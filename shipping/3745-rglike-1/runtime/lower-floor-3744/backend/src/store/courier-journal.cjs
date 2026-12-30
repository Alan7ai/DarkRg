'use strict';

const {createHash, randomUUID} = require('node:crypto');
const {isDeepStrictEqual} = require('node:util');
const {shape, BAG_WIDTH, BAG_HEIGHT} = require('./inventory-rules.cjs');
const {temporaryNativeItemId} = require('./native-item-identity.cjs');
const {designId} = require('./native-item-materialization.cjs');

const journalGrid = Object.freeze({width:BAG_WIDTH, height:BAG_HEIGHT});
const durationMs = 30_000;
const identityFields = ['pawn', 'controller', 'playerState'];
const identity = key => typeof key === 'string' && key.trim() !== '' && key !== 'None' && key.length <= 512;
function digest(event) {
  const {capturedAt, ...capture} = event.capture;
  return createHash('sha256').update(JSON.stringify({...event,capture})).digest('hex');
}
const validId = id => typeof id === 'string' && /^[1-9][0-9]{0,19}$/.test(id) && BigInt(id) < 0xffffffffffffffffn;

// New dungeon loot has no saved row. Existing IDs must belong to the selected
// character's bag or equipment, even when a journal supplies only a list of IDs.
function checkWorldIds(store, character, ids, reason) {
  if (!ids.length) return;
  const conflict = store.db.prepare(`
    SELECT 1 FROM items WHERE id IN (SELECT value FROM json_each(?))
      AND (character_id <> ? OR coalesce(json_extract(payload,'$.inventoryId'),0) NOT IN (2,3))
    LIMIT 1`).get(JSON.stringify(ids), character.id);
  if (conflict) throw new Error(reason);
}

function observedPlayer(store, character, match, event, entry, validateCapture) {
  const {capture, kind} = event;
  if (Array.isArray(capture.items)) {
    validateCapture(store, character, match, capture, kind);
    return capture.items.map(item => item.id);
  }
  const snapshot = JSON.parse(match.snapshot);
  if (capture.version !== 1 || capture.phase !== kind || capture.matchId !== match.id ||
      capture.characterId !== character.id || capture.accountId !== character.account_id ||
      !isDeepStrictEqual(capture.binding, snapshot.inventoryCaptureBinding) ||
      capture.playerKey !== entry.playerKey || capture.worldKey !== entry.worldKey ||
      !Array.isArray(capture.errors) || capture.errors.length)
    throw new Error('Invalid native courier player binding');
  const ids = capture.carriedIds;
  if (ids === null && (!event.receiver ||
      (event.receiver.inventoryId === 40 && event.receiver.expectedCount === 0))) return [];
  if (!Array.isArray(ids) || ids.length > BAG_WIDTH * BAG_HEIGHT ||
      ids.some(id => !validId(id)) || new Set(ids).size !== ids.length)
    throw new Error('Incomplete native courier backpack identities');
  // Historical recovery may run after a player moved the extracted items.
  if (match.state === 'entered')
    checkWorldIds(store, character, ids, 'Room item belongs to another inventory');
  return ids;
}

function observedCargo(store, character, receiver, carriedIds, cells) {
  const {width, height} = receiver?.grid ?? {};
  const expressman = receiver?.inventoryId === 40 && width === 6 && height === 5;
  const legacy = receiver?.inventoryId === undefined && width === BAG_WIDTH &&
    Number.isSafeInteger(height) && height >= 1 && height <= BAG_HEIGHT;
  if (!receiver || !identity(receiver.key) || !identity(receiver.inventoryKey) ||
      (!expressman && !legacy) ||
      receiver.complete !== true || !Array.isArray(receiver.slots) ||
      receiver.expectedCount !== receiver.slots.length || receiver.slots.length > width * height)
    throw new Error('Incomplete native courier grid');
  const usedCells = new Set();
  const carried = new Set(carriedIds);
  const parcelIds = new Set();
  for (const {slot,item} of receiver.slots) {
    const payload = item?.payload;
    const id = item?.id;
    if (!payload || !validId(id) || payload.itemUniqueId !== id ||
        parcelIds.has(id) || carried.has(id))
      throw new Error('Duplicated or invalid native courier item identity');
    parcelIds.add(id);
    const footprint = shape(payload.itemId);
    if (!Number.isSafeInteger(payload.itemCount) || payload.itemCount < 1 ||
        payload.itemCount > footprint.maxCount || payload.slotId !== slot)
      throw new Error('Invalid native courier item placement or count');
    for (const cell of cells(slot, footprint, receiver.grid)) {
      if (usedCells.has(cell)) throw new Error('Native courier grid contains overlapping items');
      usedCells.add(cell);
    }
  }
  checkWorldIds(store, character, [...parcelIds], 'Courier item belongs to a different inventory');
  return receiver.slots;
}

function verifyRecovery(store, match, character, final, journal, entry, opening, room, state, arrivedAt) {
  const fingerprint = store.verifyCourierSettlement(match, character, final);
  const {interaction, events} = journal;
  const expiry = events.at(-1);
  const receiver = expiry?.receiver;
  const openedAt = Date.parse(interaction?.observedAt);
  const expiresAt = Date.parse(expiry?.capture?.capturedAt);
  const finalAt = Date.parse(final.capture.capturedAt);
  if (!opening || interaction?.receiverKey !== opening.receiverKey || !identity(opening.inventoryKey) ||
      interaction.playerKey !== entry.playerKey || interaction.worldKey !== entry.worldKey ||
      !Number.isFinite(interaction.roomAgeSeconds) || interaction.roomAgeSeconds < 0 ||
      interaction.roomAgeSeconds >= durationMs / 1_000 || !Number.isFinite(openedAt) ||
      Math.abs(openedAt - interaction.roomAgeSeconds * 1_000 - arrivedAt) > 1_000 ||
      !Number.isSafeInteger(opening.deadline) || Math.abs(opening.deadline - arrivedAt - durationMs) > 1_000 ||
      expiry?.kind !== 'room-expired' || receiver?.inventoryId !== 40 || receiver.key !== opening.receiverKey ||
      !Array.isArray(receiver.slots) || !receiver.slots.length || !(openedAt < expiresAt && expiresAt <= finalAt))
    throw new Error('Recorded opening and expiry must precede the accepted extraction');

  const dispatch = store.db.prepare('SELECT deadline,cargo FROM courier_dispatch WHERE match_id=?').get(match.id);
  const shipment = store.db.prepare('SELECT manifest FROM express_shipments WHERE match_id=?').get(match.id);
  const parcels = store.db.prepare('SELECT native_id,payload,claimed_id FROM express_items WHERE match_id=?').all(match.id);
  if (parcels.some(row => row.claimed_id !== null)) throw new Error('Courier shipment already claimed');
  if (state.recoveredSettlement) {
    const cargo = JSON.stringify(state.courier);
    if (state.recoveredSettlement !== fingerprint || !room.sealed ||
        state.nativeJournal.length !== events.length || dispatch?.deadline !== room.deadline || dispatch.cargo !== cargo ||
        shipment?.manifest !== JSON.stringify(state.courier.map(row => row.item.payload)) ||
        parcels.length !== state.courier.length ||
        state.courier.some(({item}) => !parcels.some(parcel => parcel.native_id === item.id &&
          parcel.payload === JSON.stringify(item.payload))))
      throw new Error('Conflicting recovered courier shipment');
  } else if (room?.sealed || dispatch || shipment || parcels.length) {
    throw new Error('Courier room already sealed or has an existing shipment');
  }

  const extracted = new Set(final.items.map(item => item.id));
  const entered = new Map(entry.items.map(item => [item.id, item.payload]));
  const existingItem = store.db.prepare('SELECT 1 FROM items WHERE id=?');
  const existingParcel = store.db.prepare('SELECT 1 FROM express_items WHERE match_id<>? AND (native_id=? OR claimed_id=?)');
  for (const {item} of receiver.slots) {
    const id = item?.id;
    const original = entered.get(id);
    if (!validId(id) || temporaryNativeItemId(id) || !original || !item.payload ||
        designId(original.itemId) !== designId(item.payload.itemId) || original.itemCount !== item.payload.itemCount)
      throw new Error('Courier recovery requires the unchanged persistent stack from the accepted entry');
    if (extracted.has(id) || existingItem.get(id) || existingParcel.get(match.id,id,id))
      throw new Error('Courier recovery item already extracted, present or shipped');
  }
  return fingerprint;
}

function importCourierJournal(store, body, {validateCapture, receiverCells, stageCourierStock}, recovery = null) {
  return store.tx(() => {
    const {accountId, characterId, matchId, events} = body;
    const character = store.getCharacter(accountId, characterId);
    const match = store.db.prepare('SELECT * FROM matches WHERE id=? AND character_id=?').get(matchId, characterId);
    if (!['entered', 'extracted'].includes(match?.state)) throw new Error('Bound entered match required');
    if (!Array.isArray(events) || events.length < 1 || events.length > 120)
      throw new Error('Incomplete native courier journal');
    const snapshot = JSON.parse(match.snapshot);
    const entry = snapshot.inventoryEntryCapture;
    let opening = snapshot.courierOpening;
    const room = store.db.prepare('SELECT * FROM courier_rooms WHERE match_id=?').get(matchId);
    const state = room ? JSON.parse(room.inventory) : {nativeJournal:[], courier:[], player:[]};
    if (!Array.isArray(state.nativeJournal)) throw new Error('Different courier room record already active');
    if (events.length < state.nativeJournal.length) throw new Error('Stale courier journal read');
    const arrival = events[0];
    const arrivedAt = Date.parse(arrival?.capture?.capturedAt);
    if (arrival?.kind !== 'room-arrival' || !entry ||
        !Number.isFinite(arrivedAt) || arrivedAt < Date.parse(entry.capturedAt) || arrivedAt > store.clock() + 1_000 ||
        identityFields.some(field => !identity(arrival.identity?.[field])))
      throw new Error('Invalid native courier arrival');
    const recoveryFingerprint = recovery &&
      verifyRecovery(store, match, character, recovery.final, body, entry, opening, room, state, arrivedAt);
    if (!opening && body.interaction && match.state === 'entered') {
      const {receiverKey, playerKey, worldKey, roomAgeSeconds, observedAt} = body.interaction;
      const observed = Date.parse(observedAt);
      if (!identity(receiverKey) || playerKey !== entry.playerKey || worldKey !== entry.worldKey ||
          !Number.isFinite(roomAgeSeconds) || roomAgeSeconds < 0 || roomAgeSeconds >= durationMs / 1_000 ||
          !Number.isFinite(observed) || observed > store.clock() + 1_000 ||
          Math.abs(observed - roomAgeSeconds * 1_000 - arrivedAt) > 1_000)
        throw new Error('Invalid local courier interaction');
      opening = {receiverKey, inventoryKey:randomUUID(), deadline:arrivedAt + durationMs};
      snapshot.courierOpening = opening;
      store.db.prepare('UPDATE matches SET snapshot=? WHERE id=?').run(JSON.stringify(snapshot), matchId);
    }
    const deadline = room?.deadline ?? opening?.deadline ?? arrivedAt + durationMs;
    let sealed = room?.sealed === 1;
    for (const [index,event] of events.entries()) {
      const hash = digest(event);
      if (index < state.nativeJournal.length) {
        if (state.nativeJournal[index] !== hash) throw new Error('Conflicting courier journal replay');
        continue;
      }
      const {kind, seconds, capture, receiver} = event;
      if ((sealed && (kind !== 'room-abort' || state.journalAborted)) || (match.state !== 'entered' && !recovery))
        throw new Error('Courier journal already sealed');
      const elapsedMs = (seconds - arrival.seconds) * 1_000;
      const recordedAt = Date.parse(capture?.capturedAt);
      const previous = events[index - 1];
      if ((index > 0 && !['room-inventory', 'room-expired', 'room-abort'].includes(kind)) ||
          !Number.isFinite(seconds) || seconds < 0 || (previous && seconds < previous.seconds) ||
          !Number.isFinite(recordedAt) || recordedAt < arrivedAt || recordedAt > store.clock() + 1_000 ||
          (previous && recordedAt < Date.parse(previous.capture.capturedAt)) ||
          identityFields.some(field => event.identity?.[field] !== arrival.identity[field]) ||
          capture?.sequence !== entry.sequence + 1 + index)
        throw new Error('Invalid or foreign courier journal event');
      if (kind === 'room-expired') {
        if (elapsedMs < durationMs - 1 || recordedAt < deadline - 1_000)
          throw new Error('Courier countdown active');
      } else if (kind !== 'room-abort' && elapsedMs >= durationMs) {
        throw new Error('Courier inventory observed after departure');
      }
      const carriedIds = observedPlayer(store, character, match, event, entry, validateCapture);
      if (kind === 'room-abort') {
        state.journalAborted = true;
        state.courier = [];
      } else if (receiver) {
        const cargo = observedCargo(store, character, receiver, carriedIds, receiverCells);
        if ((opening || receiver.inventoryId === 40) &&
            (receiver.inventoryId !== 40 || !opening || receiver.key !== opening.receiverKey))
          throw new Error('Native courier differs from the opened courier');
        if (state.receiverKey && (state.receiverKey !== receiver.key || state.inventoryKey !== receiver.inventoryKey ||
            !isDeepStrictEqual(state.receiverGrid ?? journalGrid, receiver.grid)))
          throw new Error('Courier inventory identity changed');
        if (!index && cargo.length) throw new Error('Courier inventory was not empty at room arrival');
        state.receiverKey = receiver.key;
        state.inventoryKey = receiver.inventoryKey;
        state.receiverGrid = receiver.grid;
        state.courier = cargo;
        if (receiver.inventoryId === 40 && opening) state.localInventoryKey = opening.inventoryKey;
      } else if (kind !== 'room-arrival' && (opening || state.receiverKey || kind === 'room-inventory')) {
        throw new Error('Missing bound courier inventory observation');
      }
      state.carriedIds = carriedIds;
      if (capture.items) state.player = capture.items;
      state.nativeJournal.push(hash);
      sealed = kind === 'room-expired' || kind === 'room-abort';
    }
    if (recovery) state.recoveredSettlement = recoveryFingerprint;
    const revision = events.length - 1;
    const inventory = JSON.stringify(state);
    if (!room) {
      // The SaveGame reader records exact carried IDs, while a full inventory
      // capture already supplies its own hash. Both forms bind the arrival.
      const arrivalHash = Array.isArray(arrival.capture.items) ? arrival.capture.itemsSHA256 : digest(arrival);
      store.db.prepare('INSERT INTO courier_rooms VALUES(?,?,?,?,?,?)')
        .run(matchId, arrivalHash, deadline, revision, Number(sealed), inventory);
    } else if (revision > room.revision) {
      store.db.prepare('UPDATE courier_rooms SET revision=?,sealed=?,inventory=? WHERE match_id=?')
        .run(revision, Number(sealed), inventory, matchId);
    }
    if (state.journalAborted) {
      store.db.prepare('DELETE FROM express_items WHERE match_id=? AND claimed_id IS NULL').run(matchId);
      store.db.prepare('DELETE FROM express_shipments WHERE match_id=?').run(matchId);
      store.db.prepare('DELETE FROM courier_dispatch WHERE match_id=?').run(matchId);
    } else if (sealed && !(recovery && room?.sealed)) {
      store.db.prepare('INSERT OR IGNORE INTO courier_dispatch(match_id,deadline,cargo) VALUES(?,?,?)')
        .run(matchId, deadline, JSON.stringify(state.courier));
      stageCourierStock(store.db, recovery ? matchId : null);
    }
    return {matchId, revision, deadline, sealed, aborted:state.journalAborted === true, receiverClosed:sealed,
      remaining:sealed ? 0 : Math.max(0, Math.ceil((deadline - store.clock()) / 1_000)),
      grid:state.receiverGrid ?? journalGrid, courier:state.courier};
  });
}

module.exports = {importCourierJournal, digest, observedPlayer, observedCargo, identity, identityFields, durationMs, checkWorldIds};

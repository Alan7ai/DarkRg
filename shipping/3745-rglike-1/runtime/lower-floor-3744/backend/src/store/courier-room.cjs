'use strict';
const passiveEquipment=require("./passives/index.cjs");

// Installed beside inventory-rules.cjs only in the 3735 service copy.
const { cells, placement, shape, storageKey } = require('./inventory-rules.cjs');
const { randomUUID } = require('node:crypto');
const { itemFingerprint } = require('./match-inventory-capture.cjs');
const { allocatePersistentItemId } = require('./native-item-identity.cjs');
const { isDeepStrictEqual } = require('node:util');
const {importCourierJournal, checkWorldIds} = require('./courier-journal.cjs');
const receiverGrid = Object.freeze({width: 6, height: 5});

function receiverCells(slot, footprint, {width, height}) {
  if (!Number.isSafeInteger(slot) || slot < 0 || slot >= width * height)
    throw new Error('Receiver slot out of bounds');
  if (footprint.width > width - slot % width || footprint.height > height - Math.floor(slot / width))
    throw new Error('Item footprint crosses receiver edge');
  const occupied = [];
  for (let row = 0; row < footprint.height; row++)
    for (let column = 0; column < footprint.width; column++)
      occupied.push(slot + row * width + column);
  return occupied;
}

function validateCapture(store, character, match, capture, phase) {
  const snapshot = JSON.parse(match.snapshot);
  const entry = snapshot.inventoryEntryCapture;
  const passiveContext = passiveEquipment.worldEquipment(character,store.characterLoadout(character.account_id,character.id).state);
  const items = capture?.items;
  if (!entry || capture?.phase !== phase || capture.matchId !== match.id ||
      capture.characterId !== character.id || capture.accountId !== character.account_id ||
      !isDeepStrictEqual(capture.binding, snapshot.inventoryCaptureBinding) ||
      capture.playerKey !== entry.playerKey || capture.worldKey !== entry.worldKey ||
      !Number.isSafeInteger(capture.sequence) || capture.sequence <= entry.sequence ||
      !Array.isArray(items) || items.length > 1024 || !Array.isArray(capture.errors) || capture.errors.length ||
      !Array.isArray(capture.inventories) || capture.inventories.length !== 2 ||
      capture.itemsSHA256 !== itemFingerprint(items)) throw new Error('Incomplete room arrival capture');

  for (const inventoryId of [2, 3]) {
    const rows = capture.inventories.filter(row => row.inventoryId === inventoryId);
    const count = items.filter(item => item.payload.inventoryId === inventoryId).length;
    if (rows.length !== 1 || !rows[0].complete || rows[0].expectedCount !== count ||
        rows[0].readCount !== count) throw new Error('Incomplete room inventory');
  }
  const ids = new Set();
  for (const item of items) {
    const p = item.payload;
    if (typeof item.id !== 'string' || !/^[1-9][0-9]{0,19}$/.test(item.id) || BigInt(item.id) >= 0xffffffffffffffffn ||
        String(p.itemUniqueId) !== item.id || ids.has(item.id) || ![2, 3].includes(p.inventoryId) ||
        item.slot !== storageKey(p.inventoryId, p.slotId) || !Number.isSafeInteger(p.itemCount) ||
        p.itemCount < 1 || p.itemCount > shape(p.itemId).maxCount) throw new Error('Invalid room item');
    ids.add(item.id);
    const committedArena = snapshot.roundMode === 'rglike' && [1, 2].includes(snapshot.rglike?.version) &&
      (phase === 'final' || phase === 'rglike-cleared');
    const check = committedArena ? require('./inventory-rules.cjs').observedArenaLocation : placement;
    check({...character, items}, item, p.inventoryId, p.slotId, passiveContext);
  }
  checkWorldIds(store, character, [...ids], 'Room item belongs to another inventory');
}

function move(state, command) {
  const {itemId, destination, slot} = command;
  if (!['courier', 'backpack'].includes(destination)) throw new Error('Invalid destination');
  const deposit = destination === 'courier';
  const index = deposit ? state.player.findIndex(i => i.id === itemId && i.payload.inventoryId === 2)
                        : state.courier.findIndex(i => i.item.id === itemId);
  if (index < 0) throw new Error('Source item unavailable');
  const item = deposit ? state.player[index] : state.courier[index].item;
  const occupied = deposit ? state.courier : state.player.filter(i => i.payload.inventoryId === 2)
    .map(i => ({item: i, slot: i.payload.slotId}));
  const footprintCells = deposit
    ? (slot, footprint) => receiverCells(slot, footprint, receiverGrid)
    : cells;
  const used = new Set(occupied.flatMap(row => footprintCells(row.slot, shape(row.item.payload.itemId))));
  if (footprintCells(slot, shape(item.payload.itemId)).some(c => used.has(c))) throw new Error('Destination occupied');
  if (deposit) {
    state.player.splice(index, 1);
    state.courier.push({slot, item});
  } else {
    state.courier.splice(index, 1);
    state.player.push({...item, slot: storageKey(2, slot), payload: {...item.payload, inventoryId: 2, slotId: slot}});
  }
}

function validIdentity(key) {
  return typeof key === 'string' && key.trim().length > 0 && key.length <= 512;
}

function confirmMove(store, character, match, state, body) {
  validateCapture(store, character, match, body.capture, 'room-transfer');
  const {receiver, capture} = body;
  const previous = state.transferSequence ?? state.arrivalSequence;
  if (capture.sequence <= previous || !validIdentity(state.receiverKey) || !receiver || receiver.key !== state.receiverKey ||
      (state.inventoryKey !== undefined && receiver.inventoryKey !== state.inventoryKey) ||
      receiver.sequence !== capture.sequence || receiver.complete !== true || !Array.isArray(receiver.slots) ||
      receiver.expectedCount !== receiver.slots.length) throw new Error('Incomplete paired inventory observation');
  const cargo = new Map(state.courier.map(({slot,item}) => [item.id,{slot,item}]));
  if (cargo.size !== receiver.slots.length) throw new Error('Receiver contents differ from transfer');
  for (const row of receiver.slots) {
    const expected = cargo.get(row.id);
    if (!expected || row.slot !== expected.slot || row.itemId !== expected.item.payload.itemId ||
        row.count !== expected.item.payload.itemCount) throw new Error('Receiver item differs from transfer');
    cargo.delete(row.id);
  }
  const held = new Set(state.courier.map(row => row.item.id));
  if (capture.items.some(item => held.has(item.id))) throw new Error('Delivered item still carried');
  if (body.destination === 'backpack') {
    const expected = state.player.find(item => item.id === body.itemId);
    const observed = capture.items.find(item => item.id === body.itemId);
    if (!observed || itemFingerprint([expected]) !== itemFingerprint([observed]))
      throw new Error('Returned item missing or changed in backpack');
  }
  state.player = capture.items;
  state.transferSequence = capture.sequence;
}

const timers = new WeakMap();
function stopCourierClock(store) {
  clearTimeout(timers.get(store));
  timers.delete(store);
}

function stageCourierStock(db, matchId = null) {
  const manifest = "json_extract(r.inventory,'$.courier')";
  const rooms = db.prepare(`SELECT r.match_id,${manifest} AS cargo FROM courier_rooms r
    JOIN matches m ON m.id=r.match_id LEFT JOIN settlements s ON s.match_id=m.id
    LEFT JOIN courier_dispatch d ON d.match_id=r.match_id
    LEFT JOIN express_shipments e ON e.match_id=r.match_id
    WHERE (? IS NULL OR r.match_id=?) AND e.match_id IS NULL AND m.state IN ('entered','extracted') AND
      ((d.deadline=r.deadline AND d.cargo=${manifest}) OR
       (d.match_id IS NULL AND m.state='extracted' AND r.sealed=1 AND s.fingerprint IS NOT NULL
        AND json_type(r.inventory,'$.nativeJournal') IS NULL))`).all(matchId,matchId);
  const shipment = db.prepare('INSERT INTO express_shipments VALUES(?,?)');
  const ticketExists = db.prepare('SELECT 1 FROM express_items WHERE ticket=?');
  const ticket = db.prepare('INSERT INTO express_items(ticket,match_id,native_id,payload) VALUES(?,?,?,?)');
  for (const room of rooms) {
    const cargo = JSON.parse(room.cargo);
    if (!Array.isArray(cargo)) throw new Error('Invalid sealed courier manifest');
    const payloads = cargo.map(({item}) => {
      if (String(item.payload.itemUniqueId) !== item.id) throw new Error('Courier item identity mismatch');
      return item.payload;
    });
    shipment.run(room.match_id,JSON.stringify(payloads));
    for (const payload of payloads) {
      const id = allocatePersistentItemId(key => Boolean(ticketExists.get(key)));
      ticket.run(id,room.match_id,payload.itemUniqueId,JSON.stringify(payload));
    }
  }
}

function ensureCourierTables(db) {
  db.exec(`CREATE TABLE IF NOT EXISTS courier_rooms (
    match_id TEXT PRIMARY KEY REFERENCES matches(id), arrival_hash TEXT NOT NULL,
    deadline INTEGER NOT NULL, revision INTEGER NOT NULL, sealed INTEGER NOT NULL,
    inventory TEXT NOT NULL) STRICT;
  CREATE TABLE IF NOT EXISTS courier_dispatch (
    match_id TEXT PRIMARY KEY REFERENCES matches(id), deadline INTEGER NOT NULL, cargo TEXT NOT NULL) STRICT`);
}

function scheduleCourierClock(store) {
  stopCourierClock(store);
  if (!store.db.prepare("SELECT 1 FROM sqlite_master WHERE type='table' AND name='courier_rooms'").get()) return;
  const next = store.tx(() => {
    ensureCourierTables(store.db);
    const due = store.clock();
    store.db.prepare(`INSERT INTO courier_dispatch(match_id,deadline,cargo)
      SELECT r.match_id,r.deadline,json_extract(r.inventory,'$.courier') FROM courier_rooms r
      JOIN matches m ON m.id=r.match_id LEFT JOIN courier_dispatch d ON d.match_id=r.match_id
      WHERE m.state='entered' AND d.match_id IS NULL AND r.deadline<=?
        AND json_type(r.inventory,'$.nativeJournal') IS NULL`).run(due);
    stageCourierStock(store.db);
    return store.db.prepare(`SELECT min(r.deadline) AS deadline FROM courier_rooms r JOIN matches m ON m.id=r.match_id
      LEFT JOIN courier_dispatch d ON d.match_id=r.match_id WHERE m.state='entered' AND d.match_id IS NULL
        AND json_type(r.inventory,'$.nativeJournal') IS NULL`).get().deadline;
  });
  if (next !== null) {
    const timer = setTimeout(() => scheduleCourierClock(store), Math.max(1,next-store.clock()));
    timer.unref();
    timers.set(store,timer);
  }
}

function courierRoom(store, op, body) {
  const visits = require('./courier-visit.cjs');
  if (body.roomVisit !== undefined) {
    ensureCourierTables(store.db);
    return visits.courierVisit(store, op, body, {validateCapture, receiverCells});
  }
  if (visits.hasVisits(store.db, body.matchId)) throw new Error('Courier room visit is required');
  if (op === 'room-journal') {
    ensureCourierTables(store.db);
    return importCourierJournal(store, body, {validateCapture, receiverCells, stageCourierStock});
  }
  scheduleCourierClock(store);
  const receipt = store.tx(() => {
    const {matchId, characterId, accountId} = body;
    const character = store.getCharacter(accountId, characterId);
    const match = store.db.prepare('SELECT * FROM matches WHERE id=? AND character_id=?').get(matchId, characterId);
    if (match?.state !== 'entered') throw new Error('Entered match required');
    ensureCourierTables(store.db);
    let room = store.db.prepare('SELECT * FROM courier_rooms WHERE match_id=?').get(matchId);
    const now = store.clock();
    const snapshot = JSON.parse(match.snapshot);
    const reservedBox = snapshot.courierOpening;
    if (op === 'room-open' && body.interaction) {
      const {receiverKey, roomAgeSeconds, playerKey, worldKey, observedAt} = body.interaction;
      const entered = snapshot.inventoryEntryCapture;
      const time = Date.parse(observedAt);
      const arrivedAt = time - Math.round(roomAgeSeconds * 1000);
      if (!entered || !validIdentity(receiverKey) || receiverKey.trim() === 'None' ||
          receiverKey !== body.receiverKey || playerKey !== entered.playerKey || worldKey !== entered.worldKey ||
          !Number.isFinite(roomAgeSeconds) || roomAgeSeconds < 0 || roomAgeSeconds >= 30 ||
          !Number.isFinite(time) || arrivedAt < Date.parse(entered.capturedAt) - 1000 || time > now + 1000)
        throw new Error('Invalid local courier interaction');
      if (!room) {
        if (reservedBox && reservedBox.receiverKey !== receiverKey)
          throw new Error('Conflicting courier binding');
        const opening = reservedBox ?? {receiverKey, inventoryKey:randomUUID(), deadline:arrivedAt + 30000};
        if (opening.deadline <= now) throw new Error('Courier has departed');
        if (!reservedBox) {
          snapshot.courierOpening = opening;
          store.db.prepare('UPDATE matches SET snapshot=? WHERE id=?').run(JSON.stringify(snapshot), matchId);
        }
        return {matchId,...opening,grid:receiverGrid,pendingInventory:true};
      }
    }
    const nativeState = room && JSON.parse(room.inventory);
    if (nativeState?.nativeJournal) {
      if (op !== 'room-open' || !nativeState.localInventoryKey)
        throw new Error('Use native courier journal for this room');
      if (room.sealed || room.deadline <= now) throw new Error('Courier has departed');
      if (body.receiverKey !== nativeState.receiverKey) throw new Error('Conflicting courier binding');
      return {matchId,receiverKey:nativeState.receiverKey,inventoryKey:nativeState.localInventoryKey,
        nativeInventoryKey:nativeState.inventoryKey,deadline:room.deadline,revision:room.revision,
        remaining:Math.ceil((room.deadline - now) / 1000),grid:nativeState.receiverGrid,
        courier:nativeState.courier,carriedIds:nativeState.carriedIds};
    }
    if (op === 'room-arrive') {
      validateCapture(store, character, match, body.capture, 'room-arrival');
      if (body.receiverKey !== undefined && !validIdentity(body.receiverKey))
        throw new Error('Room receiver identity required');
      if (room) {
        const inventory = JSON.parse(room.inventory);
        if (room.arrival_hash !== body.capture.itemsSHA256 || (body.receiverKey !== undefined &&
            inventory.receiverKey !== undefined && inventory.receiverKey !== body.receiverKey))
          throw new Error('Conflicting room arrival');
        // Reopening a room from the earlier 3735 build preserves its deadline, items and revision.
        if (inventory.receiverKey === undefined && body.receiverKey !== undefined && !room.sealed && now < room.deadline) {
          inventory.receiverKey = body.receiverKey;
          room.inventory = JSON.stringify(inventory);
          store.db.prepare('UPDATE courier_rooms SET inventory=? WHERE match_id=?').run(room.inventory,matchId);
        }
      }
      if (!room) {
        if (reservedBox && body.receiverKey !== undefined && body.receiverKey !== reservedBox.receiverKey)
          throw new Error('Conflicting courier binding');
        const state = {player: body.capture.items, courier: [], arrivalSequence: body.capture.sequence,
          receiverKey:reservedBox?.receiverKey ?? body.receiverKey ?? null};
        if (reservedBox) Object.assign(state, {inventoryKey:reservedBox.inventoryKey,receiverGrid});
        store.db.prepare('INSERT INTO courier_rooms VALUES(?,?,?,0,0,?)')
          .run(matchId, body.capture.itemsSHA256, reservedBox?.deadline ?? now + 30000, JSON.stringify(state));
        room = store.db.prepare('SELECT * FROM courier_rooms WHERE match_id=?').get(matchId);
      }
    }
    if (!room) throw new Error('Room arrival required');
    const state = JSON.parse(room.inventory);
    const dispatched = op !== 'room-arrive' && store.db.prepare('SELECT 1 FROM courier_dispatch WHERE match_id=?').get(matchId);
    const remaining = room.sealed || dispatched ? 0 : Math.max(0, Math.ceil((room.deadline - now) / 1000));
    if (op === 'room-open' || op === 'room-bind') {
      if (!remaining) throw new Error('Courier has departed');
      const open = op === 'room-open';
      const {receiverKey} = body;
      if (!validIdentity(receiverKey) || receiverKey.trim() === 'None')
        throw new Error('Courier identity required');
      const inventoryKey = open ? state.inventoryKey ?? randomUUID() : body.inventoryKey;
      if (!validIdentity(inventoryKey)) throw new Error('Courier inventory identity required');
      if ((state.receiverKey != null && state.receiverKey !== receiverKey) ||
          (state.inventoryKey !== undefined && state.inventoryKey !== inventoryKey))
        throw new Error('Conflicting courier binding');
      const {width, height} = open ? receiverGrid : body.receiverGrid ?? {};
      if (width !== receiverGrid.width || height !== receiverGrid.height)
        throw new Error('Courier receiver grid must be 6x5');
      if (state.inventoryKey !== undefined && (state.receiverGrid?.width !== width || state.receiverGrid?.height !== height))
        throw new Error('Conflicting receiver grid');
      if (state.inventoryKey === undefined) {
        state.receiverKey = receiverKey;
        state.inventoryKey = inventoryKey;
        state.receiverGrid = receiverGrid;
        store.db.prepare('UPDATE courier_rooms SET inventory=? WHERE match_id=?').run(JSON.stringify(state), matchId);
      }
    } else if (op === 'room-transfer') {
      if (remaining === 0 || room.sealed) throw new Error('Courier has departed');
      if (body.revision !== room.revision) throw new Error('Refresh room inventory before moving');
      if (!validIdentity(state.inventoryKey) || state.receiverGrid?.width !== receiverGrid.width ||
          state.receiverGrid?.height !== receiverGrid.height) throw new Error('Bind the 6x5 courier receiver before moving');
      move(state, body);
      confirmMove(store, character, match, state, body);
      room.revision++;
      store.db.prepare('UPDATE courier_rooms SET revision=?,inventory=? WHERE match_id=?')
        .run(room.revision, JSON.stringify(state), matchId);
    } else if (!['room-arrive', 'room-view', 'room-depart'].includes(op)) throw new Error('Unknown room operation');
    if (op === 'room-depart') {
      if (remaining) throw new Error('Room countdown active');
      validateCapture(store, character, match, body.capture, 'room-departure');
      if (body.capture.sequence <= (state.transferSequence ?? state.arrivalSequence)) throw new Error('Stale room departure');
      if (room.sealed && body.capture.itemsSHA256 !== itemFingerprint(state.player))
        throw new Error('Conflicting departure replay');
      if (!room.sealed) {
        const held = new Set(state.courier.map(row => row.item.id));
        if (body.capture.items.some(item => held.has(item.id))) throw new Error('Delivered item still carried');
        state.player = body.capture.items;
        store.db.prepare('UPDATE courier_rooms SET sealed=1,inventory=? WHERE match_id=?')
          .run(JSON.stringify(state), matchId);
        room.sealed = 1;
      }
    }
    return {matchId, revision: room.revision, deadline: room.deadline, remaining, receiverClosed:remaining===0, sealed: Boolean(room.sealed),
      grid: receiverGrid, ...state};
  });
  if (op === 'room-arrive') scheduleCourierClock(store);
  return receipt;
}

function checkCourierExtraction(store, matchId, items) {
  if (!store.db.prepare("SELECT 1 FROM sqlite_master WHERE type='table' AND name='courier_rooms'").get()) return;
  const room = store.db.prepare('SELECT sealed,inventory FROM courier_rooms WHERE match_id=?').get(matchId);
  if (!room) return;
  const inventory = JSON.parse(room.inventory);
  if (!room.sealed) {
    // A native journal without an expiration snapshot cannot authorize a shipment.
    // The extraction itself can still settle the player's measured inventory.
    if (Array.isArray(inventory.nativeJournal)) return;
    throw new Error('Room departure has not completed');
  }
  const held = new Set(inventory.courier.map(row => row.item.id));
  if (items.some(item => held.has(item.id))) throw new Error('Delivered item still in player inventory');
}

function recoverCourierJournal(store, journal, final) {
  return importCourierJournal(store, journal, {validateCapture, receiverCells, stageCourierStock}, {final});
}

module.exports = {recoverCourierJournal, courierRoom, checkCourierExtraction, validateCapture, scheduleCourierClock, stopCourierClock};

'use strict';

const {randomUUID} = require('node:crypto');
const {
  digest, observedPlayer, observedCargo, identity, identityFields, durationMs,
} = require('./courier-journal.cjs');
const {allocatePersistentItemId} = require('./native-item-identity.cjs');

const grid = Object.freeze({width: 6, height: 5});
const timeToleranceMs = 1000;

function hasVisitsTable(db) {
  return Boolean(db.prepare("SELECT 1 FROM sqlite_master WHERE type='table' AND name='courier_room_visits'").get());
}

function hasVisits(db, matchId) {
  return hasVisitsTable(db) &&
    Boolean(db.prepare('SELECT 1 FROM courier_room_visits WHERE match_id=? LIMIT 1').get(matchId));
}

function ensureVisitTables(db) {
  db.exec(`
    CREATE TABLE IF NOT EXISTS courier_room_visits (
      match_id TEXT NOT NULL REFERENCES matches(id),
      visit INTEGER NOT NULL CHECK(visit > 0),
      arrived_at INTEGER NOT NULL,
      deadline INTEGER NOT NULL,
      sealed_at INTEGER,
      inventory TEXT NOT NULL,
      PRIMARY KEY(match_id,visit)
    ) STRICT;
    CREATE TABLE IF NOT EXISTS courier_visit_tickets (
      ticket TEXT PRIMARY KEY REFERENCES express_items(ticket),
      match_id TEXT NOT NULL,
      visit INTEGER NOT NULL,
      FOREIGN KEY(match_id,visit) REFERENCES courier_room_visits(match_id,visit)
    ) STRICT;
  `);
}

function timesForInteraction(interaction, entry, now) {
  const {receiverKey, playerKey, worldKey, roomAgeSeconds, observedAt} = interaction ?? {};
  const openedAt = Date.parse(observedAt);
  if (!identity(receiverKey) || playerKey !== entry.playerKey || worldKey !== entry.worldKey ||
      !Number.isFinite(roomAgeSeconds) || roomAgeSeconds < 0 || roomAgeSeconds >= durationMs / 1000 ||
      !Number.isFinite(openedAt) || openedAt > now + timeToleranceMs)
    throw new Error('Invalid local courier interaction');
  return {openedAt, arrivedAt: openedAt - Math.round(roomAgeSeconds * 1000)};
}

function openVisit(room, state, body, entry, now, oldest, forJournal) {
  const {interaction} = body;
  if (!interaction || (body.receiverKey !== undefined && body.receiverKey !== interaction.receiverKey))
    throw new Error('Bound courier interaction required');
  const {openedAt, arrivedAt} = timesForInteraction(interaction, entry, now);
  if (arrivedAt < oldest - timeToleranceMs || Math.abs(arrivedAt - room.arrived_at) > timeToleranceMs ||
      openedAt >= room.deadline || (!forJournal && (now >= room.deadline || room.sealed_at !== null)))
    throw new Error('Courier has departed or interaction belongs to another visit');
  if (state.opening && state.opening.receiverKey !== interaction.receiverKey)
    throw new Error('Conflicting courier receiver');
  state.opening ??= {receiverKey: interaction.receiverKey, inventoryKey: randomUUID()};
}

function readJournal(store, character, match, room, state, events, entry, helpers, now, otherCargo) {
  if (!Array.isArray(events) || !events.length || events.length > 120 || events.length < state.journal.length)
    throw new Error('Incomplete or stale courier journal');
  const arrival = events[0];
  const arrivedAt = Date.parse(arrival?.capture?.capturedAt);
  if (arrival?.kind !== 'room-arrival' || !Number.isFinite(arrivedAt) ||
      Math.abs(arrivedAt - room.arrived_at) > timeToleranceMs ||
      identityFields.some(field => !identity(arrival.identity?.[field])))
    throw new Error('Invalid native courier arrival');
  for (const [index, event] of events.entries()) {
    if (!event?.capture) throw new Error('Invalid courier journal event');
    const hash = digest(event);
    if (index < state.journal.length) {
      if (state.journal[index] !== hash) throw new Error('Conflicting courier journal replay');
      continue;
    }
    if (match.state !== 'entered' || (room.sealed_at !== null && (event.kind !== 'room-abort' || state.aborted)))
      throw new Error('Courier journal already sealed');
    const {kind, seconds, capture, receiver} = event;
    const previous = events[index - 1];
    const elapsedMs = (seconds - arrival.seconds) * 1000;
    const recordedAt = Date.parse(capture.capturedAt);
    if ((index && !['room-inventory', 'room-expired', 'room-abort'].includes(kind)) ||
        !Number.isFinite(seconds) || seconds < 0 || (previous && seconds < previous.seconds) ||
        !Number.isFinite(recordedAt) || recordedAt < arrivedAt || recordedAt > now + timeToleranceMs ||
        (previous && recordedAt < Date.parse(previous.capture.capturedAt)) ||
        identityFields.some(field => event.identity?.[field] !== arrival.identity[field]) ||
        capture.sequence !== entry.sequence + 1 + index)
      throw new Error('Invalid or foreign courier journal event');
    if (kind === 'room-expired') {
      if (elapsedMs < durationMs - 1 || now < room.deadline || recordedAt < room.deadline - timeToleranceMs)
        throw new Error('Courier countdown active');
    } else if (kind !== 'room-abort' && (elapsedMs >= durationMs || recordedAt >= room.deadline)) {
      throw new Error('Courier inventory observed after departure');
    }
    const carriedIds = observedPlayer(store, character, match, event, entry, helpers.validateCapture);
    if (carriedIds.some(id => otherCargo.has(id)))
      throw new Error('Previously dispatched courier item still carried');
    if (kind === 'room-abort') {
      state.aborted = true;
      state.courier = [];
    } else if (receiver) {
      if (receiver.inventoryId !== 40 || receiver.key !== state.opening?.receiverKey ||
          receiver.grid?.width !== grid.width || receiver.grid?.height !== grid.height ||
          (state.nativeInventoryKey && state.nativeInventoryKey !== receiver.inventoryKey))
        throw new Error('Courier journal receiver does not match this visit');
      const cargo = observedCargo(store, character, receiver, carriedIds, helpers.receiverCells);
      if ((!index && cargo.length) || cargo.some(row => otherCargo.has(row.item.id)))
        throw new Error('Courier cargo belongs to a previous visit');
      state.nativeInventoryKey = receiver.inventoryKey;
      state.courier = cargo;
    } else if (kind === 'room-inventory' || (kind === 'room-expired' && state.opening)) {
      throw new Error('Missing bound courier inventory observation');
    }
    state.carriedIds = carriedIds;
    state.journal.push(hash);
    if (kind === 'room-expired' || kind === 'room-abort')
      room.sealed_at = Math.max(recordedAt, kind === 'room-expired' ? room.deadline : room.arrived_at);
  }
}

function view(room, state, now, characterId) {
  const sealed = room.sealed_at !== null;
  const remaining = sealed ? 0 : Math.max(0, Math.ceil((room.deadline - now) / 1000));
  return {
    matchId: room.match_id, characterId, roomVisit: room.visit, deadline: room.deadline,
    revision: Math.max(0, state.journal.length - 1), sealed, sealedAt: room.sealed_at, aborted: state.aborted === true,
    receiverClosed: remaining === 0, remaining, grid, courier: state.courier,
    ...state.opening, nativeInventoryKey: state.nativeInventoryKey,
    carriedIds: state.carriedIds, pendingInventory: !state.nativeInventoryKey,
  };
}

function courierVisit(store, op, body, helpers) {
  return store.tx(() => {
    const {accountId, characterId, matchId, roomVisit: visit} = body;
    if (!Number.isSafeInteger(visit) || visit < 1) throw new Error('Invalid courier room visit');
    const character = store.getCharacter(accountId, characterId);
    const match = store.db.prepare('SELECT * FROM matches WHERE id=? AND character_id=?').get(matchId, characterId);
    if (!['entered', 'extracted'].includes(match?.state)) throw new Error('Bound entered match required');
    const snapshot = JSON.parse(match.snapshot);
    const entry = snapshot.inventoryEntryCapture;
    if (!entry || !snapshot.inventoryCaptureBinding) throw new Error('Native entry capture required');
    const db = store.db;
    if (snapshot.courierOpening || db.prepare('SELECT 1 FROM courier_rooms WHERE match_id=?').get(matchId) ||
        db.prepare('SELECT 1 FROM courier_dispatch WHERE match_id=?').get(matchId))
      throw new Error('Legacy courier is already bound to this match');
    ensureVisitTables(db);
    const visits = db.prepare('SELECT * FROM courier_room_visits WHERE match_id=? ORDER BY visit').all(matchId);
    const now = store.clock();
    let room = visits.find(row => row.visit === visit);
    const state = room ? JSON.parse(room.inventory) : {journal: [], courier: []};
    if (op === 'room-view') {
      if (!room) throw new Error('Courier visit has not arrived');
      return view(room, state, now, characterId);
    }
    if (!['room-open', 'room-journal'].includes(op)) throw new Error('Unknown courier visit operation');
    const latest = visits.at(-1);
    const previous = visits.find(row => row.visit === visit - 1);
    const oldest = previous?.sealed_at ?? Date.parse(entry.capturedAt);
    if (!room) {
      if (match.state !== 'entered' || visit !== (latest?.visit ?? 0) + 1 || (latest && latest.sealed_at === null))
        throw new Error('Prior courier room has not sealed or visit is out of order');
      const arrivedAt = op === 'room-open' ? timesForInteraction(body.interaction, entry, now).arrivedAt
        : Date.parse(body.events?.[0]?.capture?.capturedAt);
      if (!Number.isFinite(arrivedAt) || arrivedAt < oldest - timeToleranceMs || arrivedAt > now + timeToleranceMs)
        throw new Error('Invalid courier visit arrival');
      room = {match_id: matchId, visit, arrived_at: arrivedAt, deadline: arrivedAt + durationMs, sealed_at: null};
    }
    const otherStates = visits.filter(row => row.visit !== visit).map(row => JSON.parse(row.inventory));
    if (op === 'room-open') {
      if (match.state !== 'entered' || (latest && visit < latest.visit)) throw new Error('Courier visit is no longer open');
      openVisit(room, state, body, entry, now, oldest, false);
    } else {
      if (latest && visit < latest.visit && body.events?.length !== state.journal.length)
        throw new Error('A later courier visit has already arrived');
      if (body.interaction && !state.opening && match.state === 'entered')
        openVisit(room, state, body, entry, now, oldest, true);
      const otherCargo = new Set(otherStates.flatMap(other => other.courier.map(row => row.item.id)));
      readJournal(store, character, match, room, state, body.events, entry, helpers, now, otherCargo);
    }
    if (state.opening && otherStates.some(other => other.opening?.receiverKey === state.opening.receiverKey))
      throw new Error('Courier receiver already belongs to another visit');
    if (state.nativeInventoryKey && otherStates.some(other => other.nativeInventoryKey === state.nativeInventoryKey))
      throw new Error('Courier inventory already belongs to another visit');
    db.prepare(`INSERT INTO courier_room_visits VALUES(?,?,?,?,?,?)
      ON CONFLICT(match_id,visit) DO UPDATE SET sealed_at=excluded.sealed_at,inventory=excluded.inventory`)
      .run(matchId, visit, room.arrived_at, room.deadline, room.sealed_at, JSON.stringify(state));
    return view(room, state, now, characterId);
  });
}

// Called inside Store.extract after its native final capture and replay checks.
function stageVisitShipments(db, matchId, extractedIds, finalCapture) {
  if (!hasVisitsTable(db)) return;
  const rooms = db.prepare('SELECT * FROM courier_room_visits WHERE match_id=? ORDER BY visit').all(matchId);
  if (!rooms.length) return;
  const extractedAt = Date.parse(finalCapture.capturedAt);
  const receipts = [];
  const parcels = rooms.flatMap(room => {
    if (room.sealed_at === null || room.sealed_at > extractedAt)
      throw new Error('Courier visit must seal before extraction');
    const state = JSON.parse(room.inventory);
    receipts.push({roomVisit: room.visit, deadline: room.deadline, sealedAt: room.sealed_at,
      aborted: state.aborted === true, itemCount: state.courier.length});
    return state.courier.map(({item}) => ({visit: room.visit, item}));
  });
  if (parcels.some(({item}) => extractedIds.has(item.id)))
    throw new Error('Deposited express item is still in final inventory');
  if (!parcels.length) return receipts;
  db.prepare('INSERT INTO express_shipments VALUES(?,?)')
    .run(matchId, JSON.stringify(parcels.map(({item}) => item.payload)));
  const exists = db.prepare('SELECT 1 FROM express_items WHERE ticket=?');
  const ticket = db.prepare('INSERT INTO express_items(ticket,match_id,native_id,payload) VALUES(?,?,?,?)');
  const relation = db.prepare('INSERT INTO courier_visit_tickets VALUES(?,?,?)');
  for (const {visit, item} of parcels) {
    const id = allocatePersistentItemId(key => Boolean(exists.get(key)));
    ticket.run(id, matchId, item.id, JSON.stringify(item.payload));
    relation.run(id, matchId, visit);
  }
  return receipts;
}

module.exports = {courierVisit, hasVisits, stageVisitShipments};

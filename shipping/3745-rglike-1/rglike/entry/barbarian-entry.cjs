'use strict';

const BARBARIAN = 'DesignDataPlayerCharacter:Id_PlayerCharacter_Barbarian';
const STARTER_ITEM_ID = 'DesignDataItem:Id_Item_BattleAxe_1001';
const TORCH_ITEM_ID = 'DesignDataItem:Id_Item_Torch_1001';
const HEALING_POTION_ITEM_ID = 'DesignDataItem:Id_Item_HealingPotion_1001';
const starterAxe = {itemId: STARTER_ITEM_ID, slotId: 10, itemCount: 1};
// The native Barbarian defaults use slot 8 for the torch and 15 for healing.
// Slot 9 also accepts utility items. Each torch occupies its own slot and UID.
const starterConsumables = [
  {itemId: TORCH_ITEM_ID, slotId: 8, itemCount: 1},
  {itemId: TORCH_ITEM_ID, slotId: 9, itemCount: 1},
  {itemId: HEALING_POTION_ITEM_ID, slotId: 15, itemCount: 3},
];
const LOBBY_CHARACTER_INFO = 'DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES';

function requireBarbarian(classId) {
  if (classId !== BARBARIAN) {
    throw Object.assign(new Error('Roguelike entry requires a Barbarian'), {
      code: 'RGLIKE_CLASS_UNAVAILABLE'
    });
  }
}

function validStarterId(id) {
  return typeof id === 'string' && /^[1-9][0-9]{0,18}$/.test(id) &&
    BigInt(id) > 0x7fffffffn && BigInt(id) <= 0x7fffffffffffffffn;
}

function starterItemsFromSnapshot(rglike) {
  if (![1, 2].includes(rglike?.version) || typeof rglike.runId !== 'string' || !rglike.runId) {
    throw new Error('Roguelike entry starter binding is invalid');
  }
  const consumableIds = rglike.version === 1 ? [] : rglike.starterConsumableUniqueIds;
  const templates = rglike.version === 1 ? [starterAxe] : [starterAxe, ...starterConsumables];
  if (!Array.isArray(consumableIds) || consumableIds.length !== templates.length - 1 ||
      (rglike.version === 1 && Object.hasOwn(rglike, 'starterConsumableUniqueIds'))) {
    throw new Error('Roguelike entry starter binding is invalid');
  }
  const ids = [rglike.starterItemUniqueId, ...consumableIds];
  if (!ids.every(validStarterId) || new Set(ids).size !== templates.length) {
    throw new Error('Roguelike entry starter binding is invalid');
  }
  return ids.map((id, index) => ({
    id,
    slot: templates[index].slotId,
    payload: {...templates[index], inventoryId: 3, itemUniqueId: id}
  }));
}

function starterItemFromSnapshot(rglike) {
  return starterItemsFromSnapshot(rglike)[0];
}

// The caller holds a Store write transaction and persists the reservations
// after allocation. A batch reads the recorded round IDs once.
function roguelikeItemAllocator(db) {
  const {allocatePersistentItemId} = require('../../runtime/lower-floor-3744/backend/src/store/native-item-identity.cjs');
  const alreadyUsed = db.prepare(`
    SELECT 1 FROM items WHERE id=$id
    UNION ALL SELECT 1 FROM express_items WHERE native_id=$id OR ticket=$id OR claimed_id=$id
    UNION ALL SELECT 1 FROM match_item_identities WHERE native_item_id=$id OR persistent_item_id=$id
    LIMIT 1`);
  // Read numeric legacy IDs as exact decimal strings before they reach JavaScript.
  const historicalIds = `
    SELECT CAST(json_extract(snapshot, '$.rglike.starterItemUniqueId') AS TEXT) AS id FROM matches
    UNION ALL SELECT CAST(consumable.value AS TEXT) AS id
      FROM matches m, json_each(m.snapshot, '$.rglike.starterConsumableUniqueIds') consumable
    UNION ALL SELECT CAST(json_extract(gear.value, '$.uid') AS TEXT) AS id
      FROM matches m, json_each(m.snapshot, '$.rglike.gear.items') gear`;
  const history = db.prepare(historicalIds);
  let reserved;
  function existsInHistory(id) {
    if (!reserved) {
      reserved = new Set();
      for (const row of history.iterate()) {
        if (typeof row.id === 'string') reserved.add(row.id);
      }
    }
    return reserved.has(id);
  }

  const batch = new Set();
  return () => {
    const id = allocatePersistentItemId(candidate => batch.has(candidate) ||
      Boolean(alreadyUsed.get({$id: candidate})) || existsInHistory(candidate));
    batch.add(id);
    return id;
  };
}

// The UI slot belongs to the current client session. Only sample it when
// reserving a new lease. A retry or a floor transition uses the stored tier.
function readLobbyTier(clientStartUtc, directory = require('node:path').resolve(
  __dirname, '../../runtime/lower-floor-3744/client-profile/Saved/SaveGames')) {
  const start = Date.parse(clientStartUtc);
  if (!Number.isFinite(start)) return 1;
  const fs = require('node:fs');
  const file = require('node:path').join(directory, 'DNDRglTier3745.sav');
  const {decodeSlot} = require('../../framework/layout/slot.cjs');
  try {
    const stat = fs.lstatSync(file);
    if (!stat.isFile() || stat.mtimeMs < start || stat.size > 65536) return 1;
    const events = decodeSlot(fs.readFileSync(file));
    if (events.length === 2 && events[0] === 'RGLTIER1' && ['1','2','3'].includes(events[1])) {
      return Number(events[1]);
    }
  } catch (error) {
    if (error.code !== 'ENOENT' && !error.message.startsWith('Invalid Crypt transit GVAS:')) throw error;
  }
  return 1;
}

// Called inside prepareMatch so a process interruption cannot leave an
// unclassified lease locking the ordinary lobby. No real inventory is edited.
function reserveStarter(db, character, runId, clientStartUtc) {
  requireBarbarian(character.class_id);
  if (typeof runId !== 'string' || !runId) throw new Error('Roguelike entry run is required');
  const allocate = roguelikeItemAllocator(db);
  return {
    version: 2,
    runId,
    tier: readLobbyTier(clientStartUtc),
    starterItemUniqueId: allocate(),
    starterConsumableUniqueIds: starterConsumables.map(allocate)
  };
}

function bindEntryStarter(store, {accountId, characterId, matchId, runId}) {
  if (typeof runId !== 'string' || !runId) throw new Error('Roguelike entry run is required');
  return store.tx(() => {
    const character = store.getCharacter(accountId, characterId);
    requireBarbarian(character.class_id);
    const lease = store.db.prepare('SELECT state, entry_revision, snapshot FROM matches WHERE id=? AND character_id=?')
      .get(matchId, characterId);
    if (lease?.state !== 'prepared' || lease.entry_revision !== character.revision) {
      throw new Error('Roguelike entry requires a current prepared lease');
    }
    const snapshot = JSON.parse(lease.snapshot);
    if (snapshot.inventoryCaptureBinding?.runId !== runId) {
      throw new Error('Roguelike entry run does not own the lease');
    }
    if (snapshot.roundMode !== undefined || snapshot.rglike !== undefined) {
      if (snapshot.roundMode !== 'rglike' || snapshot.rglike?.runId !== runId) {
        throw new Error('Roguelike entry cannot change the lease mode or owner');
      }
      snapshot.rglike.tier ??= 1;
      if (![1, 2, 3].includes(snapshot.rglike.tier)) throw Error('Invalid Roguelike tier');
      const starterItems = starterItemsFromSnapshot(snapshot.rglike);
      return {rglike: snapshot.rglike, starterItem: starterItems[0], starterItems};
    }

    const rglike = reserveStarter(store.db, character, runId);
    snapshot.roundMode = 'rglike';
    snapshot.rglike = rglike;
    store.db.prepare('UPDATE matches SET snapshot=? WHERE id=?').run(JSON.stringify(snapshot), matchId);
    const starterItems = starterItemsFromSnapshot(rglike);
    return {rglike, starterItem: starterItems[0], starterItems};
  });
}

function buildEntryLoadout(snapshot, rglike, app) {
  requireBarbarian(snapshot.classId);
  const {codec} = app;
  const wire = codec.decode(LOBBY_CHARACTER_INFO, Buffer.from(snapshot.wire44Hex, 'hex'));
  const database = wire.characterDataBase;
  if (wire.result !== app.generic.SUCCESS || !database ||
      database.accountId !== snapshot.accountId || database.characterId !== snapshot.characterId ||
      database.characterClass !== BARBARIAN || database.gender !== snapshot.gender ||
      database.level !== snapshot.level) {
    throw new Error('Roguelike entry wire does not match the selected Barbarian');
  }
  const items = starterItemsFromSnapshot(rglike);

  const entryWire = {
    result: wire.result,
    characterDataBase: {
      accountId: database.accountId,
      accountNickname: database.accountNickname,
      nickName: database.nickName,
      characterClass: database.characterClass,
      characterId: database.characterId,
      gender: database.gender,
      level: database.level,
      CharacterItemList: items.map(item => item.payload)
    }
  };
  return {
    ...snapshot,
    items,
    wire44Hex: codec.encode(LOBBY_CHARACTER_INFO, entryWire).toString('hex')
  };
}

module.exports = {BARBARIAN, STARTER_ITEM_ID, requireBarbarian, readLobbyTier, reserveStarter, bindEntryStarter,
  starterItemFromSnapshot, starterItemsFromSnapshot, buildEntryLoadout, roguelikeItemAllocator};

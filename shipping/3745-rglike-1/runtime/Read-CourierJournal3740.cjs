'use strict';

const fs = require('node:fs');

const phase = new Map([
  ['room-arrive', 'room-arrival'],
  ['room-open', 'room-open'],
  ['room-transfer', 'room-inventory'],
  ['room-expired', 'room-expired'],
  ['room-abort', 'room-abort'],
]);
const exactId = text => {
  if (typeof text !== 'string' || !/^-?[1-9][0-9]{0,19}$/.test(text))
    throw new Error('Native courier item UID was not recorded as exact text');
  const signed = BigInt(text);
  if (signed < -(1n << 63n) || signed >= (1n << 64n) - 1n || signed === -1n)
    throw new Error('Native courier item UID is out of range');
  return BigInt.asUintN(64, signed).toString();
};

function readEvents(buffer) {
  let offset = 0;
  function bytes(length) {
    if (!Number.isSafeInteger(length) || length < 0 || offset + length > buffer.length)
      throw new Error('Incomplete courier SaveGame');
    const value = buffer.subarray(offset, offset + length);
    offset += length;
    return value;
  }
  const number = () => bytes(4).readInt32LE();
  function string() {
    const length = number();
    if (!length) return '';
    const width = length < 0 ? 2 : 1;
    const raw = bytes(Math.abs(length) * width);
    if (raw.subarray(-width).some(byte => byte !== 0))
      throw new Error('Unterminated courier SaveGame string');
    return raw.subarray(0, -width).toString(width === 2 ? 'utf16le' : 'utf8');
  }
  if (bytes(4).toString() !== 'GVAS' || number() !== 3) throw new Error('Unsupported courier SaveGame version');
  bytes(18);
  string();
  if (number() !== 3) throw new Error('Unsupported courier SaveGame custom versions');
  bytes(20 * number());
  if (!string().endsWith('/BP_CryptTransitRecord.BP_CryptTransitRecord_C') ||
      bytes(1)[0] !== 0 || string().toLowerCase() !== 'events')
    throw new Error('Unexpected courier SaveGame class');
  if (string() !== 'ArrayProperty' || number() !== 1 || string() !== 'StrProperty' || number() !== 0)
    throw new Error('Unexpected courier SaveGame event property');
  const size = number(), flags = bytes(1)[0];
  if (flags & ~0x0b || (flags & 1 && number() !== 0))
    throw new Error('Unsupported courier SaveGame property flags');
  if (flags & 2) bytes(16);
  const end = offset + size;
  const count = number();
  if (count < 1 || count > 2048) throw new Error('Invalid courier SaveGame event count');
  const lines = Array.from({length:count}, string);
  if (offset !== end || string() !== 'None' || number() !== 0 || offset !== buffer.length)
    throw new Error('Invalid courier SaveGame trailer');
  return lines;
}

function stages(lines) {
  const events = [];
  for (const line of lines) {
    if (line.startsWith('@')) {
      const match = /^@(room-arrive|room-open|room-transfer|room-expired|room-abort) ([0-9]+(?:\.[0-9]+)?)$/.exec(line);
      if (!match) throw new Error('Unknown courier SaveGame stage');
      events.push({kind:phase.get(match[1]), seconds:Number(match[2]), fields:new Map()});
    } else {
      const split = line.indexOf('=');
      const field = line.slice(0, split);
      const current = events.at(-1)?.fields;
      if (split < 1 || !current || current.has(field)) throw new Error('Invalid courier SaveGame field');
      current.set(field, line.slice(split + 1));
    }
  }
  if (events[0]?.kind !== 'room-arrival' || events.length > 120 ||
      events.slice(1).some((event,index) =>
        event.seconds < events[index].seconds || event.kind === 'room-arrival' || events[index].kind === 'room-abort' ||
        (events[index].kind === 'room-expired' && event.kind !== 'room-abort')))
    throw new Error('Invalid courier SaveGame chronology');
  return events;
}

function json(fields, key) {
  const value = fields.get(key);
  return value === undefined ? null : JSON.parse(value);
}

function observedIds(raw) {
  if (raw === null) return null;
  if (!Array.isArray(raw) || raw.length > 50) throw new Error('Invalid native item UID list');
  const ids = raw.map(exactId);
  if (ids.length !== new Set(ids).size) throw new Error('Duplicate native item UID');
  return ids;
}

// Values from the registered EDCItemLootState, EDCItemOriginType and
// EDCItemPermittedArea used by FItemData. UE exports enum names to JSON.
const itemLootStates = {None:0, Supplied:1, Looted:2, Handled:3, Allys:5};
const itemOriginTypes = {None:0, Found:1, Crafted:2, Bounty:3};
const itemPermittedAreas = {None:0, All:1, DungeonOnly:2, TavernOnly:3, ExpeditionOnly:4};

function nativeEnum(value, names, enumType) {
  if (Number.isInteger(value) && Object.values(names).includes(value)) return value;
  if (typeof value === 'string') {
    const prefix = enumType + '::';
    const name = value.startsWith(prefix) ? value.slice(prefix.length) : value;
    if (Object.hasOwn(names, name)) return names[name];
  }
  throw new Error('Invalid native ' + enumType);
}

function nativeAssetId(value, optional = false) {
  if (optional && (value === '' || value === 'None:None')) return null;
  // FPrimaryAssetId normally exports Type:Name using its native text formatter.
  if (value && typeof value === 'object') {
    const type = value.primaryAssetType?.name ?? value.primaryAssetType;
    const name = value.primaryAssetName;
    if (typeof type === 'string' && typeof name === 'string') return nativeAssetId(`${type}:${name}`, optional);
  }
  if (typeof value === 'string' && /^[^:\s]+:[^:\s]+$/.test(value) &&
      !value.startsWith('None:') && !value.endsWith(':None')) return value;
  throw new Error('Incomplete native courier asset ID');
}

function nativeCargoItem(row, id, slot, count) {
  const native = row?.native;
  if (!native || exactId(row.uid) !== id || row.slot !== slot || native.itemCount !== count ||
      !Number.isInteger(native.itemAmmoCount) || native.itemAmmoCount < 0 ||
      !Number.isInteger(native.itemContentsCount) || native.itemContentsCount < 0 ||
      typeof native.tradable !== 'boolean') throw new Error('Native courier item does not match the verified grid');

  // Same SItem projection as the accepted native inventory capture: the
  // current storage supplies the position, and the owning ItemData supplies item state.
  const nick = native.originNickname;
  const meta = native.metaData;
  if (!nick || typeof nick.originalNickName !== 'string' || typeof nick.streamingModeNickName !== 'string' ||
      !meta || meta.soulHeart_AccountId !== '' || meta.soulHeart_PartyId !== '')
    throw new Error('Incomplete or unsupported native courier item metadata');

  const secondaryEnchantArray = [];
  function properties(values, primary) {
    if (!Array.isArray(values) || values.length > 128) throw new Error('Incomplete native courier item properties');
    return values.map((property, index) => {
      const propertyTypeId = nativeAssetId(property?.propertyTypeId);
      const propertyValue = property.propertyValue;
      if (!Number.isSafeInteger(propertyValue)) throw new Error('Invalid native courier property value');
      const materialItemId = nativeAssetId(property.enchantSourceItemId, true);
      if (materialItemId !== null) {
        if (primary) throw new Error('Native primary enchant has no courier persistence field');
        secondaryEnchantArray.push({propertyIndex:index, materialItemId});
      }
      return {propertyTypeId, propertyValue};
    });
  }
  const primaryPropertyArray = properties(native.itemDataPrimaryPropertyArray, true);
  const secondaryPropertyArray = properties(native.itemDataSecondaryPropertyArray, false);
  if (!Array.isArray(native.permittedAreas) || native.permittedAreas.length > 64)
    throw new Error('Incomplete native courier permitted areas');
  const permittedAreaArray = native.permittedAreas.map(area => ({type:nativeEnum(area, itemPermittedAreas, 'EDCItemPermittedArea')}));
  const payload = {itemUniqueId:id, itemId:nativeAssetId(native.itemId), inventoryId:2, slotId:slot,
    itemCount:count, itemAmmoCount:native.itemAmmoCount, itemContentsCount:native.itemContentsCount,
    lootState:nativeEnum(native.lootState, itemLootStates, 'EDCItemLootState'),
    originType:nativeEnum(native.itemOriginType, itemOriginTypes, 'EDCItemOriginType'),
    originNickName:nick.originalNickName, originSteamingModeNickName:nick.streamingModeNickName,
    tradable:Number(native.tradable), primaryPropertyArray, secondaryPropertyArray, secondaryEnchantArray, permittedAreaArray};
  return {slot, item:{id, slot:-(slot + 1), payload}};
}

function cargoRows(fields, ids, entryItems) {
  const exact = json(fields, 'CargoItems');
  const slots = json(fields, 'CargoSlots');
  const counts = json(fields, 'CargoCounts');
  if (exact !== null) {
    if (!Array.isArray(exact) || exact.length !== ids.length)
      throw new Error('Incomplete native courier payloads');
    const expected = new Set(ids);
    return exact.map((row, index) => {
      const id = exactId(row?.id);
      const payload = row?.payload;
      if (!expected.delete(id) || exactId(payload?.itemUniqueId) !== id ||
          !Number.isInteger(row.slot) || row.slot !== payload.slotId ||
          (slots !== null && (id !== ids[index] || row.slot !== slots[index])) ||
          (counts !== null && payload.itemCount !== counts[index]))
        throw new Error('Native courier payload does not match the observed grid');
      return {slot:row.slot, item:{id, slot:-(row.slot + 1), payload:{...payload,itemUniqueId:id}}};
    });
  }
  if (!ids.length) return [];
  if (!Array.isArray(slots) || !Array.isArray(counts) || slots.length !== ids.length || counts.length !== ids.length)
    throw new Error('Exact cargo slots, quantities and payloads are unavailable');
  if (slots.some(slot => !Number.isSafeInteger(slot) || slot < 0) ||
      counts.some(count => !Number.isSafeInteger(count) || count < 1))
    throw new Error('Invalid native courier grid positions or counts');
  const native = json(fields, 'CargoRows');
  if (native !== null) {
    if (!Array.isArray(native) || (native.length !== 0 && native.length !== ids.length))
      throw new Error('Incomplete owning native courier item data');
    if (native.length) return ids.map((id,index) => nativeCargoItem(native[index], id, slots[index], counts[index]));
  }
  const known = new Map(entryItems.map(item => [item.id, item]));
  return ids.map((id,index) => {
    const previous = known.get(id);
    const slot = slots[index];
    if (!previous || !Number.isInteger(slot) || previous.payload.itemCount !== counts[index])
      throw new Error('Native courier payload is unavailable for a new or changed item');
    return {slot,item:{...previous,slot:-(slot + 1),payload:{...previous.payload,inventoryId:2,slotId:slot}}};
  });
}

function envelope(entry, events, modifiedAt) {
  const {accountId,characterId,matchId,capture} = entry;
  const entryTime = Date.parse(capture.capturedAt);
  if (!Number.isFinite(entryTime) || modifiedAt < entryTime) return null;
  const latest = events.at(-1).seconds;
  const estimatedArrival = modifiedAt - (latest - events[0].seconds) * 1000;
  if (estimatedArrival < entryTime - 1_000)
    throw new Error('Courier SaveGame predates the active match');
  const journal = [];
  let interaction;
  const arrival = events[0];
  const aborted = events.at(-1).kind === 'room-abort';
  for (const {kind,seconds,fields} of events) {
    if (kind === 'room-open') {
      const receiverKey = fields.get('OpenedCourier');
      const roomAgeSeconds = seconds - arrival.seconds;
      if (!receiverKey || receiverKey === 'None' || receiverKey.length > 512 ||
          (interaction && interaction.receiverKey !== receiverKey) ||
          roomAgeSeconds < 0 || roomAgeSeconds >= 30 ||
          ['Pawn', 'Controller', 'PlayerState'].some(field => !fields.get(field) ||
            fields.get(field) !== arrival.fields.get(field)))
        throw new Error('Invalid courier interaction observation');
      interaction = {receiverKey,roomAgeSeconds,playerKey:capture.playerKey,worldKey:capture.worldKey,
        observedAt:new Date(Math.max(entryTime, modifiedAt - (latest - seconds) * 1000)).toISOString()};
      continue;
    }
    try {
      const ids = observedIds(json(fields, 'CargoIds'));
      const observedSlots = json(fields, 'CargoSlots');
      if (Array.isArray(observedSlots) && observedSlots.length > 0 && ids?.length !== observedSlots.length)
        throw new Error('Occupied courier slots are missing exact item IDs at ' + kind);
      const emptyUnopened = fields.get('CargoActor') === 'None' && fields.get('CargoBox') === 'None' &&
        ids?.length === 0 && fields.get('Cargo') === '{}';
      if (kind === 'room-expired' && emptyUnopened && interaction)
        throw new Error('Opened courier inventory was not verified at expiration');
      let receiver;
      if (kind !== 'room-abort' && !emptyUnopened && ids && fields.get('CargoActor') && fields.get('CargoBox')) {
        const width = json(fields, 'CargoWidth');
        const height = json(fields, 'CargoHeight');
        const inventoryId = json(fields, 'CargoInventoryId');
        const expressman = inventoryId === 40 && width === 6 && height === 5;
        const legacy = inventoryId === null && width === 10 &&
          Number.isSafeInteger(height) && height >= 1 && height <= 5;
        if (!expressman && !legacy)
          throw new Error('Courier grid dimensions were not verified');
        if (expressman && (!interaction || fields.get('CargoActor') !== interaction.receiverKey ||
            !Array.isArray(observedSlots) || observedSlots.length !== ids.length ||
            !Array.isArray(json(fields, 'CargoCounts')) || json(fields, 'CargoCounts').length !== ids.length))
          throw new Error('Native courier grid was not bound to the observed interaction and complete slot/count arrays');
        receiver = {key:fields.get('CargoActor'),inventoryKey:fields.get('CargoBox'),
          grid:{width,height},complete:true,expectedCount:ids.length,
          slots:cargoRows(fields, ids, capture.items), ...(expressman && {inventoryId})};
      } else if (!emptyUnopened && !['room-arrival','room-abort'].includes(kind)) {
        throw new Error('Courier grid was not verified at ' + kind);
      }
      const carriedIds = observedIds(json(fields, 'PlayerIds'));
      if (receiver && carriedIds === null && (receiver.inventoryId !== 40 || receiver.slots.length))
        throw new Error('Native character backpack was not verified');
      journal.push({kind,seconds,identity:{pawn:fields.get('Pawn'),controller:fields.get('Controller'),
        playerState:fields.get('PlayerState')},capture:{
        accountId,characterId,matchId,version:1,phase:kind,binding:capture.binding,
        playerKey:capture.playerKey,worldKey:capture.worldKey,sequence:capture.sequence + journal.length + 1,
        capturedAt:new Date(Math.max(entryTime, modifiedAt - (latest - seconds) * 1000)).toISOString(),
        errors:[],carriedIds}, ...(receiver && {receiver})});
    } catch (error) {
      // A partial frame while the panel mounts is not a completed grid move.
      // An aborted room can discard an incomplete expiration observation.
      if (kind !== 'room-inventory' && !(aborted && kind === 'room-expired')) throw error;
    }
  }
  return {accountId,characterId,matchId,events:journal,...(interaction && {interaction})};
}

function readJournal(source, entry, gameLog) {
  const before = fs.statSync(source);
  if (before.mtimeMs < Date.parse(entry.capture.capturedAt)) return null;
  if (before.size < 4 || before.size > 4 * 1024 * 1024) throw new Error('Invalid courier SaveGame size');
  const data = fs.readFileSync(source);
  const after = fs.statSync(source);
  if (after.mtimeMs !== before.mtimeMs || data.length !== before.size || data.length !== after.size)
    throw new Error('Courier SaveGame was changing');
  const events = stages(readEvents(data));
  const expiry = events.find(event => event.kind === 'room-expired');
  if (expiry?.fields.get('CargoLogExport') === 'ue-properties-v1' && events.at(-1).kind !== 'room-abort') {
    if (!gameLog) throw new Error('Missing game log for this courier session');
    const fields = expiry.fields;
    const expiryTime = after.mtimeMs - (events.at(-1).seconds - expiry.seconds) * 1000;
    const {readExport} = require('./Read-CourierExport3740.cjs');
    const {inventoryFields} = require('./courier-inventory-text.cjs');
    const report = readExport(gameLog, fields.get('CargoBox'), fields.get('PlayerBag'), expiryTime);
    const decoded = inventoryFields(report);
    for (const key of ['CargoIds','CargoSlots','CargoCounts','CargoRows','PlayerIds']) {
      if (!Array.isArray(decoded[key])) throw new Error('Incomplete courier export: ' + key);
      fields.set(key, JSON.stringify(decoded[key]));
    }
  }
  return envelope(entry, events, after.mtimeMs);
}

if (require.main === module) {
  try {
    const [source, entryPath, gameLog] = process.argv.slice(2);
    const entry = JSON.parse(fs.readFileSync(entryPath, 'utf8').replace(/^\uFEFF/,''));
    process.stdout.write(JSON.stringify(readJournal(source, entry, gameLog)));
  } catch (error) {
    process.stderr.write(error.message + '\n');
    process.exitCode = 1;
  }
}

module.exports = {readEvents, stages, envelope};

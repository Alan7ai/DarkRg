'use strict';

const {readFileSync} = require('node:fs');
const {join} = require('node:path');

let dungeonOnlyByAsset;

function assetIsDungeonOnly(itemId) {
  if (!dungeonOnlyByAsset) {
    // Existing complete V2 item catalog. Index 23 is the boolean read by the
    // native ItemInfo converter when it appends the DungeonOnly area.
    const catalog = JSON.parse(readFileSync(join(__dirname, '../research/evidence/3094-native-all-item-catalog.json'), 'utf8'));
    if (catalog.failedCount !== 0 || catalog.decodedCount !== catalog.indexedCount ||
        catalog.records.length !== catalog.decodedCount || !catalog.records.length)
      throw new Error('Incomplete native item asset catalog');
    const entries = new Map();
    for (const record of catalog.records) {
      const id = record.decoded?.Name;
      const flag = record.decoded?.Properties?.['bIsDungeonOnly[23]'];
      if (record.id !== `DesignDataItem:${id}` || record.decoded.Type !== 'DCItemDataAsset' ||
          !record.decoded.Properties || entries.has(id) || (flag !== undefined && typeof flag !== 'boolean'))
        throw new Error('Invalid native item asset catalog record');
      entries.set(id, flag === true);
    }
    dungeonOnlyByAsset = entries;
  }
  const name = itemId.slice(itemId.indexOf(':') + 1);
  if (!dungeonOnlyByAsset.has(name)) throw new Error(`Unknown native courier item asset ${itemId}`);
  return dungeonOnlyByAsset.get(name);
}

// UE 5.8 FProperty text: (Field=Value,...), (Value,...) and ((Key,Value),...).
// Integer tokens stay strings until the schema identifies a bounded number or UID.
function readProperty(text, label) {
  if (typeof text !== 'string' || !text.trim() || text.length > 2_000_000)
    throw new Error(`Missing or oversized ${label}`);
  let at = 0;
  function fail(message) { throw new Error(`${label} at ${at}: ${message}`); }
  function skip() { while (/\s/.test(text[at] ?? '')) at++; }
  function quoted(quote) {
    const escaped = {'\\':'\\', '"':'"', "'":"'", n:'\n', r:'\r', t:'\t'};
    let result = '';
    for (at++; at < text.length;) {
      const c = text[at++];
      if (c === quote) return result;
      if (c !== '\\') { result += c; continue; }
      const escape = text[at++];
      if (!Object.hasOwn(escaped, escape)) fail('Unsupported string escape');
      result += escaped[escape];
    }
    fail('Unterminated quoted value');
  }
  function value(depth) {
    skip();
    if (depth > 32) fail('Too many nested properties');
    if (text[at] === '"' || text[at] === "'") return quoted(text[at]);
    if (text[at] !== '(') {
      const start = at;
      while (at < text.length && !/[(),=\s]/.test(text[at])) {
        // A hard object reference may be Class'/Game/Package.Asset'.
        if (text[at] === '"' || text[at] === "'") quoted(text[at]);
        else at++;
      }
      if (start === at) fail('Expected property value');
      return text.slice(start, at);
    }
    at++;
    skip();
    if (text[at] === ')') { at++; return []; }
    const named = /^[A-Za-z_][A-Za-z0-9_]*(?:\[\d+\])?\s*=/.test(text.slice(at));
    const entries = named ? new Map() : [];
    for (;;) {
      if (named) {
        const field = /^([A-Za-z_][A-Za-z0-9_]*(?:\[\d+\])?)\s*=/.exec(text.slice(at));
        if (!field) fail('Expected named property');
        at += field[0].length;
        const key = field[1].toLowerCase();
        if (entries.has(key)) fail(`Duplicate property ${field[1]}`);
        skip();
        // FArrayProperty prints no characters for an empty array in a struct.
        entries.set(key, text[at] === ',' || text[at] === ')' ? [] : value(depth + 1));
      } else {
        entries.push(value(depth + 1));
      }
      skip();
      if (text[at] === ')') { at++; return entries; }
      if (text[at++] !== ',') fail('Expected comma or closing parenthesis');
      skip();
    }
  }
  const result = value(0);
  skip();
  if (at !== text.length) fail('Trailing property text');
  return result;
}

function fields(value, label) {
  if (value instanceof Map) return value;
  if (Array.isArray(value) && value.length === 0) return new Map();
  throw new Error(`Expected UE struct for ${label}`);
}

function list(value, limit, label) {
  if (!Array.isArray(value) || value.length > limit) throw new Error(`Incomplete or invalid ${label}`);
  return value;
}

function required(values, name) {
  const key = name.toLowerCase();
  if (!values.has(key)) throw new Error(`Missing native property ${name}`);
  return values.get(key);
}

function integer(value, min, max, label) {
  if (typeof value !== 'string' || !/^-?(0|[1-9][0-9]{0,9})$/.test(value))
    throw new Error(`Invalid native integer ${label}`);
  const result = Number(value);
  if (result < min || result > max) throw new Error(`Out-of-range native integer ${label}`);
  return result;
}

function uid(value) {
  // FDCItemId inherits DCInt64IdBase._. Also accept its native scalar text.
  const text = value instanceof Map ? required(value, '_') : value;
  if (typeof text !== 'string' || !/^-?[1-9][0-9]{0,19}$/.test(text))
    throw new Error('Native courier UID was not an exact decimal');
  const id = BigInt(text);
  if (id < -(1n << 63n) || id >= (1n << 64n) - 1n || id === -1n)
    throw new Error('Native courier UID is out of range');
  return BigInt.asUintN(64, id).toString();
}

function valuesById(text, limit, label) {
  const result = new Map();
  for (const pair of list(readProperty(text, label), limit, label)) {
    if (!Array.isArray(pair) || pair.length !== 2) throw new Error(`Invalid TMap entry in ${label}`);
    const key = uid(pair[0]);
    const item = fields(pair[1], `${label} item`);
    if (uid(required(item, 'Id')) !== key) throw new Error(`TMap key and item UID differ in ${label}`);
    if (result.has(key)) throw new Error(`Duplicate item UID in ${label}`);
    result.set(key, item);
  }
  return result;
}

function nativeEnum(value, type, names) {
  if (typeof value === 'string') {
    const prefix = `${type}::`;
    const name = value.startsWith(prefix) ? value.slice(prefix.length) : value;
    if (Object.hasOwn(names, name)) return names[name];
    if (/^[0-9]{1,2}$/.test(value) && Object.values(names).includes(Number(value))) return Number(value);
  }
  throw new Error(`Unknown native ${type}`);
}

function bool(value, label) {
  if (typeof value === 'string' && /^(true|1)$/i.test(value)) return true;
  if (typeof value === 'string' && /^(false|0)$/i.test(value)) return false;
  throw new Error(`Invalid native bool ${label}`);
}

const lootStates = {None:0, Supplied:1, Looted:2, Handled:3, Allys:5};
const originTypes = {None:0, Found:1, Crafted:2, Bounty:3};
const permittedAreas = {None:0, All:1, DungeonOnly:2, TavernOnly:3, ExpeditionOnly:4};

// UE omits fields that equal a struct element's constructed defaults. These
// values were checked against the native FDCItemInfo constructor at 0x60434C0.
const itemDefaults = {Stack:'1', AmmoCount:'0', InnerStack:'0', LootState:'0',
  bCanTrade:'true', PermittedArea:'1', bIsTavernOnly:'false', bIsExpeditionOnly:'false'};

function itemField(item, name) {
  return item.get(name.toLowerCase()) ?? itemDefaults[name];
}

function assetId(value, optional = false) {
  if (value instanceof Map) {
    const rawType = required(value, 'PrimaryAssetType');
    const type = rawType instanceof Map ? required(rawType, 'Name') : rawType;
    return assetId(`${type}:${required(value, 'PrimaryAssetName')}`, optional);
  }
  if (optional && (value === '' || value === 'None:None')) return 'None:None';
  if (typeof value === 'string' && /^(?!None:)[A-Za-z0-9_]+:(?!None$)[A-Za-z0-9_]+$/.test(value)) return value;
  throw new Error('Incomplete native primary asset ID');
}

function itemAsset(value) {
  if (typeof value === 'string') {
    const path = /^(?:[\w/.]+')?\/Game\/DungeonCrawler\/Data\/Generated\/V2\/Item\/Item\/(Id_Item_[A-Za-z0-9_]+)\.\1'?$/.exec(value);
    if (path) return `ItemData:${path[1]}`;
  }
  const id = assetId(value);
  if (!/^(?:ItemData|DesignDataItem):Id_Item_[A-Za-z0-9_]+$/.test(id))
    throw new Error('Invalid native courier item asset ID');
  return id.replace(/^DesignDataItem:/, 'ItemData:');
}

function itemProperties(value, primary, label, typeProperty) {
  return list(value, 128, label).map(entry => {
    const record = fields(entry, label);
    const enchantSourceItemId = record.has('enchantsourceitemid')
      ? assetId(record.get('enchantsourceitemid'), true) : 'None:None';
    if (primary && enchantSourceItemId !== 'None:None') throw new Error('Unsupported primary enchant source');
    return {
      // The effect record and its cached ItemData use two prefixes for the same type.
      propertyTypeId:assetId(required(record, typeProperty))
        .replace(/^ItemPropertyTypeData:/, 'DesignDataItemPropertyType:'),
      propertyValue:integer(required(record, 'PropertyValue'), -2147483648, 2147483647, 'PropertyValue'),
      enchantSourceItemId,
    };
  });
}

function count(item, name, minimum = 0) {
  return integer(itemField(item, name), minimum, 2147483647, name);
}

function nickname(origin) {
  const names = fields(origin.get('originnickname') ?? [], 'OriginNickname');
  // FString members in the constructed Nickname default to the empty string.
  return {originalNickName:names.get('originalnickname') ?? '', streamingModeNickName:names.get('streamingmodenickname') ?? ''};
}

function soulHeart(item) {
  const heart = fields(item.get('soulheartinfo') ?? [], 'SoulHeartInfo');
  for (const key of ['accountid', 'partyid']) {
    if (heart.has(key) && (fields(heart.get(key), key).get('_') ?? '') !== '')
      throw new Error('Unsupported native courier soul-heart metadata');
  }
  if (heart.has('nickname') && fields(heart.get('nickname'), 'SoulHeartInfo.NickName').size ||
      heart.has('itemskindata') && heart.get('itemskindata') !== 'None')
    throw new Error('Unsupported native courier soul-heart metadata');
  return {soulHeart_AccountId:'', soulHeart_PartyId:''};
}

function propertyArray(item, primary) {
  const name = primary ? 'PrimaryProperties' : 'SecondaryProperties';
  const cache = primary ? 'PrimaryItemDataProperties' : 'SecondaryItemDataProperties';
  // The stock FDCItemInfo to FItemData converter iterates the effect records.
  const values = itemProperties(item.get(name.toLowerCase()) ?? [], primary, name, 'PropertyId');
  const cacheValue = item.get(cache.toLowerCase());
  if (cacheValue !== undefined) {
    const cached = itemProperties(cacheValue, primary, cache, 'PropertyTypeId');
    if (JSON.stringify(values) !== JSON.stringify(cached)) throw new Error(`Native ${name} cache differs from the effect records`);
  }
  return values;
}

function cargoNativeItem(item) {
  const origin = fields(item.get('itemorigininfo') ?? [], 'ItemOriginInfo');
  const itemCount = count(item, 'Stack', 1);
  const originNickname = nickname(origin);
  if (Object.values(originNickname).some(value => typeof value !== 'string'))
    throw new Error('Invalid native courier nickname');
  const itemId = itemAsset(required(item, 'DataAsset'));
  const area = nativeEnum(itemField(item, 'PermittedArea'), 'EDCItemPermittedArea', permittedAreas);
  const dungeonOnly = assetIsDungeonOnly(itemId);
  if (area === 2 && !dungeonOnly) throw new Error('Native PermittedArea disagrees with the item asset');
  const areas = dungeonOnly ? [2] : [];
  for (const [label, code] of [['bIsTavernOnly', 3], ['bIsExpeditionOnly', 4]]) {
    if (bool(itemField(item, label), label)) areas.push(code);
    else if (area === code) throw new Error(`Native PermittedArea disagrees with ${label}`);
  }
  return {
    itemId,
    itemCount,
    itemAmmoCount:count(item, 'AmmoCount'),
    itemContentsCount:count(item, 'InnerStack'),
    tradable:bool(itemField(item, 'bCanTrade'), 'bCanTrade'),
    lootState:nativeEnum(itemField(item, 'LootState'), 'EDCItemLootState', lootStates),
    itemOriginType:nativeEnum(origin.get('itemorigintype') ?? '0', 'EDCItemOriginType', originTypes),
    originNickname,
    metaData:soulHeart(item),
    itemDataPrimaryPropertyArray:propertyArray(item, true),
    itemDataSecondaryPropertyArray:propertyArray(item, false),
    permittedAreas:areas,
  };
}

function inventoryFields({cargoValues, cargoData, bagValues}) {
  const cargo = valuesById(cargoValues, 30, 'cargo Values');
  const bag = valuesById(bagValues, 50, 'backpack Values');
  const inventory = fields(readProperty(cargoData, 'cargo InventoryData'), 'InventoryData');
  const items = list(required(inventory, 'Items'), 30, 'InventoryData.Items');
  if (items.length !== cargo.size) throw new Error('Cargo Values and InventoryData item counts differ');
  const slots = new Set();
  const rows = [];
  for (const element of items) {
    const record = fields(element, 'InventoryData.Items element');
    const item = fields(required(record, 'Value'), 'InventoryData.Items.Value');
    const id = uid(required(item, 'Id'));
    const slot = integer(required(record, 'Index'), 0, 29, 'cargo Index');
    if (!cargo.has(id)) throw new Error('Missing or duplicate cargo UID in InventoryData');
    if (slots.has(slot)) throw new Error('Duplicate cargo slot in InventoryData');
    if (bag.has(id)) throw new Error('Native cargo item still exists in the backpack');
    const live = cargo.get(id);
    if (count(live, 'Stack', 1) !== count(item, 'Stack', 1))
      throw new Error('Cargo Values and InventoryData stack counts differ');
    const native = cargoNativeItem(item);
    if (JSON.stringify(native) !== JSON.stringify(cargoNativeItem(live)))
      throw new Error('Cargo Values and InventoryData item details differ');
    slots.add(slot);
    cargo.delete(id);
    rows.push({uid:id, slot, native});
  }
  rows.sort((a, b) => a.slot - b.slot);
  return {
    CargoIds:rows.map(row => row.uid),
    CargoSlots:rows.map(row => row.slot),
    CargoCounts:rows.map(row => row.native.itemCount),
    CargoRows:rows,
    PlayerIds:[...bag.keys()],
  };
}

module.exports = {inventoryFields};

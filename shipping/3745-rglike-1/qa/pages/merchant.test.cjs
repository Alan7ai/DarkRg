'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const root = path.resolve(__dirname, '../..');
const src = path.join(root, 'runtime/lower-floor-3744/backend/src');
const pages = require(path.join(src, 'app/pages-merchant.cjs'));
const {loadSchema} = require(path.join(src, 'protocol/schema.cjs'));
const {Codec} = require(path.join(src, 'protocol/codec.cjs'));
const schema = loadSchema(path.join(root, 'research/evidence/descriptors'));
const commands = schema.enums['DC.Packet.PacketCommand'].values;
const codec = new Codec(schema);
const app = Object.freeze({
  generic: schema.enums['DC.Packet.PacketResult'].values,
  merchantAssets: Object.freeze(['Id_Merchant_Squire', 'Id_Merchant_Cockatrice'])
});
const squire = 'DesignDataMerchant:Id_Merchant_Squire';
const cockatrice = 'DesignDataMerchant:Id_Merchant_Cockatrice';

function check(id, input, expected) {
  const name = Object.keys(commands).find(key => commands[key] === id);
  const response = name.replace(/^C2S_/, 'S2C_').replace(/_REQ$/, '_RES');
  assert.equal(commands[response], id + 1);
  const req = 'DC.Packet.S' + name;
  const res = 'DC.Packet.S' + response;
  const request = Object.freeze(codec.decode(req, codec.encode(req, input)));
  const body = pages[name]({app, request, name, context: Object.freeze({})});
  assert.deepEqual(body, expected);
  const decoded = codec.decode(res, codec.encode(res, body));
  for (const [field, value] of Object.entries(expected)) {
    if (Array.isArray(value)) assert.equal(Object.hasOwn(decoded, field), false);
    else assert.equal(decoded[field], typeof decoded[field] === 'bigint' ? BigInt(value) : value);
  }
}

test('merchant pages add only the ten missing reads and leave established routes alone', () => {
  assert.deepEqual(Object.keys(pages).map(k => commands[k]).sort((a, b) => a - b),
    [1367, 1371, 1376, 1450, 1452, 1466, 1495, 1500, 1502, 4017]);
  check(1367, {}, {remainResetTimeMS: 0, canReRoll: 0, resetTermMS: 0});
  check(1371, {}, {infos: []});
  check(1376, {}, {recoveryFlag: 0});
  check(1452, {}, {equipBaseGears: []});
  check(1466, {}, {gearSets: []});
});

test('Cockatrice reward stock and Squire base gear terminate in one empty reply', () => {
  for (let i = 0; i < 2; i++) {
    check(1495, {merchantId: cockatrice}, {result: 1, loopMessageFlag: 0, stockList: []});
    check(1450, {merchantId: squire}, {result: 1, loopMessageFlag: 0, baseGears: []});
  }
  check(1450, {merchantId: cockatrice}, {result: 751, loopMessageFlag: 0, baseGears: []});
  check(1495, {merchantId: 'Id_Merchant_Cockatrice'}, {result: 60, loopMessageFlag: 0, stockList: []});
  check(1495, {}, {result: 60, loopMessageFlag: 0, stockList: []});
});

test('empty delivery pages do not consume an Express ticket or mark a parcel read', () => {
  check(1500, {}, {infos: [], pageIndex: 0, pageMax: 0});
  check(1500, {pageIndex: 2, parcelsPerPage: 10}, {infos: [], pageIndex: 2, pageMax: 0});
  check(1500, {pageIndex: -1, parcelsPerPage: -1}, {infos: [], pageIndex: 0, pageMax: 0});
  check(1502, {parcelIndex: 42}, {result: 1280});
  check(1502, {}, {result: 1280});
});

test('workshop reward list echoes the requested identifier and cannot grant items', () => {
  const workshopId = 'Id_Workshop_ArmorySmithy';
  check(4017, {workshopId}, {result: 1, workshopId, rewards: []});
  check(4017, {}, {result: 10, workshopId: '', rewards: []});
});

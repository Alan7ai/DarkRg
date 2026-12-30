'use strict';

// Reads a completed 3745 session and the candidate's TCP audit only. No Store,
// player database, sockets, game files, service startup or client interaction.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {loadSchema} = require('../../runtime/lower-floor-3744/backend/src/protocol/schema.cjs');
const {Codec} = require('../../runtime/lower-floor-3744/backend/src/protocol/codec.cjs');
const base = path.resolve(__dirname, '../..');
const read = file => fs.readFileSync(path.join(base, file), 'utf8').replace(/^\uFEFF/, '');
const jsonLines = file => read(file).split(/\r?\n/).filter(Boolean).map(line => JSON.parse(line));
const baseline = 'InventoryRoundtrip-20261219-193306227';
const session = process.argv[2] ?? baseline;
assert.match(session, /^InventoryRoundtrip-\d{8}-\d{9}$/);
const run = 'runtime/runs/' + session + '/';
const end = Date.parse(JSON.parse(read(run + 'cleanup.json')).FinishedUtc);
const ready = Date.parse(jsonLines(run + 'start-events.jsonl').find(x => x.event === 'lobby-ready')?.at);
const match = JSON.parse(read(run + 'final-receipt.json')).matchId;
assert.ok(match && ready < end, 'Need a completed lobby session with a final receipt');
const log = jsonLines('runtime/lower-floor-3744/backend/logs/service.jsonl');
const first = log.findLastIndex(x => x.event === 'service_ready' && Date.parse(x.time) <= ready);
assert.ok(first >= 0, 'No backend ready event for the selected session');
const events = log.slice(first).filter(x => Date.parse(x.time) <= end);
assert.equal(events.filter(x => x.event === 'service_ready').length, 1, 'Overlapping backend sessions');
assert.ok(events.some(x => x.event === 'tutorial_inventory_control' && x.matchId === match),
  'Service log does not match the session receipt');
assert.equal(events.filter(x => x.event === 'tcp_connected').length, 1, 'Ambiguous client binding');
assert.equal(events.filter(x => x.event === 'tcp_closed').length, 1, 'Connection did not finish cleanly');

const schema = loadSchema(path.join(base, 'research/evidence/descriptors'));
const codec = new Codec(schema);
const ids = schema.enums['DC.Packet.PacketCommand'].values;
const names = new Map(Object.entries(ids).map(([name, id]) => [id, name]));
const rows = [];
for (const [i, event] of events.entries()) {
  const id = event.requestCommand;
  if (event.event !== 'tcp_message' || !((id >= 501 && id <= 551) || [1355, 1359, 1400].includes(id))) continue;
  const previous = events[i - 1];
  const next = events[i + 1];
  const row = {time: event.time, request: id, name: names.get(id), response: event.responseCommand,
    result: event.responseResult, bytes: [event.inputBytes, event.outputBytes],
    adjacentCharacterRefresh: next?.event === 'tcp_post_response_notification' &&
      next.commandId === ids.S2C_LOBBY_CHARACTER_INFO_RES};
  if (previous?.event === 'inventory_move_result') {
    const {action, accepted, changed, srcInventoryId, srcSlotId, dstInventoryId, dstSlotId} = previous;
    row.movement = {action, accepted, changed, srcInventoryId, srcSlotId, dstInventoryId, dstSlotId};
  }
  rows.push(row);
}

// Compare possible native messages by length. Length cannot prove the merchant
// identity, page number, sold items, quantities, quote or replay identity.
const assets = read('research/evidence/asset-index.tsv').split(/\r?\n/);
const merchants = new Set(assets.map(line => line.match(/\/Merchant\/Merchant\/(Id_Merchant_\w+)\.uasset\t/)?.[1]).filter(Boolean));
const lengths = [...new Set(rows.filter(x => x.request === 1400).map(x => x.bytes[0]))];
const merchantCandidatesByLength = Object.fromEntries(lengths.map(length => [length, [...merchants].filter(asset =>
  codec.encode('DC.Packet.SC2S_MERCHANT_QUEST_LIST_INFO_REQ', {merchantId: 'DesignDataMerchant:' + asset}).length === length)]));
const counts = {};
for (const row of rows) {
  const key = [row.request, row.response, row.result ?? 'no-result', ...row.bytes].join('/');
  counts[key] = (counts[key] ?? 0) + 1;
}
if (session === baseline) {
  assert.deepEqual(counts, {'507/508/no-result/20/0': 1, '521/522/10/2/2': 8, '525/526/10/2/2': 1,
    '1400/1401/1/45/2': 1, '1359/1360/10/2008/2': 2});
  assert.ok(rows.filter(x => x.request < 600).every(x => x.adjacentCharacterRefresh));
  assert.ok(rows.filter(x => x.request === 1359).every(x => !x.adjacentCharacterRefresh));
  assert.equal(schema.enums['DC.Packet.PacketResult'].values.FAIL_GENERAL, 10);
  assert.ok(merchantCandidatesByLength[45].includes('Id_Merchant_TheCollector'));
  assert.ok(merchantCandidatesByLength[45].length > 1);
}
console.log(JSON.stringify({session, matchPrefix:match.slice(0, 8), counts, merchantCandidatesByLength,
  requestBodiesRecorded:false, clientAcceptance:false, rows}, null, 2));

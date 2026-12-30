'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

const branch = path.resolve(__dirname, '../../..');
const project = path.resolve(branch, '../..');
const source = path.join(branch, 'runtime/lower-floor-3744/backend/src');
const load = relative => require(path.join(source, relative));
const {loadSchema} = load('protocol/schema.cjs');
const {Codec} = load('protocol/codec.cjs');
const {FrameDecoder} = load('protocol/frame.cjs');
const {dungeonDirectory,isRoguelikeSelection} = load('app/dungeon-directory.cjs');
const schema = loadSchema(path.join(branch, 'research/evidence/descriptors'));
const codec = new Codec(schema);
const message = (name, family) => schema.messages[`DC.Packet.S${family}_${name}`];
const read = file => JSON.parse(fs.readFileSync(path.join(project, file), 'utf8').replace(/^\uFEFF/, ''));

test('historical Tuesday ArenaTrio selection packet had no preceding 80/81 exchange', () => {
    const file = path.join(project, 'runtime/runs/FirewallStartup-20261027-100913/backend-events.jsonl');
    const events = fs.readFileSync(file, 'utf8').trim().split(/\r?\n/).map(line => JSON.parse(line));
    const fault = events.findIndex(event => event.event === 'tcp_protocol_error');
    assert(fault > 0);
    const session = events.slice(0, fault);
    assert(session.some(event => event.event === 'tcp_connected'));
    assert(session.some(event => event.requestCommand === 21 && event.responseCommand === 22 && event.responseResult === 1));
    assert(session.some(event => event.commandId === 10550));
    assert(!session.some(event => [80,81,10670].some(id =>
        [event.requestCommand,event.responseCommand,event.commandId].includes(id))));
    assert.equal(new Date(events[fault].time).getUTCDay(), 2);
    const frames = new FrameDecoder().push(Buffer.from(events[fault].chunkPrefixHex, 'hex'));
    assert.deepEqual(frames.map(frame => frame.commandId), [63,51]);
    assert.deepEqual(codec.decode(message('LOBBY_GAME_TYPE_SELECT_REQ','C2S').name, frames[1].body),
        {gameTypeIndex:8,dungeonIdTag:'Id.Arena'});
});

test('recorded native Arena mode/types are distinct from the untyped 80/81 fields', () => {
    const {values} = read('research/evidence/266-native-game-type-enum.json');
    const arenas = values.filter(value => value.name.startsWith('EGameType::Arena'));
    assert.deepEqual(arenas.map(({value,name}) => [value,name.split('::')[1]]),
        [[7,'ArenaDuo'],[8,'ArenaTrio'],[9,'ArenaSolo'],[22,'ArenaSoloDuo']]);
    const {enums} = read('out/network-analysis/dungeon-mode-evidence.json');
    assert.equal(enums.find(row => row.literal === 'EModeType::Arena').value, 2);
    assert.equal(schema.enums['DC.Packet.CONTENT_TYPE'].values.ARENA, 6);
    for (const [packet,family,field] of [
        ['CONTENTS_OPEN_STATUS_REQ','C2S','toggleContentType'],
        ['CONTENTS_OPEN_STATUS_RES','S2C','toggleContentType'],
        ['CONTENTS_OPEN_STATUS_RES','S2C','openStatus'],
    ]) {
        const type = message(packet,family).fields.find(row => row.name === field);
        assert.equal(type.type, 13);
        assert.equal(type.typeName, '');
    }
    for (const {value} of arenas) {
        const found = dungeonDirectory().filter(row => row.gameType === value);
        assert.equal(found.length, value === 8 ? 1 : 0);
        assert.equal(isRoguelikeSelection({gameTypeIndex:value,dungeonIdTag:'Id.Arena',gearPoolIndex:0}), value === 8);
    }
    const results = schema.enums['DC.Packet.SS2C_AUTO_MATCH_REG_RES.RESULT'].values;
    assert.equal(results.FAIL_SHORTAGE_LEVEL, 9);
    assert.equal(results.FAIL_CAN_NOT_SQUIRE, 15);
    assert.equal(results.FAIL_INSUFFICIENT_GEAR_SCORE, 16);
    assert.equal(results.FAIL_ARENA_SCHEDULE_CLOSED, 22);
    assert.equal(results.FAIL_FAIL_MAX_GEAR_SCORE_LIMIT, 24);
});


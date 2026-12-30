'use strict';

const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const {writeFileSync} = require('node:fs');
const {buildLayout, NATIVE_LAYOUT_3744} = require('../../../framework/layout/publish.cjs');
const {encodeSlot} = require('../../../framework/layout/slot.cjs');
const {buildClientGrades} = require('../../../framework/generation/client-grades.cjs');
const {buildDeck, deckEvents, format, width, count} = require('../../core/plan.cjs');
const {roguelikeGrades} = require('../../ruins/grade-policy.cjs');
const path = require('node:path');
const local = path.resolve(__dirname,'../../../runtime/lower-floor-3744/native');
const reference = require('node:fs').existsSync(path.join(local,'grade-catalog.json')) ? local :
    path.resolve(__dirname,'../../../../../candidates/3745-rglike-1/runtime/lower-floor-3744/native');
const ordinary = require(path.join(reference,'grade-catalog.json'));
const rgl = require(path.join(reference,'grade-catalog-rglike.json'));

function blob(name, bytes) {
    return `constexpr unsigned char ${name}[] = {${bytes.join(',')}};`;
}

function matchKey(label) {
    return createHash('sha256').update(label).digest().subarray(0, 16);
}

const ordinaryKey = matchKey('ordinary-a');
const foreignKey = matchKey('ordinary-b');
const source = Buffer.alloc(64 + 608 + 0x9000);
source.writeBigUInt64LE(0x31303533444e444cn);
source.writeBigUInt64LE(3745n, 8);
source.writeUInt32LE(source.length, 16);
source.writeUInt32LE(3053, 20);
source.writeBigUInt64LE(17n, 24);
ordinaryKey.copy(source, 48);
const ordinaryLayout = buildLayout(source, undefined, NATIVE_LAYOUT_3744).out;

const seal = (visit, key = ordinaryKey, generation = 17, digit = 'a') =>
    encodeSlot(['DNDSEAL3744.1', key.toString('hex'), String(generation), digit.repeat(64), String(visit)]);

const lines = [blob('ordinaryLayout', ordinaryLayout), blob('validFirst', seal(1)),
    blob('validSecond', seal(2)), blob('foreignFirst', seal(1, foreignKey)),
    blob('staleFirst', seal(1, ordinaryKey, 16)), blob('wrongVisit', seal(1)),
    blob('wrongDigest', seal(2, ordinaryKey, 17, 'b')), blob('badHex', seal(2, ordinaryKey, 17, 'z'))];

for (const [published, generated, catalog] of [
    [ordinary, buildClientGrades(), 'ordinaryCatalog'],
    [rgl, roguelikeGrades(), 'rglCatalog'],
]) {
    for (const field of ['settings', 'resources', 'catalogHash']) assert.deepEqual(published[field], generated[field]);
    lines.push(`constexpr unsigned ${catalog} = 0x${published.catalogHash.slice(0, 8)}u;`);
}
assert.notEqual(ordinary.catalogHash.slice(0, 8), rgl.catalogHash.slice(0, 8));
const floors = ['ruins', 'crypt', 'inferno'];
const nightmare = require('../../ruins/nightmare.json').floors;
const assignments = floors.flatMap(f => nightmare[f].map(id => f + '/' + id));
assert.equal(new Set(assignments).size,64);
assert.equal(new Set(floors.flatMap(f => nightmare[f])).size,43);
for (const [i, floor] of floors.entries()) {
    const rows = ordinary.resources[floor];
    assert.equal(rows.length, rgl.resources[floor].length);
    lines.push(`constexpr ExpectedRule ${floor}Rows[] = {`);
    for (const [index, row] of rows.entries()) {
        const rglRow = rgl.resources[floor][index];
        assert.deepEqual(rglRow, {...row, grade: row.grade ? 2021 + i : 0});
        assert.equal(row.grade, row.grade ? 3021 + i : 0);
        const bit = assignments.indexOf(floor + '/' + row.id);
        if (bit>=0) {
            assert.equal(row.source,'monster');
            assert.equal(row.grade,3021+i);
            assert.match(row.id,/^Id_Spawner_/);
        }
        lines.push(`    {${JSON.stringify(row.id)}, ${row.grade}, ${rglRow.grade}, ${bit}},`);
    }
    lines.push('};');
}

function appendRglDeck(name, roundOffset, tier=1) {
    const key = Buffer.from(ordinaryKey);
    key.writeBigUInt64LE(key.readBigUInt64LE() + BigInt(roundOffset));
    const identity = {matchKey: key.toString('hex'), generation: 17 + roundOffset, planDigest: 'd'.repeat(64)};
    const deck = buildDeck({seed: `band-proof-${name}`, identity, tier});
    const events = deckEvents(deck);
    assert.equal(events.length, count);
    lines.push(`constexpr Text ${name}Deck[] = {`, ...events.map(event => `    ${JSON.stringify(event)},`), '};');
    lines.push(`constexpr Text ${name}Requests[][9] = {`);
    for (const stage of deck.stages) {
        const option = stage.kind === 'boss' ? 1 : stage.kind === 'choice'
            ? (stage.index === 5 ? 2 : 3) : (stage.index - 1) % format.slots + 1;
        const fields = ['DND3745.RglFloor.Request.1', deck.matchKey, String(deck.generation), deck.planDigest,
            String(stage.index), stage.nonce, String(option), stage.rooms[option - 1].id, deck.deckDigest];
        lines.push(`    {${fields.map(field => JSON.stringify(field)).join(', ')}},`);
    }
    lines.push('};');
}

lines.push('#if TEST_DUAL', `constexpr unsigned wireDeckWidth = ${width}, wireDeckLength = ${count};`);
appendRglDeck('firstRgl', 1);
appendRglDeck('secondRgl', 3);
appendRglDeck('highRgl', 4, 2);
appendRglDeck('nightmareRgl', 5, 3);
lines.push('#endif');
writeFileSync(process.argv[2], `${lines.join('\n')}\n`, {flag: 'wx'});

'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const {buildDeck, deckEvents, readDeck} = require('../../core/plan.cjs');
const {encodeRglLayout} = require('../../ruins/layout.cjs');
const {floors} = require('../../rooms/rooms.json');
const {placements, resources} = require('../../../framework/generation/spawner-grades.json');
const classes = require('../../../qa/grade-coverage/actor-classes-3745.json');
const rawRows = require('../../../qa/grade-rows/grade-rows.json').resources;
const nativeCatalog = require('../../../research/evidence/ruins-5x5-20261108/generator/catalog.json');
const {getCatalog} = require('../../../framework/layout/catalog.cjs');

const branch = path.resolve(__dirname, '../../..');
const source = file => fs.readFileSync(path.join(branch, file), 'utf8');
const bath = 'Id_DungeonModule_Ruins_Bath';
const floorNames = ['ruins', 'crypt', 'inferno'];
const nativeRooms = new Map(floorNames.flatMap(floor => getCatalog(floor).modules)
    .map(room => [room.moduleId, room]));
const rooms = Object.values(floors).flatMap(floor => [...floor.normal, ...floor.boss]);

function block(text, start, next) {
    const first = text.indexOf(start);
    const last = text.indexOf(next, first + start.length);
    assert(first >= 0 && last > first, [start, next].join(' to '));
    return text.slice(first, last);
}

function inOrder(text, markers) {
    let cursor = 0;
    for (const marker of markers) {
        const found = text.indexOf(marker, cursor);
        assert(found >= cursor, 'Missing or out of order: ' + marker);
        cursor = found + marker.length;
    }
}

test('opening publishes only Bath while the real deck names all 40 stock scenes', () => {
    const matchKey = '1'.repeat(32);
    const input = Buffer.alloc(64 + 608 + 0x9000);
    input.write('LDND3501', 0, 'ascii');
    input.writeBigUInt64LE(1n, 8);
    input.writeUInt32LE(input.length, 16);
    input.writeUInt32LE(3053, 20);
    input.writeBigUInt64LE(1n, 24);
    Buffer.from(matchKey, 'hex').copy(input, 48);
    const opening = encodeRglLayout(input, {roundMode: 'rglike', generation: 1, matchKey, seed: '10'});
    assert.equal(opening.toString('ascii', 0, 8), 'DLRGL001');
    assert.equal(opening.readUInt32LE(48), 1);
    assert.equal(nativeCatalog.modules[opening[56]].moduleId, bath);
    assert.deepEqual([...opening.subarray(57, 59)], [2, 2]);
    assert(opening.subarray(59).every(value => value === 0));

    const used = new Set();
    for (let n = 0; n < 24; n++) {
        const identity = {matchKey, planDigest: 'b'.repeat(64), generation: n + 1};
        const deck = readDeck(deckEvents(buildDeck({seed: 'spawn-chain-' + n, identity})));
        const origins = new Set(['0:0']);
        const offered = new Map();
        for (const {index, floor, originX, originY, rooms: cards} of deck.stages) {
            assert.equal(floor, floorNames[Math.floor((index - 1) / 5)]);
            const origin = [originX, originY].join(':');
            assert(!origins.has(origin), 'Reused encounter center');
            origins.add(origin);
            const fork = index === 5 || index === 10;
            assert.equal(cards.length, index === 15 ? 1 : 3);
            assert.equal(new Set(cards.map(card => card.id)).size, cards.length, 'Repeated option in one hand');
            for (const [slot, card] of cards.entries()) {
                const native = nativeRooms.get(card.id);
                assert(native, card.id);
                const pool = floors[floor][index === 15 || (fork && slot === 2) ? 'boss' : 'normal'];
                assert(pool.some(room => room.id === card.id), 'Wrong floor or type for ' + card.id);
                // Each floor has twelve normal rooms. After the first four hands
                // only the two new branch options can reuse an earlier draw.
                if (offered.has(card.id)) {
                    assert(fork && slot < 2 && offered.get(card.id) <= index - 2,
                        'Reused room outside the non-adjacent bonus hand');
                }
                offered.set(card.id, index);
                used.add(card.id);
                for (const layer of ['A', 'D', 'S']) assert.equal(card['path' + layer], native.layers[layer], card.id);
            }
        }
        assert.equal(origins.size, 16);
        assert.equal(offered.size, 39); // 36 normal rooms + one boss per floor.
    }
    assert.deepEqual([...used].sort(), rooms.map(room => room.id).sort());
    for (const room of rooms) assert.deepEqual(room.layerSha256, nativeRooms.get(room.id).layerSha256, room.id);
    assert(used.has(bath)); // Bath may be selected, but as a fresh off-center encounter.
});

test('director and room graph retire old handles, arm observation, then expose native D', () => {
    const director = source('rglike/ue/director.py');
    const graph = source('rglike/ue_rooms/rgl_room_graph.py');
    const start = block(director, "flow=graph('StartRoom')", "flow=graph('Loading')");
    inOrder(start, ["'BandTries','0'", "'BandChecked','false'", "run(flow,'SyncBand')", "invoke(flow,'RglRequestRoom'"]);
    const entering = block(director, "flow=graph('Loading')", "flow=graph('Battle')");
    inOrder(entering, ["flow,retry=branch(flow,field('BandChecked'))", "run(retry,'SyncBand')", "invoke(flow,'RglTickRoom')"]);
    const drained = block(director, "flow=graph('Draining')", "flow=graph('Leave')");
    inOrder(drained, ["invoke(flow,'RglTickRoom')", "same(get('RglRoomState'),'0')", "'drained-another-room'",
        "put(idle,'Stage'", "run(idle,'BeginStage')"]);
    const loading = block(graph, 'g = rr_graph("RglRoomLoad")', 'g = rr_graph("RglRoomWaitForLayers")');
    inOrder(loading, ['for layer in ("D", "A", "S", "Nav")', '"LoadLevelInstance"', '"BeginRGLCombat"',
        'bInShouldBeVisible="false"', '"WaitingD", "true"']);
    const visibility = block(graph, 'g = rr_graph("RglRoomWaitForLayers")', 'g = rr_graph("RglRoomCaptureEarlyStart")');
    inOrder(visibility, ['for layer in ("A", "S", "D", "Nav")', '"IsLevelLoaded"',
        '"PrepareRglCryptBoss"', '"RglCombatCryptPrepared"', '"FilterInfernoGroups3745"',
        'bInShouldBeVisible="true"', '"WaitingD", "false"', '"IsLevelVisible"']);
    assert.doesNotMatch(loading + visibility, /K2_SpawnActor|BeginDeferredActorSpawnFromClass|SpawnMonster/);
    const retire = block(graph, 'g = rr_graph("RglRoomRetire")', 'g = rr_graph("RglRoomPrepareEarlyStart")');
    inOrder(retire, ['"EndRGLCombat"', 'for layer in _RR_ALL_STREAMS:', '"RglRoomRetireStream"',
        'g = rr_graph("RglRoomDrain")', 'rr_registered(stream)', '"IsLevelLoaded"', '"IsLevelVisible"', '"RglRoomLoad"']);
});

test('the native run tier and floor select the band, and high tiers require confirmation', () => {
    const save = source('rglike/ue_gear/StageSave3745.hpp');
    inOrder(save, ['RglCarryBound3745(image)', 'DNDRglPlan3745', 'stage_grade::validate', 'stage_grade::apply',
        'DNDRglFloorAck3745_', 'slots.save(path,out)']);
    const grades = source('rglike/ue_gear/StageGrade3745.hpp');
    const start = grades.indexOf('bool apply(State& live,bool sameRun,const Admission& plan)');
    assert.notEqual(start, -1);
    const apply = grades.slice(start);
    assert.deepEqual([...apply.matchAll(/live[.]([A-Za-z]+) *=/g)].map(([, name]) => name), ['inCrypt', 'inInferno']);
    assert(apply.includes('live.gradeSealDigest[0]'));
    assert(apply.includes('live.gradeSealDigest[1]'));
    const floor = source('framework/native/FloorGrades3744.hpp');
    assert(apply.includes('live.gradeSealDigest[31]'));
    inOrder(floor, ['if (HasRglOpening(state))','state.gradeSealDigest[31]',
        'state.inInferno ? gradeConfig::rglInferno', 'state.inCrypt ? gradeConfig::rglCrypt', 'gradeConfig::rglRuins',
        'inline int FloorGrade','tier=RglTier3745(state)','tier==1 ? NormalFloorGrade(state) : HighFloorGrade3745(state,actor)',
        'level!=state.lastGradeLevel', 'ReadSealedVisit']);
    const sync = block(source('rglike/ue/director.py'), "flow=graph('SyncBand')", "flow=graph('StartRoom')");
    inOrder(sync, ["'BandTries',plus", "run(flow,'BindBand')", "ordinary,strict=branch(missed,ordinary_band())",
        "branch(ordinary,gt(field('BandTries'),'3')", "reached(strict,5)", "fault(expired,'tier-band-unconfirmed')",
        "join(exhausted,bound)", "'BandChecked','true'", "'unconfirmed'"]);
});

test('fallback and stale bands do not remove every compatible enemy row from a selected generator', () => {
    const monster = row => classes[row.resources.MonsterId]?.startsWith('/Game/DungeonCrawler/Characters/Monster/');
    for (const room of rooms) {
        const ids = [...new Set(Object.values(placements[room.floor][room.id].layers).flat())];
        const eligible = ids.filter(id => resources[id].rows.some(row => row.grades.includes(room.grade) && monster(row)));
        assert(eligible.length > 0, room.id);
        for (const id of eligible) {
            for (const grade of [0, 2021, 2022, 2023]) {
                assert(resources[id].rows.some(row => row.grades.includes(grade) && monster(row)), [room.id, id, grade]);
            }
        }
    }
    const batRows = rawRows.Id_Spawner_New_Monster_DemonBat.rows;
    const matchingRates = grade => batRows.filter(row => row.monster && row.grades.includes(grade)).map(row => row.rate);
    assert.deepEqual([2021, 2022, 2023].map(matchingRates), [[9000, 1000], [7900, 2000, 100], [7000, 3500, 500]]);
});

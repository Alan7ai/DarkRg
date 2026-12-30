'use strict';

const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const {encodeSlot} = require('../../../framework/layout/slot.cjs');
const {buildClientGrades} = require('../../../framework/generation/client-grades.cjs');
const {SOURCE_NAMES} = require('../../../framework/generation/grades.cjs');
const {buildDeck, deckEvents, format} = require('../../core/plan.cjs');
const {lootGroup, roguelikeCatalog, targets, validateCatalog} = require('./catalog.cjs');
const {reviewArchive, reviewTimeline} = require('./review.cjs');

const catalog = roguelikeCatalog();
const matchId = '00000000-1234-4621-a140-781122221111';
const matchKey = createHash('sha256').update(matchId).digest('hex').slice(0, 32);
const identity = {matchKey, generation: 17, planDigest: 'a'.repeat(64)};
const slot = (floor, source, kind) => catalog.resources[floor].findIndex(rule => rule.source === source &&
    (kind === 'group' ? lootGroup(rule.id) : kind === 'fixed' ? rule.grade === 0 : rule.grade > 0));

function frame(updates, includeThird = true) {
    const base = Buffer.alloc(1552), third = Buffer.alloc(776);
    for (const [floor, slot, count, grade] of updates) {
        assert(slot >= 0 && slot < 194);
        const bytes = floor === 'inferno' ? third : base;
        bytes.writeUInt32LE(count * 65536 + grade, 4 * slot + (floor === 'crypt' ? 776 : 0));
    }
    return {matchId, round: identity.generation, grades: {matchKey, generation: identity.generation,
        catalog: catalog.catalogHash.slice(0, 8), observations: base.toString('base64'),
        ...(includeThird ? {infernoObservations: third.toString('base64')} : {})}};
}

test('three ordinary catalogs retain fixed rows and cover the actual stage rooms', () => {
    const report = validateCatalog();
    assert.deepEqual(Object.values(report.floors).map(floor => floor.grade), [2021, 2022, 2023]);
    assert.deepEqual(Object.values(report.floors).map(floor => floor.rules.monster.fixed), [2, 4, 0]);
    assert.deepEqual(Object.values(report.floors).map(floor => floor.rooms.boss), [2, 1, 1]);
});

test('numbered and mixed selector arguments stay distinct across three floor snapshots', () => {
    const cryptMonster = slot('crypt', 'monster', 'normal');
    const cryptFixed = slot('crypt', 'monster', 'fixed');
    const ruinsBoss = slot('ruins', 'boss', 'normal');
    const infernoDrop = slot('inferno', 'drop', 'group');
    const snapshots = [frame([['ruins', ruinsBoss, 1, 2021]], false),
        frame([['ruins', ruinsBoss, 4, 2021], ['crypt', cryptMonster, 7, 3022], ['crypt', cryptFixed, 2, 0],
            ['inferno', infernoDrop, 5, 2023]]),
        frame([['ruins', ruinsBoss, 6, 2021], ['crypt', cryptMonster, 7, 3022], ['crypt', cryptFixed, 3, 0],
            ['inferno', infernoDrop, 8, 65535], ['inferno', 193, 65535, 2023]])];
    const report = reviewTimeline(identity, snapshots, catalog);
    assert.equal(report.status, 'deviation');
    assert.equal(report.samples.inferno, 2);
    assert.equal(report.floors.ruins.sources.boss.normal, 6);
    assert.equal(report.floors.crypt.sources.monster.deviation, 7);
    assert.equal(report.floors.crypt.sources.monster.nativeFixed, 3);
    assert.equal(report.floors.crypt.sources.boss.normal, 0);
    assert.equal(report.floors.inferno.sources.drop.lootGroups.mixedOrInvalid, 8);
    assert.equal(report.floors.inferno.unclassified.loot.calls, 65535);
});

test('stale round, malformed base64, ordinary catalog and counter regression cannot supply coverage', () => {
    const ruinsBoss = slot('ruins', 'boss', 'normal');
    const good = frame([['ruins', ruinsBoss, 4, 2021]], false);
    const stale = {...good, round: 16};
    const foreign = {...good, matchId: '11111111-1234-4621-a140-781122221111'};
    const wrongCatalog = {...good, grades: {...good.grades, catalog: '01234567'}};
    const malformed = {...good, grades: {...good.grades, observations: good.grades.observations + '\n'}};
    const lower = frame([['ruins', ruinsBoss, 2, 2021]], false);
    const unusedSlot = frame([['ruins', 191, 1, 2021]]);
    const report = reviewTimeline(identity, [stale, foreign, wrongCatalog, malformed, good, lower, unusedSlot], catalog);
    assert.equal(report.status, 'partial');
    assert.deepEqual(report.samples, {matched: 1, inferno: 0, foreignRound: 2, foreignCatalog: 1,
        withoutGrades: 0, malformed: 3});
    assert.equal(report.floors.ruins.sources.boss.normal, 4);
    assert.equal(report.floors.inferno, null);
    assert.equal(reviewTimeline(identity, [stale, foreign], catalog).status, 'no-matching-sample');
    assert.equal(reviewTimeline(identity, [malformed], catalog).status, 'invalid-samples');
    assert.equal(reviewTimeline(identity, [wrongCatalog], catalog).status, 'catalog-mismatch');
    assert.equal(reviewTimeline(identity, [good], buildClientGrades()).status, 'catalog-mismatch');
});

test('prop spawner counts cannot substitute for coverage of real loot groups', () => {
    const updates = Object.entries(targets).flatMap(([floor, grade]) => SOURCE_NAMES.map(source =>
        [floor, slot(floor, source, ['monster', 'boss'].includes(source) ? 'normal' : 'group'), 1, grade]));
    assert.equal(reviewTimeline(identity, [frame(updates)], catalog).status, 'observed');
    const chestGroup = slot('ruins', 'chest', 'group');
    const chestSpawner = catalog.resources.ruins.findIndex(rule => rule.source === 'chest' && !lootGroup(rule.id));
    const withoutChestGroup = updates.map(update => update[0] === 'ruins' && update[1] === chestGroup ?
        ['ruins', chestSpawner, 5, 2021] : update);
    const report = reviewTimeline(identity, [frame(withoutChestGroup)], catalog);
    assert.equal(report.status, 'partial');
    assert.equal(report.floors.ruins.sources.chest.normal, 5);
    assert.equal(report.floors.ruins.sources.chest.lootGroups.normal, 0);
});

test('whole-floor normal uses its own gate and session publication even with the same catalog as Roguelike', () => {
    const session = fs.mkdtempSync(path.join(__dirname, 'normal-'));
    const dir = path.join(session, 'round-' + matchId);
    fs.mkdirSync(dir);
    const files = new Set();
    const put = (base, name, bytes) => {
        const file = path.join(base, name);
        files.add(file);
        fs.writeFileSync(file, Buffer.isBuffer(bytes) ? bytes : JSON.stringify(bytes));
    };
    const prepared = {sourceGeneration: 17, matchId, binding: {runId: path.basename(session)}, dungeonDifficulty: 'normal'};
    const layout = Buffer.alloc(256);
    layout.write('DLAYOUT2');
    layout.writeBigUInt64LE(17n, 16);
    layout.write(matchKey, 24, 'hex');
    layout.writeUInt32LE(2021, 52);
    try {
        put(dir, 'DNDRoundPlan3744.sav', encodeSlot(['DND3744.3', matchKey, '17', identity.planDigest]));
        put(session, 'prepared-source-17.json', prepared);
        put(session, 'layout-source-17.bin', layout);
        put(session, 'dungeon-plan-17.json', {...identity, dungeonDifficulty: 'normal'});
        put(session, 'plan-check-17.json', {matchKey, planHash: identity.planDigest});
        put(dir, 'registry-timeline.jsonl', frame([['ruins', slot('ruins', 'boss', 'normal'), 3, 2021],
            ['crypt', slot('crypt', 'monster', 'fixed'), 1, 0], ['inferno', 193, 2, 3023]]));
        put(session, 'grade-catalog.json', catalog);
        assert.equal(reviewArchive(dir).missing, 'grade-catalog.json');
        put(dir, 'grade-catalog.json', buildClientGrades());
        assert.equal(reviewArchive(dir).status, 'catalog-mismatch');
        put(dir, 'grade-catalog.json', catalog);
        const result = reviewArchive(dir);
        assert.equal(result.mode, 'whole-floor');
        assert.equal(result.dungeonDifficulty, 'normal');
        assert.equal(result.floors.ruins.sources.boss.normal, 3);
        assert.equal(result.floors.crypt.sources.monster.nativeFixed, 1);
        assert.equal(result.status, 'deviation');
        put(session, 'prepared-source-17.json', {...prepared, roundMode: 'rglike'});
        assert.throws(() => reviewArchive(dir));
        put(session, 'prepared-source-17.json', prepared);
        layout.writeBigUInt64LE(16n, 16);
        put(session, 'layout-source-17.bin', layout);
        assert.throws(() => reviewArchive(dir));
        layout.writeBigUInt64LE(17n, 16);
        layout.writeUInt32LE(0, 52);
        put(session, 'layout-source-17.bin', layout);
        assert.throws(() => reviewArchive(dir));
    } finally {
        for (const file of files) fs.unlinkSync(file);
        fs.rmdirSync(dir);
        fs.rmdirSync(session);
    }
});

test('T2 high selectors and T3 dedicated invocations share a catalog but require distinct native evidence', () => {
    const high = buildClientGrades();
    const mapping = require('../../ruins/nightmare.json').floors;
    const hash = createHash('sha256').update(JSON.stringify(mapping)).digest('hex');
    const updates = Object.entries(mapping).flatMap(([floor, ids]) => ids.map(id =>
        [floor, high.resources[floor].findIndex(row => row.id === id), 2, targets[floor] + 1000]));
    assert.equal(updates.length, 64);
    updates.push(['inferno', slot('inferno', 'drop', 'group'), 6, 3023]);
    const sample = (tier, bitmap, map = hash) => {
        const row = frame(updates);
        Object.assign(row.grades, {catalog: high.catalogHash.slice(0, 8), rglTier3745: tier,
            nightmare3745: bitmap?.toString('base64'), nightmareMap3745: map});
        return row;
    };
    const all = Buffer.alloc(8, 255);
    const run = (...rows) => reviewTimeline({...identity, tier: 3}, rows, high);
    const t2 = reviewTimeline({...identity, tier: 2}, [sample(2)], high);
    assert.equal(t2.floors.inferno.sources.drop.lootGroups.high, 6);
    assert.equal(t2.nightmare, undefined);
    assert.equal(run(sample(2)).status, 'invalid-samples');
    assert.equal(run(sample(3)).nightmare.status, 'unknown');
    assert.equal(run(sample(3, all, 'stale-map')).nightmare.status, 'unknown');
    const sparse = Buffer.from([1,0,16,0,16,0,0,128]);
    const some = run(sample(3, sparse)).nightmare;
    assert.deepEqual(some.observed.map(row => row.bit), [0,20,36,63]);
    assert.deepEqual(some.observed.map(row => row.dedicatedGrade), [7321,7322,7323,7323]);
    assert.equal(some.unresolved.length, 60);
    assert.equal(run(sample(3, all), sample(3, sparse)).nightmare.status, 'unknown');
    const result = run(sample(3, sparse), sample(3, all));
    assert.equal(result.nightmare.observed.length, 64);
    assert.equal(result.nightmare.status, 'observed');
    assert.equal(result.floors.inferno.sources.drop.lootGroups.high, 6);
    assert.equal(reviewTimeline({...identity, tier: 4}, [sample(3, all)], high).status, 'unknown-mode');
});

test('the Roguelike gate requires its own deck', () => {
    // Synthetic archive. Exercise real slot encoders but never publish game saves.
    const directory = fs.mkdtempSync(path.join(__dirname, 'fixture-'));
    const files = new Set();
    const put = (name, value) => {
        const file = path.join(directory, name);
        fs.writeFileSync(file, value);
        files.add(file);
    };
    const writeGate = (mode, key = matchKey) => put('DNDRoundPlan3744.sav',
        encodeSlot([mode, key, String(identity.generation), identity.planDigest]));
    try {
        assert.equal(reviewArchive(directory).status, 'archive-incomplete');
        writeGate('DND3744.3');
        assert.equal(reviewArchive(directory).status, 'ordinary-round');
        writeGate(format.mode);
        assert.equal(reviewArchive(directory).missing, 'DNDRglPlan3745.sav');
        put('DNDRglPlan3745.sav', encodeSlot(deckEvents(buildDeck({seed: 'grade-test', identity}))));
        assert.equal(reviewArchive(directory).missing, 'grade-catalog.json');
        put('grade-catalog.json', JSON.stringify(catalog));
        assert.equal(reviewArchive(directory).missing, 'registry-timeline.jsonl');
        put('registry-timeline.jsonl', JSON.stringify(frame([['inferno', slot('inferno', 'drop', 'group'), 3, 2023]])));
        assert.equal(reviewArchive(directory).floors.inferno.sources.drop.lootGroups.normal, 3);
        assert.equal(reviewArchive(directory).tier, 1);
        const high = buildClientGrades();
        const mapping = require('../../ruins/nightmare.json').floors;
        const first = high.resources.ruins.findIndex(rule => rule.id === mapping.ruins[0]);
        put('grade-catalog.json', JSON.stringify(high));
        for (const tier of [2, 3]) {
            put('DNDRglPlan3745.sav', encodeSlot(deckEvents(buildDeck({seed: 'grade-test', identity, tier}))));
            const sample = frame([['ruins', first, 2, 3021]]);
            Object.assign(sample.grades, {rglTier3745: tier, catalog: high.catalogHash.slice(0, 8)});
            if (tier === 3) Object.assign(sample.grades, {
                nightmare3745: 'AQAAAAAAAAA=',
                nightmareMap3745: createHash('sha256').update(JSON.stringify(mapping)).digest('hex')
            });
            put('registry-timeline.jsonl', JSON.stringify(sample));
            const report = reviewArchive(directory);
            assert.equal(report.mode, 'rglike');
            assert.equal(report.tier, tier);
            assert.equal(report.floors.ruins.sources.monster.high, 2);
            if (tier === 3) {
                assert.deepEqual(report.floors.ruins.sources.monster.catalogBands, {3021: 2});
                assert.deepEqual(report.nightmare.observed, [{floor: 'ruins', id: mapping.ruins[0], bit: 0, dedicatedGrade: 7321}]);
            } else assert.equal(report.nightmare, undefined);
        }
        writeGate(format.mode, 'b'.repeat(32));
        assert.throws(() => reviewArchive(directory));
    } finally {
        for (const file of files) fs.unlinkSync(file);
        fs.rmdirSync(directory);
    }
});

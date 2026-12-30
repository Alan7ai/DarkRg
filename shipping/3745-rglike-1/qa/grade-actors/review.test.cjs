'use strict';
const assert = require('node:assert/strict');
const test = require('node:test');
const {classify, observations, review, reviewOrdinaryFixture} = require('./review.cjs');
const selected = stamp => reviewOrdinaryFixture('InventoryRoundtrip-20261219-' + stamp, true).rounds[0];

test('first-floor exit and new barbarian round use independent plans and observations', () => {
    const {rounds} = reviewOrdinaryFixture('InventoryRoundtrip-20261226-080952838');
    assert.deepEqual(rounds.map(r => r.generation), [1,2]);
    assert.deepEqual(Object.keys(rounds[0].floors), ['ruins']);
    assert.equal(rounds[0].floors.ruins.graded, 18);
    assert.deepEqual(Object.keys(rounds[1].floors), ['ruins','crypt']);
    const crypt = rounds[1].floors.crypt;
    assert.equal(rounds[1].floors.ruins.graded,28);
    assert.deepEqual(crypt.tiers,{Elite:36,Nightmare:21});
    assert.deepEqual(crypt.bossesAndConflicts.map(r=>r.cls),['BP_SkeletonWarlord_Elite_C']);
});

test('deduplicate all sources by full actor path within each floor only', () => {
    const actor = n => '/Game/Map_LevelInstance_' + n + '.Map:PersistentLevel.BP_SpiderMummy_Common_C_8';
    const sample = (n, t) => 'CryptMonsterAppearance=' + actor(n) + ' | class=BP_SpiderMummy_Common_C | time=' + t;
    const identity = ['ActorEquipment3744 | match=q | generation=1 | phase=6 | state=summary | worldSeconds=6 | actor=' + actor(1)];
    const trace = ['@crypt-arrive 5', sample(1, 6), sample(2, 6), sample(1, 7), '@inferno-arrive 10', sample(1, 11)];
    const plan = {matchKey: 'q', generation: 1};
    const {active} = observations({plan, identity, trace});
    const partial = observations({plan,identity:[identity[0],identity[0].replace('phase=6 | ', '')],trace:[]});
    assert.equal(partial.active.get('ruins').size,0);
    assert.equal(partial.unresolvedRows,2);
    assert.equal(active.get('crypt').size, 2);
    assert.equal(active.get('crypt').get(actor(1)).times.length, 3);
    assert.equal(active.get('inferno').size, 1);
    assert.throws(() => observations({plan: {...plan, matchKey: 'other'}, identity, trace}));
    assert.throws(() => review('..'));
    assert.throws(() => reviewOrdinaryFixture('..'));
});
test('native grade entries distinguish fixed, persistent, unknown and omitted parent cases', () => {
    const site = {moduleId: 'Id_DungeonModule_CenterTower', layer: 'D'};
    assert.equal(classify('crypt', 'BP_Mimic_Medium_Simple_Common_C', site).status, 'fixed');
    const spider = classify('inferno', 'BP_SpiderMummy_Common_C', null, true);
    assert.equal(spider.status, 'persistent');
    assert.equal(spider.referenceCompatible, false);
    assert.deepEqual(spider.allowed, ['BP_SpiderMummy_Elite_C', 'BP_SpiderMummy_Nightmare_C']);
    assert.equal(classify('crypt', 'BP_SkeletonRoyalGuard_C', site).status, 'unknown');
    assert.equal(classify('crypt', 'BP_DeathSkull_Common_Summoned_C', site).status, 'summoned');
    assert.equal(classify('crypt', 'BP_GhostKing_Common_C', site).status, 'unattributed');
    const room = {moduleId: 'Id_DungeonModule_Crypt_DarkRitualRoom_01', layer: 'D'};
    for (const cls of ['Lich', 'GhostKing', 'SkeletonWarlord']) {
        assert.equal(classify('crypt', 'BP_' + cls + '_Common_C', room, false, 2022).status, 'compatible');
        assert.equal(classify('crypt', 'BP_' + cls + '_Elite_C', room, false, 2022).status, 'conflict');
        assert.equal(classify('crypt', 'BP_' + cls + '_Common_C', room).status, 'conflict');
        assert.equal(classify('crypt', 'BP_' + cls + '_Elite_C', room).status, 'compatible');
    }
});
test('163111083 actual actor classes and selector evidence cannot substitute for each other', () => {
    const round = selected('163111083');
    const {crypt, inferno} = round.floors;
    assert.equal(round.unresolvedRows, 0);
    assert.deepEqual(crypt.tiers, {Common: 11, Elite: 57, Nightmare: 59});
    assert.equal(crypt.status.summoned, 6);
    assert.equal(crypt.status.conflict, 2);
    assert.deepEqual(crypt.bossesAndConflicts.map(b => b.cls).sort(), ['BP_GhostKing_Common_C', 'BP_Lich_Common_C']);
    assert.equal(crypt.selectors.sources.boss.calls, 0);
    assert.equal(crypt.selectors.sources.boss.configured, 3022);
    for (const name of ['GhostKing', 'SkeletonWarlord', 'Lich']) {
        assert.deepEqual(crypt.selectors.spawners['Id_Spawner_New_Monster_' + name],
            {configured: 3022, calls: 0, actual: null});
    }
    assert.deepEqual(inferno.selectors.spawners.Id_Spawner_Monster_DemonOverseer,
        {configured: 3023, calls: 1, actual: 3023});
    assert.equal(inferno.selectors.spawners.Id_Spawner_New_Props_SpiderPot, undefined);
    assert.equal(crypt.selectors.sources.monster.actual[3022], 276);
    assert.equal(inferno.selectors.sources.boss.actual[3023], 1);
    assert.equal(inferno.bossesAndConflicts[0].cls, 'BP_DemonOverseer_Elite_C');
    assert.equal(inferno.bossesAndConflicts[0].status, 'compatible');
    assert.deepEqual(inferno.tiers, {Common: 27, Elite: 30, Nightmare: 60});
    assert.deepEqual(inferno.referenceIncompatibleUnbound, {BP_SpiderMummy_Common_C: 27});
    assert.equal(inferno.selectors.tracked.Id_Spawner_New_Monster_SpiderMummy, 0);
    assert.equal(inferno.selectors.tracked.Id_LootDropGroup_SpiderPot, 3);
    assert.equal(inferno.selectors.sources.drop.actual[3023], 347);
    assert.equal(inferno.selectors.unclassified.loot.calls, 377);
    assert.doesNotMatch(JSON.stringify(round), /[a-f0-9]{32}|\/Game\/|PersistentLevel|_C_\d+/i);
});
test('other 3745 archives, including one that never reached Inferno', () => {
    const early = selected('140231174'), next = selected('143308165'), prior = selected('152313952');
    assert.equal(early.floors.ruins.status.conflict, 2);
    assert.equal(next.floors.ruins.status.conflict, 7);
    assert.equal(next.floors.crypt.status.conflict, 2);
    assert.equal(next.floors.crypt.status.unknown, 16);
    assert.equal(next.floors.crypt.status.summoned, 3);
    assert.equal(next.floors.inferno, undefined);
    assert.equal(prior.floors.inferno.status.effect, 11);
    assert.equal(prior.floors.inferno.referenceIncompatibleUnbound.BP_SpiderMummy_Common_C, 6);
    assert.equal(prior.floors.inferno.graded, 78);
    for (const run of [early, next, prior]) {
        assert.equal(run.unresolvedRows, 0);
        for (const floor of Object.values(run.floors)) {
            assert.equal(Object.values(floor.status).reduce((a, b) => a + b, 0), floor.distinct);
            assert.equal(Object.values(floor.tiers).reduce((a, b) => a + b, 0), floor.graded);
        }
    }
});

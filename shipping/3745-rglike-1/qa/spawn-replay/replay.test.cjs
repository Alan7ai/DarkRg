'use strict';
const assert = require('node:assert/strict');
const test = require('node:test');
const {review, sessions} = require('./replay.cjs');
const fixtures = require('./evidence.json');

test('archived plans, traces and grade timelines reproduce the redacted evidence', () => {
    const actual = sessions.map(review);
    assert.deepEqual(JSON.parse(JSON.stringify(actual)), fixtures);
    assert.doesNotMatch(JSON.stringify(actual), /[0-9a-f]{32}|\/Game\/|PersistentLevel\.|BP_\w+_C_\d+/i);
    assert.throws(() => review('../'));
});
test('both bosses share one room instance and a sample clock, only the Lich is bound', () => {
    const [before, after] = fixtures.map(r => r.crypt);
    assert.deepEqual(before.levels, {});
    const [lich, ghost] = after.bosses;
    assert.equal(lich.instance, ghost.instance);
    assert.equal(lich.observations[0].time, ghost.observations[0].time);
    assert.deepEqual(lich.observations.map(o => o.xyz[2]), [-226.749, -250.13, -588.504]);
    assert.deepEqual(lich.reward, [[263.787037, 'observed-alive']]);
    assert.deepEqual(ghost.reward, []);
    assert.equal(after.summons[0].locations['0,0,88'], 6);
    assert.deepEqual(after.nav[0].bracket, [283.327193, 284.36693]);
    assert.equal(after.pawn[0].time, 285.831357);
});
test('overlapping dog observations match three distinct group children', () => {
    const [old, recent] = fixtures.map(r => r.inferno.bloodyfalls);
    assert.deepEqual(old.commonOffset.indices, [43, 45, 47]);
    assert.deepEqual(old.commonOffset.delta, [-85, -45, 312.15]);
    assert.equal(old.dogs.filter(d => d.time === 240.014136 && d.controllerPresent && d.meshHidden === false).length, 2);
    assert.equal(recent.commonOffset, null);
});
test('actor summaries, other sources, cumulative selector calls and registry counts stay separate', () => {
    const rows = fixtures.map(r => r.inferno);
    assert.deepEqual(rows.map(f => [f.sourceRows.summary, f.summaryDistinct, f.sampledDistinct, f.moduleCount]),
        [[93, 87, 89, 14], [126, 114, 117, 20]]);
    assert.deepEqual(rows.map(f => f.changesUtcRegistryMonsterCallsBossCalls.at(-1).slice(1)),
        [[282, 240, 1], [429, 329, 1]]);
    assert.equal(fixtures[1].appearanceRows, 160);
    assert.equal(fixtures[1].summaryAndAttachmentRows, 320);
});

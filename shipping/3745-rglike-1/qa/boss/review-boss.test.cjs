'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {reviewRound, review} = require('./review-boss.cjs');
const {rooms, sources} = require('./original-placements.json');
const {encodeSlot, decodeSlot} = require('../../framework/layout/slot.cjs');

const match = 'ab'.repeat(16), digest = 'ca'.repeat(32);
const [barbican, hall, crypt, inferno] = rooms;
const d = room => sources.moduleRoot + room.package;
const boss = 'BP_DemonOverseer_Elite_C';
const gate = 'BP_BossRewardDoor_C';
const player = 'BP_LevelSequenceActor_C';
const center = 'X=0.000 Y=0.000 Z=0.000';

function rows(room) {
    return Array.from({length: 25}, (_, i) => {
        const row = Array(22).fill('-');
        row[12] = i === 12 ? '1' : '0';
        if (i === 12) {
            row[0] = room.floor + ':2:2:' + room.module;
            row[2] = d(room);
            row[4] = row[5] = row[6] = '0';
        }
        return row.join('|');
    });
}

function plan(lower = crypt, upper = barbican) {
    return [lower === crypt ? 'DND3744.3' : 'DND3745.I', match, '1', digest, ...rows(upper), ...rows(lower)];
}

function actor(cls, room = inferno, id = 123) {
    return d(room) + '_LevelInstance_55.' + room.package.split('/').at(-1) + ':PersistentLevel.' + cls + '_' + id;
}

function event(kind, time, room, data) {
    return [kind, 'match=' + match, 'generation=1', 'phase=' + (room.floor === 'ruins' ? 0 : 6),
        'worldSeconds=' + time, ...Object.entries(data).map(([k, v]) => k + '=' + v)].join(' | ');
}
function note(stage, time, cls = boss, room = inferno, id = 123) {
    return event('BossReward3745', time, room, {stage, room: d(room), actor: actor(cls, room, id), origin: center});
}
const alive = note('observed-alive', 10);
const death = note('confirmed-death', 20);
const check = events => reviewRound(plan(), plan(inferno), decodeSlot(encodeSlot(events))).rooms[2];

test('exact class, D level, floor, horizontal footprint and identity fields only', () => {
    const summary = (cls, location = center) => event('ActorEquipment3744', 1, inferno,
        {actor: actor(cls), class: cls, state: 'summary', location, controllerClass: boss, account: 'PRIVATE'});
    const result = check([summary(boss, 'X=1599.999 Y=-50.000 Z=401.907'),
        summary('BP_DemonOverseer_DelayedMine_C'), summary('BP_DemonOverseer_FlameWave_Elite_C'),
        summary('BP_DemonOverseer_AIController_C'), summary(boss, 'X=-1600 Y=0 Z=0'),
        summary(boss).replace(d(inferno), d(crypt)), summary(boss).replace('phase=6', 'phase=0'),
        summary(boss).replace(match, 'b'.repeat(32)), summary(boss).replace('generation=1', 'generation=2'),
        summary(boss).replace('class=' + boss, 'class=BP_HellMaggot_Nightmare_C')]);
    assert.deepEqual(result.observations, [{time: 1, boss: 1, class: boss, location: [1599.999, -50, 401.907]}]);
    assert.equal(result.confirmedDeath, 'unknown');
    assert.equal(result.playback, 'unknown');
    assert.deepEqual(result.observedAlive, []);
    assert.doesNotMatch(JSON.stringify(result), /PRIVATE|_123|LevelInstance|ab(?:ab){15}/);
});

test('no kill from first sighting of corpse, unbound actor, stale time, different origin or different instance', () => {
    const result = check([note('missing-ability-system', 1), note('missing-boss-tag', 2),
        note('first-seen-dead', 3), death, alive, note('confirmed-death', 9),
        death.replace(center, 'X=0 Y=0 Z=2'), note('confirmed-death', 20, boss, inferno, 124),
        note('condition-restored', 25, gate), note('scene-playing', 25, player)]);
    assert.equal(result.diagnostics.length, 3);
    assert.equal(result.confirmedDeath, 'unknown');
    assert.equal(result.rejectedNotes, 6);
    assert.deepEqual(result.doorConditions, []);
    assert.equal(result.playback, 'unknown');
});

test('door condition and sequence playback remain separate from native unlocking', () => {
    const result = check([alive, death, note('condition-missing', 21, gate),
        note('condition-restored', 22, gate), note('already-ready', 23, gate, inferno, 124),
        note('condition-restored', 24, 'BP_DoubleStoneDoor_C'), note('scene-playing', 25, player)]);
    assert.deepEqual(result.confirmedDeath, {time: 20, boss: 1, class: boss});
    assert.deepEqual(result.doorConditions.map(r => r.door), [1, 1, 2]);
    assert.equal(result.unlocked, 'unknown');
    assert.equal(result.rejectedNotes, 1);
    assert.equal(result.playback, 'playing-at-check');
});

test('ambiguous, unavailable, requested or preserved sequence does not establish IsPlaying', () => {
    const result = check([alive, death, note('scene-ambiguous', 21, 'BP_Pawn_C'),
        note('scene-unavailable', 22, 'BP_Pawn_C'), note('scene-requested', 23, player),
        note('scene-preserved', 24, player), note('scene-playing', 25, gate)]);
    assert.equal(result.scene.length, 4);
    assert.equal(result.rejectedNotes, 1);
    assert.equal(result.playback, 'unknown');
});

test('Crypt alternatives, alternate ruins room and persistent actors stay scoped to each module', () => {
    const banshee = 'BP_Banshee_Common_C';
    const result = reviewRound(plan(crypt, hall), null, [
        note('observed-alive', 1, banshee, hall).replace(actor(banshee, hall), '/Game/Main.Main:PersistentLevel.' + banshee + '_22'),
        note('observed-alive', 1, 'BP_SpectralKnight_Elite_C', hall), note('observed-alive', 5, 'BP_Lich_Elite_C', crypt),
        note('confirmed-death', 7, 'BP_GhostKing_Elite_C', crypt), alive, death]);
    assert.equal(result.rooms.length, 2);
    assert.deepEqual(result.rooms[0].observedAlive.map(r => r.class), [banshee]);
    assert.equal(result.rooms[1].confirmedDeath, 'unknown');
    assert.deepEqual(result.rooms[1].observedAlive.map(r => r.class), ['BP_Lich_Elite_C']);
});

test('reject mismatched windows, incorrect module or center and unsafe names', () => {
    const wrong = plan(inferno);
    wrong[3] = 'de'.repeat(32);
    assert.throws(() => reviewRound(plan(), wrong, []));
    const bad = plan();
    bad[16] = bad[16].replace(d(barbican), d(hall));
    assert.throws(() => reviewRound(bad, null, []));
    const shifted = plan();
    shifted[41] = shifted[41].replace('|0|0|0|', '|3200|0|0|');
    assert.throws(() => reviewRound(shifted, null, []));
    assert.throws(() => review('../InventoryRoundtrip-20261219-152313952'));
});

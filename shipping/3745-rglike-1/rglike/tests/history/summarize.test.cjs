'use strict';

const assert = require('node:assert/strict');
const {spawnSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const {encodeSlot} = require('../../../framework/layout/slot.cjs');
const {select} = require('../../../framework/server/Archive-Round3745.cjs');
const {buildDeck, deckEvents, format} = require('../../core/plan.cjs');
const {templates: consumables} = require('../../gear_pool/consumables.cjs');
const {resultSlotName} = require('../../ue_exit/read-result.cjs');
const {summarizeArchive} = require('./summarize.cjs');

const identity = {matchKey: 'a'.repeat(32), generation: 7, planDigest: 'b'.repeat(64)};
const foreign = {...identity, matchKey: 'c'.repeat(32)};
const deck = buildDeck({seed: 'history fixture', identity});
const gate = 'DNDRoundPlan3744.sav';
const deckFile = `${format.name}.sav`;
const historyFile = `DNDRglHistory3745_${identity.matchKey}.sav`;
const resultFile = resultSlotName(identity.matchKey);
const exitAckFile = 'DNDRglExitAck3745.sav';
const hostFault = 'DNDRglHostFault3745.sav';

const gateRows = (scope = identity, mode = format.mode) =>
    [mode, scope.matchKey, String(scope.generation), scope.planDigest];
const resultRows = (stage, scope = identity) => ['DND3745.RglResult.1', scope.matchKey, String(scope.generation),
    scope.planDigest, String(stage), deck.stages[stage - 1].nonce, stage === 15 ? 'cleared' : 'withdrawn', stage % 5 ? 'kills' : 'boss'];
const room = stage => deck.stages[stage - 1].rooms[0];
const reward = stage => deck.stages[stage - 1].rewards[0];
const event = (stage, phase, step, seconds, combat = '0/0', chosen = room(stage).id) =>
    `${stage}|${phase}|${step}|${chosen}|${combat}|${deck.stages[stage - 1].nonce}|${seconds}`;
const boot = event(1, 1, 'boot', 0, '0/0', '');

function fixture(t) {
    const root = fs.realpathSync.native(__dirname);
    const directory = fs.mkdtempSync(path.join(root, '.history-fixture-'));
    t.after(() => {
        const resolved = fs.realpathSync.native(directory);
        assert.equal(path.dirname(resolved), root);
        assert(path.basename(resolved).startsWith('.history-fixture-'));
        fs.rmSync(resolved, {recursive: true});
    });
    const write = (name, data) => fs.writeFileSync(path.join(directory, name), data);
    const put = (name, rows) => write(name, encodeSlot(rows));
    put(gate, gateRows());
    put(deckFile, deckEvents(deck));
    return {directory, write, put, report: () => summarizeArchive(directory), cli: () =>
        spawnSync(process.execPath, [path.join(__dirname, 'summarize.cjs'), directory], {encoding: 'utf8'})};
}

test('history ties the planned tier to the observed floor band',t=>{
    const f=fixture(t);
    for(const tier of [1,2,3]) {
        f.put(deckFile,deckEvents(buildDeck({seed:'history fixture',identity,tier})));
        const band=tier===1?2021:3021;
        const start=[boot,event(1,3,'room-request',2)];
        f.put(historyFile,[...start,event(1,3,'band:'+band,3)]);
        const report=f.report();
        assert.equal(report.tier,tier);
        assert.equal(report.stages[0].band.value,band);
        f.put(historyFile,[...start,event(1,3,'band:'+(tier===1?3021:2021),3)]);
        assert.equal(f.report().anomalies[0].code,'history-stage-band');
    }
});

function legacyRows(firstHand) {
    const stages = structuredClone(deck.stages);
    for (const stage of stages) {
        if (stage.kind === 'choice') {
            stage.kind = 'boss';
            const {boon, boonLabel, boonText, ...room} = stage.rooms[2];
            stage.rooms = [{...room, boon: '', boonLabel: '', boonText: ''}];
        }
        stage.rerolls = stage.rerolls.slice(0, 3);
    }
    if (firstHand) {
        const [offered, replacement] = firstHand;
        stages[0].rewards[0] = offered;
        stages[0].rerolls[0] = replacement;
    }
    const digest = createHash('sha256').update(JSON.stringify(stages)).digest('hex');
    const rows = ['DNDRGL3745.2', identity.matchKey, String(identity.generation), identity.planDigest, digest, '15'];
    for (const stage of stages) {
        rows.push(...format.stage.map(key => String(stage[key])));
        for (let index = 0; index < 3; index++) {
            rows.push(...format.room.map(key => stage.rooms[index]?.[key] ?? ''));
        }
        const cards = [...stage.rewards, ...stage.rerolls];
        for (let index = 0; index < 6; index++) {
            rows.push(...format.reward.map(key => cards[index]?.[key] ?? ''));
        }
    }
    return rows;
}

test('summarizes the exact output selected by the real archiver with no evidence of a reward or exit', t => {
    const f = fixture(t);
    const rows = [boot, event(1, 3, 'room-request', 2), event(1, 4, 'landed', 4),
        event(1, 4, 'count:7:0', 5, '4/10')];
    const records = new Map([[gate, gateRows()], [deckFile, deckEvents(deck)], [historyFile, rows]]);
    const context = {key: identity.matchKey, generation: '7', digest: identity.planDigest,
        start: 1, entered: 2, end: 10, roundMode: 'rglike'};
    const archive = select(context, name => records.has(name) ? {bytes: encodeSlot(records.get(name)), mtime: 6} : null,
        () => assert.fail('Synthetic archive should be valid'));
    assert.deepEqual(archive.map(([name]) => name), [gate, deckFile, historyFile]);
    for (const [name, record] of archive) f.write(name, record.bytes);
    // These names are outside the archive reader. Even malformed files are ignored.
    for (const name of ['local.sqlite', 'final-native.json', 'death-receipt.json', 'prepared.json']) f.write(name, 'PRIVATE-ROLE');
    const before = fs.readdirSync(f.directory).sort();
    const result = f.cli();
    assert.equal(result.status, 0, result.stderr);
    assert.deepEqual(fs.readdirSync(f.directory).sort(), before);
    const report = JSON.parse(result.stdout);
    assert.equal(report.reachedStage, 1);
    assert.equal(report.landedStage, 1);
    assert.equal(report.completedStage, null);
    assert.equal(report.coverage, 'from-boot');
    assert.deepEqual(report.lastWaiting, {stage: 1, phase: 'combat', seconds: 5, step: 'count'});
    assert.deepEqual(report.stages[0].combat, {clear: 'below-target-at-sample', dead: 4, observed: 10, required: 7, pending: 0});
    assert.equal(report.stages[0].choice.ordinal, 1);
    assert.equal(report.stages[0].reward.state, 'unknown');
    assert.deepEqual(report.exit, {intent: 'unknown', settlement: 'unknown'});
    for (const privateValue of [identity.matchKey, identity.planDigest, deck.stages[0].nonce, 'PRIVATE-ROLE', f.directory]) {
        assert(!result.stdout.includes(privateValue));
    }
});

test('reports optional Boss choices, merchant rest and the final loot window across 15 stages', t => {
    const f = fixture(t);
    const rows = [boot];
    for (let stage = 1; stage <= 15; stage++) {
        let seconds = stage * 20;
        const boss = stage === 5 || stage === 15;
        const selected = stage === 5 ? deck.stages[stage - 1].rooms[2] : room(stage);
        const selectedEvent = (phase, step, combat = '0/0') => event(stage, phase, step, seconds++, combat, selected.id);
        if (stage === 15) rows.push(selectedEvent(2, 'boss-room'));
        else rows.push(event(stage, 2, 'select', seconds++, '0/0', ''), selectedEvent(2, 'map-trait:' + selected.boon));
        rows.push(selectedEvent(3, 'room-request'),
            selectedEvent(3, 'band:' + (2021 + Math.floor((stage - 1) / 5))),
            selectedEvent(4, 'landed', '0/10'));
        if (stage === 15) {
            rows.push(selectedEvent(4, 'boss-loot:hoard-off', '0/1'), selectedEvent(11, 'victory-loot', '1/1'),
                selectedEvent(11, 'boss-loot:final-scene-playing', '1/1'),
                selectedEvent(11, 'boss-loot:hoard-activated', '1/1'), selectedEvent(8, 'cleared', '1/1'),
                selectedEvent(8, 'released', '1/1'));
            continue;
        }
        const combat = boss ? '1/1' : '7/10';
        rows.push(selectedEvent(5, 'earned', combat));
        let {id} = reward(stage);
        if (stage === 5) {
            for (let round = 0; round < 3; round++) rows.push(selectedEvent(5, 'reroll:1', combat));
            id = deck.stages[4].rerolls[6].id;
        }
        rows.push(selectedEvent(6, 'gear:' + id, combat), selectedEvent(6, 'in-bag:' + id, combat));
        rows.push(selectedEvent(7, 'retire', combat));
        if ([3, 6, 9, 12].includes(stage)) rows.push(selectedEvent(10, 'rest'), selectedEvent(10, 'rest-finished'));
    }
    f.put(historyFile, rows);
    f.put(resultFile, resultRows(15));
    const report = f.report();
    assert.deepEqual(report.anomalies, []);
    assert.equal(report.stages.length, 15);
    assert.equal(report.reachedStage, 15);
    assert.equal(report.landedStage, 15);
    assert.equal(report.completedStage, 15);
    assert.deepEqual(report.stages[14].loot.map(row => row.signal), ['hoard-off', 'final-scene-playing', 'hoard-activated']);
    assert.equal(report.released, 'observed');
    assert.equal(report.lastWaiting.step, 'cleared');
    assert.equal(report.lastWaiting.phase, 'native-exit');
    for (const stage of report.stages.slice(0, 14)) {
        assert.equal(stage.reward.confirmed.kind, 'gear');
        assert(stage.reward.confirmed.label);
        const chosen = deck.stages[stage.stage - 1].rooms[stage.choice.ordinal - 1];
        assert.equal(stage.mapTrait.confirmed.label, chosen.boonLabel);
    }
    for (const [stage, band] of [[5, 2021], [10, 2022], [15, 2023]]) {
        const encounter = report.stages[stage - 1];
        assert.deepEqual(encounter.band, {state: 'confirmed', value: band});
        assert.equal(encounter.combat.clear, 'confirmed');
    }
    const optional = report.stages[4];
    const terminal = report.stages[14];
    assert.equal(optional.choice.ordinal, 3);
    assert.deepEqual(optional.bossRoom, {label: deck.stages[4].rooms[2].label});
    assert.equal(optional.reward.confirmed.option, 10);
    assert.deepEqual(optional.reward.rerolls.map(row => row.round), [1, 2, 3]);
    assert.equal(report.stages[9].choice.ordinal, 1);
    assert.equal(report.stages[9].bossRoom, undefined);
    assert.deepEqual(report.stages.filter(row => row.rest?.state === 'finished').map(row => row.stage), [3, 6, 9, 12]);
    assert.equal(terminal.choice, null);
    assert.deepEqual(terminal.bossRoom, {label: room(15).label});
    assert.equal(terminal.mapTrait, undefined);
    assert(terminal.victoryLoot);
    assert.deepEqual(report.stages[14].reward, {state: 'unavailable', attempts: []});
    assert.deepEqual(report.exit, {intent: 'cleared', settlement: 'unknown', stage: 15, completion: 'boss', evidence: 'result-slot'});
});

test('reports directly assigned Boss rooms during the phase 2 handoff and rejects faux picks and wrong bands', t => {
    const f = fixture(t);
    const previous = event(14, 7, 'retire', 10, '7/10');
    f.put(historyFile, [previous, event(15, 2, 'boss-room', 11)]);
    let report = f.report();
    assert.deepEqual(report.stages[1].bossRoom, {label: room(15).label});
    assert.equal(report.stages[1].choice, null);
    assert.deepEqual(report.lastWaiting, {stage: 15, phase: 'boss-room', seconds: 11, step: 'boss-room'});
    assert.equal(report.landedStage, null);
    for (const [bad, code] of [
        [event(15, 2, 'select', 11), 'history-step-stage'],
        [event(15, 2, 'boon:trait', 11), 'history-step-stage'],
        [event(15, 3, 'boss-room', 11), 'history-step-phase'],
        [event(15, 2, 'boss-room', 11, '0/0', ''), 'history-boss-room'],
        [event(15, 3, 'room-request', 11), 'history-boss-entry-order'],
        [event(15, 3, 'band:2022', 11), 'history-stage-band'],
        [event(15, 4, 'band:unconfirmed', 11), 'history-stage-band'],
    ]) {
        f.put(historyFile, [previous, bad]);
        report = f.report();
        assert.equal(report.slots.history, 'invalid');
        assert.equal(report.anomalies[0].code, code);
    }
});

test('reports recovered bindings, unconfirmed band and gear, continued inventory, and sanitized combat faults', t => {
    const f = fixture(t);
    const id = reward(1).id;
    const rows = [
        boot, event(1, 1, 'bound-after-retry', 1, '0/0', ''),
        event(1, 3, 'room-request', 2), event(1, 3, 'band:unconfirmed', 3), event(1, 4, 'landed', 4, '0/10'),
        event(1, 4, 'binding-lost', 5, '1/10'), event(1, 4, 'binding-restored', 6, '1/10'),
        event(1, 5, 'earned', 7, '7/10'), event(1, 6, 'gear:' + id, 8, '7/10'),
        event(1, 5, 'gear-unverified', 45, '7/10'), event(1, 5, 'continued-with-bag', 46, '7/10'),
        event(1, 7, 'retire', 46, '7/10'),
        event(2, 9, 'fault:combat:ordinary-roster-unresolved', 50),
    ];
    f.put(historyFile, rows);
    const report = f.report();
    const first = report.stages[0];
    assert.deepEqual(first.band, {state: 'unconfirmed'});
    assert.deepEqual(first.binding, {state: 'restored', events: [
        {state: 'bound', seconds: 1}, {state: 'lost', seconds: 5}, {state: 'restored', seconds: 6},
    ]});
    assert.equal(first.reward.state, 'continued-with-bag');
    assert.deepEqual(first.reward.attempts.map(attempt => attempt.state), ['requested', 'gear-unverified', 'continued-with-bag']);
    assert.equal(first.reward.confirmed, undefined);
    assert.deepEqual(report.anomalies.map(({code, severity}) => [code, severity]), [
        ['stage-band-unconfirmed', 'observed'], ['combat:ordinary-roster-unresolved', 'observed'],
    ]);
    for (const [last, expected] of [[3, 'band'], [5, 'binding-lost'], [6, 'binding-restored'],
        [9, 'gear-unverified'], [10, 'continued-with-bag'], [12, 'fault']]) {
        f.put(historyFile, rows.slice(0, last + 1));
        assert.equal(f.report().lastWaiting.step, expected);
    }
    f.put(historyFile, rows.with(12, event(2, 9, 'fault:combat:SECRET-REASON', 50)));
    const safe = f.report();
    assert.equal(safe.anomalies.at(-1).code, 'unrecognized-fault');
    assert(!JSON.stringify(safe).includes('SECRET-REASON'));
});

test('reports tile enhancement attempts and physical rewards after independent refreshes', t => {
    const f = fixture(t);
    const stage = deck.stages[0];
    const [selected, failed] = stage.rooms;
    const ordinal = 2;
    const replacement = stage.rerolls[ordinal - 1];
    const rows = [
        boot,
        event(1, 2, 'select', 1, '0/0', ''),
        event(1, 2, 'map-trait-failed:' + failed.boon, 2, '0/0', failed.id),
        event(1, 2, 'map-trait:' + selected.boon, 3),
        event(1, 3, 'room-request', 4), event(1, 4, 'landed', 5, '0/10'),
        event(1, 5, 'earned', 6, '7/10'),
        event(1, 5, 'reroll:1', 7, '7/10'),
        event(1, 5, 'reroll:2', 8, '7/10'),
        event(1, 5, 'reroll:3', 9, '7/10'),
        event(1, 6, 'gear:' + replacement.id, 10, '7/10'),
        event(1, 5, 'retry-reward', 11, '7/10'),
        event(1, 6, 'gear:' + replacement.id, 12, '7/10'),
        event(1, 6, 'in-bag:' + replacement.id, 13, '7/10'),
    ];
    f.put(historyFile, rows);
    const cli = f.cli();
    assert.equal(cli.status, 0, cli.stderr);
    const report = JSON.parse(cli.stdout);
    const first = report.stages[0];
    assert.deepEqual(first.choice, {label: selected.label, ordinal: 1});
    assert.deepEqual(first.mapTrait.attempts, [
        {state: 'not-applied', label: failed.boonLabel, ordinal: 2, seconds: 2},
        {state: 'applied', label: selected.boonLabel, ordinal: 1, seconds: 3},
    ]);
    assert.deepEqual(first.mapTrait.confirmed, first.mapTrait.attempts[1]);
    assert.deepEqual(first.reward.rerolls, stage.rerolls.slice(0, 3).map((card, index) => ({
        ordinal: index + 1, round: 1, kind: 'gear', label: card.label, seconds: index + 7,
    })));
    assert.deepEqual(first.reward.confirmed, {
        kind: 'gear', ordinal, option: ordinal + 3, label: replacement.label, state: 'confirmed',
    });
    assert.deepEqual(first.reward.attempts.map(({state}) => state), [
        'requested', 'retry-reported', 'requested', 'confirmed',
    ]);
    for (const privateValue of [replacement.id, selected.id, selected.boon, failed.id, failed.boon]) {
        assert(!cli.stdout.includes(privateValue));
    }
    f.put(historyFile, rows.slice(0, 3));
    assert.equal(f.report().stages[0].choice, null);
    assert.equal(f.report().lastWaiting.step, 'map-trait-failed');
    f.put(historyFile, rows.slice(0, 7));
    assert.equal(f.report().stages[0].reward.state, 'available');
    assert.deepEqual(f.report().lastWaiting, {stage: 1, phase: 'reward-available', seconds: 6, step: 'earned'});
    f.put(historyFile, rows.slice(0, 10));
    assert.equal(f.report().lastWaiting.step, 'reroll');
    f.put(historyFile, rows.with(8, rows[7]));
    assert.equal(f.report().anomalies[0].code, 'history-reroll-duplicate');
    f.put(historyFile, [...rows.slice(0, 7), rows[10]]);
    assert.equal(f.report().anomalies[0].code, 'history-reward-inactive');
});

test('reads legacy archives with a consumable reward and replacement', t => {
    const f = fixture(t);
    const [offered, replacement] = consumables
        .filter(({family, tier}) => tier === 2 && ['Bandage', 'HealingPotion'].includes(family))
        .map(({card}) => card);
    f.put(deckFile, legacyRows([offered, replacement]));
    f.put(historyFile, [boot, event(1, 5, 'earned', 3, '7/10'),
        event(1, 5, 'reroll:1', 4, '7/10'), event(1, 6, 'gear:' + replacement.id, 5, '7/10'),
        event(1, 6, 'in-bag:' + replacement.id, 6, '7/10')]);
    const report = f.report();
    assert.deepEqual(report.anomalies, []);
    assert.deepEqual(report.stages[0].reward.confirmed, {
        kind: 'consumable', ordinal: 1, option: 4, label: replacement.label, state: 'confirmed',
    });
});

test('a partial history distinguishes an observed refresh from a known offer', t => {
    const f = fixture(t);
    const replacement = deck.stages[5].rerolls[8];
    f.put(historyFile, [event(6, 5, 'reroll:3', 4, '7/10'),
        event(6, 6, 'gear:' + replacement.id, 5, '7/10'),
        event(6, 6, 'in-bag:' + replacement.id, 6, '7/10')]);
    const report = f.report();
    assert.deepEqual(report.anomalies, []);
    assert.equal(report.coverage, 'partial');
    assert.deepEqual(report.stages[0].reward.rerolls, [{ordinal: 3, state: 'unverified', seconds: 4}]);
    assert.deepEqual(report.stages[0].reward.confirmed, {
        kind: 'gear', ordinal: 3, option: 12, label: replacement.label, state: 'confirmed',
    });
});

test('allows same equipment request to retry and flags two confirmation events in one stage', t => {
    const f = fixture(t);
    const {id} = reward(1);
    const rows = [boot, event(1, 5, 'earned', 3, '7/10'), event(1, 6, `gear:${id}`, 4, '7/10'),
        event(1, 5, 'retry-reward', 5, '7/10'), event(1, 6, `gear:${id}`, 6, '7/10'),
        event(1, 6, `in-bag:${id}`, 7, '7/10')];
    f.put(historyFile, rows);
    assert.deepEqual(f.report().anomalies, []);
    f.put(historyFile, [...rows, event(1, 6, 'in-bag:' + id, 8, '7/10')]);
    const report = f.report();
    assert.equal(report.anomalies[0].code, 'duplicate-reward-confirmation');
    assert.equal(report.stages[0].reward.confirmed.kind, 'gear');
    assert.equal(f.cli().status, 1);
});

test('rejects unrelated slots, incorrect nonces, wrong phases and result conflicting with history', t => {
    const f = fixture(t);
    f.put(deckFile, deckEvents(buildDeck({seed: 'other match', identity: foreign})));
    f.put(historyFile, [boot]);
    f.put(resultFile, resultRows(1, foreign));
    f.put(hostFault, gateRows(foreign));
    let report = f.report();
    assert.deepEqual(report.slots, {gate: 'verified', deck: 'invalid', history: 'unverified', result: 'invalid',
        exitAck: 'missing', hostFault: 'invalid'});
    assert.deepEqual(report.anomalies.map(row => row.code), ['deck-foreign-round', 'history-deck-unavailable',
        'result-foreign-round', 'host-fault-foreign-round']);
    f.put(deckFile, deckEvents(deck));
    f.put(historyFile, [boot, event(2, 4, 'landed', 2).replace(deck.stages[1].nonce, deck.stages[0].nonce)]);
    f.put(resultFile, resultRows(15).with(5, deck.stages[13].nonce));
    report = f.report();
    assert(report.anomalies.some(row => row.code === 'history-stage-nonce' && row.stage === 2));
    assert(report.anomalies.some(row => row.code === 'result-stage-nonce' && row.stage === 15));
    f.put(historyFile, [boot, event(1, 3, 'earned', 2)]);
    assert(f.report().anomalies.some(row => row.code === 'history-step-phase'));
    f.put(historyFile, [boot, event(3, 4, 'landed', 2)]);
    assert(f.report().anomalies.some(row => row.code === 'history-stage-order'));
    f.put(historyFile, [boot, event(1, 4, 'landed', 2), event(1, 5, 'earned', 3, '7/10'),
        event(1, 8, 'withdrawn', 4, '7/10')]);
    f.put(resultFile, resultRows(2));
    report = f.report();
    assert.equal(report.exit.intent, 'withdrawn');
    assert.equal(report.exit.stage, 1);
    assert.equal(report.slots.result, 'invalid');
    assert(report.anomalies.some(row => row.code === 'terminal-history-conflict'));
});

test('keeps unknown step names private and distinguishes pre-admission fault from absent records', t => {
    const f = fixture(t);
    let report = f.report();
    assert.equal(report.slots.history, 'missing');
    assert.equal(report.lastWaiting, null);
    f.put(historyFile, [boot, event(1, 4, 'future-stage-event:SECRET-NAME', 2)]);
    report = f.report();
    assert.equal(report.slots.history, 'verified');
    assert.equal(report.lastWaiting.step, 'unrecognized-step');
    assert(!JSON.stringify(report).includes('SECRET-NAME'));
    f.write(deckFile, 'bad save');
    f.put(historyFile, ['0|9|fault:round-or-deck-unbound||0/0||1']);
    f.put(hostFault, gateRows());
    report = f.report();
    assert.equal(report.coverage, 'startup-fault-only');
    assert.equal(report.reachedStage, null);
    assert.equal(report.lastWaiting.phase, 'fault');
    assert(report.anomalies.some(row => row.code === 'round-or-deck-unbound' && row.severity === 'observed'));
    assert(report.anomalies.some(row => row.code === 'host-startup-fault'));
    f.put(gate, gateRows(identity, 'DND3744.3'));
    assert.equal(f.report().slots.gate, 'invalid');
    assert.equal(f.report().slots.history, 'unverified');
});

test('reports legacy independent result intent with a missing journal, never assumes delivery', t => {
    const f = fixture(t);
    f.put(deckFile, legacyRows());
    f.put(resultFile, resultRows(5));
    const report = f.report();
    assert.equal(report.reachedStage, 5);
    assert.equal(report.landedStage, null);
    assert.equal(report.completedStage, null);
    assert.deepEqual(report.exit, {intent: 'withdrawn', settlement: 'unknown', stage: 5, completion: 'boss', evidence: 'result-slot'});
});

test('a v3 result without audited victory history remains unverified', t => {
    const f = fixture(t);
    f.put(resultFile, resultRows(15));
    const report = f.report();
    assert.equal(report.reachedStage, null);
    assert.equal(report.exit.intent, 'unknown');
    assert.notEqual(report.slots.result, 'verified');
});

test('binds a stage five withdrawal to the selected encounter and its own clear condition', t => {
    const f = fixture(t);
    for (const [ordinal, completion, clear] of [[0, 'kills', '7/10'], [2, 'boss', '1/1']]) {
        const room = deck.stages[4].rooms[ordinal];
        f.put(historyFile, [event(5, 2, 'select', 1, '0/0', ''),
            event(5, 2, 'map-trait:' + room.boon, 2, '0/0', room.id),
            event(5, 3, 'room-request', 3, '0/0', room.id),
            event(5, 4, 'landed', 4, '0/1', room.id),
            event(5, 5, 'earned', 5, clear, room.id),
            event(5, 8, 'withdrawn', 6, clear, room.id)]);
        f.put(resultFile, resultRows(5).with(7, completion));
        let report = f.report();
        assert.deepEqual(report.anomalies, []);
        assert.deepEqual(report.exit, {intent: 'withdrawn', settlement: 'unknown', stage: 5,
            completion, evidence: 'result-slot'});
        f.put(resultFile, resultRows(5).with(7, completion === 'boss' ? 'kills' : 'boss'));
        report = f.report();
        assert.equal(report.slots.result, 'invalid');
        assert.equal(report.anomalies[0].code, 'terminal-history-conflict');
    }
});

test('archives and reports native exit acceptance only with a matching admitted-round intent', t => {
    const f = fixture(t);
    const legacy = legacyRows();
    f.put(deckFile, legacy);
    const context = {key: identity.matchKey, generation: '7', digest: identity.planDigest,
        start: 1, entered: 5, end: 12, roundMode: 'rglike'};
    const records = new Map([[gate, gateRows()], [deckFile, legacy]]);
    const warnings = [];
    let ackTime = 9;
    const choose = (round = context) => select(round, name => {
        const rows = records.get(name);
        return rows ? {bytes: encodeSlot(rows), mtime: name === exitAckFile ? ackTime : 8} : null;
    }, warning => warnings.push(warning));
    const intent = resultRows(5);
    const ack = intent.with(0, 'DND3745.RglExit.Accept.1');
    records.set(exitAckFile, ack);
    f.put(exitAckFile, ack);
    assert.deepEqual(choose().map(([name]) => name), [gate, deckFile]);
    assert.equal(f.report().anomalies.at(-1).code, 'exit-ack-intent-unavailable');
    records.set(resultFile, intent);
    const exact = choose();
    assert.deepEqual(exact.map(([name]) => name), [gate, deckFile, resultFile, exitAckFile]);
    for (const [name, record] of exact) f.write(name, record.bytes);
    const accepted = f.report();
    assert.equal(accepted.slots.exitAck, 'verified');
    assert.deepEqual(accepted.exit, {intent: 'withdrawn', settlement: 'unknown', stage: 5,
        completion: 'boss', evidence: 'result-slot', acceptance: 'recorded'});
    assert(!JSON.stringify(accepted).includes(identity.matchKey));
    assert(!JSON.stringify(accepted).includes(deck.stages[4].nonce));
    assert.deepEqual(warnings, []);
    ackTime = 4;
    assert.deepEqual(choose().map(([name]) => name), [gate, deckFile, resultFile]);
    assert.deepEqual(choose({...context, entered: null}).map(([name]) => name), [gate, deckFile]);
    ackTime = 9;
    assert.deepEqual(warnings, []);
    for (let index = 0; index < ack.length; index++) {
        const changed = ack.with(index, 'forged-value');
        records.set(exitAckFile, changed);
        f.put(exitAckFile, changed);
        assert.deepEqual(choose().map(([name]) => name), [gate, deckFile, resultFile]);
        assert.match(warnings.at(-1), /exit-ack-(?:format|intent-mismatch)/);
        const report = f.report();
        assert.equal(report.slots.exitAck, 'invalid');
        assert.equal(report.exit.acceptance, undefined);
        assert.equal(report.exit.settlement, 'unknown');
        assert(!JSON.stringify(report).includes('forged-value'));
    }
    records.set(resultFile, intent.with(5, deck.stages[5].nonce));
    records.set(exitAckFile, ack.with(5, deck.stages[5].nonce));
    assert.deepEqual(choose().map(([name]) => name), [gate, deckFile]);
    assert.match(warnings.at(-1), /Result belongs to another stage/);
    f.put(resultFile, intent);
    f.put(exitAckFile, ack);
    f.put(historyFile, [boot, event(1, 8, 'withdrawn', 2)]);
    const conflicting = f.report();
    assert.equal(conflicting.slots.exitAck, 'verified');
    assert.equal(conflicting.exit.intent, 'conflicting');
    assert.equal(conflicting.exit.acceptance, undefined);
});

test('keeps loading-time trait audit failures and the applicable native fault reasons', t => {
    const f = fixture(t);
    const context = {key: identity.matchKey, generation: '7', digest: identity.planDigest,
        start: 1, entered: 2, end: 12, roundMode: 'rglike'};
    const records = new Map([[gate, gateRows()], [deckFile, deckEvents(deck)]]);
    const choose = () => select(context, name => {
        const rows = records.get(name);
        return rows ? {bytes: encodeSlot(rows), mtime: 8} : null;
    }, () => {}).map(([name]) => name);
    for (const stage of [1, 5, 15]) {
        const rows = [event(stage, 3, 'room-request', 3), event(stage, 3, 'traits-unconfirmed', 4),
            event(stage, 4, 'landed', 5)];
        records.set(historyFile, rows);
        assert.deepEqual(choose(), [gate, deckFile, historyFile]);
        f.put(historyFile, rows);
        const report = f.report();
        assert.equal(report.landedStage, stage);
        assert.deepEqual(report.stages[0].traitAudit, {state: 'unconfirmed', seconds: 4});
        assert.deepEqual(report.anomalies, [{code: 'traits-unconfirmed', stage, row: undefined, severity: 'observed'}]);
        f.put(historyFile, rows.slice(0, 2));
        assert.deepEqual(f.report().lastWaiting, {stage, phase: 'room-loading', step: 'traits-unconfirmed', seconds: 4});
    }
    for (const [row, code] of [
        [event(1, 4, 'traits-unconfirmed', 4), 'history-step-phase'],
        [event(1, 3, 'traits-unconfirmed', 4, '0/0', ''), 'history-room'],
    ]) {
        records.set(historyFile, [row]);
        assert.deepEqual(choose(), [gate, deckFile]);
        f.put(historyFile, [row]);
        assert.equal(f.report().anomalies[0].code, code);
    }
    for (const reason of ['bath-stream-identity.s', 'bath-pawn-outside-center', 'unknown-item', 'missing-map-trait',
        'wrong-boss-room', 'invalid-recovery-pick', 'exit-unconfirmed']) {
        f.put(historyFile, [event(1, 9, 'fault:' + reason, 4)]);
        assert.equal(f.report().anomalies[0].code, reason);
    }
});

test('archives repeated spawn backups as diagnostics while preserving progress and old histories', t => {
    const f = fixture(t);
    const context = {key: identity.matchKey, generation: '7', digest: identity.planDigest,
        start: 1, entered: 2, end: 12, roundMode: 'rglike'};
    const records = new Map([[gate, gateRows()], [deckFile, deckEvents(deck)]]);
    const choose = () => select(context, name => {
        const rows = records.get(name);
        return rows ? {bytes: encodeSlot(rows), mtime: 8} : null;
    }, () => {}).map(([name]) => name);
    const handoff = [boot, event(1, 3, 'room-request', 3)];
    const landed = event(1, 4, 'landed', 6);
    const oldRows = [...handoff, landed];
    records.set(historyFile, oldRows);
    assert.deepEqual(choose(), [gate, deckFile, historyFile]);
    f.put(historyFile, oldRows);
    const old = f.report();
    assert.equal(old.stages[0].startBackups, undefined);

    const backups = [event(1, 3, 'start-backup', 4), event(1, 3, 'start-backup', 5)];
    const rows = [...handoff, ...backups, landed];
    records.set(historyFile, rows);
    assert.deepEqual(choose(), [gate, deckFile, historyFile]);
    f.put(historyFile, rows);
    const revised = f.report();
    const {startBackups, ...sameStage} = revised.stages[0];
    assert.deepEqual(startBackups, [{seconds: 4}, {seconds: 5}]);
    assert.deepEqual({...revised, stages: [sameStage]}, old);
    assert.equal(f.cli().status, 0);

    const backupOnly = [event(5, 3, 'start-backup', 8)];
    records.set(historyFile, backupOnly);
    assert.deepEqual(choose(), [gate, deckFile, historyFile]);
    f.put(historyFile, backupOnly);
    const partial = f.report();
    assert.deepEqual(partial.lastWaiting, {stage: 5, phase: 'room-loading', seconds: 8, step: 'start-backup'});
    assert.equal(partial.stages[0].choice, null);
    assert.equal(partial.stages[0].bossRoom, undefined);
    assert.equal(partial.landedStage, null);
    assert.deepEqual(partial.anomalies, []);
    for (const [row, code] of [
        [event(1, 4, 'start-backup', 4), 'history-step-phase'],
        [event(1, 3, 'start-backup', 4, '0/0', ''), 'history-room'],
    ]) {
        records.set(historyFile, [row]);
        assert.deepEqual(choose(), [gate, deckFile]);
        f.put(historyFile, [row]);
        assert.equal(f.report().anomalies[0].code, code);
    }
});

test('distinguishes captured, backup and live starts while validating the captured-room handoff', t => {
    const f = fixture(t);
    const context = {key: identity.matchKey, generation: '7', digest: identity.planDigest,
        start: 1, entered: 2, end: 12, roundMode: 'rglike'};
    const records = new Map([[gate, gateRows()], [deckFile, deckEvents(deck)]]);
    const choose = rows => {
        f.put(historyFile, rows);
        records.set(historyFile, rows);
        return select(context, name => {
            const contents = records.get(name);
            return contents ? {bytes: encodeSlot(contents), mtime: 8} : null;
        }, () => {}).map(([name]) => name);
    };
    const request = event(1, 3, 'room-request', 1);
    const captured = event(1, 3, 'start-captured', 2);
    const landed = event(1, 4, 'landed', 3, '0/10');
    const retire = event(1, 7, 'retire', 4, '7/10');
    const rows = [boot, request, captured, landed, retire,
        event(2, 3, 'room-request', 5), event(2, 3, 'start-backup', 6),
        event(2, 4, 'landed', 7), event(2, 7, 'retire', 8),
        event(3, 3, 'room-request', 9), event(3, 4, 'landed', 10)];
    assert.deepEqual(choose(rows), [gate, deckFile, historyFile]);
    const report = f.report();
    const [early, backup, live] = report.stages;
    assert.deepEqual(early.startCaptures, [{seconds: 2}]);
    assert.equal(early.startBackups, undefined);
    assert.deepEqual(backup.startBackups, [{seconds: 6}]);
    assert.equal(backup.startCaptures, undefined);
    assert.equal(live.startCaptures, undefined);
    assert.equal(live.startBackups, undefined);
    assert.equal(report.landedStage, 3);
    assert.deepEqual(report.anomalies, []);

    const tail = event(5, 3, 'start-captured', 8);
    assert.deepEqual(choose([tail]), [gate, deckFile, historyFile]);
    assert.deepEqual(f.report().stages[0].startCaptures, [{seconds: 8}]);
    assert.equal(f.report().stages[0].choice, null);
    assert.equal(f.report().landedStage, null);
    assert.deepEqual(f.report().lastWaiting, {stage: 5, phase: 'room-loading', step: 'start-captured', seconds: 8});
    const wrongRoom = deck.stages[0].rooms[1].id;
    for (const [invalid, code] of [
        [[request, event(1, 2, 'start-captured', 2)], 'history-step-phase'],
        [[request, event(1, 4, 'start-captured', 2)], 'history-step-phase'],
        [[request, event(1, 3, 'start-captured', 2, '0/0', '')], 'history-room'],
        [[request, event(1, 3, 'start-captured', 2, '0/0', wrongRoom)], 'history-room-selection-conflict'],
        [[captured, event(1, 4, 'landed', 3, '0/10', wrongRoom)], 'history-room-selection-conflict'],
        [[boot, captured], 'history-start-capture-order'],
        [[boot, request, captured, captured], 'history-start-capture-order'],
        [[boot, request, landed, event(1, 3, 'start-captured', 4)], 'history-start-capture-order'],
        [[boot, request, landed, retire, event(2, 3, 'start-captured', 5)], 'history-start-capture-order'],
        [[request, event(1, 3, 'start-backup', 2), captured], 'history-start-source-conflict'],
        [[request, captured, event(1, 3, 'start-backup', 2)], 'history-start-source-conflict'],
    ]) {
        assert.deepEqual(choose(invalid), [gate, deckFile]);
        assert.equal(f.report().anomalies[0].code, code);
    }
});

test('records cumulative enemy returns in combat without changing its progress or filling count gaps', t => {
    const f = fixture(t);
    const context = {key: identity.matchKey, generation: '7', digest: identity.planDigest,
        start: 1, entered: 2, end: 12, roundMode: 'rglike'};
    const records = new Map([[gate, gateRows()], [deckFile, deckEvents(deck)]]);
    const choose = rows => {
        f.put(historyFile, rows);
        records.set(historyFile, rows);
        return select(context, name => {
            const contents = records.get(name);
            return contents ? {bytes: encodeSlot(contents), mtime: 8} : null;
        }, () => {}).map(([name]) => name);
    };
    const waiting = [boot, event(1, 3, 'room-request', 3)];
    const fight = [...waiting, event(1, 4, 'landed', 4, '2/10')];
    const first = event(1, 4, 'enemy-return:1', 5, '3/10');
    const next = event(1, 4, 'enemy-return:4', 6, '7/10');
    assert.deepEqual(choose(fight), [gate, deckFile, historyFile]);
    assert.equal(f.report().stages[0].enemyReturns, undefined);
    assert.deepEqual(choose([...fight, first, next]), [gate, deckFile, historyFile]);
    const report = f.report();
    assert.deepEqual(report.stages[0].enemyReturns, [{seconds: 5, total: 1}, {seconds: 6, total: 4}]);
    assert.deepEqual(report.stages[0].combat, {clear: 'unknown', dead: 2, observed: 10});
    assert.equal(report.completedStage, null);
    assert.equal(report.stages[0].reward.state, 'unknown');
    assert.deepEqual(report.anomalies, []);
    assert.deepEqual(report.lastWaiting, {stage: 1, phase: 'combat', seconds: 6, step: 'enemy-return'});

    assert.deepEqual(choose([next]), [gate, deckFile, historyFile]);
    assert.equal(f.report().landedStage, null);
    assert.deepEqual(f.report().stages[0].enemyReturns, [{seconds: 6, total: 4}]);
    const earned = event(1, 5, 'earned', 7, '7/10');
    const retire = event(1, 7, 'retire', 8, '7/10');
    const secondStage = event(2, 4, 'enemy-return:1', 10);
    assert.deepEqual(choose([...fight, first, next, earned, retire, event(2, 4, 'landed', 9), secondStage]),
        [gate, deckFile, historyFile]);
    assert.deepEqual(f.report().stages[1].enemyReturns, [{seconds: 10, total: 1}]);

    const malformed = ['enemy-return', 'enemy-return:0', 'enemy-return:-1', 'enemy-return:01',
        'enemy-return:1:4', 'enemy-return:12345678901'].map(step => [
        [...fight, event(1, 4, step, 5)], 'history-enemy-return-count',
    ]);
    for (const [invalid, code] of [
        ...malformed,
        [[...fight, event(1, 4, 'enemy-return:1', 5, '0/0', '')], 'history-room'],
        [[...fight, event(1, 5, 'enemy-return:1', 5)], 'history-step-phase'],
        [[...fight, event(1, 4, 'enemy-return:1', 5, '0/0', deck.stages[0].rooms[1].id)], 'history-room-selection-conflict'],
        [[...fight, next, event(1, 4, 'enemy-return:4', 7)], 'history-enemy-return-count'],
        [[...fight, next, event(1, 4, 'enemy-return:3', 7)], 'history-enemy-return-count'],
        [[...waiting, first], 'history-enemy-return-order'],
        [[...fight, earned, event(1, 4, 'enemy-return:1', 8)], 'history-enemy-return-order'],
        [[...fight, earned, retire, secondStage], 'history-enemy-return-order'],
        [[...fight, event(3, 4, 'enemy-return:1', 8)], 'history-stage-order'],
    ]) {
        assert.deepEqual(choose(invalid), [gate, deckFile]);
        assert.equal(f.report().anomalies[0].code, code);
    }
});

test('keeps the four navigation statuses separate from progress and accepts truncated observations', t => {
    const f = fixture(t);
    const context = {key: identity.matchKey, generation: '7', digest: identity.planDigest,
        start: 1, entered: 2, end: 12, roundMode: 'rglike'};
    const records = new Map([[gate, gateRows()], [deckFile, deckEvents(deck)]]);
    const choose = rows => {
        f.put(historyFile, rows);
        records.set(historyFile, rows);
        return select(context, name => {
            const contents = records.get(name);
            return contents ? {bytes: encodeSlot(contents), mtime: 8} : null;
        }, () => {}).map(([name]) => name);
    };
    const handoff = [boot, event(1, 3, 'room-request', 1)];
    const fight = [...handoff, event(1, 4, 'landed', 2, '0/10'), event(1, 4, 'count:7:0', 3, '2/10')];
    assert.deepEqual(choose(fight), [gate, deckFile, historyFile]);
    const baseline = f.report();
    const states = ['building', 'projected', 'projection-failed', 'unavailable'];
    const nav = states.map((state, index) => event(1, 4, 'nav:' + state, index + 4, '7/10'));
    assert.deepEqual(choose([...fight, ...nav]), [gate, deckFile, historyFile]);
    const report = f.report();
    const {navigation, ...sameStage} = report.stages[0];
    assert.deepEqual(navigation, states.map((state, index) => ({state, seconds: index + 4})));
    assert.deepEqual({...report, stages: [sameStage]}, baseline);
    assert.equal(f.cli().status, 0);
    assert.deepEqual(choose([event(15, 4, 'nav:unavailable', 8)]), [gate, deckFile, historyFile]);
    assert.deepEqual(f.report().stages[0].navigation, [{state: 'unavailable', seconds: 8}]);
    assert.equal(f.report().landedStage, null);
    assert.deepEqual(f.report().stages[0].combat, {clear: 'unknown'});
    for (const [invalid, code] of [
        [[...fight, event(1, 4, 'nav:PRIVATE-NAME', 4)], 'history-navigation-status'],
        [[...fight, event(1, 3, 'nav:building', 4)], 'history-step-phase'],
        [[...fight, event(1, 4, 'nav:building', 4, '0/0', '')], 'history-room'],
        [[...handoff, nav[0]], 'history-navigation-order'],
        [[...fight, event(1, 4, 'released', 4), nav[1]], 'history-navigation-order'],
        [[...fight, event(1, 4, 'nav:projected', 4, '0/0', deck.stages[0].rooms[1].id)], 'history-room-selection-conflict'],
    ]) {
        assert.deepEqual(choose(invalid), [gate, deckFile]);
        assert.equal(f.report().anomalies[0].code, code);
        assert(!JSON.stringify(f.report()).includes('PRIVATE-NAME'));
    }
});

test('reports repeated health listener rebinds as passive observations during phases 1–8', t => {
    const f = fixture(t);
    const context = {key: identity.matchKey, generation: '7', digest: identity.planDigest,
        start: 1, entered: 2, end: 12, roundMode: 'rglike'};
    const records = new Map([[gate, gateRows()], [deckFile, deckEvents(deck)]]);
    const choose = rows => {
        f.put(historyFile, rows);
        records.set(historyFile, rows);
        return select(context, name => {
            const contents = records.get(name);
            return contents ? {bytes: encodeSlot(contents), mtime: 8} : null;
        }, () => {}).map(([name]) => name);
    };
    const request = event(1, 3, 'room-request', 3);
    const landed = event(1, 4, 'landed', 4, '1/10');
    const count = event(1, 4, 'count:7:0', 5, '2/10');
    const earned = event(1, 5, 'earned', 7, '7/10');
    const withdrawn = event(1, 8, 'withdrawn', 9, '7/10');
    const final = [boot, request, landed, count, earned, withdrawn];
    assert.deepEqual(choose(final), [gate, deckFile, historyFile]);
    const baseline = f.report();
    const rebinds = [
        event(1, 1, 'health-rebound', 1, '0/0', ''),
        event(1, 4, 'health-rebound', 6, '6/10'),
        event(1, 4, 'health-rebound', 6, '6/10'),
        event(1, 5, 'health-rebound', 8, '9/10'),
        event(1, 8, 'health-rebound', 10, '10/10'),
    ];
    assert.deepEqual(choose([boot, rebinds[0], request, landed, count, ...rebinds.slice(1, 3),
        earned, rebinds[3], withdrawn, rebinds[4]]), [gate, deckFile, historyFile]);
    const report = f.report();
    const {healthRebounds, ...sameStage} = report.stages[0];
    assert.deepEqual(healthRebounds, [
        {phase: 1, seconds: 1}, {phase: 4, seconds: 6}, {phase: 4, seconds: 6},
        {phase: 5, seconds: 8}, {phase: 8, seconds: 10},
    ]);
    assert.deepEqual({...report, stages: [sameStage]}, baseline);
    assert.deepEqual(choose([boot, request, landed, count, rebinds[1]]), [gate, deckFile, historyFile]);
    assert.equal(f.report().stages[0].combat.dead, 2);
    assert.equal(f.report().lastWaiting.step, 'count');
    for (let phase = 1; phase <= 8; phase++) {
        assert.deepEqual(choose([event(1, phase, 'health-rebound', 1, '0/0', '')]), [gate, deckFile, historyFile]);
        assert.deepEqual(f.report().stages[0].healthRebounds, [{phase, seconds: 1}]);
        assert.equal(f.report().reachedStage, null);
        assert.equal(f.report().lastWaiting, null);
    }

    const retire = event(4, 7, 'retire', 3);
    const bossArena = deck.stages[4].rooms[2];
    const legacy = legacyRows();
    f.put(deckFile, legacy);
    records.set(deckFile, legacy);
    const oldRoom = event(5, 7, 'health-rebound', 4, '0/0', room(4).id);
    const emptyRoom = event(5, 7, 'health-rebound', 5, '0/0', '');
    const boss = event(5, 2, 'boss-room', 6, '0/0', bossArena.id);
    const bossRequest = event(5, 3, 'room-request', 7, '0/0', bossArena.id);
    assert.deepEqual(choose([retire, oldRoom, emptyRoom, boss, bossRequest]), [gate, deckFile, historyFile]);
    const bossReport = f.report().stages[1];
    assert.deepEqual(bossReport.healthRebounds, [{phase: 7, seconds: 4}, {phase: 7, seconds: 5}]);
    assert.deepEqual(bossReport.bossRoom, {label: bossArena.label});
    assert.equal(bossReport.choice, null);
    for (const [invalid, code] of [
        [[event(1, 9, 'health-rebound', 1)], 'history-step-phase'],
        [[event(1, 8, 'health-rebound:PRIVATE', 1)], 'history-step-phase'],
        [[event(1, 9, 'fault:combat:ordinary-roster-empty', 1), rebinds[1]], 'history-health-rebound-order'],
        [[event(1, 4, 'released', 1), rebinds[1]], 'history-health-rebound-order'],
        [[retire, event(5, 7, 'health-rebound', 4, '0/0', deck.stages[3].rooms[1].id)], 'history-room'],
        [[retire, oldRoom, boss, event(5, 3, 'health-rebound', 7, '0/0', room(4).id)], 'history-room'],
        [[boot, request, landed, event(1, 4, 'health-rebound', 5, '0/0', deck.stages[0].rooms[1].id)], 'history-room-selection-conflict'],
        [[retire, oldRoom, bossRequest], 'history-boss-entry-order'],
        [[retire, oldRoom, event(6, 2, 'select', 7, '0/0', '')], 'history-stage-order'],
    ]) {
        assert.deepEqual(choose(invalid), [gate, deckFile]);
        assert.equal(f.report().anomalies[0].code, code);
        assert(!JSON.stringify(f.report()).includes('PRIVATE'));
    }
});

test('keeps supported native Boss door and hoard observations independent of reward and clear status', t => {
    const f = fixture(t);
    const boss = deck.stages[9].rooms[2].id;
    f.put(historyFile, [event(10, 4, 'boss-loot:hoard-off', 20, '0/0', boss),
        event(10, 5, 'boss-loot:door-condition-restored', 24, '1/7', boss),
        event(10, 5, 'boss-loot:hoard-activation-unconfirmed', 26, '1/7', boss)]);
    const report = f.report();
    assert.equal(report.coverage, 'partial');
    assert.equal(report.lastWaiting.step, 'boss-loot');
    assert.equal(report.stages[0].combat.clear, 'unknown');
    assert.equal(report.stages[0].reward.state, 'unknown');
    assert.deepEqual(report.stages[0].loot.map(row => row.signal), ['hoard-off', 'door-condition-restored', 'hoard-activation-unconfirmed']);
    assert.deepEqual(report.anomalies, [{code: 'hoard-activation-unconfirmed', stage: 10, row: undefined, severity: 'observed'}]);
    f.put(historyFile, [event(6, 4, 'boss-loot:hoard-off', 20)]);
    assert(f.report().anomalies.some(row => row.code === 'history-boss-loot'));
});

test('rejects a final vault scene outside the final boss room', t => {
    const f = fixture(t);
    f.put(historyFile, [event(10, 5, 'boss-loot:final-scene-playing', 25, '1/1', deck.stages[9].rooms[2].id)]);
    assert(f.report().anomalies.some(row => row.code === 'history-boss-loot'));
});

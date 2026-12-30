'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {test} = require('node:test');
const {fixture, options} = require('./harness.cjs');
const {decideRestart} = require('../../server/restart/decide.cjs');
const {encodeSlot} = require('../../../framework/layout/slot.cjs');

const write = (file, value) => fs.writeFileSync(file, JSON.stringify(value));
const read = file => JSON.parse(fs.readFileSync(file, 'utf8'));

async function ended(t, {stage, entered = true, death = false, mode = 'rglike'} = {}) {
    const f = fixture(t);
    const old = await f.start('run-1');
    const started = await old.run('start', mode);
    assert.equal(started.generation, 1, started.refusal);
    if (entered) await old.run('enter', 1);
    const final = stage ? await old.run('confirm', 1, stage) : null;
    if (death) await old.run('fail', 1, false);
    const input = await old.run('decisionInput', started.prepared.matchId);
    await old.stop();
    const session = path.join(input.runsDirectory, 'run-1');
    const original = final ? path.join(input.saveDirectory, `DNDRglResult3745_${final.rglikeTerminal.matchKey}.sav`) : null;
    return {input, final, session, original, root: f.root, start: f.start};
}

function quarantine(input, reason) {
    const result = decideRestart(input);
    assert.equal(result.action, 'quarantine', JSON.stringify(result));
    assert.match(result.detail, reason);
}

test('released preparation and interrupted entry can be closed using the verified old binding', options, async t => {
    await t.test('published but unconsumed', async subtest => {
        const {input, session} = await ended(subtest, {entered: false});
        assert.deepEqual(decideRestart(input), {action: 'close', reason: 'unconsumed-preparation'});
        quarantine({...input, stoppedBinding: {...input.stoppedBinding, clientPid: input.stoppedBinding.clientPid + 1}},
            /stopped client does not own/i);
        const preparedFile = path.join(session, 'prepared-source-1.json');
        const prepared = read(preparedFile);
        const {characterRevision, equipmentRevision, rglikePlan} = prepared;
        assert.equal(rglikePlan.deckMagic, 'DNDRGL3745.3');
        assert.match(rglikePlan.deckDigest, /^[a-f0-9]{64}$/);
        write(preparedFile, {...prepared, rglikePlan: {...rglikePlan, deckDigest: '0'.repeat(64)}});
        quarantine(input, /published source has a different plan identity/i);
        write(preparedFile, prepared);
        write(path.join(session, 'source-consumed.json'), {Binding: input.stoppedBinding, SourceGeneration: 1,
            Source: {generation: 1, status: 100, characterRevision, equipmentRevision}});
        assert.deepEqual(decideRestart(input), {action: 'close', reason: 'interrupted-before-entry-commit'});
        write(path.join(session, 'entry-receipt.json'), {state: 'entered', id: input.match.id});
        quarantine(input, /conflicting entry or terminal/i);
    });
    await t.test('database lease before layout publication', async subtest => {
        const f = fixture(subtest);
        const old = await f.start('run-1');
        const lease = await old.run('parkBeforePublication');
        const input = await old.run('decisionInput', lease.id);
        await old.stop();
        assert.deepEqual(decideRestart(input), {action: 'close', reason: 'unconsumed-preparation'});
    });
    await t.test('entered with an earlier rejected escape and no terminal signals', async subtest => {
        const {input, session} = await ended(subtest);
        write(path.join(session, 'escape-call-observation.json'), {
            status: 'native_edge_returned', calls: 1, completed: 1, accepted: 0, finalStatus: 0,
        });
        assert.deepEqual(decideRestart(input), {action: 'close', reason: 'interrupted-without-terminal'});
    });
    await t.test('ordinary match is outside the recovery scope', async subtest => {
        const {input} = await ended(subtest, {entered: false, mode: 'ordinary'});
        assert.deepEqual(decideRestart(input), {action: 'ignore', reason: 'ordinary-round'});
    });
});

test('old native capture and archived result recover a withdrawal without the final request', options, async t => {
    const {input, final, original, session, start} = await ended(t, {stage: 1});
    const dedicated = path.join(session, `round-${input.match.id}`);
    fs.mkdirSync(dedicated);
    for (const name of ['entry-native.json', 'entry-possession-proof.json', 'entry-request.json',
        'entry-receipt.json', 'final-native.json']) {
        fs.renameSync(path.join(session, name), path.join(dedicated, name));
    }
    fs.renameSync(original, path.join(dedicated, path.basename(original)));
    fs.unlinkSync(path.join(session, 'final-request.json'));
    fs.unlinkSync(path.join(session, 'rglike-terminal.json'));
    const first = decideRestart(input);
    assert.equal(first.action, 'settle', JSON.stringify(first));
    assert.deepEqual(first.terminal, final.rglikeTerminal);
    assert.deepEqual(first.request, {
        accountId: final.accountId, characterId: final.characterId, matchId: final.matchId,
        runId: input.stoppedBinding.runId, outcome: 'extracted', capture: final.capture,
    });
    assert.deepEqual(decideRestart(input), first);
    const newProcess = await start('run-2');
    const state = await newProcess.run('state');
    assert.equal(state.matches[0].state, 'entered');
    assert.deepEqual(state.parcels, []);
    assert.deepEqual(state.settlements, []);
});

test('supported final stage uses cleared capture and matching death wins when both terminal signals were written', options, async t => {
    await t.test('15th stage clear', async subtest => {
        const {input, final} = await ended(subtest, {stage: 15});
        const result = decideRestart(input);
        assert.equal(result.action, 'settle', JSON.stringify(result));
        assert.equal(result.request.outcome, 'cleared');
        assert.deepEqual(result.request.capture, final.capture);
        const {rglike: {gear}} = JSON.parse(input.match.snapshot);
        const [reward] = gear.items;
        const capturedReward = result.request.capture.items.find(item => item.id === reward.uid);
        assert.equal(capturedReward.payload.itemId, reward.itemId);
        assert.deepEqual([capturedReward.payload.lootState, capturedReward.payload.tradable,
            capturedReward.payload.originType], [2, 1, 0]);
    });
    await t.test('death after withdrawal archive', async subtest => {
        const {input, session} = await ended(subtest, {stage: 1, death: true});
        const result = decideRestart(input);
        assert.equal(result.action, 'close', JSON.stringify(result));
        assert.equal(result.reason, 'native-death');
        assert.equal(result.death.reason, 'player-health-zero');
        assert.equal(result.death.generation, 1);
        assert.equal(result.death.newHealth, 0);
        const slot = path.join(input.saveDirectory, 'DNDDeath3744.sav');
        const archive = path.join(session, 'death-native.json');
        write(archive, {content: fs.readFileSync(slot).toString('base64'), slotMtime: fs.statSync(slot).mtimeMs});
        fs.unlinkSync(slot);
        assert.deepEqual(decideRestart(input), result);
        write(archive, {...read(archive), slotMtime: 1});
        quarantine(input, /older than this round/i);
    });
});

test('an early raw LevelTransition cannot override a complete native portal exit', options, async t => {
    const {input, final, session} = await ended(t, {stage: 14});
    const {matchKey, planDigest} = final.rglikeTerminal;
    const save = path.join(input.saveDirectory, 'DNDAbandon3745.sav');
    fs.writeFileSync(save, encodeSlot(['DND3745.Abandon.1', matchKey, '1', planDigest, 'level-transition']));
    const outcome = decideRestart(input);
    assert.equal(outcome.action, 'settle', JSON.stringify(outcome));
    assert.deepEqual(outcome.request.capture, final.capture);
    for (const name of ['abandon-evidence.json', 'abandon-transition.sav', 'abandon-request.json',
        'native-capture-rejected.json']) {
        const file = path.join(session, name);
        fs.copyFileSync(save, file);
        quarantine(input, /conflicting terminal evidence/i);
        fs.unlinkSync(file);
    }
});

test('a matching lobby transition and the owned game log prove abandonment', options, async t => {
    const {input, session} = await ended(t);
    const prepared = read(path.join(session, 'prepared-source-1.json'));
    const enteredAt = Date.parse(read(path.join(session, 'entry-request.json')).capture.capturedAt);
    const lobbyStart = enteredAt + 1000;
    const slotTime = lobbyStart + 40;
    const {matchKey, planDigest} = prepared.rglikePlan;
    const save = path.join(input.saveDirectory, 'DNDAbandon3745.sav');
    fs.writeFileSync(save, encodeSlot(['DND3745.Abandon.1', matchKey, '1', planDigest, 'level-transition']));
    fs.utimesSync(save, slotTime / 1000, slotTime / 1000);
    const owned = path.join(input.runsDirectory, 'FirewallStartup-20261226-150000');
    fs.mkdirSync(owned);
    write(path.join(owned, 'owned-client-process.json'), {
        ProcessId: prepared.binding.clientPid, StartUtc: prepared.binding.clientStartUtc, SHA256: 'A'.repeat(64),
    });
    const config = path.join(session, 'controller-configuration.json');
    write(config, {...read(config), firewallRun: owned});
    const lobby = '/Game/DungeonCrawler/Maps/Lobby_P';
    const tutorial = '/Game/DungeonCrawler/Maps/Dungeon/Modules/Tutorial/Tutorial_Sewers_1/Tutorial_Sewers_1_P';
    const lines = [`LogLoad: LoadMap: ${lobby}`, `LogWorld: BeginTearingDown for ${tutorial}`,
        `LogWorld: Bringing World ${lobby}.Lobby_P up for play (max tick rate 0)`, `LogLoad: Took 0.5 seconds to LoadMap(${lobby})`];
    fs.writeFileSync(path.join(owned, 'game.log'), lines.map((line, index) => {
        const stamp = new Date(lobbyStart + index * 30).toISOString();
        const time = stamp.slice(11, 23).replaceAll(':', '.').replace(/\.(\d{3})$/, ':$1');
        return `[${stamp.slice(0, 10).replaceAll('-', '.')}-${time}][  9]${line}`;
    }).join('\n') + '\n');
    const result = decideRestart(input);
    assert.equal(result.action, 'close', JSON.stringify(result));
    assert.equal(result.reason, 'native-abandonment');
    assert.equal(result.abandon.lobbyLoadStartedAt, new Date(lobbyStart).toISOString());
    // A cancelled, never accepted withdrawal cannot turn Esc into a
    // successful extraction or prevent closing the interrupted session.
    const nonce = require('../../core/plan.cjs').stageNonce(prepared.rglikePlan, 1);
    const intent = path.join(input.saveDirectory, `DNDRglResult3745_${matchKey}.sav`);
    fs.writeFileSync(intent, encodeSlot(['DND3745.RglResult.1', matchKey, '1', planDigest,
        '1', nonce, 'withdrawn', 'kills']));
    fs.utimesSync(intent, lobbyStart / 1000, lobbyStart / 1000);
    assert.deepEqual(decideRestart(input), result);
    fs.copyFileSync(save, path.join(session, 'abandon-transition.sav'));
    assert.deepEqual(decideRestart(input), result);
    fs.unlinkSync(path.join(owned, 'game.log'));
    quarantine(input, /owned game log/i);
});

test('evidence that is missing, edited, stale or redirected cannot authorize settlement or closure', options, async t => {
    const {input, final, session, original, root} = await ended(t, {stage: 1});
    function changing(file, changed, expectation) {
        const snapshot = fs.readFileSync(file);
        try {
            write(file, changed(read(file)));
            quarantine(input, expectation);
        } finally {
            fs.writeFileSync(file, snapshot);
        }
    }
    changing(path.join(session, 'final-request.json'), row => {
        row.capture.items[1].payload.itemCount += 20;
        return row;
    }, /archived final request differs/i);
    changing(path.join(session, 'final-native.json'), row => ({...row, world: '0x20002', worldKey: '20002:30001'}),
        /another world/i);
    changing(path.join(session, 'final-native.json'), row => ({...row, accountSession: '0x40002'}),
        /another world or account session/i);
    changing(path.join(session, 'entry-possession-proof.json'), row => ({...row, Pawn: '0x20002'}),
        /entry possession proof/i);
    changing(path.join(session, 'source-consumed.json'), row => ({...row, SourceGeneration: 2}),
        /native consumption/i);
    changing(path.join(session, 'prepared-source-1.json'), row => ({...row, characterId: 'invalid-role'}),
        /prepared source differs/i);
    quarantine({...input, settlementPresent: true}, /conflicting settlement/i);
    quarantine({...input, accountId: 'other-account'}, /inconsistent owner/i);

    const outside = path.join(root, 'unrelated-directory');
    fs.mkdirSync(outside);
    const redirected = path.join(session, `round-${input.match.id}`);
    fs.symlinkSync(outside, redirected, 'junction');
    quarantine(input, /directory is missing or redirected/i);
    fs.unlinkSync(redirected);

    const contents = fs.readFileSync(original);
    const deathFile = path.join(input.saveDirectory, 'DNDDeath3744.sav');
    fs.writeFileSync(deathFile, encodeSlot(['DND3744.Death.1', final.rglikeTerminal.matchKey, '3',
        final.rglikeTerminal.planDigest, '12', '0']));
    quarantine(input, /death generation or plan conflicts/i);
    fs.unlinkSync(deathFile);
    fs.unlinkSync(original);
    quarantine(input, /corresponding native result slot/i);
    fs.writeFileSync(original, contents);
    const archived = path.join(session, path.basename(original));
    const {matchKey, planDigest, stageNonce} = final.rglikeTerminal;
    fs.writeFileSync(archived, encodeSlot(['DND3745.RglResult.1', matchKey, '2', planDigest, '1', stageNonce, 'withdrawn', 'kills']));
    quarantine(input, /result slot and archive disagree/i);
    fs.unlinkSync(archived);

    fs.unlinkSync(path.join(session, 'final-native.json'));
    quarantine(input, /final capture/i);
    fs.unlinkSync(path.join(session, 'final-request.json'));
    fs.unlinkSync(path.join(session, 'rglike-terminal.json'));
    assert.deepEqual(decideRestart(input), {action: 'close', reason: 'interrupted-before-native-acceptance'});
    fs.unlinkSync(original);
    write(path.join(session, 'escape-call-observation.json'), {status: 'native_edge_returned',
        calls: 1, completed: 1, accepted: 1, finalStatus: 100});
    quarantine(input, /lacks a verified terminal/i);
});

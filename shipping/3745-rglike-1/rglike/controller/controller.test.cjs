'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const test = require('node:test');
const {patchWatcher} = require('./patch-watchers.cjs');
const {readSettlement} = require('./Read-RglikeSettlement3745.cjs');
const {stageNonce} = require('../core/plan.cjs');

function fixture() {
    const identity = {matchId: '92d11ef8-0d77-4a29-8de9-26837af74ffc', accountId: 'a', characterId: 'c'};
    const matchKey = createHash('sha256').update(identity.matchId).digest('hex').slice(0, 32);
    const planDigest = '1'.repeat(64);
    const sourceGeneration = 2;
    const binding = {runId: 'InventoryRoundtrip-20261226-123000000'};
    const prepared = {...identity, binding, roundMode: 'rglike', sourceGeneration,
        rglikePlan: {matchKey, planDigest, generation: sourceGeneration}};
    const entry = {...identity, capture: {...identity, binding, phase: 'entry', capturedAt: '2026-12-26T12:30:00.0000000Z'}};
    const snapshot = {phase: 'final', complete: true, nativeStatus: 100, nativeSequence: 2, pawn: '0x1234',
        capturedAt: '2026-12-26T12:42:00.0000000Z',
        escapeObservation: {status: 'native_edge_returned', calls: 2, completed: 2, accepted: 1, finalStatus: 100,
            accountMatches: 1, pawn: '0x1234'}};
    const terminal = {version: 1, matchKey, planDigest, sourceGeneration, stage: 10,
        stageNonce: stageNonce(prepared.rglikePlan, 10),
        outcome: 'withdrawn', completion: 'boss', proof: {kind: 'withdrawal-selected'}};
    return {prepared, entry, snapshot, terminal};
}

test('a bound ordinary-room or Boss-room withdrawal routes to the Roguelike withdrawal operation', () => {
    const {prepared, entry, snapshot, terminal} = fixture();
    const available = readSettlement(prepared, entry, snapshot, expected => {
        assert.deepEqual(expected, {matchKey: terminal.matchKey, planDigest: terminal.planDigest,
            sourceGeneration: 2, enteredAt: Date.parse(entry.capture.capturedAt)});
        return terminal;
    });
    assert.deepEqual(available, {operation: 'rglike-extract', terminal});
    terminal.stage = 14;
    terminal.stageNonce = stageNonce(prepared.rglikePlan, 14);
    terminal.completion = 'kills';
    assert.equal(readSettlement(prepared, entry, snapshot, () => terminal).operation, 'rglike-extract');
});

test('the final Boss routes to clear and stage 15 cannot report an ordinary withdrawal', () => {
    const {prepared, entry, snapshot, terminal} = fixture();
    terminal.stage = 15;
    terminal.stageNonce = stageNonce(prepared.rglikePlan, 15);
    assert.throws(() => readSettlement(prepared, entry, snapshot, () => terminal), /withdrawal stage/);
    terminal.outcome = 'cleared';
    terminal.proof.kind = 'final-boss-death';
    assert.equal(readSettlement(prepared, entry, snapshot, () => terminal).operation, 'rglike-cleared');
    terminal.stage = 10;
    terminal.stageNonce = stageNonce(prepared.rglikePlan, 10);
    assert.throws(() => readSettlement(prepared, entry, snapshot, () => terminal), /final Boss/);
});

test('absent result waits and foreign generation or conflicting plan is rejected', () => {
    const {prepared, entry, snapshot, terminal} = fixture();
    assert.equal(readSettlement(prepared, entry, snapshot, () => null), null);
    for (const terminalField of ['matchKey', 'planDigest', 'sourceGeneration']) {
        assert.throws(() => readSettlement(prepared, entry, snapshot, () => ({...terminal, [terminalField]: 'wrong'})),
            /different plan/);
    }
    assert.throws(() => readSettlement(prepared, entry, snapshot, () => ({...terminal, stageNonce: '3'.repeat(32)})),
        /published stage nonce/);
    assert.throws(() => readSettlement({...prepared, roundMode: undefined}, entry, snapshot, assert.fail),
        /preparation required/);
    assert.throws(() => readSettlement(prepared, {...entry, matchId: 'different'}, snapshot, assert.fail),
        /different round/);
    assert.throws(() => readSettlement({...prepared, sourceGeneration: 3}, entry, snapshot, assert.fail),
        /different generation/);
});

test('failed or unowned native escape cannot be promoted by a result slot', () => {
    const {prepared, entry, snapshot} = fixture();
    for (const field of ['accepted', 'accountMatches', 'finalStatus']) {
        const changed = {...snapshot, escapeObservation: {...snapshot.escapeObservation, [field]: 0}};
        assert.throws(() => readSettlement(prepared, entry, changed, assert.fail), /acceptance missing/);
    }
    assert.throws(() => readSettlement(prepared, entry, {...snapshot, pawn: '0x9876'}, assert.fail),
        /acceptance missing/);
    assert.throws(() => readSettlement(prepared, entry, {...snapshot, capturedAt: '2026-12-25'}, assert.fail),
        /post-entry inventory/);
});

test('v3 settlement requires a fresh matching terminal history and a publication-bound deck', t => {
    const {buildDeck, deckEvents, format} = require('../core/plan.cjs');
    const {encodeSlot, decodeSlot} = require('../../framework/layout/slot.cjs');
    const {readRglResult, resultSlotName} = require('../ue_exit/read-result.cjs');
    const {readLiveTerminalHistory} = require('./archive-evidence.cjs');
    const {prepared, entry, snapshot, terminal} = fixture();
    const deck = buildDeck({seed: 'terminal v3 coverage', identity: prepared.rglikePlan});
    Object.assign(prepared.rglikePlan, {deckMagic: deck.magic, deckDigest: deck.deckDigest});
    terminal.completion = 'kills';
    const room = deck.stages[terminal.stage - 1].rooms[0];
    const directory = fs.mkdtempSync(path.join(__dirname, '.controller-v3-test-'));
    const resultName = resultSlotName(terminal.matchKey);
    const historyName = `DNDRglHistory3745_${terminal.matchKey}.sav`;
    const deckName = format.name + '.sav';
    t.after(() => {
        for (const name of [resultName, historyName, deckName]) fs.rmSync(path.join(directory, name), {force: true});
        fs.rmdirSync(directory);
    });
    const publish = (name, rows) => fs.writeFileSync(path.join(directory, name), encodeSlot(rows));
    const check = () => readSettlement(prepared, entry, snapshot,
        expected => readRglResult(directory, expected, decodeSlot),
        (expected, received) => readLiveTerminalHistory(directory, expected, received, decodeSlot));
    const row = (phase, step) => [10, phase, step, room.id, '7/10', terminal.stageNonce, '118'].join('|');
    publish(resultName, ['DND3745.RglResult.1', terminal.matchKey, '2', terminal.planDigest, '10', terminal.stageNonce,
        'withdrawn', 'kills']);
    publish(deckName, deckEvents(deck));
    assert.equal(check(), null);
    const transitions = [row(2, 'map-trait:' + room.boon), row(4, 'landed'), row(5, 'earned'), row(8, 'withdrawn')];
    publish(historyName, transitions);
    assert.deepEqual(check(), {operation: 'rglike-extract', terminal});
    publish(historyName, transitions.with(2, row(5, 'earned').replace('7/10', '6/10')));
    assert.throws(check, /kill quota/);
    publish(historyName, transitions);
    publish(deckName, deckEvents(buildDeck({seed: 'unpublished deck', identity: prepared.rglikePlan})));
    assert.throws(check, /differs from the published/);
});

const parseOnly = '[System.Management.Automation.Language.Parser]::ParseInput([Console]::In.ReadToEnd(), '
    + '[ref]$null, [ref]$errors) | Out-Null; if ($errors) { $errors | Out-String; exit 1 }';

function assertParses(source) {
    const result = spawnSync('pwsh', ['-NoLogo', '-NoProfile', '-Command', '$errors=$null; ' + parseOnly],
        {input: source, encoding: 'utf8'});
    assert.ifError(result.error);
    assert.equal(result.status, 0, result.stdout + result.stderr);
}

test('both packaged controllers patch idempotently and retain their death and release paths', () => {
    const baseline = path.resolve(__dirname, '../../../3745/framework/server/candidate-controller-3744');
    const installed = path.resolve(__dirname, '../../framework/server/candidate-controller-3744');
    for (const variant of [3715, 3724]) {
        const name = `Watch-TwoModuleObservation3744-${variant}.ps1`;
        const file = path.join(baseline, name);
        const patched = patchWatcher(fs.readFileSync(file, 'utf8'));
        assert.equal(patchWatcher(patched), patched);
        const upgraded = patchWatcher(fs.readFileSync(path.join(installed, name), 'utf8'));
        assert.doesNotMatch(upgraded, /Wait-DndRglikeSettlement3745/);
        assert.equal(patchWatcher(upgraded), upgraded);
        assert.match(patched, /Complete-DndPlayerDeath3744 \$playerDeath3744/);
        assert.match(patched, /Post 'next-round'/);
        assert.match(patched, /-not \$rglikeRound3745 -and -not \(Update-DndCourierJournal3744/);
        assert.match(patched, /\$op=if\(\$entryDone\)\{'extract'\}else\{'entry'\}/);
        assert.match(patched, /\$playerDeath3744=\$dispatch3745.death/);
        if (variant === 3724) assert.match(patched, /Complete-DndAbandon3745 \$candidateAbandon3745/);
        assertParses(patched);
        if (upgraded !== patched) assertParses(upgraded);
    }
    assertParses(fs.readFileSync(path.join(__dirname, 'Watch-RglikeSettlement3745.ps1'), 'utf8'));
    assert.throws(() => patchWatcher('unrecognized source'), /watcher anchor/);
});

test('PowerShell reads the actual result slot, shapes the clear capture and checks its receipt', t => {
    const {encodeSlot} = require('../../framework/layout/slot.cjs');
    const {resultSlotName} = require('../ue_exit/read-result.cjs');
    const {prepared, entry, snapshot, terminal} = fixture();
    // Keep all fixture files in this test's own directory next to the adapter.
    const temporary = fs.mkdtempSync(path.join(__dirname, '.controller-test-'));
    const files = new Map([
        ['prepared-source-2.json', JSON.stringify(prepared)],
        ['entry-resume-request.json', JSON.stringify(entry)],
        ['final-native.json', JSON.stringify(snapshot)],
        [resultSlotName(terminal.matchKey), encodeSlot(['DND3745.RglResult.1', terminal.matchKey, '2', terminal.planDigest,
            '15', stageNonce(prepared.rglikePlan, 15), 'cleared', 'boss'])]
    ]);
    t.after(() => {
        for (const file of files.keys()) fs.rmSync(path.join(temporary, file), {force: true});
        fs.rmdirSync(temporary);
    });
    for (const [file, contents] of files) fs.writeFileSync(path.join(temporary, file), contents);
    const capture = {phase: 'final', sequence: 2, capturedAt: snapshot.capturedAt, binding: prepared.binding,
        extraction: {accepted: true}};
    const request = {matchId: prepared.matchId, characterId: prepared.characterId, capture, items: [{id: 'fixture'}]};
    const receipt = {kind: 'rglike-return-v1', matchId: prepared.matchId, characterId: prepared.characterId,
        runId: prepared.binding.runId, outcome: 'cleared', state: 'extracted', itemCount: 1,
        capturedAt: snapshot.capturedAt, captureSequence: 2};
    const fixturePath = path.join(temporary, 'request-fixture.json');
    files.set('request-fixture.json', JSON.stringify({request, receipt}));
    fs.writeFileSync(fixturePath, files.get('request-fixture.json'));
    const shellLiteral = value => "'" + value.replaceAll("'", "''") + "'";
    const command = [
        "$ErrorActionPreference='Stop'",
        '. ' + shellLiteral(path.join(__dirname, 'Watch-RglikeSettlement3745.ps1')),
        '$fixture=Get-Content -LiteralPath ' + shellLiteral(fixturePath) + ' -Raw|ConvertFrom-Json -DateKind String',
        '$settlement=Read-DndRglikeSettlement3745 ' + [process.execPath, path.join(temporary, 'prepared-source-2.json'),
            temporary, temporary].map(shellLiteral).join(' '),
        'Set-DndRglikeSettlement3745 $fixture.request $settlement',
        'Assert-DndRglikeReceipt3745 $fixture.receipt $fixture.request',
        "$fixture.receipt.outcome='extracted'",
        "try { Assert-DndRglikeReceipt3745 $fixture.receipt $fixture.request; throw 'Fixture accepted wrong outcome' } " +
        "catch { if ($_.Exception.Message -notmatch 'does not match') { throw } }",
        '$fixture.request|ConvertTo-Json -Depth 20 -Compress'
    ].join('\n');
    const result = spawnSync('pwsh', ['-NoLogo', '-NoProfile', '-NonInteractive', '-EncodedCommand',
        Buffer.from(command, 'utf16le').toString('base64')], {encoding: 'utf8', timeout: 15000});
    assert.ifError(result.error);
    assert.equal(result.status, 0, result.stdout + result.stderr);
    const routed = JSON.parse(result.stdout);
    assert.deepEqual(routed.capture.items, request.items);
    assert.equal(routed.items, undefined);
    assert.equal(routed.capture.phase, 'rglike-cleared');
    assert.deepEqual(routed.capture.extraction, capture.extraction);
    assert.equal(routed.rglikeTerminal.outcome, 'cleared');
});

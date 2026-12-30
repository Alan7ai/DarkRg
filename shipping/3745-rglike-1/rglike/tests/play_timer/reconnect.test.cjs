'use strict';

const assert = require('node:assert/strict');
const {spawnSync} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const {after, before, test} = require('node:test');
const {patchSettlement, patchReleaseWatcher} = require('../../server/complete-offline-round.cjs');

const directory = fs.mkdtempDisposableSync(path.join(__dirname, '.reconnect-'));
const settlement = path.join(directory.path, 'Watch-RglikeSettlement3745.ps1');
const watchers = path.resolve(__dirname, '../../../framework/server/candidate-controller-3744');

function powerShell(args, input) {
    const result = spawnSync('pwsh', ['-NoLogo', '-NoProfile', '-NonInteractive', ...args],
        {encoding: 'utf8', input, timeout: 15000});
    assert.ifError(result.error);
    assert.equal(result.status, 0, result.stdout + result.stderr);
    return result.stdout;
}

before(() => {
    const source = fs.readFileSync(path.resolve(__dirname, '../../controller/Watch-RglikeSettlement3745.ps1'), 'utf8');
    fs.writeFileSync(settlement, patchSettlement(source));
});
after(() => directory.remove());

test('both release watchers and settlement adapter parse and transform only once', () => {
    const patched = fs.readFileSync(settlement, 'utf8');
    assert.equal(patchSettlement(patched), patched);
    const parse = "$errors=$null; [Management.Automation.Language.Parser]::ParseInput([Console]::In.ReadToEnd(), [ref]$null, [ref]$errors) | Out-Null; if ($errors) { $errors | Out-String; exit 1 }";
    powerShell(['-Command', parse], patched);
    for (const variant of [3715, 3724]) {
        const watcher = fs.readFileSync(path.join(watchers, `Watch-TwoModuleObservation3744-${variant}.ps1`), 'utf8');
        const changed = patchReleaseWatcher(watcher);
        assert.equal(patchReleaseWatcher(changed), changed);
        powerShell(['-Command', parse], changed);
    }
});

function replay(mode) {
    return JSON.parse(powerShell(['-File', path.join(__dirname, 'reconnect.fixture.ps1'), settlement, mode]));
}

test('native result is archived once, waits for the original role, and settles after rechecking death', () => {
    const {result, failure, events, states, files} = replay('reconnected');
    assert.equal(failure, null);
    assert.equal(result.outcome, 'extracted');
    assert.deepEqual(events.filter(event => event !== 'death-probe'),
        ['read-terminal', 'rglike-extract', 'selection', 'selection', 'selection', 'rglike-extract']);
    assert.equal(events.at(-2), 'death-probe');
    assert.deepEqual(states, ['rglike_waiting_for_original_lobby_role']);
    assert.deepEqual(files.sort(), ['final-receipt.json', 'final-request.json', 'rglike-terminal.json']);
});

test('same-round death while disconnected still wins after the original role returns', () => {
    const {result, events, files} = replay('death-during-disconnect');
    assert.equal(result.outcome, 'death');
    assert.equal(events.filter(event => event === 'rglike-extract').length, 1);
    assert.equal(events.at(-1), 'death-post');
    assert.ok(!files.includes('final-receipt.json'));
});

test('lobby connection loss during Roguelike release waits without repeating settlement', () => {
    const {result, failure, events} = replay('release');
    assert.equal(failure, null);
    assert.equal(result.releasedMatchId, 'match');
    assert.deepEqual(events, ['next-round', 'selection', 'selection', 'selection', 'next-round']);
});

test('Roguelike release retries only HTTP 400 with an exact lobby reason', () => {
    const cases = [
        ['release-forbidden', 'One authenticated current selection is required'],
        ['release-other-reason', 'Invalid session for another round'],
    ];
    for (const [mode, reason] of cases) {
        const {result, failure, events, states} = replay(mode);
        assert.equal(result, null);
        assert.equal(JSON.parse(failure).error, reason);
        assert.deepEqual(events, ['next-round']);
        assert.deepEqual(states, []);
    }
});

test('a stale generation remains a hard rejection after the original role reconnects', () => {
    const {result, failure, events, files} = replay('old-generation');
    assert.equal(result, null);
    assert.match(failure, /terminal evidence differs from the active run/);
    assert.equal(events.filter(event => event === 'rglike-extract').length, 2);
    assert.ok(!files.includes('final-receipt.json'));
});

test('the original process exiting stops retry and preserves unsent evidence', () => {
    const {result, failure, events, files} = replay('client-exited');
    assert.equal(result, null);
    assert.match(failure, /terminal evidence preserved/);
    assert.ok(!events.includes('selection'));
    assert.deepEqual(files.sort(), ['final-request.json', 'rglike-terminal.json']);
});

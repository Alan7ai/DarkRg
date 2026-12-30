'use strict';

const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const test = require('node:test');
const base = '../../framework/server/candidate-controller-3744';
const {findLobby, observe, publish} = require(`${base}/Read-Abandon3745.cjs`);
const {encodeSlot} = require('../../framework/layout/slot.cjs');

const map = '/Game/DungeonCrawler/Maps/Lobby_P';
const tutorial = '/Game/DungeonCrawler/Maps/Dungeon/Modules/Tutorial/Tutorial_Sewers_1/Tutorial_Sewers_1_P';
const lines = [
    `[2026.12.26-06.59.24:022][584]LogLoad: LoadMap: ${map}`,
    `[2026.12.26-06.59.24:022][584]LogWorld: BeginTearingDown for ${tutorial}`,
    `[2026.12.26-06.59.26:944][584]LogWorld: Bringing World ${map}.Lobby_P up for play (max tick rate 400) at 2026.12.26-14.59.26`,
    `[2026.12.26-06.59.27:801][584]LogLoad: Took 3.779231 seconds to LoadMap(${map})`,
];
const log = rows => rows.join('\r\n') + '\r\n';
const entered = '2026-12-26T06:57:45.017Z';
const departed = '2026-12-26T06:59:24.312Z';
const matchId = 'fixture-match';
const key = crypto.createHash('sha256').update(matchId).digest('hex').slice(0, 32);
const hash = 'a'.repeat(64);
const nonce = '5610348008006287129';
const slot = ['DND3745.Abandon.1', key, '4', hash, 'level-transition'];

function fixture(t, firstRound = false) {
    const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'dnd-3745-abandon-controller-'));
    t.after(() => fs.rmSync(temporary, {recursive: true, force: true}));
    const session = path.join(temporary, 'InventoryRoundtrip-20261226-065149371');
    const round = firstRound ? session : path.join(session, 'round-' + matchId);
    const saves = path.join(temporary, 'SaveGames');
    const firewall = path.join(temporary, 'FirewallStartup-20261226-145158');
    for (const dir of [round, saves, firewall]) fs.mkdirSync(dir, {recursive: true});
    const putJson = (dir, name, value) => fs.writeFileSync(path.join(dir, name), JSON.stringify(value));
    const putLog = rows => fs.writeFileSync(path.join(firewall, 'game.log'), log(rows));
    const putSlot = (values, file = 'DNDAbandon3745.sav', time = departed) => {
        const target = path.join(saves, file);
        fs.writeFileSync(target, Array.isArray(values) ? encodeSlot(values) : values);
        fs.utimesSync(target, new Date(time), new Date(time));
    };
    const binding = {runId: path.basename(session), clientPid: 25956, clientStartUtc: '2026-12-26T06:51:59.7816802+00:00'};
    const identity = {accountId: 'account', characterId: 'rogue', matchId};
    putJson(session, 'prepared-source-4.json', {...identity, binding, sourceGeneration: 4});
    putJson(session, 'dungeon-plan-4.json', {nonce, generation: 4, matchKey: key, seed: '123'});
    putJson(session, 'plan-check-4.json', {matchKey: key, planHash: hash, seed: '123'});
    putJson(round, 'entry-request.json', {...identity, capture: {capturedAt: entered}});
    putJson(round, 'entry-receipt.json', {id: matchId, state: 'entered'});
    putJson(firewall, 'owned-client-process.json', {ProcessId: binding.clientPid, StartUtc: '2026-12-26T06:51:59.7816802Z'});
    putLog(lines);
    putSlot(slot);
    return {observe: () => observe(session, round, '4', saves, firewall),
        publish: () => publish(session, round, '4', nonce), putJson, putLog, putSlot, round, session, firewall};
}

test('matches the completed Lobby_P load and its teardown to the slot timestamp', () => {
    const find = rows => findLobby(log(rows), Date.parse(entered), Date.parse(departed));
    const found = find(lines);
    assert.deepEqual(found.lines, lines);
    assert.equal(found.frame, '584');
    for (let index = 0; index < lines.length; index++) assert.equal(find(lines.filter((_, i) => i !== index)), null);
    assert.equal(find(lines.with(3, lines[3].replace('[584]', '[585]'))), null);
    assert.equal(find(lines.with(1, lines[1].replace(tutorial, map))), null);
    assert.equal(find(lines.map(line => line.replace('-06.59.', '-06.58.'))), null);
    assert.equal(findLobby(log(lines), Date.parse(departed), Date.parse(departed)), null);
});

test('archives bound transition and builds the permit after matching receipts for initial and subsequent rounds', async t => {
    for (const first of [true, false]) await t.test(first ? 'initial' : 'subsequent', st => {
        const run = fixture(st, first);
        const request = run.observe();
        assert.deepEqual(request, run.observe());
        assert.equal(request.matchId, matchId);
        assert.equal(request.reason, 'native-level-transition-to-lobby');
        const saved = JSON.parse(fs.readFileSync(path.join(run.round, 'abandon-evidence.json')));
        assert.deepEqual(saved.request, request);
        assert.deepEqual(saved.lobby.lines, lines);
        assert.deepEqual(fs.readFileSync(path.join(run.round, 'abandon-transition.sav')), encodeSlot(slot));
        assert.throws(run.publish);
        const receipt = {matchId, matchKey: key, generation: 4, planHash: hash,
            state: 'aborted', outcome: 'abandon', characterUnchanged: true};
        run.putJson(run.round, 'abandon-receipt.json', receipt);
        assert.throws(run.publish);
        run.putJson(run.round, 'abandon-release.json', {releasedMatchId: 'other-match', sourceGeneration: 4});
        assert.throws(run.publish);
        assert.equal(fs.existsSync(path.join(run.session, 'abandon-ready.bin')), false);
        run.putJson(run.round, 'abandon-release.json', {releasedMatchId: matchId, sourceGeneration: 4});
        run.publish();
        run.publish();
        const bytes = fs.readFileSync(path.join(run.session, 'abandon-ready.bin'));
        assert.equal(bytes.length, 40);
        assert.equal(bytes.subarray(0, 8).toString('ascii'), 'DNDQUIT1');
        assert.equal(bytes.readBigUInt64LE(8), BigInt(nonce));
        assert.equal(bytes.readBigUInt64LE(16), 4n);
        assert.equal(bytes.subarray(24).toString('hex'), key);
        assert.deepEqual(bytes, fs.readFileSync(path.join(run.round, 'abandon-permit.bin')));
        assert.equal(fs.existsSync(path.join(run.session, 'death-ready.bin')), false);
    });
});

test('unbound, incomplete, wrong process and terminal signals do not produce abandonment', t => {
    const run = fixture(t);
    run.putLog(lines.slice(0, -1));
    assert.equal(run.observe(), null);
    run.putLog(lines);
    run.putSlot(slot.with(2, '3'));
    assert.equal(run.observe(), null);
    run.putSlot(slot, 'DNDAbandon3745.sav', '2026-12-26T06:56:00.000Z');
    assert.equal(run.observe(), null);
    run.putSlot(slot);
    run.putJson(run.firewall, 'owned-client-process.json', {ProcessId: 42, StartUtc: entered});
    assert.throws(run.observe, /Wrong client/);
    run.putJson(run.firewall, 'owned-client-process.json', {ProcessId: 25956, StartUtc: '2026-12-26T06:51:59.7816802Z'});
    const deathSlot = 'DNDDeath3744.sav';
    run.putSlot(['DND3744.Death.1', key, '4', hash, '2', '0'], deathSlot);
    assert.equal(run.observe(), null);
    run.putSlot(Buffer.alloc(16), deathSlot);
    assert.throws(run.observe, /GVAS/);
    run.putSlot(['DND3744.Death.1', 'b'.repeat(32), '3', hash, '2', '0'], deathSlot);
    for (const name of ['death-receipt.json', 'final-native.json', 'final-request.json', 'final-receipt.json', 'native-capture-rejected.json']) {
        run.putJson(run.round, name, {});
        assert.equal(run.observe(), null);
        fs.unlinkSync(path.join(run.round, name));
    }
    assert.equal(fs.existsSync(path.join(run.round, 'abandon-evidence.json')), false);
});

test('PowerShell final guard requires an empty native final snapshot and no accepted extraction', t => {
    const run = fixture(t);
    const script = path.join(run.session, 'guard.ps1');
    fs.writeFileSync(script, `param($Watcher)
$ErrorActionPreference='Stop'
$tokens=$errors=$null
$ast=[System.Management.Automation.Language.Parser]::ParseFile($Watcher,[ref]$tokens,[ref]$errors)
if($errors){throw ($errors | Out-String)}
$guard=$ast.Find({param($n) $n.Name -eq 'Test-DndAbandonFinalEmpty3745'},$true)
. ([scriptblock]::Create($guard.Extent.Text))
$sample=@{status='not_captured';complete=$false;nativeSequence=0;nativeStatus=0;escapeObservation=@{status='edge_not_observed'}}
if(-not (Test-DndAbandonFinalEmpty3745 $sample)){throw 'Empty snapshot rejected'}
$sample.nativeSequence=2
if(Test-DndAbandonFinalEmpty3745 $sample){throw 'Non-empty snapshot accepted'}
$sample.nativeSequence=0
$sample.nativeStatus=100
if(Test-DndAbandonFinalEmpty3745 $sample){throw 'Native final status accepted'}
$sample.nativeStatus=0
$sample.escapeObservation=@{status='native_edge_returned';accepted=0;finalStatus=0}
if(-not (Test-DndAbandonFinalEmpty3745 $sample)){throw 'Rejected escape should not block abandonment'}
$sample.escapeObservation.accepted=1
if(Test-DndAbandonFinalEmpty3745 $sample){throw 'Accepted escape should block abandonment'}
$sample.escapeObservation=@{status='edge_in_progress'}
if(Test-DndAbandonFinalEmpty3745 $sample){throw 'In-progress escape should block abandonment'}
`);
    execFileSync('pwsh', ['-NoProfile', '-File', script,
        path.resolve(__dirname, base, 'Watch-TwoModuleObservation3744-3724.ps1')], {windowsHide: true});
});

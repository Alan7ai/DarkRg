'use strict';

const assert = require('node:assert/strict');
const {spawnSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const {encodeSlot, decodeSlot} = require('../../framework/layout/slot.cjs');
const {stageNonce} = require('../core/plan.cjs');
const {resultSlotName} = require('../ue_exit/read-result.cjs');

function replay(t, mode) {
    const round = fs.mkdtempSync(path.join(require('node:os').tmpdir(), 'dnd-rgl-arbitration-'));
    const file = name => path.join(round, name);
    const files = [];
    t.after(() => {
        for (const name of files) fs.rmSync(file(name), {force: true});
        fs.rmdirSync(round);
    });
    const write = (name, data) => {
        files.push(name);
        if (data !== undefined) fs.writeFileSync(file(name), Buffer.isBuffer(data) ? data : JSON.stringify(data));
    };
    const matchId = '90a36ff0-ac80-404f-bd3d-ef0b291a5882';
    const matchKey = createHash('sha256').update(matchId).digest('hex').slice(0, 32);
    const planDigest = 'd'.repeat(64);
    const identity = {matchKey, planDigest, generation: 2};
    const role = {matchId, accountId: 'fixture-account', characterId: 'fixture-character'};
    const binding = {runId: 'InventoryRoundtrip-20261226-120000000'};
    const prepared = {...role, binding, sourceGeneration: 2, roundMode: 'rglike', rglikePlan: identity};
    const capturedAt = new Date().toISOString();
    const entry = {...role, capture: {...role, binding, phase: 'entry',
        capturedAt: new Date(Date.now() - 30000).toISOString()}};
    const snapshot = {phase: 'final', complete: true, nativeStatus: 100, nativeSequence: 2, pawn: '0x9', capturedAt,
        escapeObservation: {status: 'native_edge_returned', calls: 1, completed: 1, accepted: 1,
            finalStatus: 100, accountMatches: 1, pawn: '0x9'}};
    const request = {...role, capture: {phase: 'final', sequence: 2, capturedAt, binding}, items: []};
    const nativeDeath = ['DND3744.Death.1', matchKey, '2', planDigest, '25', '0'];
    const nativeResult = ['DND3745.RglResult.1', matchKey, '2', planDigest,
        '1', stageNonce(identity, 1), 'withdrawn', 'kills'];
    const resultName = resultSlotName(matchKey);
    write('prepared-source-2.json', prepared);
    const publication = new Date(Date.now() - 40000);
    fs.utimesSync(file('prepared-source-2.json'), publication, publication);
    write('dungeon-plan-2.json', {matchKey, generation: 2, seed: 'fixture'});
    write('plan-check-2.json', {matchKey, planHash: planDigest, seed: 'fixture'});
    write('entry-request.json', entry);
    write('final-native.json', snapshot);
    write('mode.json', {mode, request, resultName});
    write('publish-death.fixture', encodeSlot(nativeDeath));
    write('publish-result.fixture', encodeSlot(nativeResult));
    const notification = 'DNDRglExitAck3745.sav';
    write(notification);
    if (mode === 'death-first') write('DNDDeath3744.sav', encodeSlot(nativeDeath));
    else if (mode === 'death-still-writing') write('DNDDeath3744.sav', Buffer.alloc(0));
    else if (mode === 'foreign-death') write('DNDDeath3744.sav', encodeSlot(nativeDeath.with(2, '1')));
    else write('DNDDeath3744.sav');
    write(resultName, mode === 'death-while-waiting' ? undefined : encodeSlot(nativeResult));
    if (mode === 'old-then-duplicate-result') fs.utimesSync(file(resultName), publication, publication);

    const quote = value => "'" + value.replaceAll("'", "''") + "'";
    const script = [
        "$ErrorActionPreference='Stop'",
        '. ' + quote(path.resolve(__dirname, '../../framework/server/Watch-Death3744.ps1')),
        '. ' + quote(path.join(__dirname, 'Watch-RglikeSettlement3745.ps1')),
        '$round=' + quote(round),
        '$test=Get-Content -LiteralPath (Join-Path $round "mode.json") -Raw|ConvertFrom-Json -DateKind String',
        '$preparedPath=Join-Path $round "prepared-source-2.json"',
        '$prepared=Get-Content -LiteralPath $preparedPath -Raw|ConvertFrom-Json -DateKind String',
        '$script:resultReads=0; $script:probes=0; $script:posted=@(); $script:saved=@{}',
        '$script:realRead=(Get-Command Read-DndRglikeSettlement3745).ScriptBlock',
        '$script:realProbe=(Get-Command Read-DndRglikeDeathEvidence3745).ScriptBlock',
        'function New-TestDeath { Copy-Item -LiteralPath (Join-Path $round "publish-death.fixture") ' +
            '-Destination (Join-Path $round "DNDDeath3744.sav") -Force }',
        'function New-TestResult { Copy-Item -LiteralPath (Join-Path $round "publish-result.fixture") ' +
            '-Destination (Join-Path $round $test.resultName) -Force }',
        'function Read-DndRglikeSettlement3745 {',
        ' $script:resultReads++',
        ' $value=& $script:realRead @args',
        ' if ($test.mode -eq "death-while-waiting") { New-TestDeath }',
        ' if ($test.mode -eq "old-then-duplicate-result") { New-TestResult }',
        ' return $value',
        '}',
        'function Read-DndRglikeDeathEvidence3745 {',
        ' $script:probes++',
        ' if ($test.mode -eq "death-still-writing" -and $script:probes -eq 3) { New-TestDeath }',
        ' if ($test.mode -eq "old-then-duplicate-result" -and $script:probes -eq 4) { New-TestResult }',
        ' & $script:realProbe @args',
        '}',
        'function Save-Once($name,$value) {',
        ' if ($script:saved.ContainsKey($name)) { throw "duplicate archive write" }',
        ' $script:saved[$name]=$value',
        ' if ($test.mode -eq "death-after-archive" -and $name -eq "final-request.json") { New-TestDeath }',
        '}',
        'function Post($op,$body) {',
        ' $script:posted+=@($op)',
        ' if ($op -eq "death") {',
        '  return @{matchId=$body.matchId; state="aborted"; outcome="death"; characterUnchanged=$true; ' +
            'planHash=$body.planHash; generation=$body.generation}',
        ' }',
        ' return @{kind="rglike-return-v1"; matchId=$body.matchId; characterId=$body.characterId; ' +
            'runId=$body.capture.binding.runId; outcome="extracted"; state="extracted"; itemCount=0; ' +
            'capturedAt=$body.capture.capturedAt; captureSequence=$body.capture.sequence}',
        '}',
        '$outcome=Complete-DndRglikeFinal3745 ' + quote(process.execPath) +
            ' $round $preparedPath $prepared $round $round $test.request',
        '@{outcome=$outcome.receipt.outcome; posted=$script:posted; saved=@($script:saved.Keys); ' +
            'resultReads=$script:resultReads; probes=$script:probes}|ConvertTo-Json -Depth 10 -Compress'
    ].join('\n');
    const proc = spawnSync('pwsh', ['-NoLogo', '-NoProfile', '-NonInteractive', '-EncodedCommand',
        Buffer.from(script, 'utf16le').toString('base64')], {encoding: 'utf8', timeout: 15000});
    assert.ifError(proc.error);
    assert.equal(proc.status, 0, proc.stdout + proc.stderr);
    const actual = JSON.parse(proc.stdout);
    if (actual.outcome === 'extracted' || mode === 'death-after-archive') {
        assert.deepEqual(decodeSlot(fs.readFileSync(file(notification))),
            nativeResult.with(0, 'DND3745.RglExit.Accept.1'));
    } else {
        assert.equal(fs.existsSync(file(notification)), false);
    }
    return actual;
}

for (const [mode, resultReads] of [['death-first', 0], ['death-while-waiting', 1],
    ['death-still-writing', 0], ['death-after-archive', 1]]) {
    test(`valid same-round death wins over success: ${mode}`, t => {
        const outcome = replay(t, mode);
        assert.deepEqual(outcome.posted, ['death']);
        assert.equal(outcome.outcome, 'death');
        assert.equal(outcome.resultReads, resultReads);
        assert(outcome.saved.includes('death-receipt.json'));
        assert(outcome.saved.includes('death-native.json'));
        assert(!outcome.saved.includes('final-receipt.json'));
    });
}

test('a death signal with this match key but an earlier generation cannot win', t => {
    const outcome = replay(t, 'foreign-death');
    assert.deepEqual(outcome.posted, ['rglike-extract']);
    assert.equal(outcome.outcome, 'extracted');
    assert(outcome.saved.includes('final-receipt.json'));
    assert(!outcome.saved.includes('death-receipt.json'));
});

test('an expired terminal is ignored and repeated fresh terminal slots submit exactly once', t => {
    const outcome = replay(t, 'old-then-duplicate-result');
    assert.deepEqual(outcome.posted, ['rglike-extract']);
    assert.equal(outcome.outcome, 'extracted');
    assert.equal(outcome.resultReads, 2);
    assert(outcome.probes >= 4);
});

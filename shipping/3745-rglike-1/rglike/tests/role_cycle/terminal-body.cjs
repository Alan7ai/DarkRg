'use strict';

const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const {randomUUID} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {createInterface} = require('node:readline');
const {patchDeath, patchSettlement} = require('../../server/complete-offline-round.cjs');
const {patchWatcher} = require('../../controller/patch-watchers.cjs');

const root = path.resolve(__dirname, '../../..');
const journey = path.join(root, 'rglike/tests/journey');
const savePath = 'runtime/lower-floor-3744/client-profile/Saved/SaveGames';
const join = path.join;
const sources = new Map([
    ['framework/server/Watch-Death3744.ps1', patchDeath],
    ['framework/server/Read-Death3744.cjs'],
    ['framework/server/Archive-Round3745.cjs'],
    ['rglike/controller/archive-evidence.cjs'],
    ['rglike/controller/Watch-RglikeSettlement3745.ps1', patchSettlement],
    ['rglike/controller/Read-RglikeSettlement3745.cjs'],
    ['framework/server/candidate-controller-3744/Watch-TwoModuleObservation3744-3724.ps1', patchWatcher],
    ['framework/server/candidate-controller-3744/Read-Abandon3745.cjs'],
    ['framework/server/candidate-controller-3744/Save-Floor3744TransitEvidence.ps1'],
    ['tools/Build-TutorialInventoryEnvelope3744.cjs'],
]);
const operations = new Set(['abandon', 'death', 'extract', 'next-round', 'rglike-cleared', 'rglike-extract', 'selection']);

function ordinary(entry, directory = false) {
    const normalized = path.resolve(entry);
    const stats = fs.lstatSync(normalized);
    assert(!stats.isSymbolicLink() && (directory ? stats.isDirectory() : stats.isFile()), 'Expected an ordinary fixture path');
    assert.equal(fs.realpathSync.native(normalized), normalized, 'Reparse paths are outside the fixture');
    return normalized;
}

function fixtureRoot(project) {
    const directory = path.resolve(project);
    assert(path.dirname(directory) === journey && /^\.arena-fixture-[\w-]+$/.test(path.basename(directory)),
        'Expected the generated journey fixture directory');
    return ordinary(directory, true);
}

function within(project, entry, directory = false) {
    const target = path.resolve(entry);
    assert(target.startsWith(project + path.sep), 'Path is outside the generated fixture');
    return ordinary(target, directory);
}

function ensureDirectory(project, relative) {
    let directory = project;
    for (const component of path.dirname(relative).split('/')) {
        directory = join(directory, component);
        if (!fs.existsSync(directory)) fs.mkdirSync(directory);
        within(project, directory, true);
    }
}

function prepare(project) {
    project = fixtureRoot(project);
    for (const [name, patch] of sources) {
        ensureDirectory(project, name);
        const destination = join(project, name);
        let bytes = fs.readFileSync(join(root, name));
        if (patch) {
            const installed = patch(bytes.toString('utf8'));
            assert.equal(patch(installed), installed);
            bytes = Buffer.from(installed);
        }
        if (fs.existsSync(destination)) {
            assert.deepEqual(fs.readFileSync(within(project, destination)), bytes, 'Conflicting fixture source');
        } else fs.writeFileSync(destination, bytes, {flag: 'wx'});
    }
}

function fixtureInput({project, session, round, saveDirectory, preparedPath, nativeNonce, snapshot,
    logDirectory, deathDuringFinal}) {
    project = fixtureRoot(project);
    for (const name of sources.keys()) within(project, join(project, name));
    session = within(project, session, true);
    const runId = path.basename(session);
    assert(path.dirname(session) === join(project, 'runtime/runs') && /^InventoryRoundtrip-[\d-]+$/.test(runId),
        'Expected a generated InventoryRoundtrip session inside the fixture');
    saveDirectory = within(project, saveDirectory, true);
    assert.equal(saveDirectory, join(project, savePath));
    preparedPath = within(project, preparedPath);
    assert.equal(path.dirname(preparedPath), session);
    const prepared = JSON.parse(fs.readFileSync(preparedPath, 'utf8').replace(/^\uFEFF/, ''));
    const {binding, matchId, sourceGeneration} = prepared;
    assert.equal(binding.runId, runId);
    assert(/^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/i.test(matchId), 'Invalid fixture match identity');
    assert(Number.isSafeInteger(sourceGeneration) && sourceGeneration > 0);
    assert.equal(path.basename(preparedPath), `prepared-source-${sourceGeneration}.json`);
    round = within(project, round, true);
    assert(round === session || round === join(session, `round-${matchId}`), 'Unexpected fixture archive directory');
    for (const name of ['controller-configuration.json', 'source-consumed.json', `dungeon-plan-${sourceGeneration}.json`,
        `plan-check-${sourceGeneration}.json`]) within(project, join(session, name));
    for (const name of ['entry-request.json', 'entry-receipt.json']) within(project, join(round, name));
    assert(typeof snapshot?.complete === 'boolean', 'Expected a post-entry fixture observation');
    assert(/^[1-9][0-9]{0,19}$/.test(String(nativeNonce)) && BigInt(nativeNonce) <= 0xffffffffffffffffn);
    if (logDirectory) logDirectory = within(project, logDirectory, true);
    if (deathDuringFinal) {
        deathDuringFinal = within(project, deathDuringFinal);
        assert.equal(path.dirname(deathDuringFinal), saveDirectory);
        assert.notEqual(path.basename(deathDuringFinal), 'DNDDeath3744.sav');
    }
    return {project, session, round, saveDirectory, logDirectory: logDirectory || session, preparedPath,
        node: process.execPath, nativeNonce: String(nativeNonce), snapshot, deathDuringFinal};
}

async function drive({handle, beforePost = () => {}, ...input}) {
    assert.equal(typeof handle, 'function');
    const fixture = fixtureInput(input);
    const file = join(fixture.round, `.terminal-fixture-${randomUUID()}.json`);
    fs.writeFileSync(file, JSON.stringify(fixture), {flag: 'wx'});
    let child, closed, timeout;
    try {
        child = spawn('pwsh', ['-NoLogo', '-NoProfile', '-NonInteractive', '-File',
            join(__dirname, 'terminal-body.ps1'), '-FixturePath', file], {windowsHide: true});
        closed = new Promise((resolve, reject) => {
            child.once('error', reject);
            child.once('close', resolve);
        });
        void closed.catch(() => {});
        const lines = createInterface({input: child.stdout, crlfDelay: Infinity});
        child.stdin.on('error', () => {});
        timeout = setTimeout(() => child.kill(), 15000);
        let errorOutput = '';
        child.stderr.setEncoding('utf8');
        child.stderr.on('data', data => {errorOutput += data;});
        let report;
        for await (const line of lines) {
            let reply;
            try { reply = JSON.parse(line); }
            catch (error) { throw new Error(`Candidate body emitted an unexpected record: ${line}`, {cause: error}); }
            if (reply.report) {
                assert(!report, 'Duplicate candidate body report');
                report = reply.report;
                continue;
            }
            assert(!report && operations.has(reply.operation), 'Unexpected candidate fixture operation');
            await beforePost(reply.operation, reply.body);
            let answer;
            try { answer = {ok: true, value: await handle(reply.operation, reply.body)}; }
            catch (error) { answer = {ok: false, status: error.status || 400, error: error.message}; }
            child.stdin.write(JSON.stringify(answer) + '\n');
        }
        assert.equal(await closed, 0, errorOutput);
        assert(report, 'Candidate body fixture did not report: ' + errorOutput);
        return report;
    } finally {
        clearTimeout(timeout);
        if (child?.exitCode === null) {
            child.kill();
            await closed.catch(() => {});
        }
        fs.unlinkSync(file);
    }
}

module.exports = {prepare, drive};

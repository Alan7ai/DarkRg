'use strict';

const assert = require('node:assert/strict');
const {fork} = require('node:child_process');
const {once} = require('node:events');
const fs = require('node:fs');
const path = require('node:path');
const {copyRuntime} = require('../carry_check/fixture.cjs');

const candidate = path.resolve(__dirname, '../../..');
const options = {skip: process.platform !== 'win32', timeout: 90000};

function fixture(t) {
    const directory = fs.mkdtempDisposableSync(path.join(__dirname, '.restart-scope-'));
    const root = directory.path;
    const children = [];
    t.after(async () => {
        await Promise.all(children.map(child => child.stop()));
        assert.equal(path.dirname(fs.realpathSync.native(root)), fs.realpathSync.native(__dirname));
        assert.match(path.basename(root), /^\.restart-scope-/);
        directory.remove();
    });
    copyRuntime(root);
    for (const name of [
        'framework/server/Read-Death3744.cjs',
        'framework/server/candidate-controller-3744/Read-Abandon3745.cjs',
        'rglike/server/restart',
        'research/evidence/descriptors',
        'research/evidence/ruins-3x3-20261108/assets/asset-exports.json',
        'research/evidence/lower-floors-3722/stair-placed-ruins.json',
        'research/evidence/map-generation-audit-20261107/Module-assets.json',
        'rglike/rooms',
        'rglike/ruins/layout.cjs',
        'rglike/traits',
        'rglike/controller/Read-RglikeSettlement3745.cjs',
        'rglike/controller/archive-evidence.cjs',
        'tools/Build-TutorialInventoryEnvelope3744.cjs',
    ]) {
        fs.cpSync(path.join(candidate, name), path.join(root, name), {recursive: true});
    }

    async function start(runId, reopen = false) {
        const child = fork(path.join(__dirname, 'worker.cjs'), [root, runId, ...(reopen ? ['resume-original'] : [])],
            {execArgv: [], windowsHide: true, serialization: 'advanced', stdio: ['ignore', 'ignore', 'pipe', 'ipc']});
        let diagnostics = '';
        child.stderr.setEncoding('utf8');
        child.stderr.on('data', chunk => { diagnostics += chunk; });
        const exited = once(child, 'exit');
        const stop = async () => {
            if (child.exitCode === null && child.signalCode === null) child.kill('SIGKILL');
            await exited;
        };
        children.push({stop});
        const next = () => new Promise((resolve, reject) => {
            const onExit = () => {
                child.off('message', onMessage);
                reject(new Error(`Fixture exited without replying\n${diagnostics}`));
            };
            const onMessage = message => {
                child.off('exit', onExit);
                resolve(message);
            };
            child.once('exit', onExit);
            child.once('message', onMessage);
        });
        assert.deepEqual(await next(), {ready: true});
        return {stop, async crash(action, ...args) {
            const replied = once(child, 'message').then(([{error}]) => {
                throw new Error(error ?? 'Fixture returned without triggering the crash checkpoint');
            });
            child.send({action, args});
            const [code] = await Promise.race([exited, replied]);
            assert.notEqual(code, 0, diagnostics);
        }, async run(action, ...args) {
            const reply = next();
            child.send({action, args});
            const {ok, value, error} = await reply;
            if (!ok) throw new Error(error);
            return value;
        }};
    }
    return {start, root, recover() {
        assert.equal(fs.realpathSync.native(root), root);
        return require(path.join(root, 'rglike/server/restart/recover.cjs')).recoverStopped();
    }};
}

module.exports = {fixture, options};

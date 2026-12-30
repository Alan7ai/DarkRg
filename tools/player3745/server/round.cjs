'use strict';

const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {record, MAGIC, HEADER, ROLE, LOADOUT} = require('../backend/src/app/tutorial-live-input.cjs');
const {readPublishedLayout3744} = require('../framework/layout/publish.cjs');
const {verifyRglLayout} = require('../rglike/ruins/layout.cjs');
const {observe, publish} = require('../framework/server/candidate-controller-3744/Read-Abandon3745.cjs');

function read(session, name) {
    const file = path.resolve(session, name);
    const real = fs.realpathSync.native(file);
    assert(fs.lstatSync(file).isFile() && (process.platform === 'win32'
        ? real.toLowerCase() === file.toLowerCase() : real === file), 'Invalid publication file: ' + name);
    return fs.readFileSync(file);
}

function json(session, name) {
    return JSON.parse(read(session, name).toString('utf8').replace(/^\uFEFF/, ''));
}

// Date.parse alone loses the last four digits of Windows process start times.
function ticks(value) {
    const millis = Date.parse(value);
    assert(Number.isFinite(millis), 'Invalid client start time');
    const digits = /\.(\d+)/.exec(value)?.[1] || '';
    return BigInt(millis) * 10000n + BigInt(digits.padEnd(7, '0').slice(3, 7));
}

function readStarted(session, binding, nativeNonce, minimumGeneration, accountId) {
    let fd;
    try { fd = fs.openSync(path.join(session, 'native-current-input.bin'), 'r'); }
    catch (error) {
        if (error.code === 'ENOENT') return null;
        throw error;
    }
    const header = Buffer.alloc(HEADER);
    const size = HEADER + ROLE + LOADOUT;
    try {
        assert(fs.fstatSync(fd).size === size && fs.readSync(fd, header, 0, HEADER, 0) === HEADER,
            'Published current source size mismatch');
    } finally { fs.closeSync(fd); }
    assert(header.readBigUInt64LE() === MAGIC && header.readBigUInt64LE(8) === BigInt(nativeNonce) &&
        header.readUInt32LE(16) === size && header.readUInt32LE(20) === 3053,
    'Published current source header, version or run nonce mismatch');
    const generation = Number(header.readBigUInt64LE(24));
    assert(generation > 0 && generation <= 0x7fffffff, 'Published current source generation invalid');
    if (generation < minimumGeneration) return null;

    // Once the pointer advances, a missing immutable manifest is a publication failure.
    const prepared = json(session, 'prepared-source-' + generation + '.json');
    const current = prepared.binding;
    assert(prepared.version === 1 && prepared.sourceGeneration === generation &&
        /^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/i.test(prepared.matchId) &&
        prepared.accountId === accountId && current?.version === binding.version &&
        current.runId === binding.runId && current.clientPid === binding.clientPid &&
        ticks(current.clientStartUtc) === ticks(binding.clientStartUtc) && current.nonce === binding.nonce &&
        Number.isSafeInteger(prepared.characterRevision) && Number.isSafeInteger(prepared.equipmentRevision) &&
        BigInt(prepared.characterRevision) === header.readBigUInt64LE(32) &&
        BigInt(prepared.equipmentRevision) === header.readBigUInt64LE(40),
    'Published current source identity or revisions mismatch');
    assert(crypto.createHash('sha256').update(prepared.matchId).digest().subarray(0, 16).equals(header.subarray(48)),
        'Published current source match hash mismatch');
    return prepared;
}

function assertLayout(session, generation) {
    generation = Number(generation);
    assert(Number.isInteger(generation) && generation > 0 && generation <= 0x7fffffff);
    const cfg = json(session, 'controller-configuration.json');
    assert.equal(cfg.layoutInputEnabled, true);
    const prepared = json(session, 'prepared-source-' + generation + '.json');
    assert.equal(prepared.sourceGeneration, generation);
    assert.deepEqual(prepared.binding, cfg.binding, 'Prepared source belongs to a different run');
    // The current pointer may already have changed. Rebuild the exact consumed generation.
    const source = record(prepared, cfg.nativeNonce, generation);
    if (prepared.roundMode !== 'rglike') {
        readPublishedLayout3744(session, source, prepared);
        return;
    }
    assert.equal(prepared.dungeonDifficulty, undefined, 'Unexpected difficulty on an Arena run');
    const identity = prepared.rglikePlan;
    const opening = json(session, 'dungeon-plan-' + generation + '.json');
    const scene = json(session, 'scene-plan-' + generation + '.json');
    assert(identity?.generation === generation && identity.matchKey === opening.matchKey &&
        identity.matchKey === source.toString('hex', 48, 64) && /^[a-f0-9]{64}$/.test(identity.planDigest) &&
        scene.sha256 === identity.planDigest && scene.seed === opening.seed &&
        opening.nonce === source.readBigUInt64LE(8).toString(),
    'Published Roguelike plan does not match the active native source');
    verifyRglLayout(read(session, 'layout-source-' + generation + '.bin'), source, {...opening, roundMode: 'rglike'});
}

function empty(snapshot) {
    const escape = snapshot?.escapeObservation;
    return snapshot?.status === 'not_captured' && snapshot.complete === false &&
        snapshot.nativeSequence === 0 && snapshot.nativeStatus === 0 &&
        (escape?.status === 'edge_not_observed' ||
        (escape?.status === 'native_edge_returned' && escape.accepted === 0 && escape.finalStatus === 0));
}

function makeAbandon({session, round, saveDir, prepared, post, save, delay, cfg, firewallRun}) {
    const generation = String(prepared.sourceGeneration);
    const slot = path.join(saveDir, 'DNDAbandon3745.sav');
    let enteredAt;
    const sameRound = body => body.matchId === prepared.matchId && body.accountId === prepared.accountId &&
        body.characterId === prepared.characterId;

    async function candidate(snapshot) {
        if (!empty(snapshot)) return null;
        let request;
        try {
            const stat = fs.lstatSync(slot, {throwIfNoEntry: false, bigint: true});
            if (!stat) return null;
            // Previous rounds leave a slot behind. Avoid reopening all evidence on every poll.
            if (enteredAt === undefined) {
                const name = fs.existsSync(path.join(round, 'entry-request.json'))
                    ? 'entry-request.json' : 'entry-resume-request.json';
                enteredAt = ticks(json(round, name).capture.capturedAt);
            }
            if (stat.mtimeNs / 100n < enteredAt) return null;
            // observe checks the entry timestamp, native death slot and same-frame lobby evidence.
            request = observe(session, round, generation, saveDir, firewallRun);
        } catch (error) {
            console.warn('Abandonment evidence could not be read: ' + error.message);
            return null;
        }
        if (!request) return null;
        assert(sameRound(request) && request.generation === prepared.sourceGeneration,
            'Abandonment evidence belongs to a different published round');
        return request;
    }

    async function control(operation, body) {
        for (let attempt = 1; ; attempt++) {
            try { return await post(operation, body); }
            catch (error) {
                const code = error.cause?.code || error.code;
                const retry = /One authenticated current selection is required|fetch failed|timed? ?out|socket hang up/i.test(error.message) ||
                    /^(ECONNRESET|ECONNREFUSED|EPIPE|ETIMEDOUT|UND_ERR_SOCKET|UND_ERR_.*TIMEOUT)$/.test(code) ||
                    ['TimeoutError', 'AbortError'].includes(error.name);
                if (!retry || attempt >= 3) throw error;
                await delay(500 * attempt);
            }
        }
    }

    async function complete(request) {
        assert(sameRound(request) && request.generation === prepared.sourceGeneration);
        save('abandon-request.json', request);
        const receipt = await control('abandon', request);
        assert(receipt.matchId === request.matchId && receipt.state === 'aborted' &&
            receipt.outcome === 'abandon' && receipt.characterUnchanged === true &&
            receipt.matchKey === request.matchKey && receipt.planHash === request.planHash &&
            receipt.generation === request.generation, 'Unexpected abandonment acknowledgement');
        save('abandon-receipt.json', receipt);
        return receipt;
    }

    async function release(releaseRequest) {
        assert(sameRound(releaseRequest));
        const released = await control('next-round', releaseRequest);
        assert(released.releasedMatchId === prepared.matchId && released.sourceGeneration === prepared.sourceGeneration,
            'Settled release identity mismatch');
        save('abandon-release.json', released);
        publish(session, round, generation, cfg.nativeNonce);
        return released;
    }
    return {candidate, complete, release, empty};
}

module.exports = {readStarted, assertLayout, makeAbandon};

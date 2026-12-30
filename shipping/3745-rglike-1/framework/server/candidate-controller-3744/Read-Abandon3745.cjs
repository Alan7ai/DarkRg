'use strict';

const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {decodeSlot} = require('../../layout/slot.cjs');

const lobbyMap = '/Game/DungeonCrawler/Maps/Lobby_P';
const tutorialMap = '/Game/DungeonCrawler/Maps/Dungeon/Modules/Tutorial/Tutorial_Sewers_1/Tutorial_Sewers_1_P';
const slotName = 'DNDAbandon3745.sav';
const terminalRecords = ['final-native.json', 'final-request.json', 'final-receipt.json',
    'death-request.json', 'death-receipt.json', 'native-capture-rejected.json'];

function fileStat(file) {
    const stat = fs.lstatSync(file, {throwIfNoEntry: false});
    if (stat) assert(stat.isFile() && !stat.isSymbolicLink(), 'Expected ordinary evidence file');
    return stat;
}

function readStableSlot(file) {
    const stat = fileStat(file);
    if (!stat) return null;
    assert(stat.size > 0 && stat.size <= 65536, 'Invalid terminal slot size');
    const bytes = fs.readFileSync(file);
    const after = fileStat(file);
    assert(after && bytes.length === stat.size && after.size === stat.size &&
        after.mtimeMs === stat.mtimeMs && after.ino === stat.ino, 'Terminal slot changed while reading');
    return {bytes, time: Math.trunc(stat.mtimeMs)};
}

function readLogTail(file) {
    const stat = fileStat(file);
    if (!stat) return '';
    const start = Math.max(0, stat.size - 8 * 1024 * 1024);
    const data = Buffer.alloc(stat.size - start);
    const fd = fs.openSync(file, 'r');
    try {
        assert.equal(fs.fstatSync(fd).ino, stat.ino, 'Game log replaced during read');
        return data.subarray(0, fs.readSync(fd, data, 0, data.length, start)).toString('utf8');
    } finally { fs.closeSync(fd); }
}

function findLobby(text, enteredAt, slotAt) {
    let loading = null;
    // The load and teardown are synchronous on one UE frame in the owned log.
    for (const line of text.slice(0, text.lastIndexOf('\n') + 1).split(/\r?\n/)) {
        const row = /^\[(\d{4})\.(\d\d)\.(\d\d)-(\d\d)\.(\d\d)\.(\d\d):(\d{3})\]\[\s*(\d+)\](LogLoad|LogWorld): (.*)$/.exec(line);
        if (!row) continue;
        const [, year, month, day, hour, minute, second, millis, frame, category, message] = row;
        const iso = `${year}-${month}-${day}T${hour}:${minute}:${second}.${millis}Z`;
        const at = Date.parse(iso);
        if (!Number.isFinite(at) || at < enteredAt) continue;
        if (category === 'LogLoad' && message.startsWith('LoadMap: ')) {
            loading = message === 'LoadMap: ' + lobbyMap && at <= slotAt
                ? {loadAt: iso, frame, lines: [line]} : null;
            continue;
        }
        if (loading?.frame !== frame || at < Date.parse(loading.loadAt)) continue;
        if (category === 'LogWorld' && loading.lines.length === 1 && message === 'BeginTearingDown for ' + tutorialMap)
            loading.lines.push(line);
        if (category === 'LogWorld' && loading.lines.length === 2 &&
            message.startsWith(`Bringing World ${lobbyMap}.Lobby_P up for play (`)) loading.lines.push(line);
        if (category === 'LogLoad' && /^Took \d+(?:\.\d+)? seconds to LoadMap\(/.test(message)) {
            if (loading.lines.length === 3 && message.endsWith(`LoadMap(${lobbyMap})`) && at >= slotAt)
                return {...loading, completedAt: iso, lines: [...loading.lines, line]};
            loading = null;
        }
    }
    return null;
}

function readJson(file) {
    assert(fileStat(file), 'Required round evidence is missing: ' + path.basename(file));
    return JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));
}

function context(session, round, generation) {
    assert(/^[1-9]\d*$/.test(generation));
    const load = name => readJson(path.join(session, `${name}-${generation}.json`));
    const {accountId, characterId, matchId, sourceGeneration, binding} = load('prepared-source');
    assert.equal(String(sourceGeneration), generation);
    assert.equal(binding.runId, path.basename(session));
    assert(round === session || round === path.join(session, 'round-' + matchId));
    const plan = load('dungeon-plan');
    const check = load('plan-check');
    const matchKey = crypto.createHash('sha256').update(matchId).digest('hex').slice(0, 32);
    assert.equal(plan.matchKey, matchKey);
    assert.equal(check.matchKey, matchKey);
    assert.equal(plan.generation, sourceGeneration);
    assert.equal(check.seed, plan.seed);
    assert(/^[a-f0-9]{64}$/.test(check.planHash));
    const request = {accountId, characterId, matchId, matchKey, generation: sourceGeneration, planHash: check.planHash,
        reason: 'native-level-transition-to-lobby', transition: 'LevelTransition', lobbyLoaded: true,
        managerDead: false, managerExtracted: false, firstLocalRole: true};
    return {request, binding, nonce: plan.nonce};
}

function writeOnce(file, data) {
    const temp = `${file}.${crypto.randomUUID()}.tmp`;
    fs.writeFileSync(temp, data, {flag: 'wx'});
    try {
        try { fs.linkSync(temp, file); }
        catch (error) {
            if (error.code !== 'EEXIST') throw error;
            assert(fileStat(file) && fs.readFileSync(file).equals(data), 'Conflicting archive: ' + path.basename(file));
        }
    } finally { fs.unlinkSync(temp); }
}

function blockedByDeath(directory, enteredAt, matchKey) {
    const file = path.join(directory, 'DNDDeath3744.sav');
    const stat = fileStat(file);
    if (!stat) return false;
    // An in-flight save after entry blocks abandonment until it can be read.
    try {
        const rows = decodeSlot(readStableSlot(file).bytes);
        assert(rows.length === 6 && rows[0] === 'DND3744.Death.1', 'Unrecognized native death record');
        return rows[1] === matchKey;
    } catch (error) {
        if (stat.mtimeMs < enteredAt) return false;
        throw error;
    }
}

function observe(session, round, generation, saveDirectory, firewallRun) {
    const {request, binding} = context(session, round, generation);
    if (terminalRecords.some(name => fileStat(path.join(round, name)))) return null;
    const entryName = fileStat(path.join(round, 'entry-request.json')) ? 'entry-request.json' : 'entry-resume-request.json';
    const entry = readJson(path.join(round, entryName));
    const receipt = readJson(path.join(round, 'entry-receipt.json'));
    assert.equal(receipt.id, request.matchId);
    assert.equal(receipt.state, 'entered');
    for (const key of ['accountId', 'characterId', 'matchId']) assert.equal(entry[key], request[key]);
    const enteredAt = Date.parse(entry.capture.capturedAt);
    const processStart = Date.parse(binding.clientStartUtc);
    assert(Number.isFinite(processStart) && enteredAt >= processStart, 'Invalid entry timestamp');
    const owned = readJson(path.join(firewallRun, 'owned-client-process.json'));
    assert.equal(owned.ProcessId, binding.clientPid, 'Wrong client for game log');
    const utc = value => value.replace(/\+00:00$/, 'Z');
    assert.equal(utc(owned.StartUtc), utc(binding.clientStartUtc), 'Wrong process start for game log');
    const slot = readStableSlot(path.join(saveDirectory, slotName));
    if (!slot || slot.time < enteredAt) return null;
    const rows = decodeSlot(slot.bytes);
    assert(rows.length === 5 && rows[0] === 'DND3745.Abandon.1' && rows[4] === 'level-transition', 'Unrecognized native transition record');
    const identity = [request.matchKey, generation, request.planHash];
    if (!identity.every((value, index) => value === rows[index + 1])) return null;
    if (blockedByDeath(saveDirectory, enteredAt, request.matchKey)) return null;
    const lobby = findLobby(readLogTail(path.join(firewallRun, 'game.log')), enteredAt, slot.time);
    if (!lobby) return null;
    const evidence = {request, slotMtimeUtc: new Date(slot.time).toISOString(), lobby};
    writeOnce(path.join(round, 'abandon-transition.sav'), slot.bytes);
    writeOnce(path.join(round, 'abandon-evidence.json'), Buffer.from(JSON.stringify(evidence, null, 2) + '\n'));
    return request;
}

function publish(session, round, generation, nonce) {
    const expected = context(session, round, generation);
    const receipt = readJson(path.join(round, 'abandon-receipt.json'));
    const release = readJson(path.join(round, 'abandon-release.json'));
    const {matchId, matchKey, planHash} = expected.request;
    assert.equal(expected.nonce, nonce);
    assert.equal(receipt.matchId, matchId);
    assert.equal(receipt.matchKey, matchKey);
    assert.equal(receipt.planHash, planHash);
    assert.equal(receipt.generation, Number(generation));
    assert.equal(receipt.state, 'aborted');
    assert.equal(receipt.outcome, 'abandon');
    assert.equal(receipt.characterUnchanged, true);
    assert.equal(release.releasedMatchId, matchId);
    assert.equal(release.sourceGeneration, Number(generation));
    const bytes = Buffer.alloc(40);
    bytes.write('DNDQUIT1', 0, 'ascii');
    bytes.writeBigUInt64LE(BigInt(nonce), 8);
    bytes.writeBigUInt64LE(BigInt(generation), 16);
    Buffer.from(matchKey, 'hex').copy(bytes, 24);
    writeOnce(path.join(round, 'abandon-permit.bin'), bytes);
    const file = path.join(session, 'abandon-ready.bin');
    const temp = `${file}.${crypto.randomUUID()}.tmp`;
    fs.writeFileSync(temp, bytes, {flag: 'wx'});
    try { fs.renameSync(temp, file); }
    finally { if (fileStat(temp)) fs.unlinkSync(temp); }
}

if (require.main === module) {
    try {
        const [mode, session, round, generation, ...args] = process.argv.slice(2);
        if (mode === 'observe') process.stdout.write(JSON.stringify(observe(session, round, generation, ...args)));
        else if (mode === 'publish') publish(session, round, generation, ...args);
        else throw new Error('Unexpected abandonment controller operation');
    } catch (error) { console.error(error.message); process.exitCode = 1; }
}

module.exports = {findLobby, observe, publish};

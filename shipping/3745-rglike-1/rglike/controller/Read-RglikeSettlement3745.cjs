'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {format, stageNonce} = require('../core/plan.cjs');
const {validCompletion} = require('../ue_exit/read-result.cjs');

const readJson = file => JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));

function readEntry(roundDirectory) {
    const primary = path.join(roundDirectory, 'entry-request.json');
    try {
        return readJson(primary);
    } catch (error) {
        if (error.code !== 'ENOENT') throw error;
        return readJson(path.join(roundDirectory, 'entry-resume-request.json'));
    }
}

function expectedResult(prepared, entry) {
    assert.equal(prepared.roundMode, 'rglike', 'Roguelike preparation required');
    assert(prepared.matchId && prepared.accountId && prepared.characterId, 'Incomplete round identity');
    const {rglikePlan, sourceGeneration} = prepared;
    assert(Number.isSafeInteger(sourceGeneration) && sourceGeneration > 0, 'Invalid source generation');
    const matchKey = createHash('sha256').update(prepared.matchId).digest('hex').slice(0, 32);
    assert.equal(rglikePlan?.matchKey, matchKey, 'Roguelike plan has a different match');
    assert.equal(rglikePlan.generation, sourceGeneration, 'Roguelike plan has a different generation');
    assert(/^[a-f0-9]{64}$/.test(rglikePlan.planDigest), 'Invalid Roguelike plan digest');
    for (const field of ['matchId', 'accountId', 'characterId']) {
        assert.equal(entry[field], prepared[field], 'Entry request belongs to a different round');
        assert.equal(entry.capture?.[field], prepared[field], 'Entry capture belongs to a different round');
    }
    assert.equal(entry.capture.phase, 'entry');
    assert(prepared.binding?.runId, 'Missing prepared run binding');
    assert.deepEqual(entry.capture.binding, prepared.binding, 'Entry capture binding mismatch');
    const enteredAt = Date.parse(entry.capture.capturedAt);
    assert(Number.isFinite(enteredAt), 'Missing entry capture time');
    return {matchKey, sourceGeneration, planDigest: rglikePlan.planDigest, enteredAt, ...publishedDeck(rglikePlan)};
}

function publishedDeck(identity) {
    const {deckMagic, deckDigest} = identity;
    if (deckMagic === undefined && deckDigest === undefined) return {};
    assert(deckMagic === format.magic && typeof deckDigest === 'string' && /^[a-f0-9]{64}$/.test(deckDigest),
        'Invalid published Roguelike deck identity');
    return {deckMagic, deckDigest};
}

function verifyNativeExit(snapshot, enteredAt) {
    const edge = snapshot.escapeObservation;
    assert(snapshot.phase === 'final' && snapshot.complete === true && snapshot.nativeStatus === 100 &&
        snapshot.nativeSequence === 2 && Date.parse(snapshot.capturedAt) >= enteredAt,
    'Complete native post-entry inventory required');
    assert(edge?.status === 'native_edge_returned' && Number.isSafeInteger(edge.accepted) && edge.accepted > 0 &&
        Number.isSafeInteger(edge.completed) && edge.completed >= edge.accepted && edge.calls === edge.completed &&
        edge.finalStatus === 100 && edge.accountMatches === 1 && edge.pawn === snapshot.pawn,
    'Native escape acceptance missing for this final snapshot');
}

function selectOperation(terminal, expected) {
    assert.equal(terminal.version, 1);
    for (const field of ['matchKey', 'sourceGeneration', 'planDigest']) {
        assert.equal(terminal[field], expected[field], 'Roguelike result belongs to a different plan');
    }
    assert(Number.isInteger(terminal.stage) && terminal.stage >= 1 && terminal.stage <= 15);
    assert.equal(terminal.stageNonce, stageNonce({...expected, generation: expected.sourceGeneration}, terminal.stage),
        'Roguelike result does not match the published stage nonce');
    assert(validCompletion(terminal.stage, terminal.completion, expected.deckMagic), 'Invalid stage completion type');
    if (terminal.outcome === 'cleared') {
        assert.equal(terminal.stage, 15, 'Only the final Boss can clear the run');
        assert.equal(terminal.proof?.kind, 'final-boss-death');
        return 'rglike-cleared';
    }
    assert(terminal.outcome === 'withdrawn' && terminal.stage < 15, 'Invalid withdrawal stage');
    assert.equal(terminal.proof?.kind, 'withdrawal-selected');
    return 'rglike-extract';
}

function readSettlement(prepared, entry, snapshot, readResult, verifyHistory) {
    const expected = expectedResult(prepared, entry);
    verifyNativeExit(snapshot, expected.enteredAt);
    const terminal = readResult(expected);
    if (terminal === null) return null;
    const operation = selectOperation(terminal, expected);
    if (expected.deckMagic === format.magic) {
        assert.equal(typeof verifyHistory, 'function', 'Roguelike terminal history verification required');
        if (!verifyHistory(expected, terminal)) return null;
    }
    return {operation, terminal};
}

function nativeAcknowledgement(terminal) {
    return ['DND3745.RglExit.Accept.1', terminal.matchKey, String(terminal.sourceGeneration),
        terminal.planDigest, String(terminal.stage), terminal.stageNonce, terminal.outcome, terminal.completion];
}

if (require.main === module) {
    try {
        const [preparedPath, roundDirectory, saveDirectory, option] = process.argv.slice(2);
        assert(process.argv.length === 5 || (process.argv.length === 6 && option === '--notify'),
            'Expected prepared path, round directory and SaveGames directory with optional --notify');
        const {decodeSlot, publishSlot} = require('../../framework/layout/slot.cjs');
        const {readRglResult} = require('../ue_exit/read-result.cjs');
        const {readLiveTerminalHistory} = require('./archive-evidence.cjs');
        const value = readSettlement(readJson(preparedPath), readEntry(roundDirectory),
            readJson(path.join(roundDirectory, 'final-native.json')),
            expected => readRglResult(saveDirectory, expected, decodeSlot),
            (expected, terminal) => readLiveTerminalHistory(saveDirectory, expected, terminal, decodeSlot));
        // Only tells the pending portal to stop retrying. Death arbitration
        // and inventory settlement always require the original evidence.
        if (value && option === '--notify') {
            const t = value.terminal;
            try {
                publishSlot(saveDirectory, nativeAcknowledgement(t), 'DNDRglExitAck3745.sav');
            } catch (error) {
                value.ackWarning = error.code || 'notification_unavailable';
            }
        }
        process.stdout.write(JSON.stringify(value));
    } catch (error) {
        console.error(error.message);
        process.exitCode = 1;
    }
}

module.exports = {expectedResult, publishedDeck, selectOperation, readSettlement, nativeAcknowledgement};

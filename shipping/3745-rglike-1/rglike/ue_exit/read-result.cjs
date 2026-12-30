'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {magic: currentDeckMagic} = require('../core/format.json');

const HEADER = 'DND3745.RglResult.1';
const MATCH_KEY = /^[a-f0-9]{32}$/;
const DIGEST = /^[a-f0-9]{64}$/;

function resultSlotName(matchKey) {
    assert(typeof matchKey === 'string' && MATCH_KEY.test(matchKey), 'Invalid round key');
    return `DNDRglResult3745_${matchKey}.sav`;
}

function validateIdentity(expected) {
    resultSlotName(expected.matchKey);
    assert(Number.isSafeInteger(expected.sourceGeneration) && expected.sourceGeneration > 0,
        'Invalid source generation');
    assert(typeof expected.planDigest === 'string' && DIGEST.test(expected.planDigest), 'Invalid plan digest');
}

function validCompletion(stage, completion, deckMagic) {
    if (stage === 15) return completion === 'boss';
    if (stage !== 5 && stage !== 10) return completion === 'kills';
    return completion === 'boss' || (deckMagic === currentDeckMagic && completion === 'kills');
}

function readResultSlot(bytes, expected, decodeSlot) {
    validateIdentity(expected);
    const rows = decodeSlot(bytes);
    assert(Array.isArray(rows) && rows[0] === HEADER, 'Unrecognized Roguelike result slot');
    const [, matchKey, generation, planDigest, stageText, stageNonce, outcome, completion] = rows;
    if (matchKey !== expected.matchKey || generation !== String(expected.sourceGeneration) ||
        planDigest !== expected.planDigest) return null;
    assert(rows.length === 8, 'Invalid Roguelike result field count');
    assert(/^(?:[1-9]|1[0-5])$/.test(stageText) && MATCH_KEY.test(stageNonce),
        'Invalid Roguelike result stage identity');
    const stage = Number(stageText);
    assert(validCompletion(stage, completion, expected.deckMagic), 'Invalid stage completion type');
    assert(outcome === (stage === 15 ? 'cleared' : 'withdrawn'), 'Invalid outcome for stage');
    return {version: 1, matchKey, sourceGeneration: expected.sourceGeneration, planDigest, stage, stageNonce,
        outcome, completion, proof: {kind: outcome === 'cleared' ? 'final-boss-death' : 'withdrawal-selected'}};
}

function readFreshSlot(file, minimumTime, limit, decodeSlot) {
    const stat = () => fs.lstatSync(file, {throwIfNoEntry: false});
    const before = stat();
    if (!before) return null;
    assert(before.isFile() && !before.isSymbolicLink(), 'Expected an ordinary Roguelike slot');
    if (before.mtimeMs < minimumTime || before.size === 0) return null;
    assert(before.size <= limit, 'Invalid Roguelike slot size');
    let bytes;
    try { bytes = fs.readFileSync(file); }
    catch (error) {
        if (['ENOENT', 'EBUSY', 'EACCES'].includes(error.code)) return null;
        throw error;
    }
    const after = stat();
    if (!after || !after.isFile() || after.isSymbolicLink() || bytes.length !== before.size ||
        after.size !== before.size || after.mtimeMs !== before.mtimeMs || after.ino !== before.ino) return null;
    // Native SaveGameToSlot may still be finishing its direct write. Semantic
    // checks run immediately once the entire GVAS payload is decodable.
    let rows;
    try { rows = decodeSlot(bytes); }
    catch (error) {
        if (Date.now() - after.mtimeMs < 1000) return null;
        throw error;
    }
    return rows;
}

function readRglResult(saveDirectory, expected, decodeSlot) {
    validateIdentity(expected);
    const entryTime = typeof expected.enteredAt === 'number' ? expected.enteredAt : Date.parse(expected.enteredAt);
    assert(Number.isFinite(entryTime) && entryTime > 0, 'Invalid entry time');
    const rows = readFreshSlot(path.join(saveDirectory, resultSlotName(expected.matchKey)), entryTime, 16384, decodeSlot);
    return rows && readResultSlot(null, expected, () => rows);
}

module.exports = {readFreshSlot, readResultSlot, readRglResult, resultSlotName, validCompletion};

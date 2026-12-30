'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {test} = require('node:test');
const {decodeSlot, encodeSlot} = require('../../../3745/framework/layout/slot.cjs');
const {readRglResult, readResultSlot, resultSlotName} = require('./read-result.cjs');

const expected = {matchKey: 'a'.repeat(32), sourceGeneration: 8, planDigest: 'b'.repeat(64)};
const nonce = 'c'.repeat(32);

function resultRows(stage, outcome, completion) {
    return ['DND3745.RglResult.1', expected.matchKey, String(expected.sourceGeneration), expected.planDigest,
        String(stage), nonce, outcome, completion];
}

function read(rows, identity = expected) {
    return readResultSlot(encodeSlot(rows), identity, decodeSlot);
}

test('reads early withdrawals, a boss stage withdrawal, and final clear from UE GVAS', () => {
    for (const [stage, completion] of [[1, 'kills'], [5, 'boss'], [10, 'boss'], [14, 'kills']]) {
        const result = read(resultRows(stage, 'withdrawn', completion));
        assert.deepEqual(result, {...expected, version: 1, stage, stageNonce: nonce, outcome: 'withdrawn', completion,
            proof: {kind: 'withdrawal-selected'}});
    }
    assert.deepEqual(read(resultRows(15, 'cleared', 'boss')), {...expected, version: 1, stage: 15, stageNonce: nonce,
        outcome: 'cleared', completion: 'boss', proof: {kind: 'final-boss-death'}});
});

test('wrong match, generation, or plan digest cannot authorize a final snapshot', () => {
    const rows = resultRows(1, 'withdrawn', 'kills');
    assert.equal(read(rows, {...expected, matchKey: 'd'.repeat(32)}), null);
    assert.equal(read(rows, {...expected, sourceGeneration: 9}), null);
    assert.equal(read(rows, {...expected, planDigest: 'f'.repeat(64)}), null);
});

test('rejects malformed nonce, completion, and terminal stage with the correct round identity', () => {
    for (const rows of [resultRows(14, 'cleared', 'kills'), resultRows(15, 'withdrawn', 'boss'),
        resultRows(16, 'cleared', 'boss'), resultRows(0, 'withdrawn', 'kills'), resultRows('01', 'withdrawn', 'kills'),
        resultRows(5, 'withdrawn', 'kills'), resultRows(1, 'dead', 'kills'), resultRows(1, 'withdrawn', 'boss')]) {
        assert.throws(() => read(rows));
    }
    const rows = resultRows(15, 'cleared', 'boss');
    rows[5] = nonce.toUpperCase();
    assert.throws(() => read(rows), /stage identity/);
    assert.throws(() => read([...resultRows(15, 'cleared', 'boss'), 'surplus']), /field count/);
    assert.throws(() => resultSlotName('../result'), /round key/);
});

test('waits for fresh and complete GVAS in the exact match-specific slot', (context) => {
    const directory = fs.mkdtempSync(path.join(__dirname, 'result-test-'));
    const file = path.join(directory, resultSlotName(expected.matchKey));
    context.after(() => {
        if (fs.existsSync(file)) fs.unlinkSync(file);
        fs.rmdirSync(directory);
    });
    const options = {...expected, enteredAt: Date.now() - 1000};
    const check = () => readRglResult(directory, options, decodeSlot);
    assert.equal(check(), null);
    const bytes = encodeSlot(resultRows(15, 'cleared', 'boss'));
    fs.writeFileSync(file, bytes.subarray(0, 12));
    assert.equal(check(), null);
    fs.writeFileSync(file, bytes);
    assert.equal(check().outcome, 'cleared');
    const old = new Date(options.enteredAt - 10000);
    fs.utimesSync(file, old, old);
    assert.equal(check(), null);
    fs.writeFileSync(file, encodeSlot(resultRows(5, 'cleared', 'boss')));
    assert.throws(check, /outcome for stage/);
});

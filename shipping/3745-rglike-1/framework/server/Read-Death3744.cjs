'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const {decodeSlot} = require('../layout/slot.cjs');

function fromSlot(data, prepared, plan, check) {
    assert(data.length <= 65536, 'Unexpected death receipt size');
    const values = decodeSlot(data);
    assert.equal(values.length, 6);
    const [schema, matchKey, generation, planHash, old, current] = values;
    assert.equal(schema, 'DND3744.Death.1');
    const {matchId, characterId, accountId, sourceGeneration} = prepared;
    assert(matchId && characterId && accountId && Number.isSafeInteger(sourceGeneration) && sourceGeneration > 0);
    const expected = crypto.createHash('sha256').update(matchId).digest('hex').slice(0,32);
    assert.equal(plan.matchKey, expected);
    assert.equal(check.matchKey, expected);
    assert.equal(plan.generation, sourceGeneration);
    assert.equal(check.seed, plan.seed);
    if (matchKey !== expected || generation !== String(sourceGeneration) || planHash !== check.planHash) return null;
    assert(/^[a-f0-9]{64}$/.test(planHash));
    for (const v of [old, current]) assert(/^-?\d+(?:\.\d+)?$/.test(v) && Number.isFinite(Number(v)));
    assert(Number(old) > 0 && Number(current) <= 0, 'Invalid health transition');
    return {accountId, characterId, matchId, matchKey, generation:sourceGeneration, planHash,
        oldHealth:Number(old), newHealth:Number(current), reason:'player-health-zero'};
}

function read(file, directory, generation, withSource = false) {
    assert(/^[1-9]\d*$/.test(generation));
    assert(fs.lstatSync(file).isFile() && fs.statSync(file).size <= 65536);
    const load = name => JSON.parse(fs.readFileSync(path.join(directory,name+'-'+generation+'.json'),'utf8').replace(/^\uFEFF/,''));
    const before = fs.statSync(file);
    const bytes = fs.readFileSync(file);
    const after = fs.statSync(file);
    assert(before.mtimeMs === after.mtimeMs && before.ino === after.ino &&
        before.size === bytes.length && bytes.length === after.size, 'Death slot changed while being read');
    const request = fromSlot(bytes, load('prepared-source'), load('dungeon-plan'), load('plan-check'));
    if (withSource === '--with-source' && request) {
        return {request, source: {slotMtime: after.mtimeMs, content: bytes.toString('base64')}};
    }
    return request;
}

if (require.main === module) {
    try { process.stdout.write(JSON.stringify(read(...process.argv.slice(2)))); }
    catch (error) { console.error(error.message); process.exitCode=1; }
}
module.exports = {fromSlot, read};

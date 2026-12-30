'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync, unlinkSync} = require('node:fs');
const {resolve} = require('node:path');
const {buildLootIndex} = require('../../framework/generation/build-loot-index.cjs');
const {audit, unique, verifyGrade} = require('./audit.cjs');

test('rebuild the index outside the production tree and compare every byte', t => {
    const temporary = resolve(__dirname, 'loot-grades-' + process.pid + '.json');
    buildLootIndex(temporary);
    t.after(() => unlinkSync(temporary));
    assert.deepEqual(readFileSync(temporary), readFileSync(resolve(__dirname, '../../framework/generation/loot-grades.json')));
});

test('all placed loot groups have an explicit Solo HR or native fixed row and valid loot and rate assets', () => {
    const result = audit();
    assert.equal(result.floors.inferno.high, 3023);
    assert(result.floors.inferno.namedRates.Id_LootDropGroup_Hoard.length > 0);
    assert(result.floors.inferno.namedRates.ID_LootDropGroup_DemonOverseer.length > 0);
});

test('fixed grade zero is reserved for resources with no graded alternatives', () => {
    assert.equal(verifyGrade([0], 3023, {grade:0}, 'fixed'), 0);
    assert.equal(verifyGrade([0,2023,3023,5023], 3023, {grade:3023}, 'hr'), 3023);
    assert.throws(() => verifyGrade([0,2023,5023], 3023, {grade:0}, 'missing'), /missing grade/);
    assert.throws(() => verifyGrade([0,3023], 3023, {grade:0}, 'wrong'));
    assert.throws(() => verifyGrade([3023], 3023, undefined, 'not listed'), /missing from client/);
    assert.throws(() => unique(['Id_LootDropGroup_Test', 'ID_LOOTDROPGROUP_TEST'], x => x), /Duplicate FName/);
});

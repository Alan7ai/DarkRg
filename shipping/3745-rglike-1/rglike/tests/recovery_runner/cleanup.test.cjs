'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const root = path.resolve(__dirname, '../../..');

function readFunctions(relative, names, dependencies = {}) {
    const source = fs.readFileSync(path.join(root, relative), 'utf8');
    const definitions = names.map(name => {
        // Top-level functions in these files close with a brace at column zero.
        const pattern = new RegExp('^function ' + name + '\\([^\\r\\n]*\\)\\s*\\{[\\s\\S]*?^}', 'gm');
        const matches = [...source.matchAll(pattern)];
        assert.equal(matches.length, 1, 'Expected a unique production definition of ' + name);
        return matches[0][0];
    });
    return vm.runInNewContext(definitions.join('\n') + '\n({' + names.join(',') + '})', dependencies, {
        filename: relative,
        timeout: 1000,
        codeGeneration: {strings: false, wasm: false},
    });
}

const {abortBoundMatch} = readFunctions('tools/Build-TutorialInventoryEnvelope3744.cjs', [
    'roundConfig', 'abortBoundMatch',
]);

function cleanupFixture({state, roundMode, preparedMode = roundMode, snapshotOverrides = {}, deleted = false, markerVersion = 1}) {
    const accountId = 'test-owner';
    const characterId = 'test-role';
    const matchId = 'test-match';
    const binding = {runId: 'test-run'};
    const prepared = {accountId, characterId, matchId, binding, roundMode: preparedMode};
    const config = {followSelection: true, repeatRounds: true, binding};
    const snapshot = {
        account_id: accountId,
        id: characterId,
        inventoryCaptureBinding: binding,
        ...(roundMode === 'rglike' ? {roundMode, rglike: {version: markerVersion, runId: binding.runId}} : {}),
        ...snapshotOverrides,
    };
    const match = {state, snapshot: JSON.stringify(snapshot)};
    const aborts = [];
    const store = {
        db: {
            prepare(sql) {
                if (sql === 'SELECT * FROM matches WHERE id=? AND character_id=?') {
                    return {get: (id, character) => {
                        assert.equal(id, matchId);
                        assert.equal(character, characterId);
                        return match;
                    }};
                }
                if (sql.startsWith('SELECT 1 FROM deleted_characters')) {
                    return {get: (character, owner) => {
                        assert.equal(character, characterId);
                        assert.equal(owner, accountId);
                        return deleted ? {exists: 1} : undefined;
                    }};
                }
                assert.equal(sql, 'SELECT state FROM matches WHERE id=?');
                return {get: id => {
                    assert.equal(id, matchId);
                    return {state: match.state};
                }};
            },
        },
        characterLoadout(owner, character) {
            assert.equal(owner, accountId);
            assert.equal(character, characterId);
            return {items: ['fixture-item']};
        },
        abortMatch(owner, id) {
            aborts.push([owner, id]);
            match.state = 'aborted';
        },
    };
    return {aborts, match, run: () => abortBoundMatch(store, config, prepared)};
}

for (const state of ['prepared', 'entered']) {
    for (const markerVersion of [1, 2]) {
        test(`Normal shutdown defers a bound Roguelike ${state} match with marker ${markerVersion}`, () => {
            const fixture = cleanupFixture({state, roundMode: 'rglike', markerVersion});
            assert.deepEqual({...fixture.run()}, {
                matchId: 'test-match', state, characterUnchanged: true, deferredRoguelike: true,
            });
            assert.equal(fixture.match.state, state);
            assert.deepEqual(fixture.aborts, []);
        });
    }

    test('Normal shutdown aborts a bound ordinary ' + state + ' match', () => {
        const fixture = cleanupFixture({state});
        assert.deepEqual({...fixture.run()}, {
            matchId: 'test-match', state: 'aborted', characterUnchanged: true,
        });
        assert.deepEqual(fixture.aborts, [['test-owner', 'test-match']]);
    });
}

test('A conflicting Roguelike identity cannot fall into ordinary cleanup', () => {
    const cases = [
        {preparedMode: 'rglike'},
        {roundMode: 'rglike', snapshotOverrides: {rglike: {version: 1, runId: 'different-run'}}},
        {roundMode: 'rglike', snapshotOverrides: {id: 'different-role'}},
        {roundMode: 'rglike', snapshotOverrides: {account_id: 'different-owner'}},
    ];
    for (const options of cases) {
        const fixture = cleanupFixture({state: 'entered', ...options});
        assert.throws(fixture.run, /Inconsistent Roguelike cleanup identity/);
        assert.equal(fixture.match.state, 'entered');
        assert.deepEqual(fixture.aborts, []);
    }
});

test('Existing terminal matches receive no second abort', () => {
    for (const state of ['extracted', 'aborted']) {
        const fixture = cleanupFixture({state, roundMode: 'rglike', deleted: true});
        assert.equal(fixture.run().state, state);
        assert.deepEqual(fixture.aborts, []);
    }
});

function stoppedDecision(queryError) {
    const decisions = [];
    const queries = [];
    const {decide} = readFunctions('rglike/server/restart/recover.cjs', ['stopped', 'decide'], {
        assert,
        binding: value => value,
        process: {
            kill(pid, signal) {
                queries.push([pid, signal]);
                if (queryError) throw Object.assign(new Error(queryError), {code: queryError});
            },
        },
        runsDirectory: 'fixture-runs',
        saveDirectory: 'fixture-saves',
        decideRestart(value) {
            decisions.push(value);
            return {action: 'close'};
        },
    });
    const row = {
        snapshot: JSON.stringify({inventoryCaptureBinding: {clientPid: 1234}}),
        owner: 'test-owner',
        state: 'entered',
        entry_revision: 7,
        current_revision: 7,
    };
    return {decisions, queries, run: (changes = {}) => decide({...row, ...changes})};
}

test('Recovery only consults evidence when the former owner has exited', () => {
    const stopped = stoppedDecision('ESRCH');
    assert.equal(stopped.run().action, 'close');
    assert.deepEqual(stopped.queries, [[1234, 0]]);
    assert.equal(stopped.decisions.length, 1);
    assert.equal(stopped.decisions[0].accountId, 'test-owner');

    for (const queryError of [null, 'EPERM']) {
        const running = stoppedDecision(queryError);
        assert.equal(running.run().action, 'quarantine');
        assert.deepEqual(running.queries, [[1234, 0]]);
        assert.deepEqual(running.decisions, []);
    }
});

test('Recovery skips evidence arbitration for deleted roles and changed entered inventories', () => {
    const stopped = stoppedDecision('ESRCH');
    assert.match(stopped.run({deleted: 1}).detail, /deleted role/);
    assert.match(stopped.run({current_revision: 8}).detail, /inventory changed/);
    assert.deepEqual(stopped.decisions, []);
});

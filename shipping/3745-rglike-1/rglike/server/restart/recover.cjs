'use strict';

// Stopped-profile recovery. The private launcher owns the process/port checks
// and launcher mutex. No invocation from queries, lobby requests, or preflight.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {DatabaseSync, backup} = require('node:sqlite');
const {directory} = require('./evidence.cjs');
const {decideRestart} = require('./decide.cjs');
const {binding} = require('../../../runtime/lower-floor-3744/backend/src/store/match-inventory-capture.cjs');
const {Store} = require('../../../runtime/lower-floor-3744/backend/src/store/store.cjs');
const {settleRun} = require('../../../runtime/lower-floor-3744/backend/src/store/rglike-settle-run.cjs');
const {Codec} = require('../../../runtime/lower-floor-3744/backend/src/protocol/codec.cjs');
const {loadSchema} = require('../../../runtime/lower-floor-3744/backend/src/protocol/schema.cjs');

const root = path.resolve(__dirname, '../../..');
const instance = path.join(root, 'runtime/lower-floor-3744');
const database = path.join(instance, 'backend/data/local.sqlite');
const runsDirectory = path.join(root, 'runtime/runs');
const saveDirectory = path.join(instance, 'client-profile/Saved/SaveGames');
const query = [
    'SELECT m.*, c.account_id AS owner, c.revision AS current_revision,',
    'EXISTS (SELECT 1 FROM settlements WHERE match_id=m.id) AS settled,',
    'EXISTS (SELECT 1 FROM deleted_characters WHERE character_id=m.character_id) AS deleted',
    'FROM matches m JOIN characters c ON c.id=m.character_id',
    "WHERE m.state IN ('prepared','entered') AND json_extract(m.snapshot,'$.roundMode')='rglike'",
].join(' ');

function stopped(binding) {
    try {
        // Signal 0 only queries existence. Denied access or PID reuse cannot
        // establish that the old owner exited, so neither allows a mutation.
        process.kill(binding.clientPid, 0);
    } catch (error) {
        if (error.code === 'ESRCH') return true;
    }
    return false;
}

function decide(row) {
    try {
        const snapshot = JSON.parse(row.snapshot);
        const stoppedBinding = binding(snapshot.inventoryCaptureBinding);
        assert(stopped(stoppedBinding), 'Previous client PID still exists or is inaccessible');
        assert(!row.deleted, 'An unfinished Roguelike belongs to a deleted role');
        assert(row.state === 'prepared' || row.current_revision === row.entry_revision,
            'Character inventory changed since the admitted round');
        return decideRestart({
            match: row, accountId: row.owner, settlementPresent: Boolean(row.settled),
            runsDirectory, saveDirectory, stoppedBinding,
        });
    } catch (error) {
        return {action: 'quarantine', reason: 'unverified-restart-owner', detail: error.message};
    }
}

function verifyDatabase() {
    directory(path.dirname(database));
    for (const suffix of ['', '-shm', '-wal', '-journal']) {
        const file = database + suffix;
        const stat = fs.lstatSync(file, {throwIfNoEntry: false});
        if (!stat && suffix) continue;
        assert(stat?.isFile() && stat.nlink === 1 && fs.realpathSync.native(file).toLowerCase() === file.toLowerCase(),
            'Unexpected or redirected private profile database');
    }
}

async function checkpoint(reader, rows) {
    const parent = path.join(instance, 'role-backup');
    if (!directory(parent, true)) fs.mkdirSync(parent);
    const folder = directory(fs.mkdtempSync(path.join(directory(parent), 'restart-')));
    const file = path.join(folder, 'local.sqlite');
    await backup(reader, file);
    const copy = new DatabaseSync(file, {readOnly: true});
    try {
        assert.equal(copy.prepare('PRAGMA quick_check').get().quick_check, 'ok', 'Recovery backup failed SQLite validation');
        assert.deepEqual(copy.prepare(query + ' ORDER BY m.id').all(), rows, 'Private profile changed during recovery backup');
    } finally {
        copy.close();
    }
    return folder;
}

class StoppedStore extends Store {
    tx(action) {
        return super.tx(() => {
            if (this.pinned) {
                const {row, decision} = this.pinned;
                const actual = this.db.prepare(query + ' AND m.id=?').get(row.id);
                assert.deepEqual(actual, row, 'Private match changed after backup');
                assert.deepEqual(decide(actual), decision, 'Roguelike restart evidence changed before commit');
            }
            return action();
        });
    }

    complete(row, decision, codec) {
        this.pinned = {row, decision};
        try {
            if (decision.action === 'settle') {
                for (const item of decision.request.capture.items) codec.encode('DC.Packet.SItem', item.payload);
                const receipt = settleRun(this, decision.request);
                return {state: receipt.state, outcome: receipt.outcome, itemCount: receipt.itemCount};
            }
            assert.equal(decision.action, 'close');
            if (decision.abandon) {
                this.abandonMatch(row.owner, row.character_id, row.id,
                    binding(JSON.parse(row.snapshot).inventoryCaptureBinding), decision.abandon);
            } else {
                this.abortMatch(row.owner, row.id, decision.death);
            }
            return {state: 'aborted'};
        } finally {
            this.pinned = null;
        }
    }
}

async function recoverStopped() {
    verifyDatabase();
    const report = {closed: 0, settled: 0, held: 0, matches: []};
    const reader = new DatabaseSync(database, {readOnly: true});
    let folder, candidates;
    try {
        const rows = reader.prepare(query + ' ORDER BY m.id').all();
        candidates = rows.map(row => ({row, decision: decide(row)}));
        if (candidates.some(({decision}) => ['settle', 'close'].includes(decision.action))) {
            folder = await checkpoint(reader, rows);
            report.backup = path.relative(instance, folder);
        }
    } finally {
        reader.close();
    }
    if (!candidates.length) return report;
    let store, codec;
    try {
        if (folder) {
            verifyDatabase();
            store = new StoppedStore(database);
        }
        for (const {row, decision} of candidates) {
            const detail = {matchId: row.id, reason: decision.reason};
            report.matches.push(detail);
            if (decision.action === 'quarantine') {
                report.held++;
                detail.detail = decision.detail;
                continue;
            }
            if (decision.action === 'settle') {
                codec ??= new Codec(loadSchema(path.join(root, 'research/evidence/descriptors')));
            }
            try {
                Object.assign(detail, store.complete(row, decision, codec));
                if (detail.state === 'extracted') report.settled++;
                else report.closed++;
            } catch (error) {
                report.held++;
                detail.reason = 'recovery-transaction-refused';
                detail.detail = error.message;
            }
        }
    } finally {
        store?.close();
    }
    if (folder) fs.writeFileSync(path.join(folder, 'recovery.json'), JSON.stringify(report, null, 2), {flag: 'wx'});
    return report;
}

module.exports = {recoverStopped};

if (require.main === module) {
    assert.deepEqual(process.argv.slice(2), ['--stopped'], 'Use the stopped private profile supervisor');
    require('../../launch/scope.cjs').verifyRoot(root);
    recoverStopped().then(result => process.stdout.write(JSON.stringify(result)), error => {
        console.error('Private profile recovery failed:', error.message);
        process.exitCode = 1;
    });
}

'use strict';
// Read-only support for a 3745 exit. Only the Windows minidump header, process
// identity, exception and GameThread label are queried. No process-memory reads.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const runtime = path.resolve(__dirname, '../../runtime');
const tag = /^InventoryRoundtrip-\d{8}-\d{9}$/;
const parseTime = value => {
    const t = Date.parse(value);
    assert(Number.isFinite(t), 'Invalid event time');
    return t;
};
function load(file, limit = 16 * 1024 * 1024) {
    const s = fs.lstatSync(file);
    assert(s.isFile() && s.size <= limit && fs.realpathSync.native(file).toLowerCase() === file.toLowerCase(), 'Invalid or oversized evidence');
    return fs.readFileSync(file);
}
const json = p => JSON.parse(load(p).toString('utf8').replace(/^\uFEFF/, ''));

function readException(bytes, id, from, until) {
    assert(bytes.toString('ascii', 0, 4) === 'MDMP', 'Invalid minidump header');
    const u32 = offset => bytes.readUInt32LE(offset);
    const when = u32(20) * 1000; // minidumps use whole UTC seconds
    if (when + 1000 <= from || when > until) return null;
    const entries = u32(8), table = u32(12);
    assert(entries <= 256 && table + entries * 12 <= bytes.length, 'Invalid directory');
    const streams = new Map();
    for (let i = 0; i < entries; ++i) {
        const p = table + i * 12;
        const size = u32(p + 4), start = u32(p + 8);
        assert(start + size <= bytes.length, 'Incomplete minidump');
        streams.set(u32(p), {size, start});
    }
    const meta = streams.get(15), ex = streams.get(6), names = streams.get(24);
    if (!meta || meta.size < 12 || !(u32(meta.start + 4) & 1) || u32(meta.start + 8) !== id) return null;
    assert(ex && ex.size >= 40, 'Exception missing');
    const fault = u32(ex.start);
    let main = null;
    if (names && names.size >= 4) {
        const n = u32(names.start);
        assert(n * 12 + 4 <= names.size, 'Invalid thread list');
        for (let i = 0; i < n; ++i) {
            const p = names.start + 4 + 12 * i;
            const off = Number(bytes.readBigUInt64LE(p + 4));
            if (off > 0 && off + 24 <= bytes.length && u32(off) === 20 &&
                bytes.toString('utf16le', off + 4, off + 24) === 'GameThread') main = u32(p);
        }
    }
    return {timeUtcSecond: new Date(when).toISOString(), code: u32(ex.start + 8), fault, main,
        gameThreadFault: main === null ? null : main === fault};
}

function correlate(snapshot, binding, tid, init, until) {
    if (!snapshot) return {status: 'not-recorded'};
    const start = parseTime(binding.clientStartUtc), sample = parseTime(snapshot.sampledUtc);
    assert(snapshot.version === 1 && snapshot.runId === binding.runId && snapshot.clientPid === binding.clientPid &&
        parseTime(snapshot.clientStartUtc) === start && sample >= start && sample <= until && Array.isArray(snapshot.threads),
        'Lobby sample belongs to another process or session');
    const rows = snapshot.threads.filter(t => t.id === tid);
    if (!rows.length) return {status: 'not-in-sample', unavailable: snapshot.unavailable};
    assert.equal(rows.length, 1, 'Duplicate thread ID');
    const created = parseTime(rows[0].createdUtc);
    assert(created >= start && created <= sample, 'Thread time outside sample');
    // IDs can be reused after a thread exits. Timing is a lead, never attribution.
    return {status: 'id-seen-in-lobby', createdUtc: new Date(created).toISOString(),
        relativeToWwiseInitMs: init === null ? null : created - init};
}

function review(name) {
    const runs = path.join(runtime, 'runs');
    if (name === 'latest') name = fs.readdirSync(runs).filter(s => tag.test(s)).sort().at(-1);
    assert(tag.test(name), 'Specify an InventoryRoundtrip directory name or latest');
    const session = path.join(runs, name);
    const cfg = json(path.join(session, 'controller-configuration.json'));
    const dir = path.basename(cfg.firewallRun);
    assert(/^FirewallStartup-\d{8}-\d{6}$/.test(dir), 'Invalid launch directory');
    const launch = path.join(runs, dir);
    const owned = json(path.join(launch, 'owned-client-process.json'));
    const result = json(path.join(launch, 'result.json'));
    const cleanup = json(path.join(session, 'cleanup.json'));
    const b = cfg.binding;
    const from = parseTime(owned.StartUtc), until = parseTime(cleanup.FinishedUtc);
    assert(b.runId === name && owned.ProcessId === b.clientPid && result.Pid === b.clientPid &&
        parseTime(b.clientStartUtc) === from && until > from && result.GameLaunched === true, 'Run identity mismatch');
    const log = load(path.join(launch, 'game.log'), 128 * 1024 * 1024).toString('utf8');
    const hit = log.match(/^\[(\d{4})\.(\d\d)\.(\d\d)-(\d\d)\.(\d\d)\.(\d\d):(\d{3})\]\[ *\d+\]LogAkAudio: Display: Wwise\(R\) SDK Version/m);
    const init = hit ? Date.UTC(+hit[1], +hit[2] - 1, ...hit.slice(3).map(Number)) : null;
    const file = path.join(session, 'lobby-thread-times.json');
    const snapshot = fs.existsSync(file) ? json(file) : null;
    const report = {runId: name, pid: b.clientPid, exitCode: result.ExitCode, restored: cleanup.ClientRestored === true,
        initialCleanupFailed: Boolean(cleanup.CleanupError), lobbyTiming: Boolean(snapshot),
        wwiseInitUtc: init === null ? null : new Date(init).toISOString(), matchingDumps: [], unreadableDumps: 0};
    const reports = path.join(runtime, 'lower-floor-3744/client-profile/.sentry-native/reports');
    for (const filename of fs.existsSync(reports) ? fs.readdirSync(reports) : []) {
        if (!/^[\da-f-]{36}\.dmp$/i.test(filename)) continue;
        let crash;
        try { crash = readException(load(path.join(reports, filename), 64 * 1024 * 1024), b.clientPid, from, until); }
        catch { ++report.unreadableDumps; continue; }
        if (!crash) continue;
        report.matchingDumps.push({...crash, code: '0x' + crash.code.toString(16),
            matchesExit: crash.code === (result.ExitCode >>> 0),
            timing: correlate(snapshot, b, crash.fault, init, parseTime(crash.timeUtcSecond) + 999)});
    }
    return report;
}
module.exports = {readException, correlate};
if (require.main === module) console.log(JSON.stringify(review(process.argv[2]), null, 2));

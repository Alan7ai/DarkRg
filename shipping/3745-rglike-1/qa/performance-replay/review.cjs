'use strict';

// Offline, single-round review. UTC comes from the logs, not the directory names.
// Only event counts, durations, timestamps and UE frame numbers leave this reader.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const runs = path.resolve(__dirname, '../../runtime/runs');
function read(dir, file) {
    const name = path.join(dir, file);
    const info = fs.lstatSync(name);
    assert(info.isFile() && info.size < 96 * 1024 * 1024, 'Missing or oversized evidence');
    return fs.readFileSync(name, 'utf8').replace(/^\uFEFF/, '');
}
function folder(name, pattern) {
    assert(pattern.test(name), 'Expected a run name');
    const dir = path.join(runs, name);
    assert(fs.lstatSync(dir).isDirectory(), 'Expected a local run directory');
    return dir;
}
const iso = t => new Date(t).toISOString();
const lines = content => content.split(/\r?\n/).filter(Boolean);
const inside = (rows, start, end) => rows.filter(e => e.t >= start && e.t < end);
const maximum = a => a.length ? Math.max(...a) : null;
function cadence(rows) {
    const diff = rows.slice(1).map((e, i) => e.t - rows[i].t);
    return {count: rows.length, minGapMs: diff.length ? Math.min(...diff) : null, maxGapMs: maximum(diff)};
}
function parseGame(log) {
    const out = [];
    for (const line of lines(log)) {
        const m = /^\[(\d{4})\.(\d\d)\.(\d\d)-(\d\d)\.(\d\d)\.(\d\d):(\d{3})\]\[ *(\d+)\](.*)$/.exec(line);
        if (!m) continue;
        const [, y, mo, d, h, mi, sec, ms, frame, msg] = m;
        const t = Date.UTC(+y, +mo - 1, +d, +h, +mi, +sec, +ms);
        const tick = /LogEOSRTC: TickTracker .*TimePeriod=\[([\d.]+)s\].*MaxTickInterval=\[(\d+)ms\].*? TicksCount=\[(\d+)\]/.exec(msg);
        const compact = /LogUObjectHash: Compacting FUObjectHashTables data took\s+([\d.]+)ms/.exec(msg);
        out.push({t, frame: +frame, flush: msg.startsWith('LogStreaming: Display: FlushAsyncLoading('),
            add: msg.startsWith('LogStreaming: Display: UWorld::AddToWorld:'),
            compact: compact ? +compact[1] : null, effects: msg.startsWith('LogGameplayEffects:'),
            tick: tick && {start: t - Math.round(+tick[1] * 1000), peak: +tick[2], count: +tick[3]}});
    }
    return out;
}
function summarize(events) {
    const compactions = events.filter(e => e.compact !== null).map(e => e.compact);
    return {flush: events.filter(e => e.flush).length, addToWorld: events.filter(e => e.add).length,
        hashCompactions: compactions.length, largestHashCompactionMs: maximum(compactions),
        gameplayEffectsLines: events.filter(e => e.effects).length};
}
function review(name) {
    const session = folder(name, /^InventoryRoundtrip-\d{8}-\d{9}$/);
    const launch = path.win32.basename(JSON.parse(read(session, 'controller-configuration.json')).firewallRun);
    const archive = folder(launch, /^FirewallStartup-\d{8}-\d{6}$/);
    const events = parseGame(read(archive, 'game.log'));
    const backend = lines(read(archive, 'backend-events.jsonl')).map(JSON.parse)
        .map(e => ({t: Date.parse(e.time), event: e.event, op: e.operation, cmd: e.requestCommand}));
    const registry = lines(read(session, 'registry-timeline.jsonl')).map(JSON.parse)
        .map(e => ({t: Date.parse(e.capturedUtc)}));
    const controls = backend.filter(e => e.event === 'tutorial_inventory_control');
    const entries = controls.filter(e => e.op === 'entry');
    const exits = controls.filter(e => e.op === 'extract');
    assert(entries.length === 1 && exits.length === 1, 'Requires one archived round with entry and extraction');
    const start = entries[0].t, end = exits[0].t;
    assert(end > start && events[0]?.t < start && events.at(-1)?.t > end, 'Archive timestamps disagree');
    const world = inside(events, start, end);
    const tcp = inside(backend, start, end).filter(e => e.event === 'tcp_message');
    const samples = inside(registry, start, end);
    const all = events.filter(e => e.tick);
    const windows = all.filter(e => e.tick.start >= start && e.t < end).map(e => {
        const block = inside(world, e.tick.start + 1, e.t + 1);
        return {from: iso(e.tick.start), until: iso(e.t), durationMs: e.t - e.tick.start,
            maxTickGapMs: e.tick.peak, ticksPerSecond: +(e.tick.count * 1000 / (e.t - e.tick.start)).toFixed(1),
            registrySamples: inside(samples, e.tick.start + 1, e.t + 1).length, ...summarize(block)};
    });
    assert(windows.length, 'No complete TickTracker windows');
    const frameSpans = [];
    for (let i = 1; i < world.length; i++) {
        const a = world[i - 1], b = world[i];
        if (a.flush && b.add && a.frame === b.frame && b.t - a.t >= 50 && b.t - a.t < 1000) {
            frameSpans.push({until: iso(b.t), frame: b.frame, elapsedMs: b.t - a.t});
        }
    }
    const byStream = [false, true].map(stream => {
        const peaks = windows.filter(w => Boolean(w.flush || w.addToWorld) === stream)
            .map(w => w.maxTickGapMs).sort((a, b) => a - b);
        return {loggedStreaming: stream, windows: peaks.length, maxTickGapMs: maximum(peaks),
            peaksAtLeast100ms: peaks.filter(x => x >= 100).length};
    });
    return {session: name, launch, entryUtc: iso(start), extractUtc: iso(end), elapsedMs: end - start,
        journalUtc: inside(controls, start, end).filter(e => e.op === 'room-journal').map(e => iso(e.t)),
        completeWindows: windows.length, reportedMs: windows.reduce((s, w) => s + w.durationMs, 0),
        maxTickGapMs: maximum(windows.map(w => w.maxTickGapMs)), byStream,
        nearBoundary: all.filter(e => (e.tick.start < start || e.t >= end) && e.t >= start - 15000 && e.t < end + 15000)
            .map(e => ({until: iso(e.t), maxTickGapMs: e.tick.peak})),
        ...summarize(world), tcp: cadence(tcp), command1: tcp.filter(e => e.cmd === 1).length,
        requestErrors: inside(backend, start, end).filter(e => e.event === 'request_error').length,
        registry: cadence(samples), sameFrameFlushToAddAtLeast50ms: frameSpans, windows};
}
if (require.main === module) {
    try { console.log(JSON.stringify(review(process.argv[2]), null, 2)); }
    catch (e) { console.error(e.code === 'ERR_ASSERTION' ? e.message : 'Unable to read local performance logs'); process.exitCode = 1; }
}
module.exports = {review};

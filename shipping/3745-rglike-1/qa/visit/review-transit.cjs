'use strict';
// node candidates/3745/qa/visit/review-transit.cjs latest
// Accept an exact InventoryRoundtrip or FirewallStartup basename as well.
// Post-exit archives only. No profile fallback, database or client access.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {isDeepStrictEqual} = require('node:util');
const {createHash} = require('node:crypto');
const {eventsFor, doorEvents} = require('../../framework/core/bridge.cjs');
const {decodeSlot} = require('../../framework/layout/slot.cjs');
const {decode} = require('./read-visit-trace.cjs');
const runs = path.resolve(__dirname, '../../runtime/runs');
const session = /^InventoryRoundtrip-\d{8}-\d{9}$/;
const launch = /^FirewallStartup-\d{8}-\d{6}$/;
const hash = s => createHash('sha256').update(s).digest('hex');
const samePath = (a, b) => typeof a === 'string' && a.toLowerCase() === b.toLowerCase();

function checked(file, directory = false) {
    const stat = fs.lstatSync(file);
    assert(directory ? stat.isDirectory() : stat.isFile());
    assert(samePath(fs.realpathSync.native(file), file));
    return stat;
}
function read(file, optional = false) {
    let stat;
    try { stat = checked(file); }
    catch (e) { if (optional && e.code === 'ENOENT') return null; throw e; }
    assert(stat.size > 0 && stat.size <= (path.basename(file) === 'game.log' ? 128 : 16) * 1024 ** 2);
    const bytes = fs.readFileSync(file), after = checked(file);
    assert(stat.size === bytes.length && after.size === stat.size &&
        after.mtimeMs === stat.mtimeMs && after.ino === stat.ino);
    return {bytes, time: stat.mtimeMs};
}
const json = (file, optional) => {
    const record = read(file, optional);
    return record && JSON.parse(record.bytes.toString('utf8').replace(/^\uFEFF/, ''));
};

function resolveSession(name) {
    checked(runs, true);
    const names = fs.readdirSync(runs).filter(n => session.test(n)).sort();
    if (name === 'latest') name = names.at(-1);
    const config = n => json(path.join(runs, n, 'controller-configuration.json'), true);
    if (launch.test(name)) {
        const matches = names.filter(n => samePath(config(n)?.firewallRun, path.join(runs, name)));
        assert(matches.length === 1);
        name = matches[0];
    }
    assert(session.test(name) && names.includes(name));
    const dir = path.join(runs, name), cfg = config(name), b = cfg.binding;
    const folder = path.basename(cfg.firewallRun), base = path.join(runs, folder);
    assert(launch.test(folder) && samePath(cfg.firewallRun, base));
    const owned = json(path.join(base, 'owned-client-process.json'));
    const result = json(path.join(base, 'result.json'));
    const start = Date.parse(b.clientStartUtc), end = Date.parse(json(path.join(dir, 'cleanup.json')).FinishedUtc);
    assert(b.runId === name && Number.isSafeInteger(b.clientPid) && b.clientPid > 0 &&
        owned.ProcessId === b.clientPid && result.Pid === b.clientPid && result.GameLaunched === true &&
        samePath(result.RunDirectory, base) && start === Date.parse(owned.StartUtc) && end > start);
    const log = read(path.join(base, 'game.log'));
    assert(log.time >= start && log.time <= end + 1000);
    return {dir, cfg, start, end, log: log.bytes.toString('utf8')};
}

const stages = new Set(['interaction', 'mounted', 'awaiting-page', 'activating-page', 'receiver-unavailable',
    'inventory-not-mounted', 'prior-visit-inventory', 'reopen-inventory-changed', 'recording-open', 'rendering']);
const abilityStages = new Set(['unconfirmed-pair', 'unavailable', 'definition-only', 'already-ended',
    'different-event', 'missing-hit', 'different-hit', 'no-match', 'ambiguous', 'ending-local', 'still-active', 'ended-local']);
function courierType(label) {
    if (label === undefined) return null;
    if (!label || label === 'None') return 'none';
    return /(?:^|[./:])BP[ _]Expressman(?:[ _]C(?:_\d+)?)?$/i.test(label) ? 'expressman' : 'other';
}
function panelEvents(log) {
    const events = [];
    for (const line of log.split(/\r?\n/)) {
        const row = /^\[(\d{4})\.(\d\d)\.(\d\d)-(\d\d)\.(\d\d)\.(\d\d):(\d{3})\]\[\s*(\d+)\](.*)$/.exec(line);
        if (!row) continue;
        const body = row[9];
        const ui = body === 'LogUIActionRouter: Display: Applying input config for leaf-most node [InventoryPage]';
        const panel = /^LogBlueprintUserMessages: \[BP_DNDTransit3723_C_\d+\] DND_VISIT_PANEL3744 visit=([12]) match=([a-f0-9]{32}) stage=([a-z-]+) permit=(true|false) verified=(true|false)(?: |$)/.exec(body);
        const ability = /^LogBlueprintUserMessages: \[BP_DNDTransit3723_C_\d+\] DND_COURIER_ABILITY3745 stage=(\S+) match=([a-f0-9]{32}) visit=([12])$/.exec(body);
        if (!ui && !panel && !ability) continue;
        const time = Date.UTC(+row[1], +row[2]-1, ...row.slice(3, 8).map(Number));
        const event = {time, frame: +row[8]};
        if (panel) Object.assign(event, {visit: +panel[1], key: panel[2],
            stage: stages.has(panel[3]) ? panel[3] : 'other',
            permit: panel[4] === 'true', verified: panel[5] === 'true'});
        if (event.stage === 'interaction') {
            const labels = / target=(.*?) class=(.*)$/.exec(body);
            event.targetType = courierType(labels?.[1]);
            event.classType = courierType(labels?.[2]);
        }
        if (ability) Object.assign(event, {visit: +ability[3], key: ability[2],
            ability: abilityStages.has(ability[1]) ? ability[1] : 'other'});
        events.push(event);
    }
    return events;
}

// CommonUI may apply input in the same frame just BEFORE the Blueprint
// interaction message. Reserve those observations before assigning the rest.
// One second is the stock panel search deadline. Missing terminal messages
// never extend the window into normal inventory use.
function panels(events, key, trace) {
    const rooms = [1, 2].map(visit => ({visit, presses: [],
        // Close callbacks can emit several stages after one mounted event.
        // They have no press identifier and are independent of the F window.
        abilityStages: events.filter(e => e.ability && e.key === key && e.visit === visit).map(e => e.ability),
        nativeStages: trace?.filter(r => r.visit === visit).map(r => r.stage) ?? null}));
    events = events.filter(e => !e.ability);
    let last, orphanStages = 0;
    const reserved = new Set();
    for (const [i, e] of events.entries()) {
        if (e.stage !== 'interaction') continue;
        for (let j = i - 1; j >= 0 && !events[j].stage && events[j].frame === e.frame &&
            e.time - events[j].time >= 0 && e.time - events[j].time < 1000; --j) reserved.add(j);
    }
    for (const [i, e] of events.entries()) {
        if (!e.stage) {
            if (last && !reserved.has(i) && e.time >= last.time && e.time - last.time < 1000)
                ++last.press.activations;
            continue;
        }
        if (e.key !== key) { last = null; continue; }
        if (e.stage === 'interaction') {
            let before = 0;
            while (reserved.has(i - 1 - before)) ++before;
            const press = {permit: e.permit, targetType: e.targetType, classType: e.classType,
                activations: before, sameFrameBefore: before,
                stage: null, elapsedMs: null, verified: null};
            rooms[e.visit-1].presses.push(press);
            last = {visit: e.visit, time: e.time, press};
        } else {
            if (!last || last.visit !== e.visit || e.time < last.time) ++orphanStages;
            else Object.assign(last.press, {stage: e.stage, elapsedMs: e.time - last.time, verified: e.verified});
            last = null;
        }
    }
    for (const room of rooms) {
        const list = room.presses, native = room.nativeStages;
        // Native records have no timestamps. Ordinal alignment is only a
        // candidate when every press has one trace in the same visit.
        for (const [i, p] of list.entries()) {
            p.repeats = Math.max(0, p.activations - 1);
            p.nativeStageByOrder = native?.length === list.length ? native[i] : null;
        }
        room.interactions = list.length;
        room.activations = list.reduce((n,p) => n+p.activations, 0);
        room.repeats = list.reduce((n,p) => n+p.repeats, 0);
        room.staleTimeouts = list.filter(p => p.stage === 'prior-visit-inventory').length;
        room.mountedVerified = list.filter(p => p.stage === 'mounted' && p.verified).length;
        room.missingTerminal = list.filter(p => p.stage === null).length;
    }
    return {rooms, orphanStages, nativeWithoutVisit: trace?.filter(t => !t.visit).map(t => t.stage) ?? null};
}

// Both lower floors write CryptDoor*. Only the arrival marker changes
// the active floor. A ray can hit a wall even at a paired door.
function inferno(rows, points) {
    const start = rows.findIndex(r => r.startsWith('@inferno-arrive '));
    if (start < 0) return {arrival: false};
    const pairs = new Set(), walls = new Set();
    const keeperTypes = {inferno: 0, crypt: 0, other: 0, unrecorded: 0};
    let pairedRecords = 0, wallHits = 0, clearRays = 0, otherHits = 0, rejected = 0;
    for (const line of rows.slice(start+1)) {
        if (line.startsWith('@')) break;
        if (!/^CryptDoor(Paired|Crossing)=/.test(line)) continue;
        const pair = /^CryptDoorPaired=(\d+) X=(-?[\d.]+) Y=(-?[\d.]+) Z=(-?[\d.]+)(?: \| ([^|\s]+))?$/.exec(line);
        const ray = /^CryptDoorCrossing=(\d+) \| (.+)$/.exec(line);
        const index = Number((pair ?? ray)?.[1]), expected = points[index];
        if (!expected) { ++rejected; continue; }
        if (pair) {
            if (!expected.every((x,i) => Math.abs(x - Number(pair[i+2])) <= 1)) { ++rejected; continue; }
            const keeper = /^BP_(Inferno|Crypt)ModuleConnector_C_\d+$/.exec(pair[5] ?? '');
            ++keeperTypes[keeper ? keeper[1].toLowerCase() : pair[5] ? 'other' : 'unrecorded'];
            ++pairedRecords;
            pairs.add(index);
        } else if (ray[2] === 'clear') ++clearRays;
        else if (/WallFrame|WallMesh/.test(ray[2])) { ++wallHits; walls.add(index); }
        else ++otherHits;
    }
    return {arrival: true, pairedRecords, pairedPoints: pairs.size, keeperTypes, wallHits, wallPoints: walls.size,
        pairedWallPoints: [...walls].filter(i => pairs.has(i)).length, clearRays, otherHits, rejected,
        playerPassable: null, groundMonsterPassable: null};
}

function transit(rows, journal, {key, generation, digest}) {
    const arrival = list => {
        const at = list.findIndex(r => r.startsWith('@room-arrive '));
        assert(at >= 0);
        const values = new Map();
        for (const line of list.slice(at+1)) {
            if (line.startsWith('@')) break;
            const i = line.indexOf('='), name = line.slice(0,i);
            if (i > 0 && /^(Pawn|Controller|PlayerState|PlanMatch|PlanVisit|PlanGeneration|PlanDigest)$/.test(name)) {
                assert(!values.has(name));
                values.set(name, line.slice(i+1));
            }
        }
        return values;
    };
    const a = arrival(rows), b = arrival(journal);
    assert(b.get('PlanVisit') === '1' && b.get('PlanMatch') === key &&
        b.get('PlanGeneration') === String(generation) && b.get('PlanDigest') === digest);
    assert(['Pawn','Controller','PlayerState'].every(k => a.get(k) && a.get(k) !== 'None' && a.get(k) === b.get(k)));
}

function readReport(name) {
    assert(typeof name === 'string');
    const {dir, cfg, start, end, log} = resolveSession(name);
    const events = panelEvents(log);
    assert(events.every(e => e.time >= start && e.time <= end));
    const rounds = [];
    for (const file of fs.readdirSync(dir).filter(n => /^prepared-source-[1-9]\d{0,9}\.json$/.test(n))) {
        const prep = json(path.join(dir, file)), id = prep.matchId, generation = prep.sourceGeneration;
        assert(Number.isSafeInteger(generation) && file === 'prepared-source-'+generation+'.json' &&
            isDeepStrictEqual(prep.binding, cfg.binding) && /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(id));
        const scoped = path.join(dir, 'round-'+id);
        const base = fs.existsSync(scoped) ? scoped : dir;
        const entry = json(path.join(base, 'entry-request.json'), true) ?? json(path.join(base, 'entry-resume-request.json'), true);
        if (!entry || (base === dir && entry.matchId !== id)) continue;
        const entered = Date.parse(entry.capture.capturedAt), key = hash(id).slice(0,32);
        assert(entry.matchId === id && entry.characterId === prep.characterId && entry.accountId === prep.accountId &&
            entry.capture.matchId === id && isDeepStrictEqual(entry.capture.binding, cfg.binding) && entered >= start && entered < end);
        const scene = json(path.join(dir, 'scene-plan-'+generation+'.json'));
        const check = json(path.join(dir, 'plan-check-'+generation+'.json'));
        const {sha256: digest, ...body} = scene;
        assert(check.matchKey === key && check.planHash === digest && hash(JSON.stringify(body)) === digest);
        rounds.push({base, scene, generation, entered, key, digest});
    }
    rounds.sort((a,b) => a.entered-b.entered);
    assert(new Set(rounds.map(r => r.key)).size === rounds.length);
    assert(events.every(e => !e.key || rounds.some(r => r.key === e.key)));
    return {rounds: rounds.map((r, i) => {
        const stop = rounds[i+1]?.entered ?? end;
        assert(stop > r.entered && events.every(e => e.key !== r.key || (e.time >= r.entered && e.time < stop)));
        const archive = (file, since = r.entered) => {
            const data = read(path.join(r.base, file), true);
            if (!data) return null;
            assert(data.time >= since && data.time <= stop+1000);
            return data.bytes;
        };
        const raw = archive('DNDVisitTrace3744_'+r.key+'.bin');
        const trace = raw && decode(raw);
        assert(!trace || trace.every((t,j) => t.matchKey === r.key && t.generation === String(r.generation) &&
            raw.readBigUInt64LE(j*80) === BigInt(cfg.nativeNonce)));
        const travel = archive('crypt-transit-3744.sav');
        let floor = null;
        if (travel) {
            const rows = decodeSlot(travel);
            transit(rows, decodeSlot(archive('courier-visit-1-journal.sav')), r);
            const slot = archive('DNDInfernoPlan3745.sav', start);
            if (rows.some(row => row.startsWith('@inferno-arrive ')))
                assert(isDeepStrictEqual(decodeSlot(slot), eventsFor(r.scene, r.key, r.generation, 'inferno')));
            floor = inferno(rows, doorEvents(r.scene.floors.inferno).map(line => line.split('|').slice(-3).map(Number)));
        }
        const window = events.filter(e => e.time >= r.entered && e.time < stop);
        return {round: i+1, ...panels(window, r.key, trace), inferno: floor};
    })};
}

// Never forward a path, an assertion's operands or data from the log.
const failure = '3745 review unavailable. Check session name, completed exit, local archive and record bindings.';
function review(name) {
    try { return readReport(name); }
    catch { throw new Error(failure); }
}

module.exports = {review, panelEvents, panels, inferno, transit};
if (require.main === module) {
    try {
        assert(process.argv.length === 3);
        console.log(JSON.stringify(review(process.argv[2]), null, 2));
    } catch {
        console.error(failure);
        process.exitCode = 1;
    }
}

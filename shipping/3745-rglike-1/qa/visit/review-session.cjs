'use strict';

// Readonly review of actual records. Never start or resume a client or server.
const {createHash} = require('node:crypto');
const {isDeepStrictEqual} = require('node:util');
const fs = require('node:fs');
const path = require('node:path');
const {decodeSlot} = require('../../framework/layout/slot.cjs');
const {stages: courierStages} = require('../../runtime/Read-CourierJournal3740.cjs');
const {compareVisits, settlementEvidence} = require('../../framework/evidence/round3744.cjs');
const {decode: decodeTrace} = require('./read-visit-trace.cjs');

const candidate = path.resolve(__dirname, '../..');
const runPattern = /^InventoryRoundtrip-\d{8}-\d{9}$/;
const uuidPattern = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i;
const hash = value => createHash('sha256').update(value).digest('hex');
const keyFor = match => hash(match).slice(0, 32);
const isNumber = value => Number.isSafeInteger(value) && value > 0;
const date = value => typeof value === 'string' ? Date.parse(value) : NaN;
const text = b => b.toString('utf8').replace(/^\uFEFF/, '');

function read(file, warnings, maximum = 16 * 1024 * 1024) {
    try {
        if (!fs.existsSync(file)) return null;
        const before = fs.lstatSync(file);
        if (!before.isFile() || before.size > maximum) throw Error('invalid');
        const data = fs.readFileSync(file);
        const after = fs.statSync(file);
        if (before.size !== after.size || before.mtimeMs !== after.mtimeMs || data.length !== after.size) throw Error('changing');
        return {data, time: after.mtimeMs};
    } catch {
        warnings.push('unavailable:' + path.basename(file));
        return null;
    }
}

function parse(file, warnings) {
    const value = read(file, warnings);
    if (!value) return null;
    try { return JSON.parse(text(value.data)); }
    catch { warnings.push('invalid-json:' + path.basename(file)); return null; }
}

function lines(file, warnings) {
    const value = read(file, warnings, 64 * 1024 * 1024);
    if (!value) return [];
    const result = [];
    for (const line of text(value.data).split(/\r?\n/).filter(Boolean)) {
        try { result.push(JSON.parse(line)); }
        catch { warnings.push('incomplete-line:' + path.basename(file)); }
    }
    return result;
}

function slot(file, warnings) {
    const value = read(file, warnings);
    if (!value) return null;
    try { return {...value, rows: decodeSlot(value.data)}; }
    catch { warnings.push('invalid-slot:' + path.basename(file)); return null; }
}

// The filesystem is evidence, not authority. Do not print arbitrary messages,
// raw identifiers, paths, health, inventory payloads or account details.
const knownReasons = [
    [/previous round still settling/i, 'previous-round-settling'],
    [/start account changed|selection changed|belongs to another selection|start selection changed/i, 'selection-changed'],
    [/one authenticated current selection is required|selected role is outside/i, 'no-current-selection'],
    [/start already admitted|different or stale match is active|still has an active tutorial round|run input is already consumed/i, 'active-round-conflict'],
    [/complete supported selected loadout is required/i, 'selected-loadout-unready'],
    [/start expired|no eligible lobby start|start no longer pending/i, 'start-expired'],
    [/layout worker|layout publication|layout handoff/i, 'layout-publication'],
    [/courier grid was not verified|opened courier inventory was not verified|courier grid dimensions were not verified/i, 'grid-unverified'],
    [/missing a consistent round binding|belongs to a different round|does not match the active round plan/i, 'round-binding'],
    [/different room visit|different visit|does not confirm this journal stage/i, 'receipt-binding'],
    [/conflicting courier journal replay|courier conflict requires/i, 'journal-conflict'],
    [/prior courier room|visit is out of order|already belongs to another visit/i, 'visit-isolation'],
    [/seal|expiration|countdown/i, 'seal-not-confirmed'],
    [/file|savegame|archive/i, 'file-bridge'],
];
function reason(value) {
    if (!value) return null;
    return knownReasons.find(([pattern]) => pattern.test(String(value)))?.[1] ?? 'other-unclassified';
}
const phases = new Set(['lobby-ready', 'start-requested', 'published', 'refused', 'released', 'pipe-error']);
function startEvents(file, warnings) {
    const records = lines(file, warnings).filter(row => row && phases.has(row.event));
    return records.map((row, index) => ({
        event: row.event, observation: index + 1, at: Number.isFinite(date(row.at)) ? new Date(date(row.at)).toISOString() : null,
        ...(isNumber(row.generation) && {generation: row.generation}),
        ...(Number.isSafeInteger(row.after) && row.after >= 0 && {after: row.after}),
        ...(Number.isSafeInteger(row.elapsed) && row.elapsed >= 0 && {elapsedMs:row.elapsed}),
        ...(row.event === 'refused' && {reason: reason(row.reason)}),
    }));
}

function gamePanels(directory, configuration, warnings) {
    const name = typeof configuration?.firewallRun === 'string' ? path.basename(configuration.firewallRun) : '';
    if (!/^FirewallStartup-\d{8}-\d{6}$/.test(name)) return [];
    const record = read(path.join(path.dirname(directory), name, 'game.log'), warnings, 128 * 1024 * 1024);
    if (!record) return [];
    const pattern = /DND_VISIT_PANEL3744 visit=([12]) match=([a-f0-9]{32}) stage=([a-z-]+) permit=(true|false) verified=(true|false)\b/g;
    const allowed = new Set(['interaction', 'mounted', 'awaiting-page', 'activating-page', 'receiver-unavailable',
        'inventory-not-mounted', 'prior-visit-inventory', 'reopen-inventory-changed', 'rendering']);
    return Array.from(text(record.data).matchAll(pattern), ([, visit, key, stage, permit, verified]) => ({
        visit: Number(visit), key, stage: allowed.has(stage) ? stage : 'other', permit: permit === 'true', verified: verified === 'true',
    }));
}

function nativePointer(directory, configuration, warnings) {
    const input = read(path.join(directory, 'native-current-input.bin'), warnings, 65536);
    if (!input) return null;
    const b = input.data;
    if (b.length !== 64 + 608 + 0x9000 || b.readBigUInt64LE(0) !== 0x31303533444e444cn ||
        b.readUInt32LE(16) !== b.length || b.readUInt32LE(20) !== 3053) {
        warnings.push('invalid-native-current-header'); return null;
    }
    const number = Number(b.readBigUInt64LE(24));
    if (!isNumber(number) || number > 0x7fffffff || String(b.readBigUInt64LE(8)) !== String(configuration?.nativeNonce)) {
        warnings.push('foreign-native-current-header'); return null;
    }
    return {generation:number, matchKey:b.subarray(48,64).toString('hex'),
        characterRevision:Number(b.readBigUInt64LE(32)), equipmentRevision:Number(b.readBigUInt64LE(40))};
}

function planPublication(directory, generation, configuration, warnings) {
    const load = stem => parse(path.join(directory, `${stem}-${generation}.json`), warnings);
    const prepared = load('prepared-source');
    if (!prepared || prepared.sourceGeneration !== generation || !uuidPattern.test(prepared.matchId) ||
        !isDeepStrictEqual(prepared.binding, configuration?.binding) || prepared.binding?.runId !== path.basename(directory)) {
        warnings.push('unbound-prepared:' + generation); return null;
    }
    const matchKey = keyFor(prepared.matchId);
    const plan = load('dungeon-plan'), check = load('plan-check'), scene = load('scene-plan');
    let checked = false;
    const floors = [];
    if (plan && check && scene) {
        const {sha256, ...body} = scene;
        checked = plan.generation === generation && plan.matchKey === matchKey && check.matchKey === matchKey &&
            check.planHash === sha256 && hash(JSON.stringify(body)) === sha256 && scene.seed === plan.seed && check.seed === plan.seed;
        for (const name of ['ruins', 'crypt', 'inferno']) {
            if (![plan[name], scene.floors?.[name], check.floors?.[name]].some(Boolean)) continue;
            const a = plan[name], b = scene.floors?.[name], c = check.floors?.[name];
            const matched = Boolean(a && b && c && Array.isArray(a.modules) && Array.isArray(b.modules) &&
                a.modules.length === b.modules.length && isDeepStrictEqual(a.seams, b.seams) && a.modules.every((m, index) =>
                    m.instanceId === b.modules[index].instanceId && isDeepStrictEqual(m.layers, b.modules[index].layers) &&
                    isDeepStrictEqual(m.world, b.modules[index].world)));
            checked &&= matched;
            floors.push({floor:name, matched, cells: Number.isSafeInteger(c?.planned?.cells) ? c.planned.cells : null,
                modules:Array.isArray(a?.modules) ? a.modules.length : null});
        }
        checked &&= floors.some(f => f.floor === 'ruins') && floors.some(f => f.floor === 'crypt');
    }
    if (!checked) warnings.push('plan-check-unverified:' + generation);
    return {prepared, generation, matchKey, plan, check, checked, floors};
}

function sourceConsumed(directory, context, configuration, warnings) {
    for (const name of [`source-consumed-${context.prepared.matchId}.json`, 'source-consumed.json']) {
        const f = read(path.join(directory, name), warnings);
        if (!f) continue;
        let data;
        try { data=JSON.parse(text(f.data)); } catch { warnings.push('invalid-source-consumed'); continue; }
        const s = data.Source;
        if (data.SourceGeneration !== context.generation) continue;
        if (s?.generation !== context.generation || s.status !== 100 ||
            s.characterRevision !== context.prepared.characterRevision || s.equipmentRevision !== context.prepared.equipmentRevision ||
            !isDeepStrictEqual(data.Binding, configuration?.binding)) {
            warnings.push('consumed-source-binding:' + context.generation); continue;
        }
        return {time:f.time};
    }
    return null;
}

function matchReceipt(receipt, context, key = 'matchId') {
    return Boolean(receipt && receipt[key] === context.prepared.matchId &&
        (receipt.characterId === undefined || receipt.characterId === context.prepared.characterId));
}

function reviewAbandon(scoped, context, entryConfirmed, terminal, nonce, warnings) {
    const receipt = parse(path.join(scoped,'abandon-receipt.json'),warnings);
    const release = parse(path.join(scoped,'abandon-release.json'),warnings);
    const permit = read(path.join(scoped,'abandon-permit.bin'),warnings,40)?.data;
    if (!receipt && !release && !permit) return {};
    const {matchKey,generation,check,plan,prepared} = context;
    const marker = slot(path.join(scoped,'abandon-transition.sav'),warnings);
    const valid = entryConfirmed && context.checked && matchReceipt(receipt,context) &&
        receipt.state === 'aborted' && receipt.outcome === 'abandon' && receipt.characterUnchanged === true &&
        receipt.matchKey === matchKey && receipt.generation === generation && receipt.planHash === check.planHash &&
        isDeepStrictEqual(marker?.rows,['DND3745.Abandon.1',matchKey,String(generation),check.planHash,'level-transition']);
    if (!valid || terminal) {
        warnings.push(terminal ? 'abandon-terminal-conflict' : 'unverified-abandon-receipt');
        return {};
    }
    const released = release?.releasedMatchId === prepared.matchId && release.sourceGeneration === generation &&
        permit?.length === 40 && permit.toString('latin1',0,8) === 'DNDQUIT1' &&
        String(permit.readBigUInt64LE(8)) === String(nonce) && String(plan.nonce) === String(nonce) &&
        permit.readBigUInt64LE(16) === BigInt(generation) && permit.subarray(24).toString('hex') === matchKey;
    if (!released) warnings.push('unverified-abandon-release');
    return {abandonCommitted:true,abandonReleased:released};
}

function fields(rows, stage, last = false) {
    const index = last ? rows.findLastIndex(row => row.startsWith(stage + ' ')) : rows.findIndex(row => row.startsWith(stage + ' '));
    if (index < 0) return null;
    const result = new Map();
    for (const row of rows.slice(index + 1)) {
        if (row.startsWith('@')) break;
        const split = row.indexOf('=');
        if (split > 0) result.set(row.slice(0, split), row.slice(split + 1));
    }
    return {map:result, clock:Number(rows[index].split(' ')[1])};
}

function journalBinding(value, context, visit, begin, end) {
    if (!value || !Number.isFinite(begin) || value.time < begin - 1000 || value.time > end + 1000) return null;
    const arrival = fields(value.rows, '@room-arrive');
    if (!arrival || !Number.isFinite(arrival.clock)) return null;
    const expected = new Map([['PlanMatch',context.matchKey],['PlanGeneration',String(context.generation)],
        ['PlanDigest',context.check?.planHash],['PlanVisit',String(visit)]]);
    const boundRows = value.rows.filter(row => /^Plan(?:Match|Generation|Digest|Visit)=/.test(row));
    if (boundRows.length) {
        const stages = [];
        for (const row of value.rows) {
            if (row.startsWith('@')) stages.push([]);
            else if (/^Plan(?:Match|Generation|Digest|Visit)=/.test(row)) {
                if (!stages.length) return null;
                stages.at(-1).push(row);
            }
        }
        if (!context.checked || stages.some(tags => tags.length !== expected.size ||
            [...expected].some(([name,target])=>!tags.includes(name+'='+target)))) return null;
        return 'plan-bound';
    }
    return context.checked && !context.plan.inferno ? 'legacy-round-archive' : null;
}

function matchesJournal(rows, receipt) {
    let events;
    try { events = courierStages(rows); } catch { return false; }
    const last = events.at(-1), expired = last.kind === 'room-expired', aborted = last.kind === 'room-abort';
    if (receipt.sealed !== (expired || aborted) || receipt.aborted !== aborted) return false;
    // The reader treats opens as interactions, skips partial transfer frames
    // and may discard an incomplete expiration followed by an abort.
    const maximum = events.filter(event => event.kind !== 'room-open').length - 1;
    const minimum = maximum - events.filter(event => event.kind === 'room-inventory' ||
        (aborted && event.kind === 'room-expired')).length;
    if (!Number.isSafeInteger(receipt.revision) || receipt.revision < minimum || receipt.revision > maximum) return false;
    if (receipt.sealed && (!isNumber(receipt.sealedAt) || !Array.isArray(receipt.courier))) return false;
    if (aborted && receipt.courier.length) return false;
    if (expired && !events.some(event => event.kind === 'room-open')) return receipt.courier.length === 0;
    if (expired) {
        if (!receipt.nativeInventoryKey || !receipt.receiverKey || receipt.pendingInventory !== false ||
            last.fields.get('CargoBox') !== receipt.nativeInventoryKey ||
            last.fields.get('CargoActor') !== receipt.receiverKey ||
            events.some(event => event.kind === 'room-open' && event.fields.get('OpenedCourier') !== receipt.receiverKey)) return false;
    }
    return true;
}

function traceRecords(directory, scoped, context, warnings, currentProfile) {
    const filename = `DNDVisitTrace3744_${context.matchKey}.bin`;
    for (const base of [scoped, path.join(directory,'profile-at-exit'), directory,currentProfile].filter(Boolean)) {
        const record = read(path.join(base, filename), warnings, 4 * 1024 * 1024);
        if (!record) continue;
        try {
            const decoded = decodeTrace(record.data);
            if (decoded.some(row => row.matchKey !== context.matchKey || Number(row.generation) !== context.generation)) {
                warnings.push('foreign-native-trace'); continue;
            }
            return decoded.map(({visit,stage,registeredBoxes,active,wanted,previous}) => ({visit,stage,registeredBoxes,active,wanted,previous}));
        } catch { warnings.push('invalid-native-trace'); }
    }
    return [];
}

function visitReport(directory, scoped, context, begin, end, panels, warnings, currentProfile) {
    const traces = traceRecords(directory, scoped, context, warnings,currentProfile), receipts = new Map(), journals = [];
    const visits = [1, 2].map(visit => {
        const prefix = path.join(scoped, `courier-visit-${visit}-`);
        const status = parse(prefix + 'status.json', warnings);
        const statusBound = matchReceipt(status, context, 'MatchId') && status.RoomVisit === visit;
        // A pending file is promoted by rename on success, so its presence
        // overrides the old archive even if the source timestamp regressed.
        // A recovered file preserves its original mtime. A successful status
        // naming that exact archive supersedes even a newer rejected snapshot.
        let record = null, binding = null, journal = 'unavailable';
        for (const name of ['journal','pending','rejected']) {
            const source = slot(prefix + name + '.sav', warnings);
            if (!source) continue;
            const bound = journalBinding(source, context, visit, begin, end);
            if (!bound) { warnings.push('foreign-or-unbound-journal:' + visit); continue; }
            if (record && name === 'rejected' && (journal === 'pending' || source.time < record.time ||
                (statusBound && !status.Error && !status.Blocked && String(status.JournalSHA256).toLowerCase() === hash(record.data)) ||
                (source.time === record.time && journal === 'archived' && source.data.equals(record.data)))) continue;
            record = source;
            binding = bound;
            journal = name === 'journal' ? 'archived' : name;
        }
        const rows = record?.rows ?? [];
        const arrival = fields(rows, '@room-arrive');
        const expiry = fields(rows, '@room-expired', true);
        const receipt = parse(prefix + 'receipt.json', warnings);
        const receiptBound = matchReceipt(receipt, context) && receipt.roomVisit === visit &&
            receipt.characterId === context.prepared.characterId;
        if (receipt && !receiptBound) warnings.push('foreign-visit-receipt:' + visit);
        if (status && !statusBound) warnings.push('foreign-visit-status:' + visit);
        if (receiptBound) receipts.set(visit, receipt);
        if (record) journals.push({visit, record, arrival, binding});
        const gridVerified = Boolean(expiry && expiry.map.get('CargoInventoryId') === '40' && expiry.map.get('CargoWidth') === '6' &&
            expiry.map.get('CargoHeight') === '5' && expiry.map.get('CargoBox') && expiry.map.get('CargoBox') !== 'None');
        const timing = arrival && expiry ? expiry.clock - arrival.clock : NaN;
        const saveName = `DNDCourierSeal3744Visit${visit}.sav`;
        const sealSlot = slot(path.join(scoped, saveName), warnings) ?? slot(path.join(directory,'profile-at-exit',saveName),warnings) ??
            (currentProfile && slot(path.join(currentProfile,saveName),warnings));
        const markerBound = sealSlot?.rows.length === 5 && isDeepStrictEqual(sealSlot.rows,
            ['DNDSEAL3744.1',context.matchKey,String(context.generation),context.check?.planHash,String(visit)]);
        const stageMatches = receiptBound && record ? journal === 'archived' && matchesJournal(rows, receipt) &&
            (!statusBound || (!status.Blocked && !status.Error && status.Sealed === receipt.sealed &&
                (status.JournalSHA256 === undefined || String(status.JournalSHA256).toLowerCase() === hash(record.data)))) : null;
        const sealed = stageMatches === null ? null : stageMatches && receipt.sealed === true && receipt.aborted === false;
        if (stageMatches === false) warnings.push('receipt-stage-conflict:' + visit);
        const panel = panels.filter(row => row.key === context.matchKey && row.visit === visit)
            .map(({stage, permit, verified}) => ({stage, permit, verified}));
        const native = traces.filter(row => row.visit === visit).map(({visit:_, ...row}) => row);
        return {visit, journal, binding,
            arrival:arrival !== null, expiration:expiry !== null, elapsedSeconds:Number.isFinite(timing) ? Number(timing.toFixed(3)) : null,
            opens:rows.filter(row => row.startsWith('@room-open ')).length, gridVerified,
            receipt:receiptBound ? receipt.sealed ? 'sealed' : 'pending' : 'unavailable',
            sealed,
            sealMarker:markerBound ? 'matching' : sealSlot ? 'foreign-or-invalid' : 'unavailable',
            receiptStageMatches:stageMatches,
            pendingInventory:receiptBound ? receipt.pendingInventory === true : null,
            sealedSlots:sealed && Array.isArray(receipt.courier) ? receipt.courier.length : null,
            error:statusBound ? reason(status.Error) : null, panel, native};
    });
    return {visits, receipts, journals, isolation:compareVisits(receipts, visits), unclassifiedNative:traces.filter(row => row.visit === 0).map(({stage}) => stage)};
}

function sceneReport(directory, scoped, context, begin, end, journals, isLast, warnings,currentProfile) {
    const registry = lines(path.join(scoped, 'crypt-monster-registry.jsonl'), warnings);
    const milestones = new Set(registry.flatMap(row => row.status === 'same_round_registry' &&
        row.matchId === context.prepared.matchId && date(row.saveModifiedUtc) >= begin - 1000 && date(row.saveModifiedUtc) <= end + 1000 &&
        Array.isArray(row.milestones) ? row.milestones : []));
    const archived = slot(path.join(scoped, 'crypt-transit-3744.sav'), warnings);
    const proof = journals.find(journal => journal.visit === 1 && journal.arrival)?.arrival;
    const identityFields = ['Pawn','Controller','PlayerState'];
    const conflicts = rows => proof && ['@ruins-leave','@room-arrive'].some(stage => {
        const group = fields(rows, stage);
        return group && identityFields.some(name => proof.map.has(name) && group.map.has(name) &&
            group.map.get(name) !== proof.map.get(name));
    });
    let capture = archived && archived.time >= begin - 1000 && archived.time <= end + 1000 ? archived : null;
    if (capture && conflicts(capture.rows)) {
        warnings.push('foreign-transit-player');
        capture = null;
    }
    // A live/incomplete round can leave only profile-at-exit. Bind its unkeyed
    // transit record to the current plan and observed original player identity.
    let transit = capture;
    let binding = capture ? 'round-archive' : null;
    if (!capture && isLast) {
        for(const folder of [path.join(directory, 'profile-at-exit'),currentProfile].filter(Boolean)) {
            const planSlot = slot(path.join(folder, 'DNDRoundPlan3744.sav'), warnings);
            const profile = slot(path.join(folder, 'DNDCryptTransit3728.sav'), warnings);
            const identity = profile && (fields(profile.rows, '@room-arrive') ?? fields(profile.rows, '@ruins-leave'));
            if (profile && profile.time >= begin - 1000 && profile.time <= end + 1000 &&
                planSlot?.rows[1] === context.matchKey && planSlot.rows[2] === String(context.generation) &&
                planSlot.rows[3] === context.check?.planHash && proof && identity && milestones.has('CryptArrival') &&
                !conflicts(profile.rows) && identityFields.every(name => proof.map.get(name) && proof.map.get(name) !== 'None' &&
                    proof.map.get(name) === identity.map.get(name))) {
                transit = profile; binding = folder===currentProfile ? 'current-profile-plan-and-player' : 'profile-plan-and-player';
                break;
            } else if (profile) warnings.push('unbound-profile-transit');
        }
    }
    const rows = transit?.rows ?? [];
    const has = prefix => rows.some(row => row.startsWith(prefix));
    const stage = key => has('@' + key + ' ') || null;
    const arrival = fields(rows, '@room-arrive'), leave = fields(rows, '@room-leave');
    const elapsed = arrival && leave ? leave.clock - arrival.clock : NaN;
    return {binding, ruinsDeparture:stage('ruins-leave'), firstWindow:stage('room-arrive') || milestones.has('RuinsTransit') || null,
        firstRoomStable:stage('room-stable') || milestones.has('RuinsTransit') || null,
        firstRoomSeconds:Number.isFinite(elapsed) && elapsed >= 0 ? Number(elapsed.toFixed(3)) : null,
        cryptArrival:stage('crypt-arrive') || milestones.has('CryptArrival') || null,
        cryptDownContact:has('CryptDownStairTouched=') || has('CryptRedPortalContact=') || null,
        secondWindowRequested:has('CryptTransitRequested=') || null,
        secondRoomArrival:has('CryptTransitLanded=') || journals.some(j => j.visit === 2) || null,
        secondSceneSeal:has('CryptTransitSealed=') || null,
        thirdWindowReady:stage('inferno-window-ready') || milestones.has('InfernoWindowReady') || null,
        infernoArrival:stage('inferno-arrive') || milestones.has('InfernoArrival') || null,
        spawnExhausted:stage('crypt-spawn-exhausted'), transitAborted:has('CryptTransitAborted=') || null};
}

function windowSlots(directory, context, warnings,currentProfile,scoped) {
    const folders = [scoped,path.join(directory,'profile-at-exit'),currentProfile].filter(Boolean);
    const check = (filename, expectedSchema) => {
        for (const folder of folders) {
            const value = slot(path.join(folder,filename),warnings);
            if (!value) continue;
            const [schema,key,generation,digest] = value.rows;
            if (schema === expectedSchema && key === context.matchKey &&
                generation === String(context.generation) && digest === context.check?.planHash) return 'matching';
        }
        return 'unavailable-or-foreign';
    };
    return {initial:check('DNDRoundPlan3744.sav','DND3744.3'),
        inferno:context.plan?.inferno ? check('DNDInfernoPlan3745.sav','DND3745.I') : 'not-planned'};
}

function databaseReport(db, context, receipts, final, death, warnings, abandon) {
    if (!db) return {status:'not-checked'};
    try {
        const match = db.prepare('SELECT state,character_id FROM matches WHERE id=?').get(context.prepared.matchId);
        if (!match) return {status:'no-matching-round'};
        if (match.character_id !== context.prepared.characterId) return {status:'conflict', reason:'owner-mismatch'};
        const summary = settlementEvidence(db, context.prepared.matchId);
        const table = name => Boolean(db.prepare("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?").get(name));
        const tickets = table('courier_visit_tickets') ? db.prepare(`
            SELECT t.visit,e.native_id,e.claimed_id,e.payload FROM courier_visit_tickets t
            JOIN express_items e ON e.ticket=t.ticket AND e.match_id=t.match_id
            WHERE t.match_id=?`).all(context.prepared.matchId) : [];
        const claims = tickets.map(t=>t.claimed_id).filter(id=>id!=null);
        const expectedVisits = [];
        const databaseVisits = table('courier_room_visits') ? db.prepare('SELECT visit,deadline,sealed_at,inventory FROM courier_room_visits WHERE match_id=? ORDER BY visit')
            .all(context.prepared.matchId).map(row => {
                const inventory = JSON.parse(row.inventory);
                const receipt = receipts.get(row.visit);
                const sealed = row.sealed_at !== null, aborted = inventory.aborted === true;
                const itemCount = Array.isArray(inventory.courier) ? inventory.courier.length : null;
                expectedVisits.push({roomVisit:row.visit,deadline:row.deadline,sealedAt:row.sealed_at,aborted,itemCount});
                // Both the stored inventory and the server's room view use
                // state.courier. Compare the actual slots, IDs and stacks.
                const matches = receipt ? receipt.sealed === sealed && receipt.deadline === row.deadline && receipt.sealedAt === row.sealed_at &&
                    receipt.aborted === aborted && receipt.nativeInventoryKey === inventory.nativeInventoryKey &&
                    receipt.inventoryKey === inventory.opening?.inventoryKey && receipt.receiverKey === inventory.opening?.receiverKey &&
                    receipt.pendingInventory === !inventory.nativeInventoryKey && Array.isArray(inventory.journal) &&
                    receipt.revision === Math.max(0,inventory.journal.length-1) &&
                    itemCount !== null && isDeepStrictEqual(receipt.courier,inventory.courier) : null;
                const assigned = tickets.filter(t=>t.visit===row.visit);
                const ticketsMatch = match.state === 'extracted' ? assigned.length === itemCount &&
                    assigned.every(t=>inventory.courier.some(parcel=>parcel.item.id === t.native_id &&
                        isDeepStrictEqual(parcel.item.payload,JSON.parse(t.payload)))) : assigned.length === 0;
                return {visit:row.visit, sealed, aborted, itemCount, receiptMatches:matches,
                    tickets:assigned.length, claimed:assigned.filter(t=>t.claimed_id!=null).length, ticketsMatch};
            }) : [];
        const committed = summary.settlements === 1 ? JSON.parse(db.prepare('SELECT receipt FROM settlements WHERE match_id=?')
            .get(context.prepared.matchId).receipt) : null;
        const visitsMatch = receipt => isDeepStrictEqual(receipt?.courierVisits ?? [], expectedVisits);
        const finalMatches = final ? match.state === 'extracted' && visitsMatch(final) : null;
        const receiptMismatch = databaseVisits.some(visit => visit.receiptMatches === false) ||
            [...receipts.keys()].some(visit => !databaseVisits.some(row => row.visit === visit));
        const conflict = summary.status === 'conflict' || receiptMismatch || finalMatches === false ||
            ((death || abandon) && match.state !== 'aborted') || (committed && !visitsMatch(committed)) ||
            databaseVisits.some(v=>!v.ticketsMatch) || new Set(claims).size !== claims.length;
        if (conflict) warnings.push('database-evidence-conflict');
        return {...summary, status:conflict ? 'conflict' : summary.status,
            visits:databaseVisits, finalMatches, deathMatches:death ? match.state === 'aborted' : null};
    } catch { warnings.push('database-read-failed'); return {status:'unavailable'}; }
}

function review(directory, {db = null} = {}) {
    const root = path.resolve(directory);
    if (!runPattern.test(path.basename(root)) || !fs.lstatSync(root).isDirectory()) throw Error('Expected a local InventoryRoundtrip run directory');
    const warnings = [], configuration = parse(path.join(root, 'controller-configuration.json'), warnings);
    const names = fs.readdirSync(root);
    const controller = parse(path.join(root,'inventory-controller-status.json'), warnings);
    const complete = /^(?:stopped|closed|finished|client_exited)/i.test(controller?.Phase ?? '');
    const end = complete && Number.isFinite(date(controller.Utc)) ? date(controller.Utc) : Date.now();
    const startFile = path.join(root, 'start-events.jsonl');
    const starts = startEvents(startFile, warnings), panels = gamePanels(root, configuration, warnings);
    const pointer = nativePointer(root, configuration, warnings);
    const generations = names.flatMap(name => /^prepared-source-(\d+)\.json$/.test(name) ? [Number(name.match(/\d+/)[0])] : [])
        .filter(isNumber).sort((a,b) => a-b);
    const contexts = generations.map(number => planPublication(root,number,configuration,warnings)).filter(Boolean);
    const consumed = new Map(contexts.map(c => [c.generation,sourceConsumed(root,c,configuration,warnings)]));
    const published = new Set(starts.filter(row=>row.event === 'published').map(row=>row.generation));
    const planned = contexts.map(context => {
        const {generation,matchKey,checked,floors,prepared} = context;
        const status = consumed.get(generation) ? 'consumed' : published.has(generation) ||
            (pointer?.generation === generation && pointer.matchKey === matchKey && pointer.characterRevision === prepared.characterRevision &&
                pointer.equipmentRevision === prepared.equipmentRevision) ? 'published' : 'no-publication-proof';
        return {generation,matchKey,status,planCheck:checked ? 'verified' : 'unverified',floors};
    });
    for (const n of published) if (!contexts.some(c=>c.generation===n)) warnings.push('published-generation-without-prepared:' + n);
    const admitted = contexts.filter(context => consumed.get(context.generation));
    // Only the private candidate's own runs may fall back to its current
    // profile. Historical paths use their original immutable archives.
    const currentProfile = path.dirname(root) === path.join(candidate,'runtime/runs') ?
        path.join(candidate,'runtime/lower-floor-3744/client-profile/Saved/SaveGames') : null;
    const rounds = admitted.map((context,index) => {
        const ownWarnings = [], scope = path.join(root, 'round-' + context.prepared.matchId);
        const scoped = fs.existsSync(scope) && fs.lstatSync(scope).isDirectory() ? scope : root;
        const entry = parse(path.join(scoped,'entry-request.json'),ownWarnings) ?? parse(path.join(scoped,'entry-resume-request.json'),ownWarnings);
        const validEntry = matchReceipt(entry,context) && entry.capture?.matchId === context.prepared.matchId &&
            isDeepStrictEqual(entry.capture?.binding,context.prepared.binding);
        const receipt = parse(path.join(scoped,'entry-receipt.json'),ownWarnings);
        const entryConfirmed = validEntry && matchReceipt(receipt,context,'id') && receipt.state === 'entered';
        const begin = validEntry ? date(entry.capture.capturedAt) : NaN;
        const stop = index + 1 < admitted.length ? consumed.get(admitted[index+1].generation).time : end;
        const delivery = visitReport(root,scoped,context,begin,stop,panels,ownWarnings,currentProfile);
        const scenes = sceneReport(root,scoped,context,begin,stop,delivery.journals,index===admitted.length-1,ownWarnings,currentProfile);
        const finalReceipt = parse(path.join(scoped,'final-receipt.json'),ownWarnings);
        const finalRequest = parse(path.join(scoped,'final-request.json'),ownWarnings);
        const final = matchReceipt(finalReceipt,context) && matchReceipt(finalRequest,context) &&
            finalRequest.capture?.matchId === context.prepared.matchId && finalRequest.capture?.phase === 'final' &&
            isDeepStrictEqual(finalRequest.capture?.binding,context.prepared.binding) ? finalReceipt : null;
        const deathReceipt = parse(path.join(scoped,'death-receipt.json'),ownWarnings);
        const death = matchReceipt(deathReceipt,context) && deathReceipt.outcome === 'death' && deathReceipt.state === 'aborted' &&
            deathReceipt.matchKey === context.matchKey && deathReceipt.generation === context.generation && deathReceipt.planHash === context.check?.planHash;
        const escape = parse(path.join(scoped,'escape-call-observation.json'),ownWarnings);
        const nativeExit = escape?.status === 'native_edge_returned' && Number(escape.accepted) > 0 && Number(escape.completed) > 0;
        const cleanup = lines(path.join(root,'match-cleanup.json'),ownWarnings).find(row => matchReceipt(row,context));
        if (finalReceipt && !final || deathReceipt && !death) ownWarnings.push('foreign-outcome-receipt');
        const abandoned = reviewAbandon(scoped,context,entryConfirmed,!!(finalReceipt || finalRequest || deathReceipt || nativeExit ||
            fs.existsSync(path.join(scoped,'death-request.json')) || fs.existsSync(path.join(scoped,'final-native.json'))),
            configuration?.nativeNonce,ownWarnings);
        const settlement = databaseReport(db,context,delivery.receipts,final,death,ownWarnings,abandoned.abandonCommitted);
        return {generation:context.generation,matchKey:context.matchKey,entry:entryConfirmed?'confirmed':validEntry?'pending':'unavailable',
            plannedFloorCount:context.floors.length, windows:windowSlots(root,context,ownWarnings,currentProfile,scoped), scenes,
            visits:delivery.visits, visitIsolation:delivery.isolation, unclassifiedNative:delivery.unclassifiedNative,
            outcome:{nativeExit, extractionCommitted:!!final, deathCommitted:!!death, ...abandoned,
                characterUnchanged:death ? deathReceipt.characterUnchanged === true : abandoned.abandonCommitted ? true : null,
                cleanup:['prepared','entered','extracted','aborted'].includes(cleanup?.state) ? cleanup.state : null},
            settlement,warnings:ownWarnings};
    });
    return {runId:path.basename(root), controller:typeof controller?.Phase === 'string' && /^[a-z_]{1,120}$/.test(controller.Phase) ? controller.Phase : null,
        startObservations:starts, startCounts:{requests:starts.filter(r=>r.event==='start-requested').length,
            published:starts.filter(r=>r.event==='published').length, refused:starts.filter(r=>r.event==='refused').length,
            distinctPublishedGenerations:published.size}, startEvidencePresent:fs.existsSync(startFile), publications:planned, rounds, warnings};
}

function latest() {
    const runs = path.join(candidate,'runtime/runs');
    const name = fs.readdirSync(runs).filter(name=>runPattern.test(name) &&
        fs.existsSync(path.join(runs,name,'controller-configuration.json'))).sort().at(-1);
    if (!name) throw Error('No candidate run available');
    return path.join(runs,name);
}

function readDatabase(file) {
    if (!file || !fs.existsSync(file)) return null;
    const db = new (require('node:sqlite').DatabaseSync)(file,{readOnly:true});
    try { db.exec('PRAGMA query_only=ON; BEGIN'); return db; }
    catch (error) { db.close(); throw error; }
}

if (require.main === module) {
    let db;
    try {
        const args=process.argv.slice(2), selection=args[0] && !args[0].startsWith('--') ? args.shift() : 'latest';
        const directory=selection==='latest' ? latest() : runPattern.test(selection) ? path.join(candidate,'runtime/runs',selection) : path.resolve(selection);
        let database=path.resolve(directory,'../../lower-floor-3744/backend/data/local.sqlite');
        if (args.length===1 && args[0]==='--no-db') database=null;
        else if (args.length===2 && args[0]==='--db') database=path.resolve(args[1]);
        else if (args.length) throw Error('Usage: review-session.cjs [latest|run-directory] [--no-db|--db database-file]');
        let dbUnavailable=false;
        try { db=readDatabase(database); } catch { dbUnavailable=true; }
        const report=review(directory,{db});
        if(dbUnavailable)report.warnings.push('database-open-failed');
        console.log(JSON.stringify({...report, database:db?'read-only':'unavailable-or-skipped'},null,2));
    } catch {
        console.error('Session review failed: use an existing InventoryRoundtrip directory and accessible readonly database.');
        process.exitCode=1;
    } finally { db?.close(); }
}
module.exports={review,readDatabase};

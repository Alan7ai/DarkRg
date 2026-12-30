'use strict';

const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {bytes, directory, has, json, ticks, ownedEvidence} = require('./evidence.cjs');
const {record} = require('../../../backend/src/app/tutorial-live-input.cjs');
const {verifyRglLayout} = require('../../ruins/layout.cjs');
const {format} = require('../../core/plan.cjs');
const terminal = require('./terminal.cjs');
const {requireBarbarian, starterItemsFromSnapshot} = require('../../entry/barbarian-entry.cjs');
const {envelope} = require('../../../tools/Build-TutorialInventoryEnvelope3744.cjs');
const nativeCapture = require('../../../runtime/lower-floor-3744/backend/src/store/match-inventory-capture.cjs');

const guid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
const digest = /^[0-9a-f]{64}$/;
const pawnPointer = /^0x[1-9a-f][0-9a-f]{0,15}$/;
const matchKeyFor = matchId => createHash('sha256').update(matchId).digest('hex').slice(0, 32);
const evidenceNames = [
    'entry-native.json', 'entry-possession-proof.json', 'entry-request.json', 'entry-resume-request.json',
    'entry-receipt.json', 'final-native.json', 'final-request.json', 'rglike-terminal.json', 'final-receipt.json',
    'death-native.json', 'death-request.json', 'death-receipt.json', 'abandon-evidence.json', 'abandon-transition.sav',
    'abandon-request.json', 'abandon-receipt.json',
    'escape-call-observation.json', 'native-capture-rejected.json',
];

function identityFits(value, owner) {
    return value?.accountId === owner.accountId && value?.characterId === owner.characterId && value?.matchId === owner.matchId;
}

function publication(session, owner, snapshot, match, binding) {
    const matchKey = matchKeyFor(owner.matchId);
    const gear = snapshot.rglike.gear;
    if (!gear) {
        assert(match.state === 'prepared' && !snapshot.inventoryEntryCapture, 'Admitted Roguelike is missing its database plan identity');
        const files = fs.readdirSync(session).filter(name => /^prepared-source-[1-9]\d{0,9}\.json$/.test(name));
        assert(files.length <= 4096, 'Too many round publications to confirm the unpublished lease');
        for (const name of files) {
            assert(json(session, name)?.matchId !== owner.matchId, 'Roguelike publication has no database plan identity');
        }
        return null;
    }
    const generation = gear.generation;
    assert([1, 2, format.version].includes(gear.version) && gear.matchKey === matchKey && digest.test(gear.planDigest) &&
        Number.isSafeInteger(generation) && generation > 0 && generation <= 0x7fffffff,
    'Invalid database plan identity');
    const prepared = json(session, `prepared-source-${generation}.json`);
    if (!prepared) {
        assert(match.state === 'prepared', 'Admitted Roguelike has no matching source publication');
        return null;
    }
    assert(identityFits(prepared, owner) && prepared.version === 1 && prepared.roundMode === 'rglike' &&
        prepared.sourceGeneration === generation && prepared.characterRevision === match.entry_revision &&
        Number.isSafeInteger(prepared.equipmentRevision) && prepared.equipmentRevision >= 0 &&
        prepared.rglike?.version === snapshot.rglike.version && prepared.rglike.runId === binding.runId,
    'Prepared source differs from the database match, role or revision');
    assert.deepEqual(nativeCapture.binding(prepared.binding), binding, 'Prepared source belongs to another process');
    requireBarbarian(prepared.classId);
    const identity = {matchKey, generation, planDigest: gear.planDigest};
    if (gear.version === format.version) {
        assert(digest.test(gear.deckDigest), 'Invalid database deck digest');
        Object.assign(identity, {deckMagic: format.magic, deckDigest: gear.deckDigest});
    }
    assert.deepEqual(prepared.rglikePlan, identity, 'Published source has a different plan identity');
    const starterItems = starterItemsFromSnapshot(snapshot.rglike);
    assert.deepEqual(starterItemsFromSnapshot(prepared.rglike), starterItems, 'Prepared source has a different starter binding');
    assert.deepEqual(prepared.items, starterItems, 'Prepared source has a different entry loadout');
    const plan = json(session, `dungeon-plan-${generation}.json`);
    const check = json(session, `plan-check-${generation}.json`);
    const nonce = BigInt('0x' + binding.nonce.slice(0, 16));
    assert(plan?.generation === generation && plan.matchKey === matchKey && plan.nonce === nonce.toString() &&
        check?.matchKey === matchKey && check.planHash === gear.planDigest && check.seed === plan.seed,
    'Published dungeon plan differs from the database identity');
    const layout = bytes(session, `layout-source-${generation}.bin`, 256)?.content;
    assert(layout?.length === 256 && layout.toString('ascii', 0, 8) === 'DLRGL001' &&
        layout.readBigUInt64LE(8) === nonce && layout.readBigUInt64LE(16) === BigInt(generation) &&
        layout.subarray(24, 40).toString('hex') === matchKey && layout.readBigUInt64LE(40).toString() === plan.seed,
    'Native opening layout differs from the bound Roguelike plan');
    const scene = json(session, `scene-plan-${generation}.json`);
    assert(scene?.sha256 === gear.planDigest && scene.seed === plan.seed, 'Published scene and opening plan disagree');
    verifyRglLayout(layout, record(prepared, nonce.toString(), generation), {...plan, roundMode: 'rglike'});
    return {prepared, plan, check, starterItems, gearVersion: gear.version};
}

function consumption(session, match, snapshot, source, binding) {
    const current = json(session, 'source-consumed.json');
    const archived = json(session, `source-consumed-${match.id}.json`);
    const generation = source?.prepared.sourceGeneration ?? snapshot.rglike.gear?.generation;
    for (const marker of [current, archived].filter(Boolean)) {
        assert(Number.isSafeInteger(marker.SourceGeneration) && marker.SourceGeneration > 0 &&
            marker.SourceGeneration === marker.Source?.generation && marker.Source.status === 100,
        'Native consumption has conflicting generations or status');
        assert.deepEqual(nativeCapture.binding(marker.Binding), binding, 'Native consumption belongs to another process');
    }
    // For an unfinished lease, current can describe a different round that
    // the same old controller moved on to. A bound archive is unambiguous.
    const matches = current && current.SourceGeneration === generation;
    if (current && !matches) {
        const other = json(session, `prepared-source-${current.SourceGeneration}.json`);
        assert(guid.test(other?.matchId) && other.matchId !== match.id &&
            other.sourceGeneration === current.SourceGeneration &&
            other.characterRevision === current.Source.characterRevision &&
            other.equipmentRevision === current.Source.equipmentRevision,
        'Native consumption does not identify a different prepared round');
        assert.deepEqual(nativeCapture.binding(other.binding), binding, 'Other native consumption belongs to another process');
    }
    assert(!(archived && matches), 'Two native consumption markers claim the same round');
    const readback = archived ?? (matches ? current : null);
    if (!readback) return false;
    assert(source && readback.SourceGeneration === generation && readback.Source?.generation === generation &&
        readback.Source.status === 100 && readback.Source.characterRevision === source.prepared.characterRevision &&
        readback.Source.equipmentRevision === source.prepared.equipmentRevision,
    'Native consumption does not match the prepared generation and revisions');
    return true;
}

function evidenceRound(session, matchId) {
    const dedicated = directory(path.join(session, `round-${matchId}`), true);
    const rootRecords = ['prepared.json', 'entry-request.json', 'entry-resume-request.json', 'entry-receipt.json'];
    const rootIds = rootRecords.map(name => {
        const record = json(session, name);
        return record?.matchId ?? record?.id;
    }).filter(Boolean);
    const atRoot = rootIds.includes(matchId);
    assert(!atRoot || !rootIds.some(id => id !== matchId), 'Session root evidence mixes different rounds');
    assert(!(atRoot && dedicated), 'Two evidence directories claim the same round');
    if (atRoot) return session;
    if (dedicated) return dedicated;
    if (!rootIds.length) {
        assert(!evidenceNames.some(name => has(session, name)), 'Unbound evidence at the session root');
    }
    return null;
}

function verifyNative(record, phase, processStartedAt) {
    const count = record?.items?.length;
    assert(record?.status === 'complete_owned_native_snapshot' && record.phase === phase &&
        record.sequence === (phase === 'entry' ? 1 : 2) && record.nativeSequence === 2 &&
        record.complete === true && record.nativeStatus === 100 && record.characterBindingVerified === true &&
        (phase === 'entry' || record.controlledPawnVerified === true) && pawnPointer.test(record.pawn) &&
        pawnPointer.test(record.world) && pawnPointer.test(record.gameMode) && pawnPointer.test(record.accountSession) &&
        record.worldKey === `${record.world.slice(2)}:${record.gameMode.slice(2)}` &&
        record.playerKey?.split(':').at(-1) === record.pawn.slice(2) &&
        Date.parse(record.capturedAt) >= processStartedAt &&
        Array.isArray(record.items) && count <= (phase === 'entry' ? 64 : 70) &&
        record.bagCount <= 50 && record.equipCount <= (phase === 'entry' ? 64 : 20),
    `Incomplete or unbound native ${phase} capture`);
    assert.equal(new Set(record.items.map(item => item.id)).size, count, `Duplicate native item in ${phase} capture`);
}

function entry(context, snapshot, owner) {
    const {config, prepared, round, starterItems} = context;
    const native = json(round, 'entry-native.json');
    const processStartedAt = Date.parse(prepared.binding.clientStartUtc);
    verifyNative(native, 'entry', processStartedAt);
    const possession = json(round, 'entry-possession-proof.json');
    assert(possession?.Mode === 'observe_only' && possession.ProcessId === prepared.binding.clientPid &&
        ticks(possession.ProcessStartUtc) === ticks(prepared.binding.clientStartUtc) &&
        typeof possession.ClientSHA256 === 'string' && possession.ClientSHA256.toLowerCase() === context.sha256 &&
        typeof possession.Pawn === 'string' && pawnPointer.test(possession.Pawn.toLowerCase()) &&
        BigInt(possession.Pawn) === BigInt(native.pawn), 'Entry possession proof belongs to another process or pawn');
    const expected = {binding: prepared.binding, ...owner, phase: 'entry', items: starterItems};
    const rebuilt = envelope(config, prepared, native);
    assert.deepEqual(nativeCapture.capture(rebuilt.capture, expected), snapshot.inventoryEntryCapture,
        'Native entry capture differs from the admitted database inventory');
    const archives = ['entry-request.json', 'entry-resume-request.json']
        .map(name => json(round, name)).filter(Boolean);
    assert(archives.length, 'Missing admitted entry request');
    for (const archived of archives) assert.deepEqual(archived, rebuilt, 'Archived entry differs from native capture');
    const receipt = json(round, 'entry-receipt.json');
    if (receipt) assert(receipt.id === owner.matchId && receipt.state === 'entered', 'Entry receipt belongs to another round');
    return {request: rebuilt, native};
}

function recoverFinal(context, snapshot, owner, entered, native, resolved) {
    const {config, prepared, observedEscape} = context;
    verifyNative(native, 'final', Date.parse(prepared.binding.clientStartUtc));
    assert(native.worldKey === snapshot.inventoryEntryCapture.worldKey &&
        native.accountSession === entered.native.accountSession, 'Final inventory came from another world or account session');
    if (observedEscape) {
        const accepted = native.escapeObservation;
        if (observedEscape.calls === accepted.calls) {
            assert.deepEqual(observedEscape, accepted, 'Archived escape disagrees with the accepted native capture');
        } else {
            assert(observedEscape.calls < accepted.calls && observedEscape.accepted <= accepted.accepted,
                'Archived escape conflicts with the accepted native capture');
        }
    }
    const {items, ...request} = envelope(config, prepared, native);
    request.capture.items = items;
    nativeCapture.capture(request.capture, {
        binding: prepared.binding, ...owner, phase: 'final', entry: entered.request.capture, items,
    });
    const ordinary = new Set(snapshot.items.map(item => item.id));
    assert(!items.some(item => ordinary.has(item.id)), 'Ordinary equipment appeared in the Roguelike final capture');
    const outcome = resolved.operation === 'rglike-cleared' ? 'cleared' : 'extracted';
    if (outcome === 'cleared') request.capture.phase = 'rglike-cleared';
    request.rglikeTerminal = resolved.terminal;
    // The watcher request is a redundant check. Construct the transaction
    // input from the separately verified native evidence even when it is absent.
    if (resolved.archivedRequest) assert.deepEqual(resolved.archivedRequest, request, 'Archived final request differs from native capture');
    return {action: 'settle', reason: 'native-terminal-confirmed', terminal: resolved.terminal,
        request: {...owner, runId: prepared.binding.runId, outcome, capture: request.capture}};
}

function classify({match, accountId, settlementPresent, runsDirectory, saveDirectory, stoppedBinding}) {
    const snapshot = JSON.parse(match.snapshot);
    if (snapshot.roundMode !== 'rglike') {
        assert(!snapshot.rglike, 'Roguelike marker conflicts with the database mode');
        return {action: 'ignore', reason: 'ordinary-round'};
    }
    if (match.state === 'extracted' || match.state === 'aborted') return {action: 'ignore', reason: 'terminal-database-state'};
    assert((match.state === 'prepared' || match.state === 'entered') && settlementPresent === false,
        'Unfinished database match has a conflicting settlement or state');
    assert(guid.test(match.id) && typeof accountId === 'string' && accountId.length > 0 &&
        snapshot.id === match.character_id && snapshot.account_id === accountId &&
        snapshot.revision === match.entry_revision && Array.isArray(snapshot.items),
    'Database match has an inconsistent owner or carry revision');
    requireBarbarian(snapshot.class_id);
    const binding = nativeCapture.binding(snapshot.inventoryCaptureBinding);
    assert.deepEqual(nativeCapture.binding(stoppedBinding), binding, 'Stopped client does not own the database match');
    starterItemsFromSnapshot(snapshot.rglike);
    assert(snapshot.rglike.runId === binding.runId &&
        !snapshot.inventoryDeath && !snapshot.inventoryAbandon, 'Conflicting Roguelike database identity or terminal evidence');
    const runsRoot = directory(runsDirectory);
    const session = directory(path.join(runsRoot, binding.runId));
    const profile = directory(saveDirectory);
    const config = json(session, 'controller-configuration.json');
    assert(config?.version === 3032 && config.enabled === true && config.repeatRounds === true &&
        config.followSelection === true && config.startOnClick === true && config.layoutInputEnabled === true &&
        config.liveInputEnabled === true && config.nativeNonce === BigInt('0x' + binding.nonce.slice(0, 16)).toString(),
    'Controller configuration is incomplete or belongs to another session');
    assert.deepEqual(nativeCapture.binding(config.binding), binding, 'Controller configuration belongs to another process');
    const owner = {accountId, characterId: match.character_id, matchId: match.id};
    const source = publication(session, owner, snapshot, match, binding);
    const consumed = consumption(session, match, snapshot, source, binding);
    const round = evidenceRound(session, match.id);
    const context = {...source, ...ownedEvidence(config, runsRoot, binding), config, profile, runsRoot, round: round ?? session};
    if (match.state === 'prepared') {
        // Native adoption, its capture, possession and the outgoing request
        // are written before the entry transaction. They cannot confirm a
        // terminal result, but a committed entry or a final signal conflicts.
        const pending = new Set(['entry-native.json', 'entry-possession-proof.json', 'entry-request.json', 'entry-resume-request.json']);
        assert(!snapshot.inventoryEntryCapture && (!round || !evidenceNames.some(name =>
            has(round, name) && !(consumed && pending.has(name)))),
        'Prepared lease has conflicting entry or terminal evidence');
        if (consumed && round) {
            const native = json(round, 'entry-native.json');
            const proof = json(round, 'entry-possession-proof.json');
            if (native) {
                verifyNative(native, 'entry', Date.parse(binding.clientStartUtc));
                const actual = envelope(config, source.prepared, native);
                nativeCapture.capture(actual.capture, {binding, ...owner, phase: 'entry', items: source.starterItems});
            }
            if (proof) assert(native && proof.Mode === 'observe_only' && proof.ProcessId === binding.clientPid &&
                ticks(proof.ProcessStartUtc) === ticks(binding.clientStartUtc) &&
                proof.ClientSHA256?.toLowerCase() === context.sha256 && BigInt(proof.Pawn) === BigInt(native.pawn),
            'Uncommitted entry proof belongs to another process or pawn');
            for (const name of ['entry-request.json', 'entry-resume-request.json']) {
                const request = json(round, name);
                if (!request) continue;
                assert(proof, 'Uncommitted request has no possession evidence');
                assert.deepEqual(request, envelope(config, source.prepared, native), 'Uncommitted request conflicts with entry');
            }
        }
        const plan = {matchKey: matchKeyFor(match.id)};
        assert(!terminal.hasTerminalSignal({...context, plan, enteredAt: Date.parse(binding.clientStartUtc)}),
            'Unentered lease has native terminal evidence');
        return {action: 'close', reason: consumed ? 'interrupted-before-entry-commit' : 'unconsumed-preparation'};
    }

    assert(source && consumed && round, 'Started round is missing its admitted source or native consumption');
    assert(!['final-receipt.json', 'death-receipt.json', 'abandon-receipt.json'].some(name => has(round, name)),
        'Terminal acknowledgement contradicts unfinished database state');
    const entered = entry(context, snapshot, owner);
    context.enteredAt = Date.parse(entered.request.capture.capturedAt);
    const death = terminal.death(context);
    if (death) return {action: 'close', reason: 'native-death', death};
    context.observedEscape = json(round, 'escape-call-observation.json');
    if (context.observedEscape) {
        const {status, accepted, calls, completed} = context.observedEscape;
        assert(status === 'native_edge_returned' && Number.isSafeInteger(calls) && calls >= 0 &&
            calls === completed && Number.isSafeInteger(accepted) && accepted >= 0 && accepted <= calls,
        'Archived native escape observation is incomplete');
    }
    const final = json(round, 'final-native.json');
    const resolved = terminal.settlement(context, entered.request, final);
    if (resolved && !resolved.unconfirmed) {
        // EndPlay can publish a raw LevelTransition before the client sees
        // our notification. It occurs during a normal successful exit as
        // well. The live watcher only considers abandonment on an EMPTY
        // final capture. Preserve any conflict it actually investigated.
        assert(!['abandon-evidence.json', 'abandon-transition.sav', 'abandon-request.json',
            'native-capture-rejected.json'].some(name => has(round, name)),
        'Conflicting terminal evidence accompanies native acceptance');
        return recoverFinal(context, snapshot, owner, entered, final, resolved);
    }
    assert(!has(round, 'native-capture-rejected.json') && !(context.observedEscape?.accepted > 0),
        'An observed exit or rejected capture lacks a verified terminal result');
    const abandoned = terminal.abandonment(context);
    if (abandoned) return {action: 'close', reason: 'native-abandonment', abandon: abandoned};
    assert(!has(round, 'abandon-request.json'), 'An abandonment request lacks the original lobby transition');
    if (resolved?.unconfirmed) return {action: 'close', reason: 'interrupted-before-native-acceptance'};
    return {action: 'close', reason: 'interrupted-without-terminal'};
}

// Pass a database row and an owned stopped binding established by the
// launcher. This function reads evidence only. The caller owns concurrency,
// transaction revalidation, settlement and any update to the saved match.
function decideRestart(input) {
    try {
        return classify(input);
    } catch (error) {
        return {action: 'quarantine', reason: 'unverified-restart-evidence', detail: error.message};
    }
}

module.exports = {decideRestart};

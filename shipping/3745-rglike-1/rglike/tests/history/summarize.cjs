'use strict';

const fs = require('node:fs');
const path = require('node:path');
const {decodeSlot} = require('../../../framework/layout/slot.cjs');
const {format, readDeck, stageNonce} = require('../../core/plan.cjs');
const {readResultSlot, resultSlotName} = require('../../ue_exit/read-result.cjs');
const {directorStepError, exitAckError, exitAckSlot, historyOrderError, historyRoomMatches, itemOffer, selectedBoss,
    stageHistoryAudit, verifyTerminalHistory} = require('../../controller/archive-evidence.cjs');
const {floors} = require('../../rooms/rooms.json');
const {itemLabel} = require('../../gear_pool/offers.cjs');
const {traits} = require('../../traits/barbarian.json');

const roomNames = new Map(Object.values(floors).flatMap(floor => [...floor.normal, ...floor.boss])
    .map(room => [room.id, room.label]));
const traitNames = new Map(traits.map(trait => [trait.id, trait.label]));
const phases = ['unknown', 'startup', 'room-selection', 'room-loading', 'combat', 'reward-selection',
    'gear-receipt', 'room-unloading', 'native-exit', 'fault', 'merchant-rest', 'victory-loot'];
const stepPhases = new Map(Object.entries({boot: 1, select: 2, 'boss-room': 2, 'bound-after-retry': 1,
    'room-request': 3, band: 3, 'start-backup': 3, 'start-captured': 3, 'traits-unconfirmed': 3, landed: 4,
    count: 4, 'enemy-return': 4, nav: 4,
    'boss-not-observed': 4, earned: 5,
    'map-trait': 2, 'map-trait-failed': 2, reroll: 5, 'retry-reward': 5, gear: 6, 'in-bag': 6,
    'gear-unverified': 5, 'continued-with-bag': 5, retire: 7, withdrawn: 8, cleared: 8, fault: 9,
    rest: 10, 'rest-finished': 10, 'victory-loot': 11}));
const detailsRequired = new Set(['band', 'count', 'enemy-return', 'nav', 'gear', 'map-trait', 'map-trait-failed', 'reroll', 'in-bag', 'fault']);
const bindingStates = new Map([['bound-after-retry', 'bound'], ['binding-lost', 'lost'], ['binding-restored', 'restored']]);
const rewardSteps = new Set(['gear', 'in-bag']);
const beforeFinal = new Set(['earned', 'retry-reward', 'retire', 'withdrawn', ...rewardSteps]);
const knownFaults = new Set([
    'round-or-deck-unbound', 'join-timeout', 'waiting-floor-not-confirmed', 'native-bath-streams-unconfirmed', 'tier-band-unconfirmed',
    'room-ready-timeout', 'old-stream-still-registered', 'invalid-stage', 'wrong-stage', 'no-stage-key',
    'incorrect-stage-kind', 'not-a-room', 'stale-room-pick', 'stale-room-plan', 'unbound-player-state',
    'wrong-boss-index', 'wrong-boss-column', 'wrong-boss-room', 'empty-room', 'missing-map-trait',
    'invalid-recovery-pick', 'unknown-item', 'exit-unconfirmed',
    'load-request-rejected', 'old-room-arrived', 'combat-binding', 'stale-reward', 'uncleared-reward',
    'old-reward-plan', 'unknown-card', 'retire-before-clear', 'retire-final', 'drained-another-room',
    'player-identity-changed', 'player-or-room-lost', 'holding-floor-lost', 'holding-timeout', 'holding-landing-unconfirmed',
    'unload-timeout', 'stream-or-spawn-timeout', 'crypt-encounter-prepare-failed', 'room-boundary-not-ready',
    'landing-room-exit-not-suppressed',
    ...['miss', 'no-pawn-floor', 'steep', 'pawn-blocking', 'foreign-layer']
        .map(reason => 'crypt-center-ground-unconfirmed:' + reason),
    'landing-unconfirmed', ...['A', 'D', 'S', 'Nav'].flatMap(layer =>
        ['request-failed', 'lost', 'removed'].map(reason => `stream-${layer}-${reason}`)),
    'bath-marker-not-found', 'bath-pawn-outside-center', 'bath-pawn-floor-not-current', 'bath-instance-ambiguous',
    'bath-player-start-unconfirmed', 'bath-adoption-rejected', ...['a', 'd', 's'].flatMap(layer =>
        ['missing', 'identity', 'not-ready'].map(reason => `bath-stream-${reason}.${layer}`)),
]);
const combatFaults = new Set(['boss-never-observed', 'boss-identity-lost', 'boss-initialization-unresolved',
    'ordinary-roster-empty', 'ordinary-roster-unresolved', 'boss-outside-room', 'ordinary-outside-room']);
const matchPattern = /^[a-f0-9]{32}$/;
const digestPattern = /^[a-f0-9]{64}$/;
const integerPattern = /^(?:0|[1-9]\d{0,9})$/;
const startupFailure = /^0\|9\|fault:round-or-deck-unbound\|\|0\/0\|\|(?:0|[1-9]\d{0,9})$/;

function ordinary(target, directory, stat = fs.lstatSync(target)) {
    const resolve = value => process.platform === 'win32' ? value.toLowerCase() : value;
    return !stat.isSymbolicLink() && (directory ? stat.isDirectory() : stat.isFile()) &&
        resolve(fs.realpathSync.native(target)) === resolve(target);
}

function readSlot(directory, name) {
    const file = path.join(directory, name);
    const before = fs.lstatSync(file, {throwIfNoEntry: false});
    if (!before) return null;
    if (!ordinary(file, false, before) || before.size < 1 || before.size > 8 * 1024 * 1024) throw new Error();
    const bytes = fs.readFileSync(file);
    const after = fs.lstatSync(file);
    if (!ordinary(file, false, after) || bytes.length !== before.size || after.size !== before.size ||
        after.ino !== before.ino || after.dev !== before.dev || after.mtimeMs !== before.mtimeMs) throw new Error();
    return {bytes, rows: decodeSlot(bytes)};
}

function gateIdentity(rows) {
    const [mode, matchKey, generationText, planDigest] = rows;
    const generation = Number(generationText);
    if (mode !== format.mode || !matchPattern.test(matchKey) || !digestPattern.test(planDigest) ||
        !integerPattern.test(generationText) || generation < 1) throw new Error();
    return {matchKey, generation, planDigest};
}

function sameIdentity(left, right) {
    return left.matchKey === right.matchKey && left.generation === right.generation && left.planDigest === right.planDigest;
}

function parseRow(line, planned, previous, previousTransition, legacy) {
    const fields = line.split('|');
    if (fields.length !== 7) return {error: 'history-columns'};
    const [stageText, phaseText, rawStep, room, combat, nonce, seconds] = fields;
    if (!/^(?:[1-9]|1[0-5])$/.test(stageText) || !/^(?:[1-9]|1[01])$/.test(phaseText) ||
        (legacy && Number(phaseText) > 9) || !planned) return {error: 'history-stage-phase'};
    const stage = Number(stageText);
    const phase = Number(phaseText);
    const combatFields = combat.split('/');
    if (combatFields.length !== 2 || !combatFields.every(value => integerPattern.test(value)) ||
        !integerPattern.test(seconds)) return {error: 'history-count-time'};
    const [dead, observed] = combatFields.map(Number);
    if (dead > observed || (previous && Number(seconds) < previous.seconds)) return {error: 'history-count-time'};
    if (planned.nonce !== nonce) return {error: 'history-stage-nonce'};
    if (!historyRoomMatches(planned, rawStep, room, previousTransition)) return {error: 'history-room'};
    if (rawStep.length > 280 || !/^[\w.:-]+(?:;[\w.:-]*)*$/.test(rawStep)) return {error: 'history-step-format'};
    const separator = rawStep.indexOf(':');
    const step = separator < 0 ? rawStep : rawStep.slice(0, separator);
    const detail = separator < 0 ? '' : rawStep.slice(separator + 1);
    const directorError = directorStepError(rawStep, phase, room, planned, legacy);
    if (directorError) return {error: directorError};
    const orderError = historyOrderError(stage, rawStep, previous, previousTransition, planned, legacy);
    if (orderError) return {error: orderError};
    if (((step === 'released' || bindingStates.has(step)) && separator >= 0) ||
        (stepPhases.has(step) && (stepPhases.get(step) !== phase || detailsRequired.has(step) !== (separator >= 0) ||
            (detailsRequired.has(step) && !detail)))) {
        return {error: 'history-step-phase'};
    }
    if ((step === 'boot' && stage !== 1) || (step === 'cleared' && stage !== 15) ||
        (stage === 15 && beforeFinal.has(step)) ||
        (selectedBoss(planned, room) ? step === 'count' : step === 'boss-not-observed')) {
        return {error: 'history-step-stage'};
    }
    if (step === 'count' && !/^\d{1,10}:\d{1,10}$/.test(detail)) return {error: 'history-count-time'};
    return {stage, phase, step, rawStep, detail, room, dead, observed, seconds: Number(seconds)};
}

function parseHistory(rows, deck, issue) {
    if (rows.length === 1 && startupFailure.test(rows[0])) {
        return [{stage: 0, phase: 9, step: 'fault', detail: 'round-or-deck-unbound', seconds: Number(rows[0].split('|')[6])}];
    }
    if (!deck) return null;
    if (rows.length < 1 || rows.length > 507) {
        issue('history-row-count');
        return null;
    }
    const events = [];
    const legacy = deck.magic !== format.magic;
    let budget = 1;
    let previousTransition = null;
    let audit = null;
    for (const [index, row] of rows.entries()) {
        const stageIndex = Number(row.split('|', 1)[0]);
        const planned = deck.stages[stageIndex - 1];
        const event = parseRow(row, planned, events.at(-1), previousTransition, legacy);
        if (event.error) {
            issue(event.error, Number.isInteger(stageIndex) && stageIndex >= 1 && stageIndex <= 15 ? stageIndex : undefined, index + 1);
            return null;
        }
        const healthRebound = event.step === 'health-rebound';
        if (!healthRebound && previousTransition?.stage !== event.stage) {
            if (!legacy && previousTransition === null && event.step !== 'boot') {
                budget += 2 * Math.floor((event.stage - 1) / 5);
            }
            audit = stageHistoryAudit(planned, event.phase, previousTransition === null, {legacy, initialRerolls: budget});
        }
        if (!legacy && planned.kind === 'choice' && selectedBoss(planned, event.room) && event.step === 'earned') {
            budget += 2;
        }
        if (!healthRebound || previousTransition?.stage === event.stage) {
            const auditError = audit(event.rawStep, event.room, event.phase);
            if (auditError) {
                issue(auditError, event.stage, index + 1);
                return null;
            }
        }
        if (!healthRebound) previousTransition = event;
        events.push(event);
    }
    return events;
}

function safeFault(detail) {
    if (detail.startsWith('combat:')) {
        return [combatFaults.has(detail.slice('combat:'.length)) ? detail : 'unrecognized-fault'];
    }
    return detail.replace(/^(?:room|retire):/, '').split(';').filter(Boolean)
        .map(reason => knownFaults.has(reason) ? reason : 'unrecognized-fault');
}

function summarizeEvents(events, deck, issue) {
    const stages = new Map();
    const legacy = deck?.magic !== format.magic;
    const partialRewardStage = !legacy && events[0].phase >= 5 ? events[0].stage : null;
    for (const event of events) {
        const {stage, step, detail, phase, observed, dead} = event;
        if (step === 'fault') {
            for (const code of safeFault(detail)) issue(code, stage || undefined, undefined, 'observed');
        }
        if (!stage) continue;
        const planned = deck.stages[stage - 1];
        if (!stages.has(stage)) {
            stages.set(stage, {stage, kind: planned.kind, choice: null, landed: false,
                combat: {clear: 'unknown'}, reward: {state: stage === 15 ? 'unavailable' : 'unknown', attempts: []}});
        }
        const current = stages.get(stage);
        if (step === 'health-rebound') {
            (current.healthRebounds ??= []).push({phase, seconds: event.seconds});
            continue;
        }
        if (current.room && phase >= 3 && phase <= 8 && event.room && current.room !== event.room) {
            issue('room-selection-conflict', stage);
        } else if (['room-request', 'landed', 'boss-room', 'map-trait'].includes(step)) {
            if (!event.room) issue('room-selection-conflict', stage);
            else if (!current.room) {
                current.room = event.room;
                const label = roomNames.get(event.room) ?? null;
                if (selectedBoss(planned, event.room)) current.bossRoom = {label};
                if (planned.kind !== 'boss') {
                    current.choice = {label, ordinal: planned.rooms.findIndex(card => card.id === event.room) + 1};
                }
            }
        }
        if (step === 'map-trait' || step === 'map-trait-failed') {
            const state = step === 'map-trait' ? 'applied' : 'not-applied';
            const trait = {state, label: traitNames.get(detail) ?? null,
                ordinal: planned.rooms.findIndex(card => card.id === event.room) + 1, seconds: event.seconds};
            const mapTrait = current.mapTrait ??= {attempts: []};
            mapTrait.attempts.push(trait);
            if (state === 'applied') mapTrait.confirmed = trait;
        }
        if (step === 'band') {
            current.band = detail === 'unconfirmed' ? {state: 'unconfirmed'} : {state: 'confirmed', value: Number(detail)};
            if (detail === 'unconfirmed') issue('stage-band-unconfirmed', stage, undefined, 'observed');
        }
        if (step === 'traits-unconfirmed') {
            current.traitAudit = {state: 'unconfirmed', seconds: event.seconds};
            issue('traits-unconfirmed', stage, undefined, 'observed');
        }
        if (step === 'start-backup') (current.startBackups ??= []).push({seconds: event.seconds});
        if (step === 'start-captured') (current.startCaptures ??= []).push({seconds: event.seconds});
        if (step === 'enemy-return') {
            (current.enemyReturns ??= []).push({seconds: event.seconds, total: Number(detail)});
        }
        if (step === 'nav') (current.navigation ??= []).push({state: detail, seconds: event.seconds});
        if (bindingStates.has(step)) {
            const state = bindingStates.get(step);
            const binding = current.binding ??= {events: []};
            binding.state = state;
            binding.events.push({state, seconds: event.seconds});
        }
        if (step === 'landed') current.landed = true;
        if (([4, 5].includes(phase) && !['enemy-return', 'nav'].includes(step)) ||
            ['cleared', 'victory-loot'].includes(step)) {
            Object.assign(current.combat, {dead, observed});
        }
        if (step === 'count') {
            const [required, pending] = detail.split(':').map(Number);
            Object.assign(current.combat, {required, pending});
            if (required !== Math.ceil(7 * observed / 10)) issue('inconsistent-clear-target', stage);
            else if (required > 0 && dead < required && current.combat.clear === 'unknown') {
                current.combat.clear = 'below-target-at-sample';
            } else if (current.combat.clear === 'below-target-at-sample') current.combat.clear = 'unknown';
        }
        if (step === 'earned' && !selectedBoss(planned, event.room) && (!observed || dead < Math.ceil(7 * observed / 10))) {
            issue('inconsistent-clear-evidence', stage);
        } else if (step === 'earned' || step === 'cleared' || step === 'victory-loot') current.combat.clear = 'confirmed';
        if (step === 'rest') current.rest = {state: 'entered', seconds: event.seconds};
        if (step === 'rest-finished') current.rest = {state: 'finished', seconds: event.seconds};
        if (step === 'victory-loot') current.victoryLoot = {seconds: event.seconds};
        if (step === 'earned' && current.combat.clear === 'confirmed') current.reward.state = 'available';
        if (step === 'boss-not-observed') issue('boss-not-observed-at-sample', stage, undefined, 'observed');
        if (step === 'boss-loot') {
            (current.loot ??= []).push({signal: detail, seconds: event.seconds});
            if (detail.endsWith('-unconfirmed') ||
                ['hoard-native-before-kill', 'hoard-state-changed', 'final-scene-unavailable'].includes(detail)) {
                issue(detail, stage, undefined, 'observed');
            }
        }
        if (['retry-reward', 'gear-unverified', 'continued-with-bag'].includes(step) && current.reward.state !== 'confirmed') {
            const state = step === 'retry-reward' ? 'retry-reported' : step;
            current.reward.state = state;
            current.reward.attempts.push({state});
        }
        if (step === 'withdrawn' && current.reward.state !== 'confirmed') current.reward.state = 'withdrawal-selected';
        if (step === 'reroll') {
            const ordinal = Number(detail);
            const round = 1 + (current.reward.rerolls?.filter(row => row.ordinal === ordinal).length ?? 0);
            if (current.reward.state === 'unknown') current.reward.state = 'available';
            const rerolls = current.reward.rerolls ??= [];
            if (stage === partialRewardStage && current.combat.clear !== 'confirmed') {
                rerolls.push({ordinal, state: 'unverified', seconds: event.seconds});
                continue;
            }
            const card = planned.rerolls[(round - 1) * format.slots + ordinal - 1];
            rerolls.push({
                ordinal, ...(!legacy ? {round} : {}), kind: card.kind, label: itemLabel(card.kind, card.id),
                seconds: event.seconds,
            });
        }
        if (!rewardSteps.has(step)) continue;
        const {kind, ordinal, option} = itemOffer(planned, detail);
        const state = step === 'gear' ? 'requested' : 'confirmed';
        const reward = {kind, ordinal, option, label: itemLabel(kind, detail), state};
        current.reward.attempts.push(reward);
        if (current.reward.state === 'confirmed') {
            if (state === 'confirmed') issue('duplicate-reward-confirmation', stage);
            else issue('reward-attempt-after-confirmation', stage);
        } else {
            current.reward.state = state;
            if (state === 'confirmed') current.reward.confirmed = reward;
        }
    }
    return Array.from(stages.values(), stage => {
        delete stage.room;
        return stage;
    });
}

function summarizeArchive(input) {
    const directory = path.resolve(input);
    if (!ordinary(directory, true)) throw new Error();
    const slots = {gate: 'missing', deck: 'unverified', history: 'unverified', result: 'unverified',
        exitAck: 'unverified', hostFault: 'unverified'};
    const anomalies = [];
    const issue = (code, stage, row, severity = 'error') => anomalies.push({code, stage, row, severity});
    function checkSlot(kind, name, evaluate) {
        slots[kind] = 'invalid';
        try {
            const record = readSlot(directory, name);
            if (!record) {
                slots[kind] = 'missing';
                return null;
            }
            const value = evaluate(record);
            if (value !== null) slots[kind] = 'verified';
            return value;
        } catch {
            issue(`${kind}-invalid-slot`);
            return null;
        }
    }
    const report = {version: 1, slots, reachedStage: null, landedStage: null, completedStage: null,
        coverage: 'unknown', lastWaiting: null, released: 'unknown', stages: [],
        exit: {intent: 'unknown', settlement: 'unknown'}, anomalies};
    const identity = checkSlot('gate', 'DNDRoundPlan3744.sav', ({rows}) => gateIdentity(rows));
    if (!identity) return report;
    const deck = checkSlot('deck', `${format.name}.sav`, ({rows}) => {
        const plan = readDeck(rows);
        if (sameIdentity(identity, plan)) return plan;
        issue('deck-foreign-round');
        return null;
    });
    let historyRows;
    const events = checkSlot('history', `DNDRglHistory3745_${identity.matchKey}.sav`, ({rows}) => {
        const parsed = parseHistory(rows, deck, issue);
        if (parsed) historyRows = rows;
        if (!parsed && !deck) {
            slots.history = 'unverified';
            issue('history-deck-unavailable', undefined, undefined, 'warning');
        }
        return parsed;
    });
    const verifiedResult = checkSlot('result', resultSlotName(identity.matchKey), ({bytes, rows}) => {
        const expected = {...identity, sourceGeneration: identity.generation, deckMagic: deck?.magic};
        const terminal = readResultSlot(bytes, expected, () => rows);
        if (!terminal) issue('result-foreign-round');
        else if (terminal.stageNonce !== stageNonce(identity, terminal.stage)) issue('result-stage-nonce', terminal.stage);
        else {
            if (deck?.magic === format.magic) {
                if (!historyRows) {
                    slots.result = 'unverified';
                    issue('terminal-history-unavailable', terminal.stage, undefined, 'warning');
                    return null;
                }
                try {
                    verifyTerminalHistory(historyRows, deck, terminal);
                } catch {
                    issue('terminal-history-conflict', terminal.stage);
                    return null;
                }
            }
            return {terminal, rows};
        }
        return null;
    });
    const result = verifiedResult?.terminal;
    const exitAck = checkSlot('exitAck', exitAckSlot, ({rows}) => {
        const error = exitAckError(rows, verifiedResult?.rows);
        if (!error) return true;
        issue(error);
        return null;
    });
    const hostFault = checkSlot('hostFault', 'DNDRglHostFault3745.sav', ({rows}) => {
        if (sameIdentity(identity, gateIdentity(rows))) return true;
        issue('host-fault-foreign-round');
        return null;
    });
    if (hostFault) issue('host-startup-fault', undefined, undefined, 'observed');
    if (deck) report.tier = deck.tier;
    if (events) {
        report.coverage = events[0].stage === 0 ? 'startup-fault-only' :
            events[0].step === 'boot' ? 'from-boot' : events.length === 507 ? 'bounded-tail' : 'partial';
        report.stages = summarizeEvents(events, deck, issue);
        report.reachedStage = events.findLast(event => event.stage && event.step !== 'health-rebound')?.stage ?? null;
        report.landedStage = report.stages.findLast(stage => stage.landed)?.stage ?? null;
        report.completedStage = report.stages.findLast(stage => stage.combat.clear === 'confirmed')?.stage ?? null;
        const terminal = events.findLast(event => ['cleared', 'withdrawn'].includes(event.step));
        if (terminal) report.exit = {...report.exit, intent: terminal.step, stage: terminal.stage, evidence: 'history'};
        const last = events.findLast(event => !['released', 'nav', 'health-rebound'].includes(event.step));
        report.released = events.at(-1).step === 'released' ? 'observed' : 'unknown';
        if (last) report.lastWaiting = {stage: last.stage || null,
            phase: last.step === 'boss-room' ? 'boss-room' : last.step === 'earned' ? 'reward-available' : phases[last.phase],
            seconds: last.seconds,
            step: stepPhases.has(last.step) || bindingStates.has(last.step) || last.step === 'boss-loot'
                ? last.step : 'unrecognized-step'};
    }
    if (result) {
        if (report.exit.intent !== 'unknown' && (report.exit.intent !== result.outcome || report.exit.stage !== result.stage)) {
            issue('terminal-history-conflict', result.stage);
            report.exit = {...report.exit, intent: 'conflicting', evidence: 'history-and-result-slot'};
        } else {
            report.exit = {...report.exit, intent: result.outcome, stage: result.stage,
                completion: result.completion, evidence: 'result-slot'};
            if (exitAck) report.exit.acceptance = 'recorded';
            report.reachedStage = Math.max(report.reachedStage ?? 0, result.stage);
        }
    }
    return report;
}

if (require.main === module) {
    if (process.argv.length !== 3) {
        console.error('Usage: node summarize.cjs <one Roguelike archive directory>');
        process.exitCode = 1;
    } else {
        try {
            const report = summarizeArchive(process.argv[2]);
            process.stdout.write(`${JSON.stringify(report, null, 2)}\n`);
            if (report.slots.gate !== 'verified' || report.anomalies.some(issue => issue.severity === 'error')) process.exitCode = 1;
        } catch {
            console.error('Cannot read the selected Roguelike archive.');
            process.exitCode = 1;
        }
    }
}

module.exports = {summarizeArchive};

'use strict';

const assert = require('node:assert/strict');
const path = require('node:path');
const {format, readDeck, stageNonce} = require('../core/plan.cjs');
const {readFreshSlot, readResultSlot, resultSlotName} = require('../ue_exit/read-result.cjs');

const gateSlot = 'DNDRoundPlan3744.sav';
const faultSlot = 'DNDRglHostFault3745.sav';
const exitAckSlot = 'DNDRglExitAck3745.sav';
const transitionSteps = new Set(['boot', 'select', 'boss-room', 'room-request', 'start-backup', 'start-captured',
    'traits-unconfirmed', 'landed', 'boss-not-observed', 'earned',
    'retry-reward', 'retire', 'withdrawn', 'cleared', 'released',
    'binding-lost', 'binding-restored', 'bound-after-retry', 'health-rebound', 'gear-unverified', 'continued-with-bag',
    'rest', 'rest-finished', 'victory-loot']);
const cardStep = /^(gear|in-bag):(DesignDataItem:Id_Item_[\w.-]{1,120})$/;
const mapTraitStep = /^(map-trait|map-trait-failed):([\w.-]{1,120})$/;
const rerollStep = /^reroll:([1-3])$/;
const lootStep = /^boss-loot:(?:door-(?:native|condition-(?:unconfirmed|restored))|hoard-(?:off|native-before-kill|native-on|initialization-unconfirmed|state-changed|activated|activation-unconfirmed)|final-scene-(?:unavailable|preserved|playing|requested))$/;
const faultStep = /^fault:[\w.:;-]{1,120}$/;
const countStep = /^count:\d{1,10}:\d{1,10}$/;
const enemyReturnStep = /^enemy-return:([1-9]\d{0,9})$/;
const navigationStep = /^nav:(?:building|projected|projection-failed|unavailable)$/;
const bandStep = /^band:(?:[23]02[123]|unconfirmed)$/;
const unboundBoot = /^0\|9\|fault:round-or-deck-unbound\|\|0\/0\|\|\d{1,10}$/;

function selectedBoss(planned, room) {
    return planned.kind === 'boss' ? room === planned.rooms[0]?.id :
        planned.kind === 'choice' && room === planned.rooms[2]?.id;
}

function restStage(index) {
    return index >= 3 && index < 15 && index % 3 === 0;
}

function directorStepError(step, phase, room, planned, legacy = false) {
    const {index, rooms, kind} = planned;
    const fixedBoss = kind === 'boss';
    const boss = selectedBoss(planned, room);
    if (step === 'boss-room') {
        if (!fixedBoss || !boss) return 'history-boss-room';
        if (phase !== 2) return 'history-step-phase';
    }
    if ((step === 'select' && fixedBoss) || /^(?:boon|boon-failed|trait|trait-not-applied)(?::|$)/.test(step)) {
        return 'history-step-stage';
    }
    if (/^map-trait(?:-failed)?(?::|$)/.test(step)) {
        if (fixedBoss) return 'history-step-stage';
        if (phase !== 2) return 'history-step-phase';
        const detail = mapTraitStep.exec(step)?.[2];
        if (!detail || rooms.find(offer => offer.id === room)?.boon !== detail) return 'history-map-trait';
    }
    if (/^reroll(?::|$)/.test(step)) {
        if (index === 15) return 'history-step-stage';
        if (phase !== 5) return 'history-step-phase';
        if (!rerollStep.test(step)) return 'history-reroll-slot';
    }
    if (/^(?:gear|in-bag)(?::|$)/.test(step)) {
        if (phase !== 6) return 'history-step-phase';
        if (index === 15) return 'history-step-stage';
        if (!cardStep.test(step)) return 'history-reward-item';
    }
    if (/^band(?::|$)/.test(step) && (phase !== 3 || !bandStep.test(step) ||
        (step !== 'band:unconfirmed' && step !== 'band:' + ((planned.tier > 1 ? 3021 : 2021) + Math.floor((index - 1) / 5))))) {
        return 'history-stage-band';
    }
    if (['traits-unconfirmed', 'start-backup', 'start-captured'].includes(step)) {
        if (phase !== 3) return 'history-step-phase';
        if (!rooms.some(offer => offer.id === room)) return 'history-room';
    }
    if (/^enemy-return(?::|$)/.test(step)) {
        if (phase !== 4) return 'history-step-phase';
        if (!rooms.some(offer => offer.id === room)) return 'history-room';
        if (!enemyReturnStep.test(step)) return 'history-enemy-return-count';
    }
    if (/^nav(?::|$)/.test(step)) {
        if (phase !== 4) return 'history-step-phase';
        if (!rooms.some(offer => offer.id === room)) return 'history-room';
        if (!navigationStep.test(step)) return 'history-navigation-status';
    }
    if (['binding-lost', 'binding-restored'].includes(step) &&
        ![2, 4, 5, 6].includes(phase) && (legacy || ![10, 11].includes(phase))) {
        return 'history-step-phase';
    }
    if (/^health-rebound(?::|$)/.test(step) && (step !== 'health-rebound' || phase < 1 || phase === 9 || phase > (legacy ? 8 : 11))) {
        return 'history-step-phase';
    }
    if (step === 'bound-after-retry' && (phase !== 1 || index !== 1)) return 'history-step-phase';
    if (['earned', 'retry-reward', 'gear-unverified', 'continued-with-bag'].includes(step)) {
        if (phase !== 5) return 'history-step-phase';
        if (index === 15) return 'history-step-stage';
    }
    if (step.startsWith('fault:combat:') && phase !== 9) return 'history-step-phase';
    if (step.startsWith('boss-loot:')) {
        const scene = step.startsWith('boss-loot:final-scene-');
        const earlier = !scene && (index === 5 || index === 10) && phase >= 3 && phase <= 8;
        const final = !legacy && index === 15 && (phase === 11 || (phase === 4 && step.startsWith('boss-loot:hoard-')));
        if (!boss || !lootStep.test(step) || !(earlier || final)) return 'history-boss-loot';
    }
    if ((countStep.test(step) && (fixedBoss || boss)) || (step === 'boss-not-observed' && !boss)) return 'history-step-stage';
    if (['landed', 'earned', 'withdrawn', 'cleared'].includes(step)) {
        const expectedPhase = {landed: 4, earned: 5, withdrawn: 8, cleared: 8}[step];
        if (phase !== expectedPhase) return 'history-step-phase';
        if ((step === 'cleared' && index !== 15) || (step === 'withdrawn' && index === 15)) return 'history-step-stage';
        if (!legacy && !rooms.some(offer => offer.id === room)) return 'history-room';
    }
    if (!legacy && step === 'retire' && (phase !== 7 || index === 15 || !rooms.some(offer => offer.id === room))) {
        return 'history-retire-order';
    }
    if (step === 'rest' || step === 'rest-finished') {
        if (legacy || !restStage(index)) return 'history-step-stage';
        if (phase !== 10) return 'history-step-phase';
        if (!rooms.some(offer => offer.id === room)) return 'history-room';
    }
    if (step === 'victory-loot') {
        if (legacy || index !== 15 || !boss) return 'history-step-stage';
        if (phase !== 11) return 'history-step-phase';
    }
    return null;
}

function itemOffer(planned, id) {
    const index = [...planned.rewards, ...planned.rerolls].findIndex(card => card.id === id);
    if (index < 0) return null;
    const round = Math.floor(index / format.slots);
    const replacement = round > 0;
    const ordinal = index % format.slots + 1;
    const kind = (replacement ? planned.rerolls[index - format.slots] : planned.rewards[index]).kind;
    return {ordinal, option: index + 1, replacement, round, kind};
}

function stageHistoryAudit(planned, firstPhase, startsHistory, {legacy = false, initialRerolls = 1} = {}) {
    const rerolled = [0, 0, 0];
    const startedBeforeReward = firstPhase < 5;
    let budget = initialRerolls;
    let earned = false;
    let victorious = false;
    let retired = false;
    let resting = false;
    let restFinished = false;
    let ended = false;
    let chosenRoom = '';
    let roomRequested = false;
    let request = '';
    let unverified = false;
    let enteredLoading = startsHistory && firstPhase === 3;
    let leftLoading = false;
    let loadingRoom = '';
    let capturedRoom = '';
    let usedBackup = false;
    let inCombat = startsHistory && firstPhase === 4;
    let combatRoom = '';
    let returned = 0;
    return function check(step, room, phase) {
        if (step === 'health-rebound') {
            const activeRoom = chosenRoom || combatRoom || loadingRoom;
            return room && activeRoom && room !== activeRoom ? 'history-room-selection-conflict' : null;
        }
        if (mapTraitStep.test(step)) {
            if (chosenRoom || roomRequested) return 'history-map-trait-order';
            if (step.startsWith('map-trait:')) chosenRoom = room;
        }
        const lootMayComplete = planned.index !== 15 && lootStep.test(step);
        if (ended && step !== 'released' && !step.startsWith('fault:') && !lootMayComplete) return 'history-terminal-order';
        if (step === 'retire') retired = true;
        if (step === 'rest') {
            if (resting || restFinished || (!retired && !(startsHistory && firstPhase === 10))) return 'history-rest-order';
            resting = true;
        }
        if (step === 'rest-finished') {
            if (restFinished || (!resting && !(startsHistory && firstPhase === 10))) return 'history-rest-order';
            restFinished = true;
        }
        if (step === 'victory-loot') {
            if (victorious || (!inCombat && !(startsHistory && firstPhase === 11))) return 'history-victory-order';
            victorious = true;
        }
        if (step === 'withdrawn' || step === 'cleared') {
            if (!legacy && (step === 'cleared' ? !victorious && firstPhase < 8 : !earned && firstPhase < 5)) {
                return 'history-terminal-order';
            }
            ended = true;
        }
        if (chosenRoom && room && room !== chosenRoom) return 'history-room-selection-conflict';
        if (step === 'room-request' || step === 'landed') roomRequested = true;
        if (step === 'room-request' && phase === 3) {
            enteredLoading = Boolean(room);
            loadingRoom = room;
        }
        if (phase > 3 || step === 'released') leftLoading = true;
        if (step === 'start-captured') {
            if (!enteredLoading || leftLoading || capturedRoom) return 'history-start-capture-order';
            if (usedBackup) return 'history-start-source-conflict';
            if (loadingRoom && room !== loadingRoom) return 'history-room-selection-conflict';
            capturedRoom = room;
        }
        if (step === 'start-backup') {
            if (capturedRoom) return 'history-start-source-conflict';
            usedBackup = true;
        }
        if (step === 'landed' && capturedRoom && room !== capturedRoom) return 'history-room-selection-conflict';
        if (phase > 4 || step === 'released') inCombat = false;
        if (step === 'landed' && phase === 4) {
            if (!legacy && combatRoom && combatRoom !== room) return 'history-room-selection-conflict';
            inCombat = true;
            combatRoom = room;
        }
        const recovery = enemyReturnStep.exec(step);
        const navigation = navigationStep.test(step);
        if (recovery || navigation) {
            if (!inCombat) return navigation ? 'history-navigation-order' : 'history-enemy-return-order';
            if (combatRoom && room !== combatRoom) return 'history-room-selection-conflict';
            combatRoom = room;
        }
        if (recovery) {
            const total = Number(recovery[1]);
            if (total <= returned) return 'history-enemy-return-count';
            returned = total;
        }
        if (step === 'earned') {
            if (!legacy && earned) return 'history-reward-order';
            if (!legacy && planned.kind === 'choice' && selectedBoss(planned, room)) budget += 2;
            earned = true;
        }
        const flip = rerollStep.exec(step);
        if (flip) {
            const slot = Number(flip[1]) - 1;
            const possibleBudget = !legacy && !earned && planned.kind === 'choice' && selectedBoss(planned, room) ? budget + 2 : budget;
            if (rerolled[slot] >= possibleBudget) return 'history-reroll-duplicate';
            if ((startedBeforeReward && !earned) || request || unverified) return 'history-reroll-order';
            ++rerolled[slot];
        }
        const item = cardStep.exec(step);
        if (item) {
            const [, event, id] = item;
            const offer = itemOffer(planned, id);
            if (!offer) return 'history-reward-item';
            const observedRerolls = rerolled[offer.ordinal - 1];
            const rewardHandKnown = startedBeforeReward || earned;
            const possibleBudget = !legacy && !earned && planned.kind === 'choice' && selectedBoss(planned, room) ? budget + 2 : budget;
            if (offer.round < observedRerolls || (rewardHandKnown && offer.round !== observedRerolls) || offer.round > possibleBudget) {
                return 'history-reward-inactive';
            }
            if ((startedBeforeReward && !earned) || unverified || (request && request !== id) ||
                (event === 'in-bag' && rewardHandKnown && !request)) return 'history-reward-order';
            if (event === 'gear') request = id;
        }
        if (step === 'retry-reward') request = '';
        if (step === 'gear-unverified') {
            unverified = true;
            request = '';
        }
        if (step === 'continued-with-bag' && (startedBeforeReward || earned) && !unverified) {
            return 'history-reward-order';
        }
        return null;
    };
}

function bossEntryOrderError(stage, step, previous, planned, legacy) {
    if (!previous || (planned ? planned.kind !== 'boss' : stage % 5 !== 0)) return null;
    if (previous.stage === stage) return step === 'boss-room' ? 'history-boss-entry-order' : null;
    if (step.startsWith('fault:')) return null;
    const priorEnd = !legacy && restStage(stage - 1) ? 'rest-finished' : 'retire';
    return step === 'boss-room' && previous.step === priorEnd ? null : 'history-boss-entry-order';
}

function historyRoomMatches(planned, step, room, previousTransition) {
    if (!room || planned.rooms.some(offer => offer.id === room)) return true;
    return step === 'health-rebound' && previousTransition?.stage === planned.index - 1 &&
        ['retire', 'rest-finished'].includes(previousTransition.step) && previousTransition.room === room;
}

function historyOrderError(stage, step, previous, previousTransition, planned, legacy = true) {
    const from = previousTransition?.stage ?? previous?.stage;
    if ([previous?.stage, from].some(index => index !== undefined && stage !== index && stage !== index + 1)) {
        return 'history-stage-order';
    }
    if (step === 'health-rebound') {
        const prior = previousTransition?.rawStep ?? previousTransition?.step;
        if (prior === 'released' || prior?.startsWith('fault:')) return 'history-health-rebound-order';
        return null;
    }
    const bossError = bossEntryOrderError(stage, step, previousTransition, planned, legacy);
    if (bossError) return bossError;
    if (!legacy && previousTransition && previousTransition.stage !== stage && !step.startsWith('fault:')) {
        const wasRest = restStage(previousTransition.stage);
        if (wasRest && previousTransition.step !== 'rest-finished') return 'history-rest-order';
        if (!wasRest && previousTransition.step !== 'retire') return 'history-stage-order';
    }
    return null;
}

function verifyHistory(rows, deck) {
    assert(rows.length > 0 && rows.length <= 507, 'Unexpected transition count');
    const legacy = deck.magic !== format.magic;
    const events = [];
    const [firstStage, firstPhase, , firstRoom] = rows[0].split('|');
    const firstEncounter = deck.stages[Number(firstStage) - 1];
    const firstWinMayBeTruncated = firstEncounter?.kind === 'choice' && Number(firstPhase) >= 5 &&
        (!firstRoom || selectedBoss(firstEncounter, firstRoom));
    let previous = null;
    let previousTransition = null;
    let audit = null;
    let optionalBossWins = firstEncounter ? Math.floor((firstEncounter.index - 1) / 5) : 0;
    let firstWinSeen = false;
    for (const row of rows) {
        const fields = row.split('|');
        assert.equal(fields.length, 7, 'Malformed Roguelike transition');
        const [stage, phase, step, room, combat, nonce, worldTime] = fields;
        assert(/^(?:[1-9]|1[0-5])$/.test(stage) && (legacy ? /^[1-9]$/ : /^(?:[1-9]|10|11)$/).test(phase),
            'Invalid transition stage or phase');
        assert(transitionSteps.has(step) || cardStep.test(step) || mapTraitStep.test(step) || rerollStep.test(step) ||
            faultStep.test(step) || countStep.test(step) || enemyReturnStep.test(step) || navigationStep.test(step) ||
            lootStep.test(step) || bandStep.test(step),
            'Unknown Roguelike transition');
        assert(/^\d{1,10}\/\d{1,10}$/.test(combat) && /^\d{1,10}$/.test(worldTime),
            'Invalid transition counts or world time');
        const index = Number(stage);
        const planned = deck.stages[index - 1];
        const [dead, observed] = combat.split('/').map(Number);
        const seconds = Number(worldTime);
        assert(dead <= observed && (!previous || seconds >= previous.seconds), 'Invalid transition counts or world time');
        const directorError = directorStepError(step, Number(phase), room, planned, legacy);
        assert(!directorError, 'Invalid director transition (' + directorError + ')');
        assert.equal(nonce, planned.nonce, 'History belongs to another stage');
        assert(historyRoomMatches(planned, step, room, previousTransition), 'History references an unplanned room');
        const orderError = historyOrderError(index, step, previous, previousTransition, planned, legacy);
        assert(!orderError, 'Invalid director transition (' + orderError + ')');
        if (step !== 'health-rebound' && previousTransition?.stage !== index) {
            if (!legacy && previousTransition?.stage === Number(firstStage) && firstWinMayBeTruncated && !firstWinSeen) {
                ++optionalBossWins;
            }
            audit = stageHistoryAudit(planned, Number(phase), previousTransition === null,
                {legacy, initialRerolls: legacy ? 1 : 1 + 2 * optionalBossWins});
        }
        if (step !== 'health-rebound' || previousTransition?.stage === index) {
            const evidenceError = audit(step, room, Number(phase));
            assert(!evidenceError, 'Invalid director transition (' + evidenceError + ')');
        }
        if (!legacy && step === 'earned' && planned.kind === 'choice' && selectedBoss(planned, room)) {
            assert(observed > 0 && dead === observed, 'Roguelike boss completion was not reached');
            ++optionalBossWins;
            if (index === Number(firstStage)) firstWinSeen = true;
        }
        previous = {stage: index, phase: Number(phase), step, room, dead, observed, seconds};
        events.push(previous);
        if (step !== 'health-rebound') previousTransition = previous;
    }
    return events;
}

function verifyPublishedDeck(rows, expected) {
    const deck = readDeck(rows);
    assert(deck.magic === expected.deckMagic && deck.deckDigest === expected.deckDigest &&
        deck.matchKey === expected.matchKey && deck.generation === expected.sourceGeneration &&
        deck.planDigest === expected.planDigest, 'Deck differs from the published Roguelike plan');
    return deck;
}

function verifyTerminalHistory(rows, deck, terminal) {
    assert(deck.magic === format.magic && deck.matchKey === terminal.matchKey &&
        deck.generation === terminal.sourceGeneration && deck.planDigest === terminal.planDigest,
    'Terminal history belongs to another published plan');
    const planned = deck.stages[terminal.stage - 1];
    assert.equal(planned?.nonce, terminal.stageNonce, 'Terminal history stage does not match the result');
    const events = verifyHistory(rows, deck);
    const exits = events.filter(event => event.step === 'cleared' || event.step === 'withdrawn');
    assert(exits.length === 1 && exits[0].stage === terminal.stage && exits[0].step === terminal.outcome,
        'Missing or conflicting Roguelike terminal history');
    const exit = exits[0];
    const afterExit = events.slice(events.indexOf(exit) + 1);
    assert(afterExit.every(event => event.stage === exit.stage &&
        (['released', 'health-rebound', 'fault:exit-unconfirmed'].includes(event.step) ||
            (event.room === exit.room && lootStep.test(event.step)))),
        'Roguelike history advanced or failed after the terminal decision');
    const prior = events.slice(0, events.indexOf(exit)).filter(event => event.stage === exit.stage && event.room === exit.room);
    const roomKind = selectedBoss(planned, exit.room) ? 'boss' : 'kills';
    assert.equal(terminal.completion, roomKind, 'Roguelike terminal type differs from the selected encounter');
    const landed = prior.findIndex(event => event.step === 'landed');
    const completed = prior.findIndex(event => event.step === (exit.step === 'cleared' ? 'victory-loot' : 'earned'));
    assert(landed >= 0 && completed > landed, 'Missing matching landing and completion before the terminal decision');
    if (planned.kind === 'choice') {
        assert(prior.slice(0, landed).some(event => mapTraitStep.test(event.step)),
            'Terminal history does not bind the selected encounter');
    }
    const {dead, observed} = prior[completed];
    if (roomKind === 'boss') assert(observed > 0 && dead === observed, 'Roguelike boss completion was not reached');
    else assert(observed > 0 && dead * 10 >= observed * 7, 'Roguelike terminal kill quota was not reached');
    return true;
}

function readLiveTerminalHistory(saveDirectory, expected, terminal, decodeSlot) {
    resultSlotName(expected.matchKey);
    const enteredAt = new Date(expected.enteredAt).getTime();
    assert(Number.isFinite(enteredAt) && enteredAt > 0, 'Invalid entry time');
    const historyFile = path.join(saveDirectory, `DNDRglHistory3745_${expected.matchKey}.sav`);
    const historyRows = readFreshSlot(historyFile, enteredAt, 512 * 1024, decodeSlot);
    const deckRows = readFreshSlot(path.join(saveDirectory, format.name + '.sav'), 0, 512 * 1024, decodeSlot);
    if (!historyRows || !deckRows) return false;
    return verifyTerminalHistory(historyRows, verifyPublishedDeck(deckRows, expected), terminal);
}

function exitAckError(rows, intentRows) {
    if (rows.length !== 8 || rows[0] !== 'DND3745.RglExit.Accept.1') return 'exit-ack-format';
    if (!intentRows) return 'exit-ack-intent-unavailable';
    return rows.slice(1).every((field, index) => field === intentRows[index + 1])
        ? null : 'exit-ack-intent-mismatch';
}

// Optional observations only. They are never an inventory, a delivery receipt
// or a prerequisite for returning to the lobby.
// Historical booth receipts had only open and close. A test may also end with
// the trade tab still visible. Save only a well-formed last action from this
// run for diagnosis; this observer has no role in settlement.
function boothAction(command, result) {
    if (command === 'open' || command === 'close') return true;
    if (typeof command !== 'string' || command.length > 220 || typeof result !== 'string') return false;
    const fields = command.split('|');
    const decimal = (value, limit) => /^[1-9][0-9]{0,19}$/.test(value) && BigInt(value) <= limit;
    const uid = value => decimal(value, 18446744073709551615n);
    const item = value => /^Id_Item_[A-Za-z0-9_]{1,119}$/.test(value);
    const terms = p => decimal(p[0], 2147483647n) && decimal(p[1], 2147483647n) &&
        decimal(p[2], 374509999n) && Number(p[2]) >= 374500004;
    const failure = ['closed', 'missing', 'origin', 'busy', 'ineligible', 'short', 'changed', 'unknown', 'declined'].includes(result);
    const returned = result.split('|');
    if (fields[0] === 'pick' && fields.length === 2 && /^v2_WB_BagItem_C[A-Za-z0-9_]{1,112}$/.test(fields[1])) {
        return failure || /^pick-(?:player|bag|name|map|bits|row|duplicate|miss)$/.test(result) ||
            (returned.length === 3 && returned[0] === 'item' && uid(returned[1]) && item(returned[2]));
    }
    if (!uid(fields[1]) || !item(fields[2])) return false;
    if (fields[0] === 'quote' && fields.length === 3) {
        return failure || (returned.length === 4 && returned[0] === 'quote' && terms(returned.slice(1)));
    }
    return fields[0] === 'deal' && fields.length === 6 && terms(fields.slice(3)) && (failure || result === 'sold');
}

function visitEvidence(rows, deck, stations, stage, stock) {
    if (!Array.isArray(rows) || !stations.has(stage) || !restStage(stage)) return false;
    const planned = deck.stages[stage - 1];
    const option = Number(rows[6]);
    if (!Number.isSafeInteger(option) || option < 1 || String(option) !== rows[6]) return false;
    const item = [...planned.rewards, ...planned.rerolls][option - 1];
    if (!item || rows[4] !== String(stage) || rows[5] !== planned.nonce || rows[7] !== item.id ||
        !/^[1-9]\d{0,9}$/.test(rows[8]) || Number(rows[8]) > 2147483647) return false;
    if (stock) {
        const ids = rows.slice(10);
        return rows[9] === 'ready' && ids.length <= 50 && new Set(ids).size === ids.length &&
            ids.every(id => /^Id_Item_[A-Za-z0-9_]{1,119}$/.test(id));
    }
    const keys = ['fAttempts','cursorSeen','shelfBound','offers','merchantReady','merchantValid',
        'panelSeen','panelClosed','panelCandidates','itemCandidates','peakItems','cursor','panelOpen','panels','items','scans'];
    const limits = [2147483647,1,1,54,1,1,1,1,64,64,64,1,1,64,64,24];
    if (rows.length !== 15 || !rows[9].endsWith(';')) return false;
    const data = [...rows[9].slice(0, -1).split(';'), ...rows.slice(10)];
    if ([4, 9, 13].includes(data.length - keys.length)) {
        keys.splice(11, 0, 'interactTargetSeen', 'playerMerchantSeen', 'npcInteractTagSeen', 'npcCollisionSeen');
        limits.splice(11, 0, 1, 1, 1, 1);
        // The same schema also covers the previous 159 supplies + 50 sales.
        limits[3] = 159 + 50;
        if (data.length > keys.length) {
            keys.splice(15, 0, 'playerPrimary', 'merchantPrimary', 'npcEvent', 'merchantTarget', 'merchantHit');
            limits.splice(15, 0, 1, 1, 1, 1, 1);
            if (data.length === keys.length + 4) {
                keys.splice(20, 0, 'confirmedNpc', 'pageFound', 'boothSent', 'boothBound');
                limits.splice(20, 0, 1, 1, 1, 1);
            }
        }
    }
    return data.length === keys.length && data.every((entry, i) => {
        const prefix = keys[i] + '=';
        const number = Number(entry.slice(prefix.length));
        return entry === prefix + number && Number.isInteger(number) && number >= 0 && number <= limits[i];
    });
}

function selectRoguelike(context, get, matches, warn) {
    const selected = [];
    const gate = get(gateSlot);
    if (!gate || !matches(gate.rows, format.mode)) return selected;
    selected.push([gateSlot, gate.record]);

    function keep(name, item, verify) {
        if (!item) return null;
        try {
            const value = verify(item);
            if (value) selected.push([name, item.record]);
            return value;
        } catch (error) {
            warn('Read ' + name + ' failed: ' + error.message);
            return null;
        }
    }

    // Match the ordinary skill archive on the same gate, generation and digest.
    // A malformed diagnostic must never change the exit or the player's inventory.
    keep('skill-trace-3745.sav', get('DNDFirstFloorSkill3745_' + context.key + '.sav'),
        ({rows}) => rows.length > 4 && rows.length <= 516 && matches(rows, 'DNDSKILL3745.1'));
    const deckSlot = format.name + '.sav';
    const {deckMagic, deckDigest} = context;
    const expected = {matchKey: context.key, sourceGeneration: Number(context.generation), planDigest: context.digest,
        deckMagic, deckDigest};
    const deck = keep(deckSlot, get(deckSlot), ({rows}) => {
        if (!matches(rows, rows[0])) return null;
        return deckMagic === format.magic ? verifyPublishedDeck(rows, expected) : readDeck(rows);
    });
    // The immutable reservation maps each displayed card to its exact native UID.
    // Never pair a previous round's gear file with a new plan.
    if (deck?.magic === format.magic) {
        const gear = 'DNDRglGear3745.sav';
        const count = (format.stages - 1) * format.slots * format.rewardBanks;
        keep(gear, get(gear), ({rows}) => matches(rows, 'DND3745.RglGear.Plan.' + format.version) &&
            rows[4] === deck.deckDigest && rows[5] === String(count) && rows.length === 6 + count * 6);
    }
    const history = 'DNDRglHistory3745_' + context.key + '.sav';
    const historyRows = keep(history, get(history, gate.record.mtime), ({rows}) => {
        // ReadDeck can fail before setting the stage nonce. Only the known
        // startup event can be tied by the match-specific name and gate time.
        if (!deck || rows[0]?.startsWith('0|')) return rows.length === 1 && unboundBoot.test(rows[0]);
        verifyHistory(rows, deck);
        return rows;
    });
    if (context.entered !== null && context.entered !== undefined) {
        const result = resultSlotName(context.key);
        const current = deckMagic === format.magic || deck?.magic === format.magic;
        const admitted = Math.max(context.entered, gate.record.mtime);
        if (deck?.magic === format.magic && historyRows) {
            const stations = new Set();
            for (const row of historyRows) {
                const [number, phase, step] = row.split('|');
                if (phase === '10' && ['rest','rest-finished'].includes(step) && restStage(Number(number))) {
                    stations.add(Number(number));
                }
            }
            for (const stage of stations) {
                const name = 'DNDRglVisit3745_' + context.key + '_' + stage + '.sav';
                keep(name, get(name, admitted), ({rows}) =>
                    matches(rows, 'DND3745.RglVisit.1') && visitEvidence(rows, deck, stations, stage, false));
            }
            if (stations.size) {
                const receipt = 'DNDRglBoothAck3745_' + context.key + '.sav';
                keep(receipt, get(receipt, admitted), ({rows}) => rows.length === 10 &&
                    matches(rows, 'DND3745.RglBooth.Receipt.1') && stations.has(Number(rows[4])) &&
                    rows[5] === deck.stages[Number(rows[4]) - 1]?.nonce && boothAction(rows[6], rows[9]));
                const name = 'DNDRglShop3745_' + context.key + '.sav';
                keep(name, get(name, admitted), ({rows}) =>
                    matches(rows, 'DND3745.RglShop.Stock.1') && visitEvidence(rows, deck, stations, Number(rows[4]), true));
            }
        }
        const intentRows = keep(result, get(result, admitted), ({rows, record}) => {
            const terminal = readResultSlot(record.bytes, {...expected, deckMagic: current ? format.magic : undefined}, () => rows);
            if (!terminal) return false;
            const identity = {...expected, generation: expected.sourceGeneration};
            assert.equal(terminal.stageNonce, stageNonce(identity, terminal.stage), 'Result belongs to another stage');
            if (current) {
                assert(deck && historyRows, 'Missing published deck or terminal history');
                verifyTerminalHistory(historyRows, deck, terminal);
            }
            return rows;
        });
        if (intentRows) keep(exitAckSlot, get(exitAckSlot, admitted), ({rows}) => {
            const error = exitAckError(rows, intentRows);
            assert(!error, 'Invalid Roguelike exit acknowledgement (' + error + ')');
            return true;
        });
    }
    keep(faultSlot, get(faultSlot, gate.record.mtime), ({rows}) => matches(rows, format.mode));
    return selected;
}

module.exports = {directorStepError, exitAckError, exitAckSlot, historyOrderError, historyRoomMatches, itemOffer,
    readLiveTerminalHistory, selectedBoss, selectRoguelike, stageHistoryAudit, verifyPublishedDeck, verifyTerminalHistory};

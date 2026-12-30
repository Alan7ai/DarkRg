'use strict';

const assert = require('node:assert/strict');
const {bytes, json} = require('./evidence.cjs');
const {decodeSlot} = require('../../../framework/layout/slot.cjs');
const {fromSlot: deathFromSlot} = require('../../../framework/server/Read-Death3744.cjs');
const {findLobby} = require('../../../framework/server/candidate-controller-3744/Read-Abandon3745.cjs');
const {readResultSlot, resultSlotName} = require('../../ue_exit/read-result.cjs');
const {expectedResult, selectOperation, readSettlement} = require('../../controller/Read-RglikeSettlement3745.cjs');
const {verifyPublishedDeck, verifyTerminalHistory} = require('../../controller/archive-evidence.cjs');
const {format} = require('../../core/plan.cjs');

function matchedGlobalSlot(profile, name, enteredAt, schema, count, matchKey) {
    const slot = bytes(profile, name, 65536);
    if (!slot || slot.mtime < enteredAt) return null;
    const rows = decodeSlot(slot.content);
    assert(rows[0] === schema && rows.length === count, `Unrecognized native slot: ${name}`);
    return rows[1] === matchKey ? {...slot, rows} : null;
}

function death({profile, round, prepared, plan, check, enteredAt}) {
    const archived = json(round, 'death-request.json');
    let raw = matchedGlobalSlot(profile, 'DNDDeath3744.sav', enteredAt, 'DND3744.Death.1', 6, plan.matchKey);
    const saved = json(round, 'death-native.json', 131072);
    if (saved) {
        assert(Number.isFinite(saved.slotMtime) && saved.slotMtime >= enteredAt && typeof saved.content === 'string',
            'Archived native death source is older than this round');
        const content = Buffer.from(saved.content, 'base64');
        assert(content.length && content.length <= 65536 && content.toString('base64') === saved.content &&
            (!raw || content.equals(raw.content)), 'Native death slot and archive disagree');
        raw = {content};
    }
    if (!raw) {
        assert(!archived, 'Archived death request is missing matching native evidence');
        return null;
    }
    const request = deathFromSlot(raw.content, prepared, plan, check);
    assert(request, 'Native death generation or plan conflicts with the admitted round');
    if (archived) assert.deepEqual(archived, request, 'Archived death differs from native evidence');
    const {accountId, characterId, matchId, ...details} = request;
    return details;
}

function resultCopies({profile, round, plan, enteredAt}) {
    const file = resultSlotName(plan.matchKey);
    const records = [bytes(profile, file, 16384), bytes(round, file, 16384)].filter(Boolean);
    if (!records.length) return null;
    for (const record of records) {
        assert(record.mtime >= enteredAt && record.content.length > 0, 'Native result slot is older than the admitted round or incomplete');
        assert(record.content.equals(records[0].content), 'Native result slot and archive disagree');
    }
    return records[0].content;
}

function hasTerminalSignal(context) {
    const {profile, plan, enteredAt} = context;
    return Boolean(resultCopies(context) ||
        matchedGlobalSlot(profile, 'DNDDeath3744.sav', enteredAt, 'DND3744.Death.1', 6, plan.matchKey) ||
        matchedGlobalSlot(profile, 'DNDAbandon3745.sav', enteredAt, 'DND3745.Abandon.1', 5, plan.matchKey));
}

function verifySavedHistory({round, profile, enteredAt}, expected, terminal) {
    const copies = name => [bytes(round, name, 512 * 1024), bytes(profile, name, 512 * 1024)].filter(Boolean);
    const decks = copies(format.name + '.sav');
    const histories = copies(`DNDRglHistory3745_${expected.matchKey}.sav`).filter(record => record.mtime >= enteredAt);
    assert(decks.length > 0 && histories.length > 0, 'Missing published deck or terminal history for Roguelike recovery');
    const [deck] = decks.map(record => verifyPublishedDeck(decodeSlot(record.content), expected));
    const decoded = histories.map(record => decodeSlot(record.content));
    for (const rows of decoded) verifyTerminalHistory(rows, deck, terminal);
    return true;
}

function settlement(context, entry, native) {
    const {round, prepared} = context;
    const result = resultCopies(context);
    const archivedTerminal = json(round, 'rglike-terminal.json');
    const archivedRequest = json(round, 'final-request.json');
    if (!native && !result && !archivedTerminal && !archivedRequest) return null;
    if (!native && result && !archivedTerminal && !archivedRequest && !context.observedEscape?.accepted) {
        // The director arms the portal *after* writing this file. A valid
        // intent alone never proves delivery, even for a final Boss.
        const expected = expectedResult(prepared, entry);
        const intent = readResultSlot(result, expected, decodeSlot);
        assert(intent, 'Unconfirmed intention belongs to another match');
        selectOperation(intent, expected);
        return {unconfirmed: true};
    }
    assert(result && native, 'Roguelike final capture and corresponding native result slot are both required');
    const resolved = readSettlement(prepared, entry, native,
        expected => readResultSlot(result, expected, decodeSlot),
        (expected, terminal) => verifySavedHistory(context, expected, terminal));
    assert(resolved, 'Native result slot belongs to a different match, generation or plan');
    if (archivedTerminal) assert.deepEqual(archivedTerminal, resolved.terminal, 'Archived terminal disagrees with native slot');
    return {...resolved, archivedRequest};
}

function abandonment({round, profile, owned, enteredAt, prepared, plan, check}) {
    const archived = json(round, 'abandon-evidence.json');
    const archivedSlot = bytes(round, 'abandon-transition.sav', 65536);
    const raw = matchedGlobalSlot(profile, 'DNDAbandon3745.sav', enteredAt, 'DND3745.Abandon.1', 5, plan.matchKey);
    if (!archived && !archivedSlot && !raw) return null;
    assert(raw || (archived && archivedSlot), 'Archived abandonment lacks the original slot time');
    if (raw && archivedSlot) assert(raw.content.equals(archivedSlot.content), 'Native and archived abandonment slots disagree');
    const transition = raw ?? archivedSlot;
    const rows = raw?.rows ?? decodeSlot(transition.content);
    const generation = prepared.sourceGeneration;
    const expected = ['DND3745.Abandon.1', plan.matchKey, String(generation), check.planHash, 'level-transition'];
    assert.deepEqual(rows, expected, 'Native lobby transition belongs to a different match, generation or plan');
    const slotAt = raw ? Math.trunc(raw.mtime) : Date.parse(archived.slotMtimeUtc);
    assert(Number.isFinite(slotAt) && slotAt >= enteredAt, 'Native lobby transition is older than the admitted round');
    const gameLog = bytes(owned, 'game.log', 8 * 1024 * 1024, {tail: true});
    const lobby = gameLog && findLobby(gameLog.content.toString('utf8'), enteredAt, slotAt);
    assert(lobby, 'Owned game log does not confirm this lobby transition');
    const request = {
        accountId: prepared.accountId, characterId: prepared.characterId, matchId: prepared.matchId,
        matchKey: plan.matchKey, generation, planHash: check.planHash, reason: 'native-level-transition-to-lobby',
        transition: 'LevelTransition', lobbyLoaded: true, managerDead: false, managerExtracted: false, firstLocalRole: true,
    };
    const slotMtimeUtc = new Date(slotAt).toISOString();
    if (archived) {
        assert.deepEqual(archived.request, request, 'Archived lobby request disagrees with the native transition');
        assert.deepEqual(archived.lobby, lobby, 'Archived lobby chronology disagrees with the owned log');
        assert.equal(Date.parse(archived.slotMtimeUtc), slotAt, 'Archived transition timestamp disagrees with native slot');
    }
    const {accountId, characterId, matchId, ...details} = request;
    return {...details, slotMtimeUtc, lobbyLoadedAt: lobby.completedAt, lobbyLoadStartedAt: lobby.loadAt};
}

module.exports = {abandonment, death, hasTerminalSignal, settlement};

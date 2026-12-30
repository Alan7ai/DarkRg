'use strict';

const assert = require('node:assert/strict');
const path = require('node:path');
const {format, stageNonce} = require('../core/plan.cjs');
const {readLiveTerminalHistory} = require('../controller/archive-evidence.cjs');
const {publishedDeck} = require('../controller/Read-RglikeSettlement3745.cjs');
const {readRglResult} = require('../ue_exit/read-result.cjs');
const {decodeSlot} = require('../../framework/layout/slot.cjs');

const saveDirectory = path.resolve(__dirname,'../../runtime/lower-floor-3744/client-profile/Saved/SaveGames');

function requireTerminal(prepared, snapshot, match, operation, request) {
    assert(prepared?.roundMode==='rglike' && prepared.matchId===match.id &&
        prepared.characterId===match.character_id && prepared.rglike.runId===snapshot.rglike.runId,
        'Roguelike settlement requires the current published run');
    const identity = prepared.rglikePlan;
    assert(identity?.generation===prepared.sourceGeneration, 'Roguelike plan identity unavailable');
    const gear = snapshot.rglike.gear;
    const deck = publishedDeck(identity);
    if (gear?.version === format.version || deck.deckMagic === format.magic) {
        assert(gear?.version === format.version && deck.deckMagic === format.magic && gear.deckDigest === deck.deckDigest &&
            gear.matchKey === identity.matchKey && gear.generation === identity.generation && gear.planDigest === identity.planDigest,
        'Roguelike terminal deck differs from the reserved plan');
    }
    const expected = {...identity, ...deck, sourceGeneration:identity.generation, enteredAt:snapshot.inventoryEntryCapture?.capturedAt};
    const terminal = readRglResult(saveDirectory, expected, decodeSlot);
    assert(terminal, 'Native Roguelike terminal evidence unavailable');
    assert.deepEqual(request.rglikeTerminal,terminal,'Roguelike terminal evidence differs from the active run');
    assert.equal(terminal.stageNonce,stageNonce(identity,terminal.stage),'Roguelike terminal stage nonce mismatch');
    if (deck.deckMagic === format.magic) {
        assert(readLiveTerminalHistory(saveDirectory, expected, terminal, decodeSlot),
            'Native Roguelike terminal history unavailable');
    }
    const cleared = operation==='rglike-cleared';
    assert.equal(terminal.outcome,cleared?'cleared':'withdrawn','Roguelike settlement outcome mismatch');
    assert.equal(request.capture?.phase,cleared?'rglike-cleared':'final','Roguelike settlement phase mismatch');
    const extraction=request.capture.extraction;
    assert(extraction?.kind==='native-extraction-accepted' && extraction.accepted===true &&
        Number.isSafeInteger(extraction.sequence) && extraction.sequence>0,
        'Roguelike settlement requires accepted native extraction');
}

module.exports = {requireTerminal};

'use strict';

const assert = require('node:assert/strict');
const path = require('node:path');
const test = require('node:test');
const {encodeSlot, decodeSlot} = require('../../../framework/layout/slot.cjs');
const {Codec} = require('../../../runtime/lower-floor-3744/backend/src/protocol/codec.cjs');
const {loadSchema} = require('../../../runtime/lower-floor-3744/backend/src/protocol/schema.cjs');
const {buildDeck, deckEvents, gearEvents} = require('../../core/plan.cjs');
const {prepareGear, gearVersion, rewardedStages, cardsPerStage, rewardLootFields} = require('../../ue_gear/prepare.cjs');
const {simulate, verifyStacking} = require('./simulate.cjs');

function fixture() {
    const codec = new Codec(loadSchema(path.resolve(__dirname, '../../../research/evidence/descriptors')));
    const identity = {matchKey: '4567'.repeat(8), generation: 17, planDigest: '89ab'.repeat(16)};
    const deck = buildDeck({seed: '507', identity});
    assert.equal(cardsPerStage, 18);
    for (const stage of deck.stages.slice(0, rewardedStages)) {
        assert.equal(stage.rewards.length, 3);
        assert.equal(stage.rerolls.length, 15);
    }
    assert.deepEqual([deck.stages.at(-1).rewards, deck.stages.at(-1).rerolls], [[], []]);
    const items = prepareGear(deck, codec,
        (stage, card) => String(9200190010000000000n + BigInt((stage - 1) * cardsPerStage + card)));
    const deckBuffer = encodeSlot(deckEvents(deck));
    const gearRows = gearEvents(deck, {...identity, version: gearVersion, deckDigest: deck.deckDigest, items});
    const gearBuffer = encodeSlot(gearRows);
    assert.equal(gearRows.length, 1518);
    assert.equal(gearRows[0], 'DND3745.RglGear.Plan.3');
    assert.equal(gearRows[5], '252');
    assert.equal(new Set(items.map(item => item.uid)).size, 252);
    for (const [index, {stage, card, itemId, uid}] of items.entries()) {
        assert.equal(stage, 1 + Math.floor(index / cardsPerStage));
        assert.equal(card, 1 + index % cardsPerStage);
        const hand = [...deck.stages[stage - 1].rewards, ...deck.stages[stage - 1].rerolls];
        assert.equal(hand[card - 1].kind, 'gear');
        assert.equal(itemId, hand[card - 1].id);
        const wire = Buffer.from(gearRows[6 + index * 6 + 5], 'hex');
        const {characterDataBase} = codec.decode('DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES', wire);
        assert.equal(characterDataBase.CharacterItemList.length, 1);
        const native = characterDataBase.CharacterItemList[0];
        assert.deepEqual([native.itemId, native.itemUniqueId, native.inventoryId, native.itemCount],
            [itemId, BigInt(uid), 2, 1]);
        assert.deepEqual([native.lootState, native.tradable, native.originType],
            [rewardLootFields.lootState, rewardLootFields.tradable, rewardLootFields.originType]);
    }

    const selected = deck.stages.slice(0, rewardedStages).map((_, index) => {
        const option = index === rewardedStages - 1 ? cardsPerStage : index + 1;
        return items[index * cardsPerStage + option - 1];
    });
    const equippedStages = selected.slice(0, 4).map(({stage}) => stage);
    const requests = selected.map(({stage, stageNonce, card, itemId}) => encodeSlot([
        'DND3745.RglGear.Request.1', identity.matchKey, String(identity.generation), identity.planDigest,
        String(stage), stageNonce, String(card), itemId, String(stage * 3),
    ]));
    const floorRequests = deck.stages.map(({index, nonce, rooms}) => {
        const option = index === 5 ? 3 : index === 10 ? 2 : (index - 1) % rooms.length + 1;
        return encodeSlot(['DND3745.RglFloor.Request.1', identity.matchKey, String(identity.generation),
            identity.planDigest, String(index), nonce, String(option), rooms[option - 1].id, deck.deckDigest]);
    });
    return {deckBuffer, gearBuffer, requests, selected, floorRequests, equippedStages};
}

test('252 reserved reward options and 15 room admissions round-trip through the compiled bridge', async () => {
    const {deckBuffer, gearBuffer, requests, selected, floorRequests, equippedStages} = fixture();
    const result = await simulate({deckBuffer, gearBuffer, requests, equippedStages, floorRequests});
    assert.deepEqual(result.uids, selected.map(item => item.uid));
    assert.deepEqual(result.inventoryIds, selected.map(({stage}) => equippedStages.includes(stage) ? 3 : 2));
    assert.deepEqual(result.receipts.map(decodeSlot), requests.map(buffer => [
        'DND3745.RglGear.Receipt.1', ...decodeSlot(buffer).slice(1), 'granted',
    ]));
    assert.deepEqual(result.floorReceipts.map(decodeSlot), floorRequests.map((buffer, index) => [
        'DND3745.RglFloor.Receipt.1', ...decodeSlot(buffer).slice(1), String(2021 + Math.floor(index / 5)),
    ]));
});

test('a single late stage can be replayed without materializing unrequested offers', async () => {
    const {deckBuffer, gearBuffer, requests, selected} = fixture();
    const stage = 14;
    const result = await simulate({deckBuffer, gearBuffer, requests: [requests[stage - 1]]});
    assert.deepEqual(result.uids, [selected[stage - 1].uid]);
    assert.deepEqual(result.inventoryIds, [2]);
    assert.deepEqual(result.receipts.map(decodeSlot), [[
        'DND3745.RglGear.Receipt.1', ...decodeSlot(requests[stage - 1]).slice(1), 'granted',
    ]]);
});

test('consumable reservations require a one-item change or the exact reserved UID on readback', async () => {
    await verifyStacking(fixture());
});

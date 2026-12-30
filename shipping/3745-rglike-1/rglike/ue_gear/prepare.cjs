'use strict';

const {isAllowedItem, isStageReward} = require('../gear_pool/offers.cjs');
const {items: catalogItems} = require('../gear_pool/catalog.json');
const {readRolledCard} = require('../gear_pool/rolled_card.cjs');
const {isDeepStrictEqual} = require('node:util');
const {format, maxRewardWireBytes, stageNonce} = require('../core/plan.cjs');

const wireType = 'DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES';
const gearVersion = format.version;
const rewardedStages = format.stages - 1;
const cardsPerHand = format.slots;
const cardsPerStage = format.rewardBanks * cardsPerHand;
const rewardLootFields = Object.freeze({lootState: 2, tradable: 1, originType: 0});

function prepareGear(deck, codec, reserveId) {
  if (deck?.magic !== format.magic || !Array.isArray(deck.stages) || deck.stages.length !== format.stages ||
      typeof codec?.encode !== 'function' || typeof reserveId !== 'function') {
    throw new TypeError('Missing verified reward plan, item codec, or ID reservation');
  }

  const tier = deck.tier === undefined ? 1 : deck.tier;
  const used = new Set();
  return Array.from(deck.stages, (stage, index) => {
    const number = index + 1;
    const rewarded = number <= rewardedStages;
    const handSize = rewarded ? cardsPerHand : 0;
    const rerollSize = rewarded ? cardsPerStage - cardsPerHand : 0;
    if (stage?.index !== number || stage.tier !== (tier === 1 ? undefined : tier) ||
        !/^[0-9a-f]{32}$/.test(stage.nonce) ||
        stage.nonce !== stageNonce(deck, number) ||
        !Array.isArray(stage.rewards) || stage.rewards.length !== handSize ||
        !Array.isArray(stage.rerolls) || stage.rerolls.length !== rerollSize) {
      throw new Error(`Invalid reward stage ${number}`);
    }
    const choices = [...stage.rewards, ...stage.rerolls];
    if (choices.some(card => card?.kind !== 'gear' || !isAllowedItem(card.kind, card.id) ||
        !isStageReward(tier, number, card.id))) {
      throw new Error(`Unknown native reward item at stage ${number}`);
    }
    if (new Set(choices.map(card => catalogItems[card.id].family)).size !== choices.length) {
      throw new Error(`Duplicate reward item at stage ${number}`);
    }

    return choices.map((choice, index) => {
      const card = index + 1;
      const properties = readRolledCard(choice);
      const uid = reserveId(number, card);
      if (typeof uid !== 'string' || !/^[1-9][0-9]{0,18}$/.test(uid) ||
          BigInt(uid) <= 0x7fffffffn || BigInt(uid) > 0x7fffffffffffffffn || used.has(uid)) {
        throw new Error(`Missing unique reserved reward ID at stage ${number}, card ${card}`);
      }
      used.add(uid);
      const payload = {
        itemId: choice.id, itemUniqueId: uid, itemCount: 1, inventoryId: 2, slotId: 0, ...rewardLootFields,
        ...properties,
      };
      const wire = codec.encode(wireType, {
        result: 1,
        characterDataBase: {CharacterItemList: [payload]},
      });
      if (!Buffer.isBuffer(wire) || !wire.length || wire.length > maxRewardWireBytes) {
        throw new Error(`Invalid native one-item input at stage ${number}`);
      }
      // An omitted repeated field decodes to an empty list for white equipment.
      // Never let an encoding/schema change silently strip a displayed stat.
      const decoded = codec.decode(wireType, wire)?.characterDataBase?.CharacterItemList?.[0];
      for (const [field, expected] of Object.entries(properties)) {
        if (!decoded || !isDeepStrictEqual(decoded[field] ?? [], expected)) {
          throw new Error(`Reward attribute wire mismatch at stage ${number}, card ${card}: ${field}`);
        }
      }
      return {stage: number, stageNonce: stage.nonce, card, uid, itemId: choice.id, wire44Hex: wire.toString('hex')};
    });
  }).flat();
}

module.exports = {prepareGear, gearVersion, rewardedStages, cardsPerStage, rewardLootFields};

'use strict';

const {createHash} = require('node:crypto');
const {isDeepStrictEqual} = require('node:util');
const {deckEvents} = require('../core/plan.cjs');
const {prepareGear, gearVersion, rewardedStages, cardsPerStage, rewardLootFields} = require('../ue_gear/prepare.cjs');
const {requireBarbarian, roguelikeItemAllocator, starterItemsFromSnapshot} = require('./barbarian-entry.cjs');

const lobbyCharacterInfo = 'DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES';

// Each one-item message must retain the exact item and ID on the real native
// wire. Decode it before reserving so a schema change leaves no partial table.
function checkGearWire(codec, items) {
  for (const {itemId, uid, stage, card, wire44Hex} of items) {
    const {result, characterDataBase} = codec.decode(lobbyCharacterInfo, Buffer.from(wire44Hex, 'hex'));
    const rows = characterDataBase?.CharacterItemList;
    const item = rows?.[0];
    if (result !== 1 || rows?.length !== 1 || item.itemId !== itemId || String(item.itemUniqueId) !== uid ||
        item.inventoryId !== 2 || item.itemCount !== 1 || (item.slotId ?? 0) !== 0 ||
        item.lootState !== rewardLootFields.lootState || item.tradable !== rewardLootFields.tradable ||
        item.originType !== rewardLootFields.originType) {
      throw new Error(`Roguelike reward item wire mismatch at stage ${stage}, card ${card}`);
    }
  }
}

function bindPreparedGear(store, {accountId, characterId, matchId, runId, deck, codec}) {
  deckEvents(deck);
  const {matchKey, generation, planDigest, deckDigest} = deck;
  const expectedKey = createHash('sha256').update(matchId).digest('hex').slice(0, 32);
  if (matchKey !== expectedKey || typeof runId !== 'string' || !runId || typeof codec?.decode !== 'function') {
    throw new Error('Roguelike reward plan does not match the prepared round');
  }

  return store.tx(() => {
    const character = store.getCharacter(accountId, characterId);
    requireBarbarian(character.class_id);
    const lease = store.db.prepare('SELECT state, entry_revision, snapshot FROM matches WHERE id=? AND character_id=?')
      .get(matchId, characterId);
    if (lease?.state !== 'prepared' || lease.entry_revision !== character.revision) {
      throw new Error('Roguelike reward gear requires a current prepared lease');
    }
    const snapshot = JSON.parse(lease.snapshot);
    const marker = snapshot.rglike;
    if (snapshot.roundMode !== 'rglike' || marker?.runId !== runId || snapshot.inventoryCaptureBinding?.runId !== runId) {
      throw new Error('Roguelike reward gear requires its bound mode and run');
    }
    const starterIds = new Set(starterItemsFromSnapshot(marker).map(item => item.id));
    const previous = marker.gear;
    if (previous !== undefined && (previous?.version !== gearVersion || previous.matchKey !== matchKey ||
        previous.generation !== generation || previous.planDigest !== planDigest || previous.deckDigest !== deckDigest)) {
      throw new Error('Roguelike reward plan changed for this match');
    }

    const reserveId = previous
      ? (stage, card) => previous.items?.[(stage - 1) * cardsPerStage + card - 1]?.uid
      : roguelikeItemAllocator(store.db);
    const items = prepareGear(deck, codec, reserveId);
    if (items.length !== rewardedStages * cardsPerStage || items.some(item => starterIds.has(item.uid))) {
      throw new Error('Roguelike reward reservation overlaps the entry loadout');
    }
    checkGearWire(codec, items);
    const gear = {version: gearVersion, matchKey, generation, planDigest, deckDigest, items};
    if (previous) {
      if (!isDeepStrictEqual(previous, gear)) throw new Error('Roguelike reward reservation changed during retry');
      return previous;
    }

    marker.gear = gear;
    store.db.prepare('UPDATE matches SET snapshot=? WHERE id=?').run(JSON.stringify(snapshot), matchId);
    return gear;
  });
}

module.exports = {bindPreparedGear};

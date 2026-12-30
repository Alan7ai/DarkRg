'use strict';

const path = require('node:path');

const settlementKind = 'rglike-return-v1';
const successfulOutcomes = new Set(['extracted', 'cleared']);
const failureEvidence = Object.freeze({
  dead: ['inventoryDeath', 'player-health-zero'],
  abandoned: ['inventoryAbandon', 'native-level-transition-to-lobby'],
});

function starterIds(marker) {
  const items = [marker.starterItemUniqueId];
  if (marker.version === 2) {
    if (!Array.isArray(marker.starterConsumableUniqueIds) || marker.starterConsumableUniqueIds.length !== 3)
      throw new Error('Invalid Roguelike starter inventory binding');
    items.push(...marker.starterConsumableUniqueIds);
  }
  const ids = new Set(items);
  if (ids.size !== items.length || items.some(id => typeof id !== 'string' || !/^[1-9][0-9]{0,19}$/.test(id)))
    throw new Error('Invalid Roguelike starter inventory binding');
  return ids;
}

function getFailureReceipt(outcome, match, snapshot, result) {
  const [key, reason] = failureEvidence[outcome];
  if (result || match.state !== 'aborted' || snapshot[key]?.reason !== reason)
    throw new Error('Roguelike failure has no matching confirmed outcome');
  return {
    kind: settlementKind, matchId: match.id, characterId: match.character_id,
    runId: snapshot.rglike.runId, state: 'aborted', outcome, itemCount: 0,
  };
}

// Installed beside the existing native inventory and courier Store modules.
// Successful calls come from the round adjudicator after the native terminal
// event. Inventory correlation cannot establish stage completion by itself.
function createSettlement(storeDirectory) {
  const inventoryCapture = require(path.join(storeDirectory, 'match-inventory-capture.cjs'));
  const {validateCapture} = require(path.join(storeDirectory, 'courier-room.cjs'));
  const {goldBalance} = require(path.join(storeDirectory, 'local-gold.cjs'));
  const {allocatePersistentItemId} = require(path.join(storeDirectory, 'native-item-identity.cjs'));

  function verifyFinalCapture(character, match, snapshot, outcome, capture, initialIds) {
    const entry = snapshot.inventoryEntryCapture;
    if (!entry || !Array.isArray(entry.items) || entry.items.length !== initialIds.size ||
        new Set(entry.items.map(item => item?.id)).size !== initialIds.size ||
        entry.items.some(item => !initialIds.has(item?.id)) ||
        !Array.isArray(capture?.items) || capture.items.length > 1024)
      throw new Error('Bound Roguelike entry and complete terminal inventory required');

    if (outcome === 'extracted') {
      inventoryCapture.capture(capture, {
        binding: snapshot.inventoryCaptureBinding, accountId: character.account_id,
        characterId: character.id, matchId: match.id, phase: 'final', entry, items: capture.items,
      });
    } else {
      const capturedAt = Date.parse(capture.capturedAt);
      const characterBinding = capture.nativeCharacterBinding;
      if (capture.version !== 1 || capture.phase !== 'rglike-cleared' ||
          capture.accountId !== character.account_id || capture.characterId !== character.id ||
          capture.matchId !== match.id || capture.playerKey !== entry.playerKey ||
          capture.worldKey !== entry.worldKey || !Number.isSafeInteger(capture.sequence) ||
          capture.sequence <= entry.sequence || !Number.isFinite(capturedAt) ||
          capturedAt < Date.parse(entry.capturedAt) || !snapshot.inventoryCaptureBinding ||
          !Array.isArray(capture.errors) || capture.errors.length ||
          !Array.isArray(capture.inventories) || capture.inventories.length !== 2 ||
          JSON.stringify(inventoryCapture.binding(capture.binding)) !==
            JSON.stringify(snapshot.inventoryCaptureBinding) ||
          (characterBinding && (characterBinding.kind !== 'selected-character-in-world' ||
            characterBinding.accountId !== character.account_id || characterBinding.characterId !== character.id ||
            characterBinding.controlled !== true || typeof characterBinding.pawnKey !== 'string' ||
            !characterBinding.pawnKey || characterBinding.pawnKey.length > 256 ||
            capture.playerKey !== `character:${character.account_id}:${character.id}`))) {
        throw new Error('Invalid or stale Roguelike clear inventory');
      }
      if (inventoryCapture.itemFingerprint(capture.items) !== capture.itemsSHA256)
        throw new Error('Roguelike clear inventory digest mismatch');
    }
  }

  function shipments(db, matchId, items, observedIds) {
    if (!items.length) return;
    const usedByItems = db.prepare('SELECT 1 FROM items WHERE id=?');
    const usedByParcels = db.prepare('SELECT 1 FROM express_items WHERE native_id=? OR ticket=?');
    const usedByIdentities = db.prepare('SELECT 1 FROM match_item_identities WHERE persistent_item_id=?');
    const reserved = new Set(observedIds);
    const nextId = () => {
      const id = allocatePersistentItemId(candidate => reserved.has(candidate) ||
        Boolean(usedByItems.get(candidate) || usedByParcels.get(candidate, candidate) || usedByIdentities.get(candidate)));
      reserved.add(id);
      return id;
    };

    const parcels = items.map(({id, payload}) => ({
      ticket: nextId(), observedId: id, payload: {...payload, itemUniqueId: nextId()},
    }));
    db.prepare('INSERT INTO express_shipments(match_id,manifest) VALUES(?,?)')
      .run(matchId, JSON.stringify(parcels.map(parcel => parcel.payload)));
    const insertParcel = db.prepare('INSERT INTO express_items(ticket,match_id,native_id,payload) VALUES(?,?,?,?)');
    const mapIdentity = db.prepare('INSERT INTO match_item_identities VALUES(?,?,?)');
    for (const {ticket, observedId, payload} of parcels) {
      // Checkout uses native_id for the claimed item. Fresh persistent IDs
      // stop world IDs reused in later runs from colliding in the lobby.
      insertParcel.run(ticket, matchId, payload.itemUniqueId, JSON.stringify(payload));
      mapIdentity.run(matchId, observedId, payload.itemUniqueId);
    }
  }

  return function settleRun(store, {accountId, characterId, matchId, runId, outcome, capture}) {
    if (typeof outcome !== 'string' || (!successfulOutcomes.has(outcome) && !Object.hasOwn(failureEvidence, outcome)))
      throw new Error('Unknown Roguelike outcome');
    return store.tx(() => {
      const character = store.getCharacter(accountId, characterId);
      const {db} = store;
      const match = db.prepare('SELECT * FROM matches WHERE id=? AND character_id=?').get(matchId, characterId);
      if (!match) throw new Error('Roguelike match ownership mismatch');
      const snapshot = JSON.parse(match.snapshot);
      const marker = snapshot.rglike;
      if (snapshot.roundMode !== 'rglike' || ![1, 2].includes(marker?.version) ||
          typeof runId !== 'string' || !runId || marker.runId !== runId ||
          snapshot.inventoryCaptureBinding?.runId !== runId)
        throw new Error('Unbound Roguelike match');
      const initialIds = starterIds(marker);

      const previous = db.prepare('SELECT fingerprint,receipt FROM settlements WHERE match_id=?').get(matchId);
      if (!successfulOutcomes.has(outcome)) return getFailureReceipt(outcome, match, snapshot, previous);
      verifyFinalCapture(character, match, snapshot, outcome, capture, initialIds);
      const fingerprint = JSON.stringify({kind: settlementKind, runId, outcome, digest: capture.itemsSHA256});
      if (previous) {
        if (match.state !== 'extracted' || previous.fingerprint !== fingerprint)
          throw new Error('Conflicting Roguelike settlement replay');
        return JSON.parse(previous.receipt);
      }
      if (match.state !== 'entered' || snapshot.inventoryDeath || snapshot.inventoryAbandon)
        throw new Error('Roguelike match cannot return items');

      // Reuse native bag/equipment rules and the actual carry snapshot. RGL
      // bonuses live in arena state and are never written into these SItems.
      validateCapture(store, character, match, capture, capture.phase);
      // Check the same wallet semantics used by the ordinary merchants
      // before creating any irreversible transfer or blocking the wallet.
      try {
        goldBalance({items: capture.items}, {inventoryIds: [2]});
      } catch (cause) {
        throw new Error('Invalid gold or container balance in arena return', {cause});
      }
      const items = capture.items.filter(item => !initialIds.has(item.id));
      const ordinaryCarryIds = new Set(snapshot.items.map(item => item.id));
      const candidates = items.map(item => item.id);
      const duplicateOrdinaryItem = db.prepare(
        'SELECT 1 FROM items WHERE id IN (SELECT value FROM json_each(?)) LIMIT 1',
      ).get(JSON.stringify(candidates));
      if (duplicateOrdinaryItem || candidates.some(id => ordinaryCarryIds.has(id)))
        throw new Error('Ordinary inventory item appeared in the Roguelike return');

      shipments(db, matchId, items, [...initialIds, ...capture.items.map(item => item.id)]);
      const receipt = {
        kind: settlementKind, matchId, characterId, runId, outcome, state: 'extracted',
        itemCount: items.length, capturedAt: capture.capturedAt, captureSequence: capture.sequence,
      };
      db.prepare('INSERT INTO settlements(match_id,fingerprint,receipt) VALUES(?,?,?)')
        .run(matchId, fingerprint, JSON.stringify(receipt));
      db.prepare("UPDATE matches SET state='extracted' WHERE id=?").run(matchId);
      return receipt;
    });
  };
}

let installedSettlement;
function settleRun(store, request) {
  installedSettlement ??= createSettlement(__dirname);
  return installedSettlement(store, request);
}

module.exports = {createSettlement, settleRun};

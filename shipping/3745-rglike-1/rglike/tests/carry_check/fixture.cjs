'use strict';

const assert = require('node:assert/strict');
const {createHash, randomUUID} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

const candidate = path.resolve(__dirname, '../../..');
const instance = 'runtime/lower-floor-3744';
const backend = `${instance}/backend`;
const runId = () => `carry-check-${randomUUID()}`;
const stamp = Date.parse('2026-12-26T12:00:00Z');
const iso = (delta = 0) => new Date(stamp + delta).toISOString();

function copyRuntime(target) {
  const files = [
    `${backend}/src`, `${backend}/config`, 'backend/src/app/tutorial-live-input.cjs',
    'rglike/entry/barbarian-entry.cjs', 'rglike/core/plan.cjs', 'rglike/core/format.json',
    'rglike/entry/gear-prepare.cjs', 'rglike/ue_gear/prepare.cjs',
    'rglike/gear_pool',
    'rglike/rooms/rooms.json',
    'rglike/server/terminal.cjs', 'rglike/ue_exit/read-result.cjs',
    'rglike/controller/archive-evidence.cjs', 'rglike/controller/Read-RglikeSettlement3745.cjs',
    'framework/core', 'framework/layout', 'framework/generation',
    'research/evidence/ruins-5x5-20261108/generator/catalog.json',
    'research/evidence/3094-native-all-item-catalog.json',
  ];
  for (const name of files) {
    fs.cpSync(path.join(candidate, name), path.join(target, name), {recursive: true});
  }
}

function createFixture(t, root) {
  const fromRoot = file => require(path.join(root, file));
  const fromBackend = file => fromRoot(`${backend}/src/${file}`);
  const {Store} = fromBackend('store/store.cjs');
  const {shape, cells, placement, storageKey} = fromBackend('store/inventory-rules.cjs');
  const {goldBalance} = fromBackend('store/local-gold.cjs');
  const {itemFingerprint} = fromBackend('store/match-inventory-capture.cjs');
  const {loadSchema} = fromBackend('protocol/schema.cjs');
  const {Application} = fromBackend('app/application.cjs');
  const {TutorialInventoryControl} = fromBackend('app/tutorial-inventory-control.cjs');
  const {settleRun} = fromBackend('store/rglike-settle-run.cjs');
  const {initializationPlan} = fromBackend('app/character-defaults.cjs');
  const {BARBARIAN} = fromRoot('rglike/entry/barbarian-entry.cjs');
  const {encodeSlot, decodeSlot} = fromRoot('framework/layout/slot.cjs');
  const {readResultSlot, resultSlotName} = fromRoot('rglike/ue_exit/read-result.cjs');
  const {stageNonce} = fromRoot('rglike/core/plan.cjs');
  const directory = path.join(root, 'runtime/runs', runId());
  const binding = {version: 1, runId: path.basename(directory), clientPid: 17, clientStartUtc: iso(), nonce: 'a'.repeat(64)};
  const schema = loadSchema(path.join(candidate, 'research/evidence/descriptors'));
  const file = path.join(root, instance, `${binding.runId}.sqlite`);
  let store, app, channel;
  function open() {
    store = new Store(file, () => stamp);
    app = new Application(schema, store, {merchantAssets: ['Id_Merchant_Expressman', 'Id_Merchant_TheCollector']});
    channel = app.open();
    send('C2S_ACCOUNT_LOGIN_REQ');
  }
  function send(command, payload = {}) {
    const response = app.dispatch(channel, app.commands[command], app.codec.encode(`DC.Packet.S${command}`, payload));
    const decode = row => app.codec.decode(row.message, row.body);
    const refresh = response.postNotifications.find(n => n.commandId === app.commands.S2C_LOBBY_CHARACTER_INFO_RES);
    return {body: decode(response), data: refresh && decode(refresh).characterDataBase};
  }
  open();
  t.after(() => store.close());
  const accountId = app.localAccount;
  const {id: characterId} = store.createInitializedCharacter(accountId, {nickname: 'CarryBarb'}, initializationPlan(BARBARIAN));
  const identify = {accountId, characterId};
  function select(id = characterId) {
    assert.equal(send('C2S_LOBBY_ENTER_REQ', {characterId: id}).body.result, app.generic.SUCCESS);
  }
  select();
  const read = () => ({loadout: store.characterLoadout(accountId, characterId), stash: store.storageItems(accountId, characterId)});

  const item = (id, asset, inventoryId, slotId, payload = {}) => ({id: String(id), slot: storageKey(inventoryId, slotId),
    payload: {itemId: `DesignDataItem:Id_Item_${asset}`, inventoryId, slotId, itemUniqueId: String(id), itemCount: 1, ...payload}});
  const add = row => store.db.prepare('INSERT INTO items VALUES(?,?,?,?)').run(row.id, characterId, row.slot, JSON.stringify(row.payload));
  const remove = row => store.db.prepare('DELETE FROM items WHERE id=? AND character_id=?').run(row.id, characterId);
  let courierWallet;
  function fundCourier(amount = 10000) {
    assert.equal(courierWallet, undefined);
    courierWallet = item(9007200000000100n, 'GoldCoinChest', 4, 100, {itemContentsCount: amount});
    add(courierWallet);
  }
  function fill(inventoryId) {
    const rows = [...read().loadout.character.items, ...read().stash].filter(row => row.payload.inventoryId === inventoryId);
    const occupied = new Set(rows.flatMap(({payload}) => cells(payload.slotId, shape(payload.itemId), inventoryId)));
    const inserted = [];
    for (let slot = 0; slot < (inventoryId === 2 ? 50 : 240); slot++) {
      if (occupied.has(slot)) continue;
      const bandage = item(9007200000000000n + BigInt(1000 * inventoryId + slot), 'Bandage_1001', inventoryId, slot);
      add(bandage);
      inserted.push(bandage);
    }
    return inserted;
  }

  fs.mkdirSync(directory, {recursive: true});
  const controller = new TutorialInventoryControl({enabled: true, token: 'b'.repeat(64), binding,
    liveInputEnabled: true, layoutInputEnabled: true, repeatRounds: true, followSelection: true,
    startOnClick: true, nativeNonce: '1234567', sourceDirectory: directory});
  const live = controller.liveInput;
  controller.lobby = {accountId, server: {listening: true}, note() {}};
  controller.routeDigest = 'c'.repeat(64);

  const saveDirectory = path.join(root, instance, 'client-profile/Saved/SaveGames');
  fs.mkdirSync(saveDirectory, {recursive: true});
  // Keep the application, inventory controller, match release and terminal
  // verification real. Replace the layout worker/publication at the native
  // entry boundary since no client or editor participates in this replay.
  live.buildNextRoundLayout = async () => ({});
  live.publish = prepared => {
    const generation = ++live.generation;
    const matchKey = createHash('sha256').update(prepared.matchId).digest('hex').slice(0, 32);
    const planDigest = createHash('sha256').update(`synthetic-plan-${generation}`).digest('hex');
    live.lastPrepared = {...prepared, sourceGeneration: generation,
      ...(prepared.roundMode ? {rglikePlan: {matchKey, planDigest, generation}} : {})};
    const write = (name, value) => fs.writeFileSync(path.join(directory, name), JSON.stringify(value));
    write(`dungeon-plan-${generation}.json`, {generation, nonce: live.nonce, matchKey, seed: 'carry-check'});
    write(`plan-check-${generation}.json`, {matchKey, planHash: planDigest, seed: 'carry-check'});
    fs.writeFileSync(path.join(directory, 'native-current-input.bin'), Buffer.alloc(1));
    return live.lastPrepared;
  };

  const refresh = () => ({syntheticRefresh: true});
  const handle = (op, body) => controller.handle(op, {...identify, ...body}, app, refresh);
  async function start(mode) {
    const arena = mode === 'rglike';
    const selection = {gameTypeIndex: arena ? 8 : 3, dungeonIdTag: arena ? 'Id.Arena' : 'Id.Dungeon.Ruins.Normal'};
    assert.equal(send('C2S_LOBBY_GAME_TYPE_SELECT_REQ', selection).body.result, app.generic.SUCCESS);
    const prepared = await controller.startSelected(identify, app);
    const {matchId, sourceGeneration, characterRevision, equipmentRevision} = prepared;
    const roundKey = createHash('sha256').update(matchId).digest('hex').slice(0, 32);
    const planHash = createHash('sha256').update(`synthetic-plan-${sourceGeneration}`).digest('hex');
    fs.writeFileSync(path.join(directory, 'source-consumed.json'), JSON.stringify({Binding: binding,
      SourceGeneration: sourceGeneration, Source: {generation: sourceGeneration, status: 100, characterRevision, equipmentRevision}}));
    const capture = (phase, items, sequence = 2) => ({version: 1, ...identify, matchId, phase, binding, sequence,
      capturedAt: iso(sequence * 1000), playerKey: `character:${accountId}:${characterId}`, worldKey: `world-${matchId}`,
      nativeCharacterBinding: {kind: 'selected-character-in-world', ...identify, pawnKey: `pawn-${matchId}`, controlled: true},
      errors: [], items, itemsSHA256: itemFingerprint(items),
      inventories: [2, 3].map(inventoryId => {
        const count = items.filter(i => i.payload.inventoryId === inventoryId).length;
        return {inventoryId, expectedCount: count, readCount: count, complete: true};
      }),
      ...(phase === 'entry' ? {} : {extraction: {kind: 'native-extraction-accepted', accepted: true, sequence}}),
    });
    const entry = handle('entry', {matchId, capture: capture('entry', prepared.items, 1)});
    const evidence = path.join(directory, `round-${matchId}`);
    fs.mkdirSync(evidence);
    fs.writeFileSync(path.join(evidence, 'entry-receipt.json'), JSON.stringify(entry));
    const state = () => store.db.prepare('SELECT state FROM matches WHERE id=?').get(matchId).state;
    const finish = (stage, items) => {
      if (!arena) return handle('extract', {matchId, items, capture: capture('final', items)});
      const cleared = stage === 15;
      const identity = {matchKey: roundKey, generation: sourceGeneration, planDigest: planHash};
      const resultRows = ['DND3745.RglResult.1', roundKey, String(sourceGeneration), planHash,
        String(stage), stageNonce(identity, stage), cleared ? 'cleared' : 'withdrawn', stage % 5 ? 'kills' : 'boss'];
      const terminal = encodeSlot(resultRows);
      const resultPath = path.join(saveDirectory, resultSlotName(roundKey));
      fs.writeFileSync(resultPath, terminal);
      fs.utimesSync(resultPath, stamp / 1000 + 5, stamp / 1000 + 5);
      return handle(cleared ? 'rglike-cleared' : 'rglike-extract', {matchId,
        capture: capture(cleared ? 'rglike-cleared' : 'final', items),
        rglikeTerminal: readResultSlot(terminal, {...identity, sourceGeneration}, decodeSlot)});
    };
    const common = {matchId, matchKey: roundKey, generation: sourceGeneration, planHash};
    const die = () => handle('death', {...common, oldHealth: 1, newHealth: 0, reason: 'player-health-zero'});
    function abandon() {
      const request = {...identify, ...common, reason: 'native-level-transition-to-lobby', transition: 'LevelTransition',
        lobbyLoaded: true, managerDead: false, managerExtracted: false, firstLocalRole: true};
      const lobby = {frame: '5', loadAt: iso(2000), completedAt: iso(2030), lines: [
        '[2026.12.26-12.00.02:000][  5]LogLoad: LoadMap: /Game/DungeonCrawler/Maps/Lobby_P',
        '[2026.12.26-12.00.02:010][  5]LogWorld: BeginTearingDown for /Game/DungeonCrawler/Maps/Dungeon/Modules/Tutorial/Tutorial_Ruins',
        '[2026.12.26-12.00.02:020][  5]LogWorld: Bringing World /Game/DungeonCrawler/Maps/Lobby_P.Lobby_P up for play',
        '[2026.12.26-12.00.02:030][  5]LogLoad: Took 0.030 seconds to LoadMap(/Game/DungeonCrawler/Maps/Lobby_P)',
      ]};
      fs.writeFileSync(path.join(evidence, 'abandon-transition.sav'), encodeSlot(
        ['DND3745.Abandon.1', roundKey, String(sourceGeneration), planHash, 'level-transition']));
      fs.writeFileSync(path.join(evidence, 'abandon-evidence.json'), JSON.stringify({request, lobby, slotMtimeUtc: iso(2005)}));
      return handle('abandon', request);
    }
    return {prepared, sourceGeneration, matchId, state, capture, finish, die, abandon,
      failure: outcome => settleRun(store, {...identify, matchId, runId: binding.runId, outcome}),
      release() {
        const receipt = handle('next-round', {matchId});
        assert.equal(receipt.releasedMatchId, matchId);
        assert.equal(receipt.sourceGeneration, sourceGeneration);
        assert.ok(!fs.existsSync(path.join(directory, 'source-consumed.json')));
        assert.ok(fs.existsSync(path.join(directory, `source-consumed-${matchId}.json`)));
        return receipt;
      },
    };
  }

  return {get store() { return store; }, get app() { return app; },
    accountId, characterId, BARBARIAN, initializationPlan, item, add, remove, read, fill, shape, placement, goldBalance,
    select, send, start, fundCourier,
    reopen() {store.close(); open(); select();},
    list() {return send('C2S_MERCHANT_EXPRESS_LIST_REQ').body.infos ?? [];},
    claim(parcels, fields = {}) {
      const amount = parcels.reduce((total, parcel) => total + parcel.salePriceList[0].amount, 0);
      const dealItemList = courierWallet ? [{itemUniqueId: courierWallet.id, itemContentsCount: amount}] : [];
      return send('C2S_MERCHANT_EXPRESS_BUY_REQ', {expressUniqueIds: parcels.map(row => row.expressUniqueId), dealItemList, ...fields});
    },
  };
}

module.exports = {copyRuntime, createFixture};

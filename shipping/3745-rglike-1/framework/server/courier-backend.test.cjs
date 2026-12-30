'use strict';
const {compareVisits,settlementEvidence}=require('../evidence/round3744.cjs');

const assert = require('node:assert/strict');
const {execFile, execFileSync} = require('node:child_process');
const {record} = require('../../runtime/lower-floor-3744/backend/src/app/tutorial-live-input.cjs');
const {buildLayout, NATIVE_LAYOUT_3744} = require('../layout/publish.cjs');
const {createPlan} = require('../core/session.cjs');
const {eventsFor} = require('../core/bridge.cjs');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');
const {promisify} = require('node:util');
const {install, installDeath} = require('./install-courier-backend.cjs');
const {installController} = require('./install-courier-controller.cjs');
const {encodeSlot, decodeSlot} = require('../layout/slot.cjs');

const run = promisify(execFile);

const start = Date.parse('2026-12-12T04:00:00Z');
const iso = offset => new Date(start + offset).toISOString();
const token = 'a'.repeat(64);
const binding = {version: 1, runId: 'courier-regression', clientPid: 123,
  clientStartUtc: iso(0), nonce: 'b'.repeat(64)};
const bag = (id, slotId, asset, itemCount = 1) => ({
  id: String(id), slot: -(slotId + 1), payload: {
    itemId: 'DesignDataItem:Id_Item_' + asset, itemUniqueId: String(id), itemCount, inventoryId: 2, slotId,
  },
});
const gold = bag(3000000001, 2, 'GoldCoins', 25);
const bandage = bag(3000000002, 0, 'Bandage_1001');
const potion = bag(3000000003, 1, 'HealingPotion_1001');

async function fixture(t, initial = [gold, bandage, potion], {deathRun = false, enter = true} = {}) {
  const directory = fs.mkdtempSync(path.join(__dirname, '.courier-integration-'));
  let service;
  t.after(async () => {
    if (service) await service.close();
    assert.equal(path.dirname(fs.realpathSync(directory)), fs.realpathSync(__dirname));
    fs.rmSync(directory, {recursive: true, force: true});
  });
  const backend = install(path.join(directory, 'backend'));
  let runBinding = binding;
  let layoutOptions = {};
  if (deathRun) {
    const root = path.resolve(__dirname, '../..');
    const runs = path.join(root, 'runtime/runs');
    const sourceDirectory = fs.mkdtempSync(path.join(runs, 'Test3744Death-'));
    t.after(() => {
      assert.equal(path.dirname(fs.realpathSync(sourceDirectory)), fs.realpathSync(runs));
      fs.rmSync(sourceDirectory, {recursive: true, force: true});
    });
    runBinding = {...binding, runId: path.basename(sourceDirectory)};
    layoutOptions = {sourceDirectory, nativeNonce: '12456843', liveInputEnabled: true,
      repeatRounds: true, followSelection: true, layoutInputEnabled: true};
    const temporaryRoot = fs.realpathSync.native(os.tmpdir());
    const slotDirectory = fs.mkdtempSync(path.join(temporaryRoot, 'dnd-3744-death-slots-'));
    t.after(() => {
      assert.equal(path.dirname(fs.realpathSync(slotDirectory)), temporaryRoot);
      fs.rmSync(slotDirectory, {recursive: true, force: true});
    });
    const bridge = path.join(directory, 'layout-bridge.cjs');
    fs.writeFileSync(bridge, `const shared=require(${JSON.stringify(path.join(root, 'framework/core/bridge.cjs'))});
module.exports={publishPlan:(built,dir,commit)=>shared.publishPlan(built,dir,commit,${JSON.stringify(slotDirectory)})};`);
    const entry = path.join(backend, 'src/app/tutorial-live-input.cjs');
    const candidate = fs.readFileSync(path.join(root, 'framework/layout/tutorial-live-input-3744.cjs'), 'utf8');
    const sources = {'backend/src/app/tutorial-live-input.cjs': path.join(root, 'backend/src/app/tutorial-live-input.cjs'),
      'framework/layout/publish.cjs': path.join(root, 'framework/layout/publish.cjs'), 'framework/core/bridge.cjs': bridge};
    fs.writeFileSync(entry, candidate.replace(/'\.\.\/\.\.\/\.\.\/\.\.\/\.\.\/(.+?\.cjs)'/g,
      (specifier, name) => sources[name] ? JSON.stringify(sources[name]) : specifier));
    const liveEntry = fs.readFileSync(entry);
    const installed = installDeath(backend);
    const expected = installed.map(file => fs.readFileSync(file));
    assert.deepEqual(installDeath(backend).map(file => fs.readFileSync(file)), expected);
    assert.deepEqual(fs.readFileSync(entry), liveEntry);
  }
  const {createService} = require(path.join(backend, 'src/server.cjs'));
  const {initializationPlan} = require(path.join(backend, 'src/app/character-defaults.cjs'));
  const {itemFingerprint} = require(path.join(backend, 'src/store/match-inventory-capture.cjs'));
  service = createService({database: path.join(directory, 'backend/data/test.sqlite'),
    log: path.join(directory, 'backend/logs/test.jsonl'),
    tutorialInventoryControl: {enabled: true, token, binding: runBinding, ...layoutOptions}});
  const {application: app, store} = service;
  const db = store.db;
  const clock = offset => { store.clock = () => start + offset; };
  clock(0);
  const address = await service.start(0);
  const accountId = store.account('local-account', 'password').id;
  const role = nickname => store.createInitializedCharacter(accountId, {nickname},
    initializationPlan('Id_PlayerCharacter_Fighter'));
  const character = role('CourierRole');
  const characterId = character.id;
  const otherRole = role('UnrelatedRole').id;
  const equipped = character.items;
  const channel = app.open();
  const auth = store.login('local-account', 'password').token;
  Object.assign(app.contexts.get(channel), {state: 'authenticated', token: auth, accountId, selectedCharacter: characterId});
  for (const item of initial)
    db.prepare('INSERT INTO items VALUES(?,?,?,?)').run(item.id, characterId, item.slot, JSON.stringify(item.payload));
  const owner = {accountId, characterId};
  const identity = {pawn: 'Pawn', controller: 'Controller', playerState: 'PlayerState'};
  const world = {playerKey: 'Player', worldKey: 'World'};
  const inventories = items => [2, 3].map(inventoryId => {
    const count = items.filter(item => item.payload.inventoryId === inventoryId).length;
    return {inventoryId, complete: true, readCount: count, expectedCount: count};
  });
  const full = (phase, time, sequence, items) => ({
    version: 1, phase, ...owner, ...world, binding: runBinding, capturedAt: iso(time), errors: [], sequence,
    itemsSHA256: itemFingerprint(items), inventories: inventories(items),
  });
  async function post(op, input, status = 200, requestToken = token) {
    const response = await fetch(`http://127.0.0.1:${address.port}/__local/tutorial-inventory/${op}`, {
      method: 'POST', headers: {'content-type': 'application/json', 'x-dnd-inventory-control': requestToken},
      body: JSON.stringify({...owner, ...input}),
    });
    const body = await response.json();
    assert.equal(response.status, status, JSON.stringify(body));
    return body;
  }
  const prepared = deathRun ? await post('prepare', {}) : null;
  const matchId = prepared?.matchId ?? store.prepareMatch(accountId, characterId, runBinding).id;
  owner.matchId = matchId;
  const consumedFile = deathRun && path.join(layoutOptions.sourceDirectory, 'source-consumed.json');
  const consume = source => fs.writeFileSync(consumedFile, JSON.stringify({Binding: runBinding,
    SourceGeneration: source.sourceGeneration, Source: {generation: source.sourceGeneration, status: 100,
      characterRevision: source.characterRevision, equipmentRevision: source.equipmentRevision}}));
  if (deathRun) consume(prepared);
  const entryItems = [...equipped, ...initial];
  const entry = {...owner, capture: {...full('entry', 0, 1, entryItems), items: entryItems}};
  if (enter) await post('entry', entry);
  function room(roomVisit, offset, item, carriedBefore, {legacy = false, receiverNumber = roomVisit} = {}) {
    const key = 'CourierActor-' + receiverNumber;
    const inventoryKey = 'NativeInventory-' + receiverNumber;
    const slots = item ? [{slot: 0, item: {...item, slot: -1, payload: {...item.payload, slotId: 0}}}] : [];
    const receiver = {key, inventoryKey, inventoryId: 40, grid: {width: 6, height: 5},
      complete: true, expectedCount: slots.length, slots};
    const event = (kind, elapsed, index, carriedIds, observation) => ({
      kind, seconds: (offset + elapsed) / 1000, identity,
      capture: {version: 1, phase: kind, ...owner, ...world, binding: runBinding, capturedAt: iso(offset + elapsed),
        sequence: index + 2, errors: [], carriedIds},
      ...(observation && {receiver: observation}),
    });
    const carried = carriedBefore.filter(id => id !== item?.id);
    const arrival = event('room-arrival', 0, 0, carriedBefore);
    const transfer = event('room-inventory', 2000, 1, carried, receiver);
    const expired = event('room-expired', 30000, 2, carried, receiver);
    const scope = legacy ? {} : {roomVisit};
    const interaction = {...world, receiverKey: key, roomAgeSeconds: 1, observedAt: iso(offset + 1000)};
    return {
      scope, interaction,
      open: () => post('room-open', {...scope, receiverKey: key, interaction}),
      journal: (events, status, extra) => post('room-journal', {...scope, events, ...extra}, status),
      arrival, transfer, expired,
    };
  }
  const final = (time, bagItems) => {
    const items = [...equipped, ...bagItems];
    return {items, capture: {...full('final', time, 20, items),
      extraction: {kind: 'native-extraction-accepted', accepted: true, sequence: 7}}};
  };
  function merchant(stem, request, character = characterId) {
    app.contexts.get(channel).selectedCharacter = character;
    const type = `DC.Packet.SC2S_MERCHANT_EXPRESS_${stem}_REQ`;
    const expected = `DC.Packet.SS2C_MERCHANT_EXPRESS_${stem}_RES`;
    const response = app.dispatch(channel, app.commands[`C2S_MERCHANT_EXPRESS_${stem}_REQ`], app.codec.encode(type, request));
    return app.codec.decode(expected, response.body);
  }
  return {directory, port: address.port, entry, store, db, app, accountId, characterId, otherRole,
    matchId, clock, post, room, final, merchant, prepared, consumedFile, consume, sourceDirectory: layoutOptions.sourceDirectory};
}

test('confirmed death commits once, forfeits unsettled cargo and publishes a fresh round', async t => {
  const f = await fixture(t, undefined, {deathRun: true});
  const {matchKey, planHash} = JSON.parse(fs.readFileSync(path.join(f.sourceDirectory, 'plan-check-1.json'), 'utf8'));
  const death = {matchKey, planHash, generation: 1, oldHealth: 12.5, newHealth: 0, reason: 'player-health-zero'};
  const before = f.store.getCharacter(f.accountId, f.characterId);
  const visit = f.room(1, 2000, bandage, [gold.id, bandage.id, potion.id]);
  f.clock(4000);
  await visit.open();
  await visit.journal([visit.arrival, visit.transfer]);
  f.clock(32000);
  assert.equal((await visit.journal([visit.arrival, visit.transfer, visit.expired])).sealed, true);

  await f.post('death', death, 403, 'c'.repeat(64));
  await f.post('death', {...death, characterId: f.otherRole}, 400);
  await f.post('death', {...death, generation: 2}, 400);
  await f.post('death', {...death, planHash: 'c'.repeat(64)}, 400);
  await f.post('death', {...death, oldHealth: 0}, 400);
  await f.post('death', {...death, newHealth: 0.01}, 400);
  const consumed = fs.readFileSync(f.consumedFile, 'utf8');
  const wrongSource = JSON.parse(consumed);
  wrongSource.Source.characterRevision++;
  fs.writeFileSync(f.consumedFile, JSON.stringify(wrongSource));
  await f.post('death', death, 400);
  fs.writeFileSync(f.consumedFile, consumed);
  assert.equal(f.db.prepare('SELECT state FROM matches WHERE id=?').get(f.matchId).state, 'entered');

  const marker=path.join(f.sourceDirectory,'death-ready.bin');
  assert(!fs.existsSync(marker));
  const results = await Promise.all([f.post('death', death), f.post('death', death)]);
  const ready=fs.readFileSync(marker);
  const plan=JSON.parse(fs.readFileSync(path.join(f.sourceDirectory,'dungeon-plan-1.json'),'utf8'));
  assert.equal(ready.length,40);
  assert.equal(ready.toString('ascii',0,8),'DNDDEAD1');
  assert.equal(ready.readBigUInt64LE(8),BigInt(plan.nonce));
  assert.equal(ready.readBigUInt64LE(16),1n);
  assert.equal(ready.subarray(24).toString('hex'),matchKey);
  assert.equal(results.filter(result => result.applied).length, 1);
  for (const {applied, ...result} of results) {
    assert.deepEqual(result, {matchId: f.matchId, state: 'aborted', outcome: 'death', characterUnchanged: true,
      matchKey, planHash, generation: 1, refreshed: 0});
  }
  const match = f.db.prepare('SELECT state,snapshot FROM matches WHERE id=?').get(f.matchId);
  assert.equal(match.state, 'aborted');
  assert.deepEqual(JSON.parse(match.snapshot).inventoryDeath, death);
  await f.post('death', {...death, oldHealth: 13}, 400);
  await f.post('extract', f.final(45000, [gold, potion]), 400);
  assert.deepEqual(f.store.getCharacter(f.accountId, f.characterId), before);
  assert.equal(f.db.prepare('SELECT count(*) AS n FROM settlements').get().n, 0);
  assert.equal(f.db.prepare('SELECT count(*) AS n FROM express_items').get().n, 0);

  const next = await f.post('next-round', {});
  assert.equal(next.sourceGeneration, 2);
  assert.notEqual(next.matchId, f.matchId);
  assert.deepEqual(await f.post('next-round', {}), next);
  assert.ok(fs.existsSync(path.join(f.sourceDirectory, `source-consumed-${f.matchId}.json`)));
  await f.post('death', death, 400);
  f.consume(next);
  await f.post('abort', {matchId: next.matchId});
  await f.post('next-round', {matchId: next.matchId}, 400);
});

test('death evidence cannot abort an unentered round', async t => {
  const f = await fixture(t, undefined, {deathRun: true, enter: false});
  const {matchKey, planHash} = JSON.parse(fs.readFileSync(path.join(f.sourceDirectory, 'plan-check-1.json'), 'utf8'));
  await f.post('death', {matchKey, planHash, generation: 1, oldHealth: 100, newHealth: -1,
    reason: 'player-health-zero'}, 400);
  assert.equal(f.db.prepare('SELECT state FROM matches WHERE id=?').get(f.matchId).state, 'prepared');
});

test('the same scene session accepts a real isolated seal before Crypt and one final server transaction', async t => {
  const {DungeonSession, createPlan} = require('../core/session.cjs');
  const f = await fixture(t);
  const player={characterId:f.characterId,pawn:'Pawn',controller:'Controller',playerState:'PlayerState'};
  const run=new DungeonSession({round:1,matchId:f.matchId,player,plan:createPlan({seed:'2'})});
  const arrive=()=>{
    const ticket=run.pending;
    assert(run.land(ticket,player,{owner:ticket.name,grounded:true,operable:true,streams:['stream-'+ticket.name]}));
    while(run.retiring.length){
      const {ticket,handle}=run.retiring[0];
      const ended={registered:false,liveObjects:0};
      assert(!run.confirmUnload(ticket,handle,ended));
      assert(run.confirmUnload(ticket,handle,ended));
    }
  };
  const touch=color=>{
    const module=run.active.floor.modules.find(m=>m.portal?.color===color);
    const scope=run.loadModule(run.active.ticket,module.instanceId,module.layers);
    assert(run.activate(scope,module.portal.id));
    assert(!run.activate(scope,module.portal.id));
  };
  arrive();run.tick(2);touch('red');arrive();
  const first=f.room(1,2000,bandage,[gold.id,bandage.id,potion.id]);
  f.clock(4000);run.tick(4);
  const opened=await first.open();
  assert(run.interact(run.active.ticket,{
    key:'F',owner:'transit1',actor:opened.receiverKey,box:opened.inventoryKey,...opened.grid}));
  await first.journal([first.arrival,first.transfer]);
  run.tick(32);f.clock(32000);
  assert(!run.pending&&!run.active.panel);
  const receipt=await first.journal([first.arrival,first.transfer,first.expired]);
  assert(run.sealed(run.active.ticket,receipt));
  assert.equal(run.pending.name,'crypt');
  assert.equal(f.db.prepare('SELECT count(*) AS n FROM settlements').get().n,0);
  arrive();run.tick(45);touch('blue');
  f.clock(45000);
  const final=f.final(45000,[gold,potion]);
  const result=await f.post('extract',final);
  assert.deepEqual(result,await f.post('extract',final));
  assert.equal(result.courierVisits[0].itemCount,1);
  assert(run.receipt({...run.extraction,accepted:true}));
  assert.equal(f.db.prepare('SELECT count(*) AS n FROM settlements').get().n,1);
  assert.equal(run.events.filter(e=>e.kind==='settled').length,1);
});

test('two native room journals settle once and redeem separately through the 3743 merchant wire', async t => {
  const f = await fixture(t);
  const first = f.room(1, 2000, bandage, [gold.id, bandage.id, potion.id]);
  const second = f.room(2, 35000, potion, [gold.id, potion.id]);
  f.clock(4000);
  const opened = await first.open();
  assert.deepEqual(opened.grid, {width: 6, height: 5});
  const live = await first.journal([first.arrival, first.transfer]);
  assert.equal(live.courier[0].item.id, bandage.id);
  assert.equal((await first.open()).inventoryKey, opened.inventoryKey);
  assert.equal((await first.open()).courier[0].item.id, bandage.id);
  assert.match((await second.journal([second.arrival], 400)).error, /Prior courier room/);
  assert.match((await first.journal([first.arrival, first.transfer, first.expired], 400)).error, /countdown active|journal event/);
  assert.equal((await f.post('room-view', {roomVisit: 1})).deadline, start + 32000);

  f.clock(32000);
  assert.match((await f.post('room-open', {...first.scope, interaction: first.interaction}, 400)).error, /departed/);
  assert.equal((await f.post('room-view', {roomVisit: 1})).receiverClosed, true);
  const sealed = await first.journal([first.arrival, first.transfer, first.expired]);
  assert.equal(sealed.sealed, true);
  assert.equal(sealed.characterId, f.characterId);
  assert.equal(f.db.prepare('SELECT count(*) AS n FROM settlements').get().n, 0);

  f.clock(37000);
  const openedSecond = await second.open();
  assert.notEqual(openedSecond.inventoryKey, opened.inventoryKey);
  assert.deepEqual(openedSecond.courier, []);
  const duplicate = f.room(2, 35000, bandage, [gold.id, potion.id]);
  assert.match((await duplicate.journal([duplicate.arrival, duplicate.transfer], 400)).error, /previous visit/);
  await second.journal([second.arrival, second.transfer]);
  assert.equal((await f.post('room-view', {roomVisit: 2})).courier[0].item.id, potion.id);

  const fillers = Array.from({length: 49}, (_, slot) => slot + 1).filter(slot => slot !== 2)
    .map(slot => bag(4000000000 + slot, slot, 'Bandage_1001'));
  const remainingItems = [gold, ...fillers];
  assert.match((await f.post('extract', f.final(38000, remainingItems), 400)).error, /must seal/);
  f.clock(66000);
  const secondReceipt = await second.journal([second.arrival, second.transfer, second.expired]);
  assert.equal(secondReceipt.sealed, true);
  assert.equal(secondReceipt.courier[0].item.id, potion.id);
  const observed=[sealed,secondReceipt].map(r=>({opens:1,gridVerified:true,sealed:r.sealed,pendingInventory:r.pendingInventory}));
  const comparison=r=>compareVisits(new Map([[1,sealed],[2,r]]),observed);
  assert.equal(comparison(secondReceipt).status,'separate-seals');
  assert.equal(comparison({...secondReceipt,nativeInventoryKey:sealed.nativeInventoryKey}).status,'conflict');
  assert.equal(comparison({...secondReceipt,courier:sealed.courier}).status,'conflict');
  assert.equal(comparison({...secondReceipt,matchId:'unrelated'}).status,'not-observed');
  assert.equal(settlementEvidence(f.db,f.matchId).status,'no-extraction');
  assert.equal((await f.post('room-view', {roomVisit: 1})).courier[0].item.id, bandage.id);
  assert.deepEqual(await second.journal([second.arrival, second.transfer, second.expired]), secondReceipt);
  assert.match((await second.journal([second.arrival, second.transfer], 400)).error, /stale/);
  assert.deepEqual(f.merchant('LIST', {}).infos ?? [], []);
  assert.match((await f.post('extract', f.final(66000, [...remainingItems, bandage]), 400)).error, /still in final/);

  const settlement = f.final(66000, remainingItems);
  f.db.exec("CREATE TEMP TRIGGER stop_shipment BEFORE INSERT ON courier_visit_tickets WHEN new.visit=2 BEGIN SELECT raise(ABORT,'second stock failure'); END");
  assert.match((await f.post('extract', settlement, 400)).error, /second stock failure/);
  assert.equal(f.db.prepare('SELECT state FROM matches WHERE id=?').get(f.matchId).state, 'entered');
  assert.equal(f.db.prepare('SELECT count(*) AS n FROM express_items').get().n, 0);
  assert.equal(f.db.prepare('SELECT count(*) AS n FROM settlements').get().n, 0);
  f.db.exec('DROP TRIGGER stop_shipment');
  const extracted = await f.post('extract', settlement);
  assert.deepEqual(extracted, await f.post('extract', settlement));
  assert.deepEqual(extracted.courierVisits.map(room => [room.roomVisit, room.itemCount]), [[1, 1], [2, 1]]);
  assert.deepEqual(settlementEvidence(f.db,f.matchId),{status:'settled-once',state:'extracted',
    settlements:1,tickets:2,claimed:0,visits:[{visit:1,sealedSlots:1},{visit:2,sealedSlots:1}]});
  f.db.exec('SAVEPOINT verify_tickets; UPDATE courier_visit_tickets SET visit=3-visit');
  assert.equal(settlementEvidence(f.db,f.matchId).status,'conflict');
  f.db.exec('ROLLBACK TO verify_tickets; RELEASE verify_tickets');
  assert.equal(f.db.prepare('SELECT count(*) AS n FROM settlements').get().n, 1);
  assert.deepEqual(f.db.prepare('SELECT visit FROM courier_visit_tickets ORDER BY visit').all().map(r => r.visit), [1, 2]);
  const offers = f.merchant('LIST', {}).infos;
  const a = offers.find(offer => offer.itemInfo.itemId === bandage.payload.itemId);
  const b = offers.find(offer => offer.itemInfo.itemId === potion.payload.itemId);
  assert.equal(offers.length, 2);
  assert.deepEqual(f.merchant('LIST', {}, f.otherRole).infos ?? [], []);
  const request = ({expressUniqueId, salePriceList}) => ({
    expressUniqueIds: [expressUniqueId], dealItemList: [{itemUniqueId: gold.id, itemCount: salePriceList[0].amount}],
  });
  const onHand = id => f.store.getCharacter(f.accountId, f.characterId).items.find(item => item.id === id);
  assert.notEqual(f.merchant('BUY', request(a), f.otherRole).result, f.app.generic.SUCCESS);
  assert.notEqual(f.merchant('BUY', {...request(a), dealItemList: []}).result, f.app.generic.SUCCESS);
  assert.equal(onHand(gold.id).payload.itemCount, 25);
  assert.equal(f.merchant('BUY', request(a)).result, f.app.generic.SUCCESS);
  assert.equal(onHand(bandage.id).payload.inventoryId, 2);
  assert.equal(onHand(gold.id).payload.itemCount, 20);
  assert.equal(f.merchant('BUY', request(a)).result, f.app.generic.SUCCESS);
  assert.equal(onHand(gold.id).payload.itemCount, 20);

  f.db.exec("CREATE TEMP TRIGGER stop_claim BEFORE UPDATE OF claimed_id ON express_items BEGIN SELECT raise(ABORT,'claim failure'); END");
  assert.notEqual(f.merchant('BUY', request(b)).result, f.app.generic.SUCCESS);
  assert.equal(onHand(gold.id).payload.itemCount, 20);
  assert.deepEqual(f.store.storageItems(f.accountId, f.characterId), []);
  f.db.exec('DROP TRIGGER stop_claim');
  assert.equal(f.merchant('BUY', request(b)).result, f.app.generic.SUCCESS);
  assert.equal(onHand(gold.id).payload.itemCount, 15);
  assert.equal(onHand(potion.id), undefined);
  const stored = f.store.storageItems(f.accountId, f.characterId);
  assert.equal(stored.find(item => item.id === potion.id).payload.inventoryId, 4);
  assert.equal(settlementEvidence(f.db,f.matchId).claimed,2);
  assert.deepEqual(f.merchant('LIST', {}).infos ?? [], []);
});

test('legacy unscoped room remains claimable using its existing stock after extraction', async t => {
  const f = await fixture(t, [gold, bandage]);
  const first = f.room(1, 2000, bandage, [gold.id, bandage.id], {legacy: true});
  f.clock(4000);
  await first.open();
  await first.journal([first.arrival, first.transfer]);
  assert.match((await f.post('room-view', {roomVisit: 1}, 400)).error, /Legacy courier/);
  f.clock(32000);
  assert.equal((await first.journal([first.arrival, first.transfer, first.expired])).sealed, true);
  assert.equal(f.db.prepare('SELECT count(*) AS n FROM express_items').get().n, 1);
  assert.deepEqual(f.merchant('LIST', {}).infos ?? [], []);
  await f.post('extract', f.final(32000, [gold]));
  assert.equal(f.merchant('LIST', {}).infos.length, 1);
});

test('an unopened room seals empty, while a match aborted after sealing issues no stock', async t => {
  const f = await fixture(t, [gold, bandage]);
  const first = f.room(1, 2000, bandage, [gold.id, bandage.id]);
  const emptyExpiry = structuredClone(first.expired);
  delete emptyExpiry.receiver;
  emptyExpiry.capture.sequence--;
  emptyExpiry.capture.carriedIds = [gold.id, bandage.id];
  f.clock(32000);
  const empty = await first.journal([first.arrival, emptyExpiry]);
  assert.equal(empty.sealed, true);
  assert.deepEqual(empty.courier, []);
  const second = f.room(2, 34000, bandage, [gold.id, bandage.id]);
  f.clock(36000);
  assert.equal((await second.open()).roomVisit, 2);
  f.clock(65000);
  await second.journal([second.arrival, second.transfer, second.expired]);
  await f.post('abort', {});
  assert.deepEqual(f.merchant('LIST', {}).infos ?? [], []);
  assert.equal(f.db.prepare('SELECT count(*) AS n FROM express_items').get().n, 0);
  assert.equal(f.db.prepare('SELECT count(*) AS n FROM settlements').get().n, 0);
});

test('recorded 3743 GVAS and native game log seal through the 3744 visit route', async t => {
  const runtime = path.resolve(__dirname, '../../runtime');
  const {historicalFile} = require('../../qa/historical-fixtures.cjs');
  const history = historicalFile('runtime/runs/InventoryRoundtrip-20261211-152527937');
  const log = historicalFile('runtime/runs/FirewallStartup-20261211-232547/game.log');
  const args = [path.join(runtime, 'Read-CourierJournal3740.cjs'),
    path.join(history, 'courier-journal.sav'), path.join(history, 'entry-request.json'), log];
  const recorded = JSON.parse(execFileSync(process.execPath, args, {encoding: 'utf8'}));
  assert.equal(recorded.events.at(-1).receiver.slots.length, 4);
  const f = await fixture(t, [gold]);
  const originalArrival = Date.parse(recorded.events[0].capture.capturedAt);
  const replayTime = original => iso(2000 + Date.parse(original) - originalArrival);
  const world = {playerKey: 'Player', worldKey: 'World'};
  const events = recorded.events.map(event => ({...event, capture: {...event.capture,
    accountId: f.accountId, characterId: f.characterId, matchId: f.matchId, binding, ...world,
    capturedAt: replayTime(event.capture.capturedAt)}}));
  const interaction = {...recorded.interaction, ...world, observedAt: replayTime(recorded.interaction.observedAt)};
  const now = Date.parse(events.at(-1).capture.capturedAt) - start + 2000;
  f.clock(now);
  const receipt = await f.post('room-journal', {roomVisit: 1, events, interaction});
  assert.equal(receipt.sealed, true);
  assert.equal(receipt.courier.length, 4);
  assert.equal((await f.post('extract', f.final(now, [gold]))).courierVisits[0].itemCount, 4);
});

function saveFixture(file, lines) {
  function int(number) {
    const value = Buffer.alloc(4);
    value.writeInt32LE(number);
    return value;
  }
  function string(value) {
    const bytes = Buffer.from(value + '\0');
    return Buffer.concat([int(bytes.length), bytes]);
  }
  const data = Buffer.concat([int(lines.length), ...lines.map(string)]);
  fs.writeFileSync(file, Buffer.concat([
    Buffer.from('GVAS'), int(3), Buffer.alloc(18), string('FixtureEngine'), int(3), int(0),
    string('/Game/Fixture/BP_CryptTransitRecord.BP_CryptTransitRecord_C'),
    Buffer.alloc(1), string('Events'), string('ArrayProperty'), int(1), string('StrProperty'), int(0),
    int(data.length), Buffer.alloc(1), data, string('None'), int(0),
  ]));
}

function deliveryEvents(number, arrival, initial, item, full = true) {
  const owner = ['Pawn=FixturePawn', 'Controller=FixtureController', 'PlayerState=FixturePlayerState'];
  const journal = ['@room-arrive ' + arrival, ...owner, 'CargoActor=None', 'CargoBox=None', 'Cargo={}',
    'CargoIds=[]', 'PlayerIds=' + JSON.stringify(initial)];
  if (!full) return journal;
  const itemId = item.id;
  const payload = {...item.payload, slotId: 0};
  return [...journal, '@room-open ' + (arrival + 1), ...owner, 'OpenedCourier=FixtureCourier' + number,
    '@room-expired ' + (arrival + 30), ...owner, 'CargoActor=FixtureCourier' + number,
    'CargoBox=FixtureGrid' + number, 'CargoInventoryId=40', 'CargoWidth=6', 'CargoHeight=5',
    'CargoSlots=[0]', 'CargoCounts=[1]', 'CargoIds=' + JSON.stringify([itemId]),
    'CargoItems=' + JSON.stringify([{id: itemId, slot: 0, payload}]),
    'PlayerIds=' + JSON.stringify(initial.filter(id => id !== itemId))];
}

async function exerciseFileController(t, variant, withRooms) {
  const f = await fixture(t);
  const saveDirectory = path.join(f.directory, 'savegames');
  const roundDirectory = path.join(f.directory, 'round');
  fs.mkdirSync(saveDirectory);
  fs.mkdirSync(roundDirectory);
  const plan = path.join(saveDirectory, 'DNDRoundPlan3744.sav');
  // Exercise the real match identity, scene digest and full GVAS payload.
  // A second hand-written derivation here used to mask a mismatching seal.
  const input = record({matchId:f.matchId, accountId:'fixture', characterId:'test', nickname:'fixture',
    classId:'Id_PlayerCharacter_Fighter', gender:1, level:1, characterRevision:1, equipmentRevision:1,
    wire44Hex:'01', items:[], equips:Array.from({length:6}, (_,i) => ({index:i+1,type:i<4?1:2}))}, '3744', 7);
  const built = buildLayout(input, undefined, NATIVE_LAYOUT_3744);
  const events = eventsFor(createPlan({published:built.plan}), built.plan.matchKey, built.generation);
  const planHeader = events.slice(0,4);
  const previousHeader = ['DND3744.3', 'b'.repeat(32), '6', 'c'.repeat(64)];
  const currentPlan = path.join(f.directory, 'current-plan.sav');
  const previousSeal = encodeSlot(['DNDSEAL3744.1', ...previousHeader.slice(1), '1']);
  fs.writeFileSync(plan, encodeSlot(previousHeader));
  fs.writeFileSync(currentPlan, encodeSlot(events));
  fs.writeFileSync(path.join(saveDirectory, 'DNDCourierSeal3744Visit1.sav'), previousSeal);
  const generated = installController(path.join(f.directory, 'generated')).find(file => file.endsWith(variant + '.ps1'));
  fs.writeFileSync(path.join(roundDirectory, 'entry-request.json'), JSON.stringify(f.entry));
  const before = path.join(f.directory, 'old-before.sav');
  const older = path.join(f.directory, 'old-untouched.sav');
  fs.writeFileSync(before, 'Known bytes from a previous round');
  fs.writeFileSync(older, 'File older than current entry capture');
  const settings = {
    token, port: f.port, saveDirectory, roundDirectory, plan, currentPlan,
    gameLog: path.join(f.directory, 'unused-fixture-game.log'),
    entry: {...f.entry, sourceGeneration: 7}, final: {...f.entry, ...f.final(66000, withRooms ? [gold] : [gold, bandage, potion])},
    staleBeforeStart: {source: before, mtime: iso(-30000)},
    staleTouched: {source: before, mtime: iso(1000)}, staleByDate: {source: older, mtime: iso(-1000)},
  };
  if (withRooms) {
    const snapshots = [
      ['room1', 32000, deliveryEvents(1, 2, [gold.id, bandage.id, potion.id], bandage)],
      ['room2Arrival', 35000, deliveryEvents(2, 35, [gold.id, potion.id], potion, false)],
      ['room2', 65000, deliveryEvents(2, 35, [gold.id, potion.id], potion)],
    ];
    for (const [name, mtime, events] of snapshots) {
      const source = path.join(f.directory, name + '.sav');
      const visit = name === 'room1' ? '1' : '2';
      const binding = ['PlanMatch=' + planHeader[1], 'PlanGeneration=' + planHeader[2],
        'PlanDigest=' + planHeader[3], 'PlanVisit=' + visit];
      saveFixture(source, events.flatMap(line => line.startsWith('@') ? [line, ...binding] : [line]));
      settings[name] = {source, mtime: iso(mtime)};
    }
  }
  const config = path.join(f.directory, 'controller-fixture.json');
  fs.writeFileSync(config, JSON.stringify(settings));
  f.clock(66000);
  const {stdout} = await run('pwsh', ['-NoProfile', '-File', path.join(__dirname, 'Test-CourierControllerFileBridge.ps1'),
    '-Fixture', config, '-GeneratedWatcher', generated, '-FixtureNode', process.execPath]);
  const receipt = JSON.parse(stdout);
  assert.equal(receipt.matchId, f.matchId);
  assert.equal(f.db.prepare('SELECT count(*) AS n FROM settlements').get().n, 1);
  if (withRooms) {
    for (const visit of [1, 2]) {
      const seal = fs.readFileSync(path.join(saveDirectory, 'DNDCourierSeal3744Visit' + visit + '.sav'));
      assert.deepEqual(decodeSlot(seal), ['DNDSEAL3744.1', ...planHeader.slice(1), String(visit)]);
    }
    assert.deepEqual(receipt.courierVisits.map(room => [room.roomVisit, room.itemCount]), [[1, 1], [2, 1]]);
    assert.equal(f.db.prepare('SELECT count(*) AS n FROM express_items').get().n, 2);
  } else {
    assert.deepEqual(fs.readFileSync(path.join(saveDirectory, 'DNDCourierSeal3744Visit1.sav')), previousSeal);
    assert.equal(fs.existsSync(path.join(saveDirectory, 'DNDCourierSeal3744Visit2.sav')), false);
    assert.equal(receipt.courierVisits, undefined);
    assert.equal(f.db.prepare("SELECT 1 FROM sqlite_master WHERE name='courier_room_visits'").get(), undefined);
  }
}

test('generated 3724 controller bridges both SaveGames to real candidate HTTP and waits for the second seal',
  t => exerciseFileController(t, '3724', true));

test('generated 3715 controller ignores stale SaveGames and preserves extraction without a room visit',
  t => exerciseFileController(t, '3715', false));

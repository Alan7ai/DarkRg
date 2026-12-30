'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const root = path.resolve(__dirname, '../..');
const instance = path.join(root, 'runtime/lower-floor-3744');
const src = path.join(instance, 'backend/src');
const {Store} = require(path.join(src, 'store/store.cjs'));
const {itemFingerprint} = require(path.join(src, 'store/match-inventory-capture.cjs'));
const {storageKey} = require(path.join(src, 'store/inventory-rules.cjs'));
const {pageIds} = require(path.join(src, 'store/stash-pages.cjs'));
const {Application} = require(path.join(src, 'app/application.cjs'));
const {initializationPlan} = require(path.join(src, 'app/character-defaults.cjs'));
const {TutorialInventoryControl} = require(path.join(src, 'app/tutorial-inventory-control.cjs'));
const {loadSchema} = require(path.join(src, 'protocol/schema.cjs'));
const {envelope} = require('../../tools/Build-TutorialInventoryEnvelope3744.cjs');
const schema = loadSchema(path.join(root, 'research/evidence/descriptors'));
const start = Date.parse('2026-12-20T03:55:00Z');
const iso = seconds => new Date(start + seconds * 1000).toISOString();
const binding = {version:1, runId:'stash-world-test', clientPid:123, clientStartUtc:iso(0), nonce:'c'.repeat(64)};
const config = {version:3032, binding, repeatRounds:true, followSelection:true};
const wireType = 'DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES';

function item(id, inventoryId, slotId) {
  return {id, slot:storageKey(inventoryId,slotId), payload:{itemId:'DesignDataItem:Id_Item_Bandage_1001',
    itemUniqueId:id, inventoryId, slotId, itemCount:1}};
}

function fixture(t) {
  // Store only accepts paths under the installed instance. All files, including
  // the simulated death evidence, live in this test's unique scratch directory.
  const scratch = fs.mkdtempDisposableSync(path.join(instance, 'Test3745StashWorld-'));
  const file = path.join(scratch.path, 'qa.sqlite');
  let store;
  t.after(() => { try { store?.close(); } finally { scratch.remove(); } });
  function reopen() {
    store?.close();
    store = new Store(file, () => start + 90000);
    return store;
  }
  const db = reopen().db;
  const app = new Application(schema, store, {classAssets:['Id_PlayerCharacter_Fighter']});
  const channel = app.open();
  app.dispatch(channel, 11, Buffer.alloc(0));
  const accountId = app.localAccount;
  const role = store.createInitializedCharacter(accountId, {nickname:'StashTester'},
    initializationPlan('Id_PlayerCharacter_Fighter'));
  const characterId = role.id;
  const who = {accountId, characterId};
  const args = [accountId, characterId];
  db.prepare('INSERT INTO character_stash_pages(character_id,page_count) VALUES(?,10)').run(characterId);
  const pages = pageIds;
  assert.equal(new Set(pages).size, 10);
  const insert = db.prepare('INSERT INTO items VALUES(?,?,?,?)');
  const saved = [];
  // More items than the native 64-item entry limit. Same cells on every page.
  for (const [index, page] of pages.entries()) {
    for (const slot of [0,1,2,3,4,5,6,239]) {
      // Include a legacy temporary UID on a purchased page. An extraction that
      // remaps it before checking ownership could otherwise create a duplicate.
      const id = index === 8 && slot === 239 ? '987654' : String(3000000000 + index * 1000 + slot);
      const row = item(id,page,slot);
      saved.push(row);
      insert.run(row.id, characterId, row.slot, JSON.stringify(row.payload));
    }
  }
  const last = saved.at(-1);
  const carried = item('3100000000', pages.at(-1), 12);
  insert.run(carried.id, characterId, carried.slot, JSON.stringify(carried.payload));
  const take = row => store.moveInventoryItem(...args, {
    srcInfo:{uniqueId:row.id,inventoryId:row.payload.inventoryId,slotId:row.payload.slotId},
    dstInventoryId:2,dstSlotId:0});
  assert.equal(take(carried).changed, true);
  const world = [item(carried.id,2,0), ...role.items];
  function checkStash() {
    assert.deepEqual(store.stashPageIds(...args),pages);
    assert.deepEqual(store.storageItems(...args).sort((a,b) => b.slot-a.slot),saved);
    assert.deepEqual(store.characterEquipmentState(...args).items, store.getCharacter(...args).items.map(i => i.payload));
  }
  checkStash();
  const entered = app.dispatch(channel, 21, app.codec.encode('DC.Packet.SC2S_LOBBY_ENTER_REQ',{characterId}));
  assert.equal(entered.commandId,22);
  const ctrl = new TutorialInventoryControl({enabled:true, binding, token:'a'.repeat(64)});
  const refresh = (account,id) => {
    assert.deepEqual([account,id], args);
    checkStash();
    return true;
  };
  const handle = (op,body) => ctrl.handle(op, body, app, refresh);
  const prepared = handle('prepare',who);
  const owner = {...who,matchId:prepared.matchId};
  const match = () => db.prepare('SELECT * FROM matches WHERE id=?').get(owner.matchId);
  assert.deepEqual(prepared.items,world);
  assert.deepEqual(JSON.parse(match().snapshot).items,world);
  const wire = app.codec.decode(wireType,Buffer.from(prepared.wire44Hex,'hex')).characterDataBase;
  assert.equal(wire.CharacterStorageItemList?.length ?? 0,0);
  assert.equal(wire.CharacterStorageInfos?.length ?? 0,0);
  assert.deepEqual(wire.CharacterItemList.map(i=>String(i.itemUniqueId)),world.map(i=>i.id));
  const packet = (phase,items) => envelope(config,prepared,{
    phase, complete:true, nativeStatus:100, nativeSequence:2, playerKey:'Player', worldKey:'World',
    sequence:phase==='entry'?1:9, capturedAt:iso(phase==='entry'?0:70),
    bagCount:items.filter(i=>i.payload.inventoryId===2).length,
    equipCount:items.filter(i=>i.payload.inventoryId===3).length, items});
  const entry = packet('entry',world);
  assert.equal(handle('entry',entry).state,'entered');
  assert.throws(()=>take(last),/unavailable during an entered match/);
  return {scratch,store,db,owner,args,world,saved,last,ctrl,prepared,entry,match,handle,
    extract:items=>handle('extract',packet('final',items)),checkStash,reopen};
}

test('ten pages stay outside the world, extraction replaces only bag and equipment once', t => {
  const f = fixture(t);
  const equipment = f.world.slice(1);
  assert.throws(()=>f.extract([...equipment,f.last]),/unsupported inventory/);
  for (const id of [f.last.id,'987654'])
    assert.throws(()=>f.extract([...equipment,item(id,2,0)]),/World item belongs to a different inventory/);
  assert.equal(f.match().state,'entered');
  assert.equal(f.db.prepare('SELECT count(*) AS n FROM match_item_identities').get().n,0);
  assert.equal(f.db.prepare('SELECT count(*) AS n FROM settlements').get().n,0);
  assert.deepEqual(f.store.getCharacter(...f.args).items,f.world);
  f.checkStash();
  const final = [item('123456',2,1),...equipment];
  const receipt = f.extract(final);
  assert.equal(receipt.itemCount,final.length);
  assert.deepEqual(f.extract(final),receipt);
  assert.equal(f.db.prepare('SELECT count(*) AS n FROM settlements').get().n,1);
  const reopened = f.reopen();
  f.checkStash();
  assert.deepEqual(reopened.getCharacter(...f.args).items,
    [item(receipt.itemIdMappings[0].persistentItemId,2,1),...equipment]);
});

test('confirmed death and retry preserve every original item and create no settlement', t => {
  const f = fixture(t);
  const {matchId} = f.owner;
  const matchKey = createHash('sha256').update(matchId).digest('hex').slice(0,32);
  const generation = 1, nonce = '1846', planHash = 'a'.repeat(64), seed = 'qa';
  const source = {...f.prepared, sourceGeneration:generation};
  const write = (name,value) => fs.writeFileSync(path.join(f.scratch.path,name),JSON.stringify(value),{flag:'wx'});
  write('source-consumed.json',{Binding:binding,SourceGeneration:generation,Source:{generation,status:100,
    characterRevision:source.characterRevision,equipmentRevision:source.equipmentRevision}});
  write('dungeon-plan-1.json',{generation,nonce,matchKey,seed});
  write('plan-check-1.json',{matchKey,planHash,seed});
  f.ctrl.liveInput = {lastPrepared:source,layoutInputEnabled:true,directory:f.scratch.path,nonce};
  const death = {...f.owner,generation,matchKey,planHash,oldHealth:10,newHealth:0,reason:'player-health-zero'};
  assert.equal(f.handle('death',death).applied,true);
  assert.equal(f.handle('death',death).applied,false);
  assert.equal(f.match().state,'aborted');
  assert.equal(f.db.prepare('SELECT count(*) AS n FROM settlements').get().n,0);
  const reopened = f.reopen();
  assert.deepEqual(reopened.getCharacter(...f.args).items,f.world);
  f.checkStash();
});

test('room snapshots, carried IDs and courier cargo cannot borrow a stored page ID', t => {
  const f = fixture(t);
  const owner = f.owner;
  const {playerKey,worldKey} = f.entry.capture;
  const identity = {pawn:'Pawn', controller:'Controller', playerState:'State'};
  function capture(phase,sequence,time) {
    return {version:1,...owner,playerKey,worldKey,binding,phase,sequence,capturedAt:iso(time),errors:[]};
  }
  const visit = (carriedId,parcel) => f.handle('room-journal',{
    ...owner,roomVisit:1,
    interaction:{playerKey,worldKey,receiverKey:'Courier',observedAt:iso(3),roomAgeSeconds:1},
    events:[
      {kind:'room-arrival',seconds:2,identity,
        capture:{...capture('room-arrival',2,2),carriedIds:[carriedId]}},
      {kind:'room-expired',seconds:32,identity,
        capture:{...capture('room-expired',3,32),carriedIds:[]},
        receiver:{key:'Courier',inventoryKey:'Cargo',inventoryId:40,grid:{width:6,height:5},
          expectedCount:1,complete:true,slots:[{slot:0,item:parcel}]}}
    ]
  });
  const carried = f.world[0];
  for (const page of pageIds) {
    const id = f.saved.find(i=>i.payload.inventoryId===page).id;
    const forged = item(id,2,0);
    const items = [forged,...f.world.slice(1)];
    assert.throws(()=>f.handle('room-arrive',{...owner,capture:{
      ...capture('room-arrival',2,2),items,itemsSHA256:itemFingerprint(items),
      inventories:f.entry.capture.inventories}}),/Room item belongs to another inventory/);
    assert.throws(()=>visit(id,carried),/Room item belongs to another inventory/);
    assert.throws(()=>visit(carried.id,forged),/Courier item belongs to a different inventory/);
  }
  assert.equal(visit(carried.id,carried).sealed,true);
  const receipt = f.extract(f.world.slice(1));
  assert.equal(receipt.courierVisits[0].itemCount,1);
  assert.deepEqual(f.db.prepare('SELECT native_id FROM express_items').all().map(r=>r.native_id),[carried.id]);
  f.checkStash();
});

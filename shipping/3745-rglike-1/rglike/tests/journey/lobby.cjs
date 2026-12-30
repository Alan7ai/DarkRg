'use strict';

// Exercise the original transforms or a byte copy of the actual staged service
// using an ephemeral profile. No player database is ever copied or opened.
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const net = require('node:net');
const path = require('node:path');
const quest = path.resolve(__dirname, '../..');
const branch = path.resolve(quest, '..');
const baseline = path.resolve(branch, '../3745');
const backendDir = 'runtime/lower-floor-3744/backend';
const profileDir = 'runtime/lower-floor-3744/client-profile/Saved/SaveGames';

async function fixture(t, className = 'Barbarian', {source='baseline', archivable=false}={}) {
    assert(source==='staged' || source==='baseline');
    const sourceRoot = source==='staged' ? branch : baseline;
    const root = fs.realpathSync.native(__dirname);
    const folder = fs.mkdtempSync(path.join(root, '.arena-fixture-'));
    const instance = path.join(folder, backendDir);
    let store, control;
    t.after(async () => {
        await control?.close();
        store?.close();
        assert.equal(path.dirname(fs.realpathSync.native(folder)), root);
        assert(path.basename(folder).startsWith('.arena-fixture-'));
        fs.rmSync(folder, {recursive:true});
    });
    const copy = (relative, from=path.join(sourceRoot,relative)) => {
        const to = path.join(folder,relative);
        fs.mkdirSync(path.dirname(to), {recursive:true});
        fs.cpSync(from,to,{recursive:true});
    };
    for (const relative of [
        `${backendDir}/src`, `${backendDir}/config`, 'backend/src/app/tutorial-live-input.cjs',
        'framework/layout', 'framework/core', 'framework/generation', 'research/evidence/descriptors',
        'research/evidence/3094-native-all-item-catalog.json',
        'research/evidence/ruins-5x5-20261108/generator/catalog.json',
        'research/evidence/ruins-3x3-20261108/assets/asset-exports.json',
        'research/evidence/lower-floors-3722/stair-placed-ruins.json',
        'research/evidence/map-generation-audit-20261107/Module-assets.json',
    ]) copy(relative);
    copy('framework/layout/slot.cjs',path.resolve(quest,'../framework/layout/slot.cjs'));
    for (const relative of [
        'entry/barbarian-entry.cjs','entry/gear-prepare.cjs','settlement/install-settlement.cjs','settlement/settle-run.cjs',
        'server/install-arena-backend.cjs','server/terminal.cjs','core','gear_pool','traits','rooms',
        'ruins/layout.cjs','ue_exit/read-result.cjs','ue_gear/prepare.cjs',
        'controller/archive-evidence.cjs','controller/Read-RglikeSettlement3745.cjs',
    ]) {
        copy('rglike/'+relative,path.join(quest,relative));
    }
    if (source==='baseline') {
        const installed=require(path.join(folder,'rglike/server/install-arena-backend.cjs'));
        installed.installArenaBackend();
        installed.installArenaBackend();
    }
    const saveDirectory=path.join(folder,profileDir);
    fs.mkdirSync(saveDirectory,{recursive:true});
    const {decodeSlot,encodeSlot}=require(path.join(folder,'framework/layout/slot.cjs'));
    const {stageNonce,format,readDeck}=require(path.join(folder,'rglike/core/plan.cjs'));
    const gearReservation=require(path.join(folder,'rglike/entry/gear-prepare.cjs'));
    const fromBackend=relative=>require(path.join(instance,'src',relative));
    const {Store}=fromBackend('store/store.cjs');
    const {itemFingerprint}=fromBackend('store/match-inventory-capture.cjs');
    const {Application}=fromBackend('app/application.cjs');
    const {initializationPlan}=fromBackend('app/character-defaults.cjs');
    const {loadSchema}=fromBackend('protocol/schema.cjs');
    const {TutorialInventoryControl}=fromBackend('app/tutorial-inventory-control.cjs');
    store=new Store(path.join(instance,'test.sqlite'));
    const accountId=store.account('ArenaFixture','fixture-password').id;
    const role=store.createInitializedCharacter(accountId,{nickname:'Fixture'},
        initializationPlan(`Id_PlayerCharacter_${className}`));
    const characterId=role.id;
    const original=store.getCharacter(accountId,characterId);
    const schema=loadSchema(path.join(folder,'research/evidence/descriptors'));
    let assigns=0;
    const app=new Application(schema,store,{worldService:{assignmentFor(){assigns++;return null;}}});
    const channel=app.open(), context=app.contexts.get(channel);
    Object.assign(context,{state:'authenticated',token:store.login('ArenaFixture','fixture-password').token,accountId});
    let notifications=[];
    function dispatch(name, payload) {
        const request=app.codec.encode('DC.Packet.S'+name,payload);
        const result=app.dispatch(channel,app.commands[name],request);
        notifications=result.notifications;
        return app.codec.decode(result.message,result.body);
    }
    dispatch('C2S_LOBBY_ENTER_REQ',{characterId});
    // Keep the production archiver's strict session-name check in joined tests.
    // Do not accept user-provided paths or names in this isolation boundary.
    const runId=archivable ? 'InventoryRoundtrip-' + Date.now() : 'ArenaFixture';
    const directory=path.join(folder,'runtime/runs',runId);
    const binding={version:1,runId,clientPid:123,clientStartUtc:new Date().toISOString(),nonce:crypto.randomBytes(32).toString('hex')};
    const nativeNonce=BigInt('0x'+crypto.randomBytes(8).toString('hex')).toString();
    fs.mkdirSync(directory,{recursive:true});
    control=new TutorialInventoryControl({enabled:true,token:crypto.randomBytes(32).toString('hex'),binding,nativeNonce,
        sourceDirectory:directory,liveInputEnabled:true,layoutInputEnabled:true,repeatRounds:true,followSelection:true,startOnClick:true});
    const owner={accountId,characterId};
    await control.arm(owner,app);
    control.confirmRoute({...owner,runId,clientPid:binding.clientPid,roleRecordSHA256:'a'.repeat(64)},app);
    function click(normalButton=false) {
        return new Promise((resolve,reject)=>{
            const chunks=[];
            const peer=net.createConnection(normalButton===true ? control.lobby.normalPipe : control.lobby.pipe);
            peer.setTimeout(6500,()=>peer.destroy(new Error('Timed out waiting for the local start')));
            peer.on('error',reject);
            peer.on('data',data=>chunks.push(data));
            peer.on('end',()=>{
                const bytes=Buffer.concat(chunks);
                if(bytes.length!==8)reject(new Error('Invalid start result'));
                else resolve(Number(bytes.readBigUInt64LE()));
            });
        });
    }
    const selectArena=(gearPoolIndex=0)=>dispatch('C2S_LOBBY_GAME_TYPE_SELECT_REQ',{gameTypeIndex:8,dungeonIdTag:'Id.Arena',gearPoolIndex});
    const selectRuins=()=>dispatch('C2S_LOBBY_GAME_TYPE_SELECT_REQ',{gameTypeIndex:2,dungeonIdTag:'Id.Dungeon.Ruins.HighRoller'});
    const capture=(matchId,items,phase='entry',sequence=1)=>({...owner,matchId,version:1,phase,
        binding,playerKey:'Player',worldKey:'World',sequence,capturedAt:new Date().toISOString(),errors:[],items,
        itemsSHA256:itemFingerprint(items),inventories:[2,3].map(inventoryId=>{
            const count=items.filter(item=>item.payload.inventoryId===inventoryId).length;
            return {inventoryId,complete:true,expectedCount:count,readCount:count};
        }),...(phase==='entry'?{}:{extraction:{kind:'native-extraction-accepted',accepted:true,sequence}})});
    const enter=(matchId,items)=>control.handle('entry',{...owner,matchId,capture:capture(matchId,items)},app);
    const handle=(op,matchId,body={})=>control.handle(op,{...owner,matchId,...body},app,()=>true);
    const read=name=>JSON.parse(fs.readFileSync(path.join(directory,name),'utf8'));
    const matches=()=>store.db.prepare('SELECT * FROM matches ORDER BY created_at,id').all();
    const trace=()=>fs.readFileSync(path.join(directory,'start-events.jsonl'),'utf8');
    const current=()=>store.getCharacter(accountId,characterId);
    const readSlot=name=>decodeSlot(fs.readFileSync(path.join(saveDirectory,name)));
    function publishResult(identity, stage) {
        const {matchKey,generation:sourceGeneration,planDigest}=identity;
        const completion=stage%5===0?'boss':'kills';
        const outcome=stage===15?'cleared':'withdrawn';
        const terminal={version:1,matchKey,sourceGeneration,planDigest,stage,stageNonce:stageNonce(identity,stage),
            outcome,completion,proof:{kind:stage===15?'final-boss-death':'withdrawal-selected'}};
        const values=['DND3745.RglResult.1',matchKey,String(sourceGeneration),planDigest,String(stage),
            terminal.stageNonce,outcome,completion];
        if (identity.deckMagic===format.magic) {
            const deck=readDeck(readSlot(format.name+'.sav'));
            assert.equal(deck.deckDigest,identity.deckDigest);
            const planned=deck.stages[stage-1];
            const room=completion==='boss'?planned.rooms.at(-1):planned.rooms[0];
            const event=(phase,step,combat,time)=>[stage,phase,step,room.id,combat,terminal.stageNonce,time].join('|');
            const history=[];
            if (planned.kind==='choice') {
                history.push(event(2,'map-trait:'+room.boon,'0/0',80),event(3,'room-request','0/0',90));
            }
            const progress=completion==='boss'?'1/1':'7/10';
            history.push(event(4,'landed','0/1',100),
                event(stage===15?11:5,stage===15?'victory-loot':'earned',progress,120),
                event(8,outcome,progress,130));
            fs.writeFileSync(path.join(saveDirectory,`DNDRglHistory3745_${matchKey}.sav`),encodeSlot(history),{flag:'wx'});
        }
        fs.writeFileSync(path.join(saveDirectory,`DNDRglResult3745_${matchKey}.sav`),encodeSlot(values),{flag:'wx'});
        return terminal;
    }
    return {app,store,dispatch,directory,context,owner,control,saveDirectory,folder,fromBackend,binding,selectArena,selectRuins,click,enter,handle,matches,read,trace,current,
        original,assigns:()=>assigns,capture,publishResult,readSlot,readDeck:()=>readDeck(readSlot(format.name+'.sav')),
        notifications:()=>notifications.map(({message,body})=>[message,app.codec.decode(message,body)]),gearReservation};
}

function fundCourier(f) {
    const {storageKey}=f.fromBackend('store/inventory-rules.cjs');
    const id='9007200510800200';
    const payload={itemId:'DesignDataItem:Id_Item_GoldCoinChest',inventoryId:4,slotId:100,
        itemUniqueId:id,itemCount:1,itemContentsCount:1000};
    f.store.db.prepare('INSERT INTO items VALUES(?,?,?,?)').run(id,f.owner.characterId,storageKey(4,100),JSON.stringify(payload));
    return id;
}

module.exports={fixture,fundCourier};

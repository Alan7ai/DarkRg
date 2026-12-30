'use strict';
// Use the private backend and the same Windows entry request as the button. No game, real
// player profile or test impersonation of a live game client is involved.
const test=require('node:test');
const assert=require('node:assert/strict');
const {execFile}=require('node:child_process');
const run=require('node:util').promisify(execFile);
const {randomBytes}=require('node:crypto');
const path=require('node:path'), fs=require('node:fs'), os=require('node:os');
const {decodeSlot}=require('../../framework/layout/slot.cjs');
const root=path.resolve(__dirname,'../..');
const backend=path.join(root,'runtime/lower-floor-3744/backend/src');
const {initializationPlan}=require(path.join(backend,'app/character-defaults.cjs'));
const {itemFingerprint}=require(path.join(backend,'store/match-inventory-capture.cjs'));
const bridge=require('../../framework/core/bridge.cjs');
const dir=()=>fs.realpathSync.native(os.tmpdir());
const runs=path.join(root,'runtime/runs');
function scratch(parent) {
    const folder=fs.mkdtempSync(path.join(parent,'Test3745Click-'));
    return {folder,cleanup(){
        assert.equal(path.dirname(fs.realpathSync.native(folder)),fs.realpathSync.native(parent));
        assert(path.basename(folder).startsWith('Test3745Click-'));
        fs.rmSync(folder,{recursive:true,force:true});
    }};
}
const bag=(id,slotId,asset,itemCount=1)=>({id:String(id),slot:-(slotId+1),payload:{
    itemId:'DesignDataItem:Id_Item_'+asset,itemUniqueId:String(id),itemCount,inventoryId:2,slotId}});
const gold=bag(3000000001,2,'GoldCoins',25), bandage=bag(3000000002,0,'Bandage_1001'),
      potion=bag(3000000003,1,'HealingPotion_1001');
const originalPublish=bridge.publishPlan;
let pendingPublication;
bridge.publishPlan=(...args)=>pendingPublication(...args);
async function fixture(t){
    const data=scratch(dir()), journal=scratch(runs), isolated=scratch(path.resolve(backend,'../..'));
    let failCommit=false;
    pendingPublication=(built,where,commit)=>{
        assert.equal(where,journal.folder);
        return originalPublish(built,where,()=>{
            if(failCommit)throw new Error('simulated pointer failure');
            commit();
        },data.folder);
    };
    let service;
    t.after(async()=>{
        if(service)await service.close();
        pendingPublication=undefined;
        data.cleanup();journal.cleanup();isolated.cleanup();
    });
    const {createService}=require(path.join(backend,'server.cjs'));
    const token=randomBytes(32).toString('hex'),nativeNonce=randomBytes(8).readBigUInt64LE().toString();
    const start=Date.now();
    const iso=ms=>new Date(start+ms).toISOString();
    const binding={version:1,runId:path.basename(journal.folder),clientPid:123,
        clientStartUtc:iso(0),nonce:randomBytes(32).toString('hex')};
    service=createService({database:path.join(isolated.folder,'qa.sqlite'),log:path.join(journal.folder,'service.jsonl'),
        tutorialInventoryControl:{enabled:true,binding,token,nativeNonce,sourceDirectory:journal.folder,
        liveInputEnabled:true,layoutInputEnabled:true,repeatRounds:true,followSelection:true,startOnClick:true}});
    const {store,application:app}=service, db=store.db;
    const clock=ms=>{store.clock=()=>start+ms;};
    clock(0);
    const {port}=await service.start(0);
    const accountId=store.account('isolated','password').id;
    const role=nickname=>store.createInitializedCharacter(accountId,{nickname},initializationPlan('Id_PlayerCharacter_Fighter'));
    const character=role('TestOne'),characterId=character.id, other=role('TestTwo').id;
    for(const it of [gold,bandage,potion])db.prepare('INSERT INTO items VALUES(?,?,?,?)').run(it.id,characterId,it.slot,JSON.stringify(it.payload));
    const channel=app.open(), context=app.contexts.get(channel);
    Object.assign(context,{state:'authenticated',token:store.login('isolated','password').token,accountId,selectedCharacter:characterId});
    const owner={accountId,characterId};
    async function post(op,input={},status=200){
        const res=await fetch('http://127.0.0.1:'+port+'/__local/tutorial-inventory/'+op,{method:'POST',
            headers:{'content-type':'application/json','x-dnd-inventory-control':token},body:JSON.stringify({...owner,...input})});
        const result=await res.json();
        assert.equal(res.status,status,op+' '+JSON.stringify(result).slice(0,260));
        return result;
    }
    const file=name=>path.join(journal.folder,name);
    const record=name=>JSON.parse(fs.readFileSync(file(name),'utf8'));
    const count=table=>db.prepare('SELECT count(*) AS n FROM '+table).get().n;
    const trace=()=>fs.readFileSync(file('start-events.jsonl'),'utf8');
    const click=async()=>Number((await run(path.join(__dirname,'button-pipe.exe'),[nativeNonce],{windowsHide:true,timeout:6500})).stdout);
    const verify=generation=>{
        const scene=record('scene-plan-'+generation+'.json');
        const raw=record('dungeon-plan-'+generation+'.json');
        const plan=record('plan-check-'+generation+'.json');
        assert.equal(scene.schema,2);
        assert.deepEqual(Object.keys(scene.floors),['ruins','crypt','inferno']);
        assert(raw.inferno);
        const read=name=>decodeSlot(fs.readFileSync(path.join(data.folder,name+'.sav')));
        for(const [name,tag] of [['DNDRoundPlan3744','DND3744.3'],['DNDInfernoPlan3745','DND3745.I']]){
            const events=read(name);
            assert.deepEqual(events.slice(0,4),[tag,plan.matchKey,String(generation),scene.sha256]);
        }
        assert.equal(scene.sha256,plan.planHash);
        assert.equal(raw.matchKey,plan.matchKey);
        return scene;
    };
    const consume=generation=>{
        const role=record('prepared-source-'+generation+'.json');
        assert.equal(role.sourceGeneration,generation);
        owner.matchId=role.matchId;
        fs.writeFileSync(file('source-consumed.json'),JSON.stringify({Binding:binding,SourceGeneration:generation,
            Source:{generation,status:100,characterRevision:role.characterRevision,equipmentRevision:role.equipmentRevision}}),{flag:'wx'});
        return role;
    };
    const world={playerKey:'Player',worldKey:'World'};
    const capture=(phase,time,sequence,items)=>({version:1,phase,...owner,...world,binding,capturedAt:iso(time),sequence,
        errors:[],itemsSHA256:itemFingerprint(items),inventories:[2,3].map(inventoryId=>{
            const n=items.filter(i=>i.payload.inventoryId===inventoryId).length;
            return {inventoryId,complete:true,readCount:n,expectedCount:n};
        })});
    async function enter(generation,ms) {
        clock(ms);
        const {items}=consume(generation);
        await post('entry',{capture:{...capture('entry',ms,1,items),items}});
        return items;
    }
    const extract=(ms,items)=>({items,capture:{...capture('final',ms,20,items),
        extraction:{kind:'native-extraction-accepted',accepted:true,sequence:7}}});
    async function seal(roomVisit,ms,item,carriedBefore){
        const receiverKey='CourierActor-'+roomVisit;
        const scope={roomVisit,receiverKey,interaction:{...world,receiverKey,roomAgeSeconds:1,observedAt:iso(ms+1000)}};
        const receiver={key:receiverKey,inventoryKey:'NativeInventory-'+roomVisit,inventoryId:40,grid:{width:6,height:5},
            complete:true,expectedCount:1,slots:[{slot:0,item:{...item,slot:-1,payload:{...item.payload,slotId:0}}}]};
        const events=['room-arrival','room-inventory','room-expired'].map((kind,i)=>{
            const time=ms+[0,2000,30000][i];
            return {kind,seconds:time/1000,identity:{pawn:'Pawn',controller:'Controller',playerState:'PlayerState'},
                capture:{version:1,phase:kind,...owner,...world,binding,capturedAt:iso(time),sequence:i+2,errors:[],
                carriedIds:carriedBefore.map(v=>v.id).filter(id=>!i||id!==item.id)},...(i?{receiver}:{})};
        });
        clock(ms+2000);
        const opened=await post('room-open',scope);
        assert.deepEqual(opened.grid,{width:6,height:5});
        await post('room-journal',{roomVisit,events:events.slice(0,2)});
        const reopened=await post('room-open',scope);
        assert.equal(reopened.inventoryKey,opened.inventoryKey);
        assert.equal(reopened.courier[0].item.id,item.id);
        clock(ms+30000);
        const receipt=await post('room-journal',{roomVisit,events});
        assert(receipt.sealed);
        return receipt;
    }
    async function release(generation){
        const old={releasedMatchId:owner.matchId,sourceGeneration:generation};
        assert.deepEqual(await post('next-round'),old);
        assert.deepEqual(await post('next-round'),old);
        assert(!fs.existsSync(file('native-current-input.bin')));
        assert(!fs.existsSync(file('dungeon-plan-'+(generation+1)+'.json')));
        assert(!fs.existsSync(file('source-consumed.json')));
        assert(fs.existsSync(file('source-consumed-'+old.releasedMatchId+'.json')));
    }
    function selectRegion(region) {
        const request=app.codec.encode('DC.Packet.SC2S_LOBBY_REGION_SELECT_REQ',{region});
        const reply=app.dispatch(channel,47,request);
        assert.equal(reply.commandId,48);
        assert.deepEqual(app.codec.decode(reply.message,reply.body),{result:app.generic.SUCCESS,region:8});
        assert.equal(context.region,8);
    }
    return {clock,owner,other,post,context,enter,extract,click,verify,release,trace,count,db,record,seal,file,selectRegion,
        slots:()=>fs.readdirSync(data.folder),failure:active=>{failCommit=active;}};

}
test('Region switches confirm 8 before a local start request publishes one three-floor plan',async t=>{
    const f=await fixture(t);
    await f.post('arm');
    // Replay up to the last non-East-Asia selection. This exercises the
    // button pipe after confirmation, without simulating the native UI.
    for(const region of [5,6,8,1,2])f.selectRegion(region);
    assert.equal(f.count('matches'),0);
    assert.equal(await f.click(),1,f.trace());
    assert.equal(f.count('matches'),1);
    f.verify(1);
    assert.equal(f.record('prepared-source-1.json').characterId,f.owner.characterId);
});
test('No floor in lobby, read-only button, death, both couriers, extract and re-entry',async t=>{
    const f=await fixture(t);
    const {post,click,count,trace,enter,release,seal}=f;
    for(let i=0;i<3;i++){
        const envelope=await post('arm');
        assert(!envelope.matchId&&!envelope.sourceGeneration&&!envelope.seed);
    }
    await post('prepare',{},400);
    assert.equal(count('matches'),0);
    assert(!fs.existsSync(f.file('native-current-input.bin')));
    const clicks=await Promise.all([click(),click()]);
    assert.deepEqual(clicks,[1,1],trace());
    assert.equal(await click(),1);
    assert.equal(count('matches'),1);
    const first=f.verify(1);
    await enter(1,0);
    await seal(1,2000,bandage,[gold,bandage,potion]);
    const {matchKey,planHash}=f.record('plan-check-1.json');
    const death={generation:1,matchKey,planHash,oldHealth:11,newHealth:0,reason:'player-health-zero'};
    assert.equal((await post('death',death)).applied,true);
    assert.equal((await post('death',death)).applied,false);
    await release(1);
    assert.equal(count('matches'),1);
    assert.equal(count('settlements'),0);
    assert.equal(count('express_items'),0);
    assert.equal(await click(),2,trace());
    const second=f.verify(2);
    assert.notEqual(first.seed,second.seed);
    const items=await enter(2,35000);
    const a=await seal(1,37000,bandage,[gold,bandage,potion]);
    const b=await seal(2,70000,potion,[gold,potion]);
    assert.notEqual(a.nativeInventoryKey,b.nativeInventoryKey);
    assert.equal(count('settlements'),0);
    f.clock(110000);
    const extraction=f.extract(110000,items.filter(i=>i.id!==bandage.id&&i.id!==potion.id));
    const shipped=await post('extract',extraction);
    assert.deepEqual(shipped.courierVisits.map(v=>v.itemCount),[1,1]);
    assert.deepEqual(await post('extract',extraction),shipped);
    await release(2);
    assert.equal(count('matches'),2);
    assert.equal(count('settlements'),1);
    assert.equal(count('express_items'),2);
    f.context.selectedCharacter=f.other;
    await post('arm',{characterId:f.other});
    assert.equal(count('matches'),2);
    assert.equal(await click(),3,trace());
    const third=f.verify(3);
    assert.notEqual(third.seed,second.seed);
    assert.equal(f.record('prepared-source-3.json').characterId,f.other);
    assert.equal(count('matches'),3);
    t.diagnostic(trace());
});
test('Failed button transaction leaves no half published slot. A fresh click can retry.',async t=>{
    const f=await fixture(t);
    await f.post('arm');
    f.failure(true);
    assert.equal(await f.click(),0);
    assert.match(f.trace(),/simulated pointer failure/);
    assert.deepEqual(f.slots(),[]);
    assert(!fs.existsSync(f.file('native-current-input.bin')));
    assert.equal(f.db.prepare("SELECT state FROM matches").get().state,'aborted');
    f.failure(false);
    assert.equal(await f.click(),2,f.trace());
    f.verify(2);
    assert.notEqual(f.record('prepared-source-1.json').matchId,f.record('prepared-source-2.json').matchId);
    await f.enter(2,0);
    assert.equal(f.count('settlements'),0);
});
test('Reject a stale role while the planning worker is running, then admit the current role',async t=>{
    const f=await fixture(t);
    await f.post('arm');
    const changing=f.click();
    for(let i=0;i<150&&!f.trace().includes('start-requested');i++)
        await new Promise(resolve=>setTimeout(resolve,5));
    assert.match(f.trace(),/start-requested/);
    f.context.selectedCharacter=f.other;
    assert.equal(await changing,0,f.trace());
    assert.deepEqual(f.slots(),[]);
    assert(!fs.existsSync(f.file('native-current-input.bin')));
    assert.equal(f.db.prepare('SELECT state FROM matches').get().state,'aborted');
    assert.equal(await f.click(),1,f.trace());
    assert.equal(f.record('prepared-source-1.json').characterId,f.other);
});

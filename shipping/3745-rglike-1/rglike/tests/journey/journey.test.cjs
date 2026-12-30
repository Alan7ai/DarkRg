'use strict';

// An isolated journey test. The in-process lobby, local pipe, temporary SQLite
// store, source publication, declared graph control flow and reward codec are
// real project components. No client, world process or player profile is used.
const assert=require('node:assert/strict');
const path=require('node:path');
const fs=require('node:fs');
const {spawnSync}=require('node:child_process');
const test=require('node:test');
const {fixture,fundCourier}=require('./lobby.cjs');
const {starterIds}=require('./starter.cjs');
const {simulate}=require('../reward_roundtrip/simulate.cjs');
const {readSettlement}=require('../../controller/Read-RglikeSettlement3745.cjs');
const {readLiveTerminalHistory}=require('../../controller/archive-evidence.cjs');
const {readRglResult,resultSlotName}=require('../../ue_exit/read-result.cjs');
const {summarizeArchive}=require('../history/summarize.cjs');
const {select}=require('../../../framework/server/Archive-Round3745.cjs');
const {encodeSlot,decodeSlot}=require('../../../framework/layout/slot.cjs');
const {deckEvents,format}=require('../../core/plan.cjs');
const {cardsPerStage}=require('../../ue_gear/prepare.cjs');
const py=process.env.DND_EDITOR_PYTHON||
    'python';
const options={skip:process.platform!=='win32',timeout:180000};

function drive(input) {
    const processResult=spawnSync(py,['-B',path.join(__dirname,'drive.py')],{input:JSON.stringify(input),
        encoding:'utf8',timeout:35000,maxBuffer:2000000,windowsHide:true});
    if (processResult.error) throw processResult.error;
    assert.equal(processResult.status,0,processResult.stderr);
    return JSON.parse(processResult.stdout);
}

function validateArchive(f,deck,walk,hasResult) {
    const folder=path.join(f.directory,'offline-'+deck.generation);
    fs.mkdirSync(folder);
    const context={key:deck.matchKey,generation:deck.generation,digest:deck.planDigest,
        roundMode:'rglike',start:0,entered:0,end:Date.now()};
    const chosen=select(context,name=>{
        const p=path.join(f.saveDirectory,name);
        return fs.existsSync(p)?{bytes:fs.readFileSync(p),mtime:fs.statSync(p).mtimeMs}:null;
    },message=>assert.fail(message));
    const expectedNames=['DNDRoundPlan3744.sav',format.name+'.sav','DNDRglGear3745.sav',
        'DNDRglHistory3745_'+deck.matchKey+'.sav'];
    if(hasResult) expectedNames.push('DNDRglResult3745_'+deck.matchKey+'.sav');
    assert.deepEqual(chosen.map(([name])=>name),expectedNames);
    assert.deepEqual(chosen[2][1].bytes,fs.readFileSync(path.join(f.saveDirectory,'DNDRglGear3745.sav')));
    for (const [name,item] of chosen) fs.writeFileSync(path.join(folder,name),item.bytes,{flag:'wx'});
    const report=summarizeArchive(folder);
    assert.equal(report.reachedStage,walk.stages.length);
    assert.deepEqual(report.anomalies.filter(item=>item.severity==='error'),[]);
    if (hasResult) assert.equal(report.exit.intent,walk.terminal.Outcome);
}

function takeItem(f,wire,inventoryId,slotId) {
    const {storageKey}=f.fromBackend('store/inventory-rules.cjs');
    const info=f.app.codec.decode('DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES',Buffer.from(wire.wire44Hex,'hex'));
    const [item]=info.characterDataBase.CharacterItemList;
    assert.equal(item.itemId,wire.itemId);
    assert.equal(String(item.itemUniqueId),wire.uid);
    return {id:wire.uid,slot:storageKey(inventoryId,slotId),payload:{...item,
        itemUniqueId:wire.uid,inventoryId,slotId}};
}

function manifest(f) {
    return f.store.expressList(f.owner.accountId,f.owner.characterId);
}

function returnedItems(f) {
    return [...f.current().items,...f.store.storageItems(f.owner.accountId,f.owner.characterId)];
}

async function chapter(f,example,walletId) {
    const start=returnedItems(f);
    const packets=manifest(f);
    assert.equal(f.selectArena().result,f.app.generic.SUCCESS);
    const generation=await f.click();
    assert(generation>0,f.trace());
    const prepared=f.read('prepared-source-'+generation+'.json');
    const matchId=prepared.matchId;
    const deck=f.readDeck();
    assert.equal(deck.generation,generation);
    assert.equal(prepared.roundMode,'rglike');
    const initialIds=starterIds(prepared);
    const wire=f.app.codec.decode('DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES',Buffer.from(prepared.wire44Hex,'hex'));
    assert.deepEqual(wire.characterDataBase.CharacterItemList.map(item=>[
        String(item.itemUniqueId),item.itemId,item.inventoryId,item.slotId,item.itemCount,
    ]),prepared.items.map(({id,payload})=>[id,payload.itemId,payload.inventoryId,payload.slotId,payload.itemCount]));
    const file=name=>path.join(f.saveDirectory,name);
    const deckBuffer=fs.readFileSync(file(format.name+'.sav'));
    const gearBuffer=fs.readFileSync(file('DNDRglGear3745.sav'));
    const input={deck,rows:decodeSlot(deckBuffer),...example};
    const gear=JSON.parse(f.matches().find(row=>row.id===matchId).snapshot).rglike.gear.items;
    const consumption={Binding:f.binding,SourceGeneration:generation,
        Source:{generation,status:100,characterRevision:prepared.characterRevision,equipmentRevision:prepared.equipmentRevision}};
    fs.writeFileSync(path.join(f.directory,'source-consumed.json'),JSON.stringify(consumption),{flag:'wx'});
    const entry={...f.owner,matchId,capture:f.capture(matchId,prepared.items)};
    assert.equal(f.handle('entry',matchId,entry).state,'entered');
    let walked=drive(input);
    let grants=[];
    if (walked.requests.length) {
        const equippedStages=[1];
        const proof=await simulate({deckBuffer,gearBuffer,requests:walked.requests.map(rows=>encodeSlot(rows)),
            floorRequests:walked.floorRequests.map(rows=>encodeSlot(rows)),equippedStages});
        grants=walked.requests.map(row=>gear[(Number(row[4])-1)*cardsPerStage+Number(row[6])-1]);
        assert.deepEqual(grants.map(row=>row.itemId),walked.stages.slice(0,-1).map(s=>s.item));
        assert.deepEqual(proof.uids,grants.map(row=>row.uid));
        assert.deepEqual(proof.inventoryIds,grants.map(row=>row.stage===1?3:2));
        const replay=drive({...input,receipts:proof.receipts.map(buffer=>decodeSlot(buffer)),
            floorReceipts:proof.floorReceipts.map(buffer=>decodeSlot(buffer))});
        assert.deepEqual(replay,walked);
        walked=replay;
    }
    const last=example.last;
    assert.equal(walked.stages.length,last);
    assert.deepEqual(walked.stages.filter(s=>s.boss).map(s=>s.stage),
        [...(example.bossChoices??[5,10]),15].filter(n=>n<=last));
    for(const s of walked.stages.filter(s=>!s.boss))assert.equal(s.required,Math.ceil(7*s.enemies/10));
    assert.equal(walked.claims.length,Math.min(last,14));
    assert.deepEqual(walked.claims,walked.stages.filter(s=>s.choice!==null).map(s=>deck.stages[s.stage-1].rooms[s.choice].boon));
    assert.ok(walked.stages.every(s=>s.stage===15 ? s.choice===null : [0,1,2].includes(s.choice)));
    fs.writeFileSync(file('DNDRglHistory3745_'+deck.matchKey+'.sav'),encodeSlot(walked.history),{flag:'wx'});
    const release=async()=>{
        const released=await f.handle('next-round',matchId);
        assert.equal(released.releasedMatchId,matchId);
        assert.deepEqual(await f.handle('next-round',matchId),released);
        return {matchId,generation,initialIds,gear,deck,walked};
    };
    if(example.outcome==='death'){
        const observed={matchKey:deck.matchKey,generation,planHash:deck.planDigest,
            oldHealth:23,newHealth:0,reason:'player-health-zero'};
        assert.equal(f.handle('death',matchId,observed).applied,true);
        assert.equal(f.handle('death',matchId,observed).applied,false);
        assert.equal(f.matches().find(row=>row.id===matchId).state,'aborted');
        assert.deepEqual(returnedItems(f),start);
        assert.deepEqual(manifest(f),packets);
        validateArchive(f,deck,walked,false);
        return release();
    }
    // The terminal arguments here come from the emitted gameplay graph.
    const endpoint=walked.terminal;
    const slotRows=['DND3745.RglResult.1',deck.matchKey,String(generation),deck.planDigest,
        String(endpoint.Stage),endpoint.StageNonce,endpoint.Outcome,endpoint.Completion];
    fs.writeFileSync(file(resultSlotName(deck.matchKey)),encodeSlot(slotRows),{flag:'wx'});
    const edge={phase:'final',complete:true,nativeStatus:100,nativeSequence:2,
        capturedAt:new Date().toISOString(),pawn:'synthetic',
        escapeObservation:{status:'native_edge_returned',accepted:1,completed:1,calls:1,
            finalStatus:100,accountMatches:1,pawn:'synthetic'}};
    const read=expected=>readRglResult(f.saveDirectory,expected,decodeSlot);
    assert.throws(()=>readSettlement(prepared,entry,{...edge,complete:false},read),/inventory required/);
    const delivery=readSettlement(prepared,entry,edge,read,
        (expected,terminal)=>readLiveTerminalHistory(f.saveDirectory,expected,terminal,decodeSlot));
    assert(delivery && delivery.terminal.outcome===example.outcome);
    // Use one starting potion, equip the first reward and put a later reward in the bag.
    const {storageKey,observedArenaLocation}=f.fromBackend('store/inventory-rules.cjs');
    const held=prepared.items.map(item=>item.payload.slotId===15?
        {...item,payload:{...item.payload,itemCount:2}}:item);
    if(grants[0]?.stage===1){
        const role={...f.current(),items:held};
        const reward=takeItem(f,grants[0],3,0);
        const slotId=Array.from({length:23},(_,index)=>index+1).find(slot=>{
            try { observedArenaLocation(role,reward,3,slot); }
            catch(error){
                if(error.code!=='INVENTORY_MOVE_REJECTED') throw error;
                return false;
            }
            return true;
        });
        assert(slotId,`No compatible equipment slot for ${reward.payload.itemId}`);
        held.push({...reward,slot:storageKey(3,slotId),payload:{...reward.payload,slotId}});
    }
    if(grants.length>1)held.push(takeItem(f,grants.at(-1),2,0));
    const coins=''+(6110700+generation);
    held.push({id:coins,slot:storageKey(2,49),payload:{itemId:'DesignDataItem:Id_Item_GoldCoins',
        inventoryId:2,slotId:49,itemUniqueId:coins,itemCount:21}});
    const expected=held.filter(item=>!initialIds.includes(item.id));
    const phase=example.outcome==='cleared'?'rglike-cleared':'final';
    const capture=f.capture(matchId,held,phase,2);
    const body={capture,rglikeTerminal:delivery.terminal};
    const receipt=f.handle(delivery.operation,matchId,body);
    assert.equal(receipt.itemCount,expected.length);
    assert.deepEqual(f.handle(delivery.operation,matchId,body),receipt);
    assert.deepEqual(returnedItems(f),start);
    assert.equal(manifest(f).length,packets.length+expected.length);
    assert(manifest(f).every(row=>row.salePriceList[0].amount>0));
    validateArchive(f,deck,walked,true);
    const output=await release();
    const pending=manifest(f).filter(item=>!packets.some(old=>old.expressUniqueId===item.expressUniqueId));
    const ids=pending.map(row=>row.expressUniqueId);
    const fee=pending.reduce((sum,row)=>sum+row.salePriceList[0].amount,0);
    f.store.claimExpress(f.owner.accountId,f.owner.characterId,{expressUniqueIds:ids,
        dealItemList:[{itemUniqueId:walletId,itemContentsCount:fee}]});
    assert.deepEqual(manifest(f),packets);
    const after=returnedItems(f);
    assert.equal(after.find(row=>row.id===walletId).payload.itemContentsCount,
        start.find(row=>row.id===walletId).payload.itemContentsCount-fee);
    const fresh=after.filter(row=>!start.some(old=>old.id===row.id));
    assert.equal(fresh.length,expected.length);
    assert.deepEqual(fresh.map(item=>item.payload.itemId).sort(),expected.map(item=>item.payload.itemId).sort());
    assert(fresh.every(item=>!initialIds.includes(item.id)&&!gear.some(row=>row.uid===item.id)));
    assert.equal(fresh.find(item=>item.payload.itemId.endsWith('_GoldCoins')).payload.itemCount,21);
    f.store.claimExpress(f.owner.accountId,f.owner.characterId,{expressUniqueIds:ids});
    assert.deepEqual(returnedItems(f),after);
    return output;
}

// This route cold-compiles the native reward fixture in two isolated chapters.
test('staged service: withdraw, lose a new run and return to ordinary without inherited items or traits',
    {...options,timeout:300000},async t=>{
    const f=await fixture(t,'Barbarian',{source:'staged'});
    const walletId=fundCourier(f);
    const first=await chapter(f,{route:0,last:5,outcome:'withdrawn',bossChoices:[]},walletId);
    assert.equal(first.walked.terminal.Completion,'kills');
    const second=await chapter(f,{route:1,last:7,outcome:'death',bossChoices:[]},walletId);
    assert.notEqual(first.matchId,second.matchId);
    assert.equal(new Set([...first.initialIds,...second.initialIds]).size,8);
    assert.notEqual(first.deck.deckDigest,second.deck.deckDigest);
    assert.equal(second.generation,first.generation+1);
    assert(second.gear.every(item=>!first.gear.some(old=>old.uid===item.uid)));
    const regular=f.current();
    assert.equal(f.selectRuins().result,f.app.generic.SUCCESS);
    const gen=await f.click();
    assert.equal(gen,second.generation+1,f.trace());
    const prepared=f.read('prepared-source-'+gen+'.json');
    assert.equal(prepared.roundMode,undefined);
    assert.deepEqual(prepared.items,regular.items);
    assert.equal(f.readSlot('DNDRoundPlan3744.sav')[0],'DND3744.3');
    assert.equal(fs.readFileSync(path.join(f.directory,'layout-source-'+gen+'.bin')).toString('ascii',0,8),'DLAYOUT2');
    assert.equal(f.enter(prepared.matchId,prepared.items).state,'entered');
});

test('staged service: 14 compiled item receipts, 14 map traits, 15 stages and one lobby delivery',options,async t=>{
    const f=await fixture(t,'Barbarian',{source:'staged'});
    const result=await chapter(f,{route:2,last:15,outcome:'cleared'},fundCourier(f));
    assert.equal(result.walked.requests.length,14);
    assert.equal(result.walked.claims.length,14);
    assert(result.walked.stages.slice(0,14).every(row=>row.reward==='gear'));
    assert.equal(result.walked.stages[13].option,18);
    assert.equal(result.walked.stages[14].reward,undefined);
    assert.deepEqual(result.walked.stages.slice(0,14).map(row=>row.refreshBudget),
        [1,1,1,1,3,3,3,3,3,5,5,5,5,5]);
    assert.equal(result.walked.floorRequests.length,15);
    assert.deepEqual(result.walked.history.filter(row=>row.split('|')[2]==='rest-finished')
        .map(row=>Number(row.split('|')[0])),[3,6,9,12]);
    const victory=result.walked.history.findIndex(row=>row.split('|')[2]==='victory-loot');
    assert(victory>=0 && victory<result.walked.history.findIndex(row=>row.split('|')[2]==='cleared'));
    assert.equal(result.walked.stages[9].boss,'Lich');
    assert.equal(result.walked.stages[14].boss,'DemonOverseer');
    const {deck}=result;
    for (const bossChoices of [[],[5],[10]]) {
        const walked=drive({deck,rows:deckEvents(deck),route:1,last:15,outcome:'cleared',bossChoices});
        let budget=1;
        for (const row of walked.stages.slice(0,14)) {
            if (bossChoices.includes(row.stage)) budget+=2;
            assert.equal(row.refreshBudget,budget);
        }
        assert.deepEqual(walked.stages.filter(row=>row.boss).map(row=>row.stage),[...bossChoices,15]);
    }
});

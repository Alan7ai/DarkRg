'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const net=require('node:net');
const path=require('node:path');
const {randomBytes,createHash}=require('node:crypto');
const {once}=require('node:events');
const {createInterface}=require('node:readline');
const {spawn}=require('node:child_process');
const {loader}=require('./packed-runtime.cjs');
const root=path.resolve(__dirname,'../../..');
const scratch=path.join(root,'out/rglike-player');
const {checkIsolatedLobby}=require('./fresh-profile.cjs');
const game=path.join(scratch,'game');
const home=path.join(scratch,'work','portable-data');
const source=path.join(root,'shipping/3745-rglike-1');
const protocol=path.join(source,'runtime/lower-floor-3744/backend/src/protocol');
const codec=new (require(path.join(protocol,'codec.cjs')).Codec)(
    require(path.join(protocol,'schema.cjs')).loadSchema(path.join(source,'research/evidence/descriptors')));
async function freePorts(){
    for(const port of [18080,18081]){
        const probe=net.createServer();
        probe.listen({port,host:'127.0.0.1',exclusive:true});
        await once(probe,'listening');
        await new Promise(done=>probe.close(done));
    }
}
const timeout=async(ms,p)=>{
    let timer;
    try{return await Promise.race([p,new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('deadline')),ms);})]);}
    finally{clearTimeout(timer);}
};
async function check(data,prior,tier=null) {
    await freePorts();
    const key=randomBytes(32).toString('hex');
    const pipe=net.createServer();
    pipe.listen('\\\\.\\pipe\\Adventure_'+key);
    await once(pipe,'listening');
    const child=spawn(path.join(game,'Core/node.exe'),[...require('./runtime-flags.cjs'),'-'],
        {cwd:data,windowsHide:true,env:{...process.env,ADVENTURE_SESSION:key,DND_LOCAL_FLOOR_CANDIDATE:'3744',
         DND_LOCAL_HIGHROLLER_ENTRY_3713:'1',DND_LOCAL_AFFIX_REWORK_3711:'1',DND_LOCAL_CRAFT_STONES_3712:'1'}});
    const exit=once(child,'exit');
    child.stderr.pipe(process.stderr);
    child.stdout.pipe(process.stdout);
    let peer;
    try{
        child.stdin.end(loader());
        [peer]=await timeout(180000, Promise.race([once(pipe,'connection'), exit.then(([code])=>{throw Error('early exit '+code);})]));
        const lines=createInterface({input:peer,crlfDelay:Infinity})[Symbol.asyncIterator]();
        const ready=JSON.parse((await timeout(300000,lines.next())).value);
        console.log(ready.command,ready.code||ready.lobby);
        assert.equal(ready.command,'ready');
        assert.equal(ready.pid,child.pid);
        assert.equal(ready.lobby,18081);
        const hello=await fetch('http://127.0.0.1:'+ready.port+'/dc/helloWorld');
        const info=await hello.json();
        assert.deepEqual([info.ipAddress,info.port],['127.0.0.1',ready.lobby]);
        assert.equal((await fetch('http://127.0.0.1:'+ready.port+'/__local/status')).status,404);
        assert.equal((await fetch('http://127.0.0.1:'+ready.port+'/__local/channels',{method:'POST'})).status,404);
        const recv=async()=>{const item=await timeout(180000,lines.next());assert(!item.done,'Service disconnected');return JSON.parse(item.value);};
        const send=obj=>peer.write(JSON.stringify(obj)+'\n');
        if(prior)await new Promise(done=>setTimeout(done,1050));
        const startUtc=new Date().toISOString().replace('Z','0000Z');
        const stamp=startUtc.replace(/\D/g,'');
        const session='InventoryRoundtrip-'+stamp.slice(0,8)+'-'+stamp.slice(8,17);
        const world='FirewallStartup-'+stamp.slice(0,8)+'-'+stamp.slice(8,14);
        for(const name of [session,world])fs.mkdirSync(path.join(data,'runtime/runs',name));
        send({command:'bind',session,world,startUtc,pid:process.pid});
        assert.equal((await recv()).command,'bound');
        const publish=async()=>{
            const request=await recv();
            assert.equal(request.command,'publish');
            const {armed,nonce,id}=request;
            assert.equal(armed.binding.clientPid,process.pid);
            assert.equal(armed.binding.runId,session);
            assert.equal(nonce,BigInt('0x'+armed.binding.nonce.slice(0,16)).toString());
            const wire=Buffer.from(armed.wire44Hex,'hex');
            const db=codec.decode('DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES',wire).characterDataBase;
            assert.equal(db.characterId,armed.characterId);
            assert.equal(db.accountId,armed.accountId);
            assert.equal(db.CharacterItemList.length,armed.items.length);
            assert.equal(armed.classId,db.characterClass);
            assert.equal(armed.nickname,db.nickName.originalNickName);
            assert.equal(db.accountNickname,'LocalLearner');
            assert.equal(armed.level,db.level);
            assert.equal(armed.gender,db.gender);
            assert.equal(armed.equips.length,6);
            for(const [i,slot] of [...armed.equips].sort((a,b)=>a.index-b.index).entries()){
                assert.equal(slot.index,i+1);
                assert.equal(slot.type,i<4?1:2);
            }
            if(!prior&&tier===null)console.log('armed',Object.keys(armed),'wire',wire.length,Object.keys(db),'items',armed.items.length,'slots',armed.equips);
            fs.writeFileSync(path.join(data,session+'-armed.json'),JSON.stringify(armed,null,2),{flag:'wx'});
            const hash=createHash('sha256').update(wire).digest('hex');
            send({id,ok:true,result:{hash}});
            return {armed,nonce};
        };
        const handshake=publish();
        const dir=path.join(data,'runtime/runs',session);
        const read=name=>JSON.parse(fs.readFileSync(path.join(dir,name),'utf8'));
        const saves=path.join(data,'runtime/lower-floor-3744/client-profile/Saved/SaveGames');
        const {decodeSlot,encodeSlot}=require(path.join(source,'framework/layout/slot.cjs'));
        const endpoint=require(path.join(source,'runtime/lower-floor-3744/backend/src/app/lobby-start.cjs')).endpoint;
        const sleep=ms=>new Promise(done=>setTimeout(done,ms));
        const options={timeoutMs:59000,selections:tier?[[8,'Id.Arena']]:[[1,'Id.Dungeon.Ruins.Normal']]};
        const respond=(request,result)=>send({id:request.id,ok:true,result});
        const next=async command=>{
            const event=await timeout(12000,recv());
            assert.equal(event.command,command,JSON.stringify(event));
            return event;
        };
        const run=async(generation,outcome)=>{
            const {nonce}=await handshake;
            fs.writeFileSync(path.join(saves,'DNDRglTier3745.sav'),encodeSlot(['RGLTIER1',String(tier||3)]));
            const socket=net.connect(endpoint(nonce)+(tier?'':'-normal'));
            const chunks=[];
            try{for await(const chunk of socket)chunks.push(chunk);}finally{socket.destroy();}
            const reply=Buffer.concat(chunks);
            if(reply.length!==8||Number(reply.readBigUInt64LE())!==generation)
                throw Error(fs.readFileSync(path.join(dir,'start-events.jsonl'),'utf8'));
            const sourceEvent=await next('source');
            assert.equal(sourceEvent.generation,generation);
            const prepared=read('prepared-source-'+generation+'.json');
            const round=generation===1?dir:path.join(dir,'round-'+prepared.matchId);
            const {characterRevision,equipmentRevision,items,matchId}=prepared;
            assert.equal(prepared.rglike?.tier,tier||undefined);
            assert.equal(items.length,tier?4:10);
            respond(sourceEvent,{status:100,generation,characterRevision,equipmentRevision});
            const entry=await next('entry');
            const pawn='isolated-test-'+generation;
            const makeCapture=phase=>({
                complete:true,phase,nativeStatus:100,nativeSequence:2,pawn,playerKey:pawn,worldKey:'self-test-'+generation,
                sequence:phase==='entry'?1:2,capturedAt:new Date().toISOString(),characterBindingVerified:true,controlledPawnVerified:true,
                bagCount:items.filter(x=>x.payload.inventoryId===2).length,equipCount:items.filter(x=>x.payload.inventoryId===3).length,items
            });
            if(outcome==='death'){
                const {matchKey,planHash}=read('plan-check-'+generation+'.json');
                fs.writeFileSync(path.join(saves,'DNDDeath3744.sav'),encodeSlot(['DND3744.Death.1',matchKey,String(generation),planHash,'24','0']));
            }
            respond(entry,{snapshot:makeCapture('entry'),initialization:{complete:true,basePawn:pawn,enumPawn:pawn},possessed:true});
            if(outcome!=='death'){
                const final=await next('final');
                const capture=makeCapture('final');
                capture.escapeObservation={status:'native_edge_returned',accepted:1,completed:1,calls:1,
                    finalStatus:100,accountMatches:1,pawn};
                if(tier){
                    const {readDeck,format}=require(path.join(source,'rglike/core/plan.cjs'));
                    const deck=readDeck(decodeSlot(fs.readFileSync(path.join(saves,format.name+'.sav'))));
                    const clear=outcome==='cleared',step=clear?15:1;
                    const stage=deck.stages[step-1],room=stage.rooms[0];
                    const row=(phase,event)=>[step,phase,event,room.id,clear?'1/1':'7/10',stage.nonce,'118'].join('|');
                    const history=clear?
                        [row(4,'landed'),row(4,'boss-loot:hoard-off'),row(11,'victory-loot'),row(8,'cleared')]:
                        [row(2,'map-trait:'+room.boon),row(4,'landed'),row(5,'earned'),row(8,'withdrawn')];
                    const result=['DND3745.RglResult.1',deck.matchKey,String(generation),deck.planDigest,
                        String(step),stage.nonce,clear?'cleared':'withdrawn',clear?'boss':'kills'];
                    const slot=(key,rows)=>fs.writeFileSync(path.join(saves,key+'_'+deck.matchKey+'.sav'),encodeSlot(rows),{flag:'wx'});
                    slot('DNDRglHistory3745',history);
                    slot('DNDRglResult3745',result);
                    const id=(9007200510104000n+BigInt(generation)).toString();
                    capture.items=[...items,{id,slot:-50,payload:{itemId:'DesignDataItem:Id_Item_GoldCoins',
                        inventoryId:2,slotId:49,itemUniqueId:id,itemCount:21}}];
                    ++capture.bagCount;
                }
                respond(final,capture);
            }
            const waitFile=async name=>{
                const file=path.join(round,name);
                for(let i=0;i<350;i++){
                    if(fs.existsSync(file))return JSON.parse(fs.readFileSync(file,'utf8'));
                    if(peer.destroyed)throw Error('Closed while waiting for '+name+' in '+round);
                    await sleep(35);
                }
                throw Error('Missing '+name+' in '+round);
            };
            const entered=await waitFile('entry-receipt.json');
            assert.deepEqual(entered,{id:matchId,state:'entered'});
            console.log('entry accepted',tier,generation,items.length);
            const receipt=await waitFile(outcome==='death'?'death-receipt.json':'final-receipt.json');
            console.log('receipt',outcome,Object.keys(receipt),receipt.state,receipt.characterUnchanged);
            if(outcome==='death'){
                assert.equal(receipt.state,'aborted');
                assert.equal(receipt.characterUnchanged,true);
                assert.equal(receipt.generation,generation);
            }else if(tier){
                assert.equal(receipt.itemCount,1);
                assert.equal(receipt.outcome,outcome==='cleared'?'cleared':'extracted');
                const ack=decodeSlot(fs.readFileSync(path.join(saves,'DNDRglExitAck3745.sav')));
                assert.equal(ack[1],prepared.rglikePlan.matchKey);
                assert.equal(ack[6],outcome==='cleared'?'cleared':'withdrawn');
            }else{
                assert.equal(receipt.itemCount,10);
            }
            const retired=path.join(dir,'source-consumed-'+matchId+'.json');
            for(let i=0;i<250&&!fs.existsSync(retired);i++)await sleep(30);
            assert(fs.existsSync(retired),'next-round did not release the event');
            console.log('released',tier,generation);
            return matchId;
        };
        options.onReady=async()=>{
            const first=await run(1,'death');
            const second=await run(2,'extract');
            assert.notEqual(first,second);
            if(tier)assert.notEqual(second,await run(3,'cleared'));
        };
        const [result,{armed}]=await timeout(225000,Promise.all([checkIsolatedLobby(ready.lobby,prior,options),handshake]));
        assert.equal(result.characterId,armed.characterId);
        console.log('profile round',prior?'reopened':'new','passed');
        return result;
    } catch(error) { console.error('Phase error',error);throw error; } finally{
        if(peer) peer.end();
        pipe.close();
        try { await timeout(60000,exit); }
        catch { child.kill();await exit;throw Error('service did not stop'); }
    }
}
(async()=>{
    const errors=[];
    for(const tier of [0,1,2,3]){
        const data=fs.mkdtempSync(path.join(home,'entry-'+tier+'-'));
        console.log(data);
        try{
            await check(data,null,tier);
            const {DatabaseSync}=require('node:sqlite');
            const db=new DatabaseSync(path.join(data,'runtime/lower-floor-3744/backend/data/local.sqlite'),{readOnly:true});
            try{
                const matches=db.prepare('SELECT state, json_extract(snapshot,\'$.roundMode\') mode FROM matches ORDER BY rowid').all();
                const count=table=>db.prepare('SELECT count(*) AS n FROM '+table).get().n;
                console.log('db',matches,count('items'),count('settlements'));
                assert.deepEqual(matches.map(x=>x.state),tier?['aborted','extracted','extracted']:['aborted','extracted']);
                assert.equal(count('items'),10);
                assert.equal(count('settlements'),tier?2:1);
                assert.equal(count('express_items'),tier?2:0);
                if(tier){
                    const parcels=db.prepare('SELECT payload FROM express_items').all().map(r=>JSON.parse(r.payload));
                    assert(parcels.every(p=>p.itemId==='DesignDataItem:Id_Item_GoldCoins'&&p.itemCount===21));
                    assert.equal(new Set(parcels.map(p=>p.itemUniqueId)).size,2);
                }
            }finally{db.close();}
        }catch(err){
            if(err.code==='EADDRINUSE'||err.actual==='error')throw err;
            errors.push(err);
        }
    }
    if(errors.length)throw new AggregateError(errors);
})().catch(e=>{console.error(e);process.exitCode=1});

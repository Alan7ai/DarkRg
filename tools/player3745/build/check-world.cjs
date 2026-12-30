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
const game=path.resolve(process.argv.slice(2).find(arg=>!arg.startsWith('--')) || path.join(scratch,'game'));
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
        const options={timeoutMs:59000};
        if(tier!==null){
            options.selections=tier?[[8,'Id.Arena']]:[[1,'Id.Dungeon.Ruins.Normal']];
            options.onReady=async()=>{
                const {nonce}=await handshake;
                const saves=path.join(data,'runtime/lower-floor-3744/client-profile/Saved/SaveGames');
                const {decodeSlot,encodeSlot}=require(path.join(source,'framework/layout/slot.cjs'));
                fs.writeFileSync(path.join(saves,'DNDRglTier3745.sav'),encodeSlot(['RGLTIER1',String(tier||3)]));
                const endpoint=require(path.join(source,'runtime/lower-floor-3744/backend/src/app/lobby-start.cjs')).endpoint;
                const click=net.connect(endpoint(nonce)+(tier?'':'-normal'));
                const chunks=[];
                try{for await(const chunk of click)chunks.push(chunk);}finally{click.destroy();}
                const reply=Buffer.concat(chunks);
                const dir=path.join(data,'runtime/runs',session);
                console.log(fs.readFileSync(path.join(dir,'start-events.jsonl'),'utf8'));
                assert.equal(reply.length,8);
                assert.equal(reply.readBigUInt64LE(),1n);
                const event=await recv();
                assert.equal(event.command,'source');
                assert.equal(event.generation,1);
                const read=name=>JSON.parse(fs.readFileSync(path.join(dir,name),'utf8'));
                const prepared=read('prepared-source-1.json');
                assert.equal(prepared.sourceGeneration,1);
                const opening=read('dungeon-plan-1.json');
                assert.equal(opening.generation,1);
                assert.equal(opening.nonce,nonce);
                assert.equal(opening.matchKey,createHash('sha256').update(prepared.matchId).digest('hex').slice(0,32));
                const {record}=require(path.join(source,'runtime/lower-floor-3744/backend/src/app/tutorial-live-input.cjs'));
                assert(fs.readFileSync(path.join(dir,'native-current-input.bin')).equals(record(prepared,nonce,1)));
                assert(fs.statSync(path.join(dir,'layout-source-1.bin')).size>0);
                if(tier){
                    assert.equal(prepared.rglike.tier,tier);
                    assert.equal(prepared.roundMode,'rglike');
                    const {readDeck,format}=require(path.join(source,'rglike/core/plan.cjs'));
                    const deck=readDeck(decodeSlot(fs.readFileSync(path.join(saves,format.name+'.sav'))));
                    assert.equal(deck.tier,tier);
                    assert.equal(deck.deckDigest,prepared.rglikePlan.deckDigest);
                    assert.equal(deck.planDigest,read('scene-plan-1.json').sha256);
                    assert.equal(deck.matchKey,opening.matchKey);
                    assert.equal(deck.stages.length,15);
                    // T1 deliberately preserves the original unsuffixed stage layout.
                    const {isStageReward}=require(path.join(source,'rglike/gear_pool/offers.cjs'));
                    for(const [index,stage] of deck.stages.entries()){
                        assert.equal(stage.index,index+1);
                        assert.equal(stage.tier,tier===1?undefined:tier);
                        assert.equal(stage.rewards.length,index===14?0:3);
                        assert.equal(stage.rerolls.length,index===14?0:15);
                        for(const card of [...stage.rewards,...stage.rerolls]){
                            assert.equal(card.kind,'gear');
                            assert(isStageReward(tier,index+1,card.id));
                        }
                    }
                    assert.equal(deck.stages.flatMap(s=>s.rerolls).length,210);
                    console.log('published T'+tier,deck.stages[0].rewards.map(item=>item.label),
                        'cards',deck.stages.flatMap(s=>s.rewards).length,'rerolls',deck.stages.flatMap(s=>s.rerolls).length);
                }else{
                    assert.equal(prepared.roundMode,undefined);
                    assert.equal(prepared.dungeonDifficulty,'normal');
                    assert.equal(prepared.items.length,10);
                    assert.equal(opening.dungeonDifficulty,'normal');
                    assert(opening.ruins&&opening.crypt&&opening.inferno);
                    console.log('normal published',Object.keys(opening));
                }
                // No game exists to consume the source. Do not report admission.
                send({id:event.id,ok:true,result:{pending:true}});
            };
        }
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
    if(!process.argv.includes('--rounds-only')){
        const data=fs.mkdtempSync(path.join(home,'新 档-'));
        console.log(data);
        const first=await check(data,null);
        await check(data,first);
        console.log('portable profile OK');
    }
    if(process.argv.includes('--rounds')||process.argv.includes('--rounds-only')){
        const errors=[];
        for(const tier of [0,1,2,3]){
            try {await check(fs.mkdtempSync(path.join(home,'round-'+tier+'-')),null,tier);}
            catch(error){
                if(error.code==='EADDRINUSE'||error.actual==='error')throw error;
                errors.push(error);
            }
        }
        if(errors.length)throw new AggregateError(errors,'Incomplete round publication tests');
    }
})().catch(e=>{console.error(e);process.exitCode=1;});

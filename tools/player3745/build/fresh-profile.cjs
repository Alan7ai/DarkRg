'use strict';
const fs=require('node:fs'),path=require('node:path'),net=require('node:net');
const assert=require('node:assert/strict');
const {once}=require('node:events');
const {randomUUID, randomBytes, createHash}=require('node:crypto');
const terms=createHash('sha256').update('isolated-3745-agreement').digest('hex');
const barbarian='DesignDataPlayerCharacter:Id_PlayerCharacter_Barbarian';
const backend='runtime/lower-floor-3744/backend/src/';
function stage(){
    const cwd=path.resolve(__dirname,'../../..');
    const {collect}=require(path.join(cwd,'tools/player3745/build/static-data.cjs'));
    const {modules,data}=collect(path.join(cwd,'shipping/3745-rglike-1'));
    const root=fs.mkdtempDisposableSync(path.join(cwd,'out/rglike-player/work/portable-data/new-account-'));
    try {
        for(const [key,bytes] of [...modules,...data]){
            const file=path.join(root.path,key);
            fs.mkdirSync(path.dirname(file),{recursive:true});
            fs.writeFileSync(file,bytes,{flag:'wx'});
        }
        return root;
    }catch(error){root.remove();throw error}
}

// Use only against a freshly started, isolated player server. The caller owns
// the test process, its private directories, and the dynamic loopback port.
async function exchangeProfile(port,app,frames,prior=null,options={}){
    const socket=net.connect(port,'127.0.0.1');
    socket.setTimeout(options.timeoutMs||6000,()=>socket.destroy(Error('Lobby timeout')));
    try {
        await once(socket,'connect');
        const decoder=new frames.FrameDecoder(),pending=[],stream=socket[Symbol.asyncIterator]();
        const message=id=>'DC.Packet.S'+app.names.get(id);
        async function send(id,payload={},expected=[id+1]){
            socket.write(frames.encodeFrame(id,app.codec.encode(message(id),payload)));
            const replies=[];
            for(const code of expected){
                while(!pending.length){
                    const {done,value}=await stream.next();
                    assert(!done,'Lobby disconnected before '+message(code));
                    pending.push(...decoder.push(value));
                }
                const frame=pending.shift();
                assert.equal(frame.commandId,code,'Response to '+message(id));
                assert.equal(frame.unknown,0x0100);
                replies.push(app.codec.decode(message(code),frame.body));
            }
            assert.equal(pending.length,0,'Unexpected notification after '+message(id));
            return replies;
        }
        const [friend,login]=await send(11,{eulaHash:terms,buildVersion:app.schema.clientVersion},[921,12]);
        assert.equal(friend.accountNickname,'LocalLearner');
        assert.equal(login.Result,app.loginResults.SUCCESS);
        assert.equal(login.eulaAgreementStatus,prior?app.eulaStatuses.AGREEMENT:app.eulaStatuses.DISAGREE);
        await send(26);
        if(!prior){
            await send(1);
            const [agreed]=await send(23,{eulaHash:terms,isAgree:1});
            assert.equal(agreed.result,app.generic.SUCCESS);
        }
        const [,nickname]=await send(1,{},[2,904]);
        assert.equal(nickname.accountNickname,'LocalLearner');
        await send(1);
        await send(41);
        let [,list]=await send(17,{},[25,18]);
        if(!prior){
            assert.equal(list.totalCharacterCount??0,0);
            const [created]=await send(15,{nickName:'SoloHero',characterClass:barbarian,gender:1});
            assert.equal(created.result,app.generic.SUCCESS);
            [,list]=await send(17,{},[25,18]);
        }
        assert.equal(list.totalCharacterCount,1);
        const [{characterId,nickName,characterClass}]=list.characterList;
        assert.equal(nickName.originalNickName,'SoloHero');
        assert.equal(characterClass,barbarian);
        const [,,role,,,schedule,entered]=await send(21,{characterId},
            [10550,3032,44,10101,app.commands.S2C_SERVICE_POLICY_NOT,app.commands.S2C_ARENA_SCHEDULE_NOT,22]);
        assert.equal(entered.result,app.generic.SUCCESS);
        assert.equal(entered.accountId,login.accountId);
        assert(schedule.schedules.some(s=>s.gameType===8));
        const db=role.characterDataBase;
        assert.equal(db.characterId,characterId);
        assert.equal(db.characterClass,barbarian);
        assert(db.CharacterItemList.length>0);
        const chosen=db.CharacterItemList.find(i=>i.itemId.includes('HealingPotion'))??db.CharacterItemList[0];
        const move=async(from,slot,to,destination)=>{
            const [,report]=await send(507,{srcInfo:{inventoryId:from,slotId:slot,uniqueId:chosen.itemUniqueId},
                dstInventoryId:to,dstSlotId:destination},[508,44]);
            return report.characterDataBase;
        };
        const stored=await move(chosen.inventoryId,chosen.slotId??0,4,0);
        assert.equal(stored.CharacterStorageItemList.length,1);
        assert.equal(stored.CharacterStorageItemList[0].itemUniqueId,chosen.itemUniqueId);
        const restored=await move(4,0,chosen.inventoryId,chosen.slotId??0);
        assert.equal(restored.CharacterStorageItemList?.length??0,0);
        assert.deepEqual(restored.CharacterItemList,db.CharacterItemList);
        for(const [gameTypeIndex,dungeonIdTag] of options.selections||[[1,'Id.Dungeon.Ruins.Normal'],[8,'Id.Arena']]){
            const [selection]=await send(51,{gameTypeIndex,dungeonIdTag,gearPoolIndex:0});
            assert.equal(selection.result,app.generic.SUCCESS);
            assert.equal(selection.dungeonIdTag,dungeonIdTag);
        }
        const result={characterId,accountId:login.accountId,db};
        if(prior)assert.deepEqual(result,prior);
        if(options.onReady)await options.onReady(result,send);
        return result;
    }finally{socket.destroy()}
}

// For a bundled backend, derive only the wire codec from the clean build.
// No secondary profile, service, port discovery or game process is needed.
function checkIsolatedLobby(port,prior=null,options={}) {
    assert(Number.isInteger(port)&&port>0&&port<=65535);
    const root=path.resolve(__dirname,'../../../shipping/3745-rglike-1');
    const protocol=name=>require(path.join(root,backend,'protocol',name+'.cjs'));
    const schema=protocol('schema').loadSchema(path.join(root,'research/evidence/descriptors'));
    const commands=schema.enums['DC.Packet.PacketCommand'].values;
    const app={schema,commands,codec:new (protocol('codec').Codec)(schema),
        names:new Map(Object.entries(commands).map(([k,v])=>[v,k])),
        loginResults:schema.enums['DC.Packet.SS2C_ACCOUNT_LOGIN_RES.RESULT'].values,
        eulaStatuses:schema.enums['DC.Packet.SS2C_ACCOUNT_LOGIN_RES.EulaAgreementStatus'].values,
        generic:schema.enums['DC.Packet.PacketResult'].values};
    return exchangeProfile(port,app,protocol('frame'),prior,options);
}
async function run(){
    const dir=stage(),root=dir.path,load=k=>require(path.join(root,k));
    const {createService}=load(backend+'server.cjs');
    let prior;
    try{
        for(const restart of [false,true]){
            const service=createService({affixRework:true});
            const {store,application:app}=service;
            try{
                const counts=()=>['accounts','account_names','agreements','characters','items'].map(
                    table=>store.db.prepare('SELECT count(*) n FROM '+table).get().n);
                if(!restart)assert.deepEqual(counts(),[1,1,0,0,0]);
                await service.start(0);
                prior=await checkIsolatedLobby(service.lobby.server.address().port,prior);
                const {accountId,characterId,db}=prior;
                assert.equal(store.agreement(accountId,terms).is_agreed,1);
                const pages=store.stashPageIds(accountId,characterId);
                assert.equal(pages[0],4);
                console.log({restart,counts:counts(),level:db.level,equippedAndBag:db.CharacterItemList.length,
                    stashPages:pages,stashItems:db.CharacterStorageItemList?.length??0});
                if(!restart)continue;
                const saved=store.characterLoadout(accountId,characterId);
                const {encodeSlot}=load('framework/layout/slot.cjs');
                const {bindEntryStarter,buildEntryLoadout}=load('rglike/entry/barbarian-entry.cjs');
                const saves=path.join(root,'runtime/lower-floor-3744/client-profile/Saved/SaveGames');
                fs.mkdirSync(saves,{recursive:true});
                for(const tier of [0,1,2,3]){
                    const binding={version:1,clientPid:process.pid,runId:randomUUID(),nonce:randomBytes(32).toString('hex'),
                        clientStartUtc:new Date(Date.now()-3000).toISOString()};
                    fs.writeFileSync(path.join(saves,'DNDRglTier3745.sav'),encodeSlot(['RGLTIER1',String(tier||3)]));
                    const m=store.prepareMatch(accountId,characterId,binding,tier?'rglike':undefined);
                    const snapshot=JSON.parse(store.db.prepare('SELECT snapshot FROM matches WHERE id=?').get(m.id).snapshot);
                    if(!tier){
                        assert.equal(snapshot.roundMode,undefined);
                        assert.equal(snapshot.rglike,undefined);
                        assert.equal(snapshot.items.length,db.CharacterItemList.length);
                        console.log('normal',snapshot.items.length);
                    }else{
                        assert.equal(snapshot.roundMode,'rglike');
                        const {rglike}=bindEntryStarter(store,{accountId,characterId,matchId:m.id,runId:binding.runId});
                        assert.equal(rglike.tier,tier);
                        const wire44Hex=app.codec.encode('DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES',
                            {result:app.generic.SUCCESS,characterDataBase:db}).toString('hex');
                        const entry=buildEntryLoadout({wire44Hex,accountId,characterId,classId:barbarian,gender:db.gender,level:db.level},rglike,app);
                        assert.deepEqual(entry.items.map(i=>i.payload.itemCount),[1,1,1,3]);
                        console.log('T'+tier,entry.items.map(i=>i.payload.itemId.split('_').at(-2)));
                    }
                    store.abortMatch(accountId,m.id);
                    assert.deepEqual(store.characterLoadout(accountId,characterId),saved);
                }
            }finally{await service.close()}
        }
    }finally{dir.remove()}
}

module.exports={checkIsolatedLobby,exchangeProfile,stage,run};
if(require.main===module)run().catch(err=>{console.error(err);process.exitCode=1});



'use strict';

const assert = require('node:assert/strict');
const {randomBytes} = require('node:crypto');
const {EventEmitter,once} = require('node:events');
const fs = require('node:fs');
const net = require('node:net');
const path = require('node:path');
const test = require('node:test');
const {patches}=require('../../server/install-arena-backend.cjs');
const {starterIds}=require('../journey/starter.cjs');

const branch=path.resolve(__dirname,'../../..');
const backend='runtime/lower-floor-3744/backend';
const arena={gameTypeIndex:8,dungeonIdTag:'Id.Arena'};
const ruins={gameTypeIndex:1,dungeonIdTag:'Id.Dungeon.Ruins.Normal'};
const highRoller={gameTypeIndex:2,dungeonIdTag:'Id.Dungeon.Ruins.HighRoller'};

async function setup(t,{accountStatus=2,openDungeonProbe=false,customRoomUi=false}={}) {
    const parent=fs.realpathSync.native(__dirname);
    const root=fs.mkdtempSync(path.join(parent,'replay-'));
    const instance=path.join(root,backend);
    const paths=[`${backend}/src`,`${backend}/config`,'backend/src/app/tutorial-live-input.cjs',
        'framework/core','framework/layout','framework/generation','research/evidence/descriptors',
        'research/evidence/3094-native-all-item-catalog.json',
        'research/evidence/ruins-5x5-20261108/generator/catalog.json',
        'research/evidence/ruins-3x3-20261108/assets/asset-exports.json',
        'research/evidence/lower-floors-3722/stair-placed-ruins.json',
        'research/evidence/map-generation-audit-20261107/Module-assets.json',
        'rglike/entry','rglike/core','rglike/gear_pool','rglike/traits','rglike/rooms',
        'rglike/ruins/layout.cjs','rglike/ue_gear/prepare.cjs'];
    let lobby,store,control;
    t.after(async()=>{
        await lobby?.close();
        await control?.close();
        store?.close();
        assert.equal(path.dirname(fs.realpathSync.native(root)),parent);
        assert(path.basename(root).startsWith('replay-'));
        fs.rmSync(root,{recursive:true});
    });
    for(const relative of paths) {
        const to=path.join(root,relative);
        fs.mkdirSync(path.dirname(to),{recursive:true});
        fs.cpSync(path.join(branch,relative),to,{recursive:true,
            filter:source=>!path.basename(source).startsWith('.')&&!source.endsWith('.test.cjs')});
    }
    const applicationPath='src/app/application.cjs';
    const applicationFile=path.join(instance,applicationPath);
    fs.writeFileSync(applicationFile,patches[applicationPath](fs.readFileSync(applicationFile,'utf8')));
    const use=relative=>require(path.join(instance,'src',relative));
    const {Store}=use('store/store.cjs');
    const {Application}=use('app/application.cjs');
    const {TutorialInventoryControl}=use('app/tutorial-inventory-control.cjs');
    const {loadSchema}=use('protocol/schema.cjs');
    const {itemFingerprint}=use('store/match-inventory-capture.cjs');
    const {FrameDecoder,encodeFrame}=use('protocol/frame.cjs');
    const {createLobby}=use('net/lobby.cjs');
    const schema=loadSchema(path.join(root,'research/evidence/descriptors'));
    const runId='ArenaAvailability';
    const directory=path.join(root,'runtime/runs',runId);
    const binding={version:1,runId,clientPid:123,clientStartUtc:new Date().toISOString(),nonce:randomBytes(16).toString('hex')};
    fs.mkdirSync(directory,{recursive:true});
    fs.mkdirSync(path.join(root,'runtime/lower-floor-3744/client-profile/Saved/SaveGames'),{recursive:true});
    store=new Store(path.join(instance,'replay.sqlite'));
    const assignments=[];
    const app=new Application(schema,store,{classAssets:['Id_PlayerCharacter_Barbarian'],accountStatus,openDungeonProbe,customRoomUi,
        worldService:{assignmentFor({contentId}){
            assignments.push(contentId);
            return {endpoint:{port:18081,host:'127.0.0.1'},serviceUrl:'http://127.0.0.1:18080'};
        }}});
    control=new TutorialInventoryControl({enabled:true,token:randomBytes(32).toString('hex'),binding,
        nativeNonce:(randomBytes(8).readBigUInt64LE()||1n).toString(),sourceDirectory:directory,
        liveInputEnabled:true,layoutInputEnabled:true,repeatRounds:true,followSelection:true,startOnClick:true});
    const events=[];
    const audit=new EventEmitter();
    lobby=createLobby(app,(event,payload)=>{events.push({event,...payload});audit.emit(event,payload);},
        {entryReady:accountId=>control.entryReady(accountId),lobbyReadyTimeoutMs:8000});
    const address=await lobby.start(0);
    assert.equal(address.address,'127.0.0.1');
    async function connect() {
        const socket=net.createConnection({host:'127.0.0.1',port:address.port});
        const frames=[];
        const signal=new EventEmitter();
        const decoder=new FrameDecoder();
        let failure;
        socket.on('data',chunk=>{frames.push(...decoder.push(chunk));signal.emit('progress');});
        socket.on('error',error=>{failure=error;signal.emit('progress');});
        socket.on('close',()=>signal.emit('progress'));
        await once(socket,'connect');
        const send=(name,payload={})=>socket.write(encodeFrame(app.commands['C2S_'+name+'_REQ'],
            app.codec.encode('DC.Packet.SC2S_'+name+'_REQ',payload)));
        const decode=frame=>app.codec.decode('DC.Packet.S'+app.names.get(frame.commandId),frame.body);
        async function receive(name,from) {
            const command=app.commands[`S2C_${name}`];
            assert(Number.isInteger(command),name);
            const deadline=AbortSignal.timeout(5000);
            for(;;) {
                const result=frames.slice(from).find(frame=>frame.commandId===command);
                if(result)return decode(result);
                if(socket.destroyed||failure)throw failure??new Error(`Connection closed while waiting for ${name}`);
                await once(signal,'progress',{signal:deadline});
            }
        }
        async function request(name,payload) {
            const from=frames.length;
            send(name,payload);
            return receive(name+'_RES',from);
        }
        const login=()=>request('ACCOUNT_LOGIN',{buildVersion:schema.clientVersion,eulaHash:'ArenaAvailabilitySynthetic'});
        return {socket,frames,send,receive,request,login,decode};
    }
    async function firstLobby(pair,prepareCharacter=()=>{}) {
        const logged=await pair.login();
        assert.equal(logged.Result,app.loginResults.SUCCESS);
        assert.equal((await pair.request('ACCOUNT_AGREE_ANSWER',{isAgree:1,eulaHash:'ArenaAvailabilitySynthetic'})).result,app.generic.SUCCESS);
        await pair.request('USER_HW_INFO',{});
        await pair.request('CHARACTER_SELECT_ENTER');
        assert.equal((await pair.request('ACCOUNT_CHARACTER_CREATE',{characterClass:'Id_PlayerCharacter_Barbarian',nickName:'ArenaReplay',gender:1})).result,app.generic.SUCCESS);
        const list=await pair.request('ACCOUNT_CHARACTER_LIST',{pageIndex:1,pageCapacity:3});
        const [{characterId,level}]=list.characterList;
        assert.equal(level,1);
        const owner={accountId:logged.accountId,characterId};
        prepareCharacter(owner);
        const begin=pair.frames.length;
        const wait=once(audit,'tcp_lobby_entry_wait',{signal:AbortSignal.timeout(5000)});
        pair.send('LOBBY_ENTER',{characterId});
        await wait;
        const alive=pair.request('ALIVE');
        const queued=pair.frames.length;
        pair.send('LOBBY_REGION_SELECT',{region:5});
        await alive;
        assert(!pair.frames.slice(begin).some(f=>[10101,10050,10670,22,48].includes(f.commandId)));
        await control.arm(owner,app);
        control.confirmRoute({...owner,runId,clientPid:binding.clientPid,roleRecordSHA256:'a'.repeat(64)},app);
        lobby.recheckEntries();
        assert.equal((await pair.receive('LOBBY_ENTER_RES',begin)).result,app.generic.SUCCESS);
        assert.deepEqual(await pair.receive('LOBBY_REGION_SELECT_RES',queued),{result:app.generic.SUCCESS,region:customRoomUi?5:8});
        return {owner,begin};
    }
    async function click() {
        const peer=net.createConnection(control.lobby.pipe);
        peer.setTimeout(6000,()=>peer.destroy(Error('Missing local Start response')));
        const chunks=[];
        for await(const chunk of peer)chunks.push(chunk);
        const reply=Buffer.concat(chunks);
        assert.equal(reply.length,8);
        const generation=Number(reply.readBigUInt64LE());
        assert(generation>0,fs.readFileSync(path.join(directory,'start-events.jsonl'),'utf8'));
        return generation;
    }
    const read=name=>JSON.parse(fs.readFileSync(path.join(directory,name),'utf8'));
    const matches=()=>store.db.prepare('SELECT * FROM matches ORDER BY created_at,id').all();
    const gear=owner=>store.getCharacter(owner.accountId,owner.characterId).items;
    const describe=item=>item.payload.itemId;
    function equipBetterAxe({characterId}) {
        const rows=store.db.prepare('SELECT id,payload FROM items WHERE character_id=?').all(characterId);
        const row=rows.find(item=>describe({payload:JSON.parse(item.payload)}).endsWith('BattleAxe_1001'));
        const payload=JSON.parse(row.payload);
        payload.itemId='DesignDataItem:Id_Item_BattleAxe_3001';
        use('store/inventory-rules.cjs').shape(payload.itemId);
        store.db.prepare('UPDATE items SET payload=? WHERE id=?').run(JSON.stringify(payload),row.id);
    }
    const enter=(owner,prepared)=>control.handle('entry',{...owner,matchId:prepared.matchId,capture:{
        ...owner,matchId:prepared.matchId,version:1,phase:'entry',binding,playerKey:'Player',worldKey:'World',sequence:1,
        capturedAt:new Date().toISOString(),errors:[],items:prepared.items,itemsSHA256:itemFingerprint(prepared.items),
        inventories:[2,3].map(inventoryId=>{
            const count=prepared.items.filter(item=>item.payload.inventoryId===inventoryId).length;
            return {inventoryId,complete:true,expectedCount:count,readCount:count};
        })}},app);
    return {app,assignments,connect,firstLobby,click,read,matches,equipBetterAxe,gear,enter,events};
}

const win={skip:process.platform!=='win32'};
test('首次大厅的竞技场通知、地区、队伍与报名走真实本地连接',win,async t=>{
    const f=await setup(t);
    const pair=await f.connect();
    const {owner,begin}=await f.firstLobby(pair);
    const receive=(name,from=begin)=>pair.receive(name,from);
    const directory=await receive('OPEN_DUNGEON_INFO_NOT');
    const policy=await receive('SERVICE_POLICY_NOT');
    const schedule=await receive('ARENA_SCHEDULE_NOT');
    const lobbyInfo=await receive('LOBBY_CHARACTER_INFO_RES');
    const order=pair.frames.slice(begin).map(frame=>frame.commandId);
    const directoryIndex=order.indexOf(10101);
    assert(directoryIndex>=0);
    assert.deepEqual(order.slice(directoryIndex,directoryIndex+4),[10101,10050,10670,22]);
    assert.equal(order.filter(command=>command===10050).length,1);
    assert.deepEqual(policy,{policyList:[{policyType:59,policyValue:1}]});
    assert.deepEqual(schedule,{schedules:[{gameType:8,beginUnixTime:1n,endUnixTime:253402300799n}]});
    assert(!order.some(command=>command===69||command===70));
    assert.equal(lobbyInfo.characterDataBase.level,1);
    assert(lobbyInfo.characterDataBase.CharacterItemList.length>1);
    const options=directory.infos.filter(entry=>entry.gameType===8);
    assert.equal(options.length,1);
    assert.equal(options[0].dungeonIdTag,'Id.Arena');
    assert.deepEqual(options[0].dungeonPoolInfos,[{entranceLevel:1,gearPoolIndex:0,maxIncludingRarity:0,
        isLegendaryStatusOnly:0,entranceGoldFee:0,isRequireFullParty:0}]);
    assert.deepEqual(await pair.request('LOBBY_RANDOM_MATCHMAKING',{isRandomMatchmaking:0}),{result:1});
    assert.deepEqual(await pair.request('LOBBY_RANDOM_MATCHMAKING',{isRandomMatchmaking:1}),{result:1});
    const select=await pair.request('LOBBY_GAME_TYPE_SELECT',arena);
    assert.deepEqual(select,{result:1,...arena,gearPoolIndex:0});
    assert.deepEqual(await pair.request('ARENA_RECENT_MATCH',{gameType:8,pageIndex:0}),{result:1,pageIndex:0,maxPageCount:0});
    const unavailable=f.app.generic.FAIL_GENERAL;
    assert.equal((await pair.request('PARTY_READY',{isReady:1})).result,unavailable);
    assert.equal((await pair.request('CUSTOMIZE_ARENA_RANK_CONTENT_TOGGLE',{contentType:1,toggleStatus:1})).result,unavailable);
    assert.equal((await pair.request('PARTY_FINDER_LIST',{currentPage:1,perPage:3})).result,1);
    const statusProbe=[];
    for(const toggleContentType of [0,6,8]) {
        const status=await pair.request('CONTENTS_OPEN_STATUS',{toggleContentType});
        assert.deepEqual(status,{result:f.app.generic.FAIL_NO_VALUE,toggleContentType});
        statusProbe.push(status);
    }
    const match=await pair.request('AUTO_MATCH_REG',{mode:1,gameType:8,dungeonIdTag:'Id.Arena'});
    assert.equal(match.result,f.app.schema.enums['DC.Packet.SS2C_AUTO_MATCH_REG_RES.RESULT'].values.FAIL_SERVER_DISABLE);
    assert.deepEqual(f.assignments,[]);
    assert.equal(f.matches().length,0);
    assert.equal(await f.click(),1);
    const prepared=f.read('prepared-source-1.json');
    assert.equal(prepared.roundMode,'rglike');
    starterIds(prepared);
    assert.equal(f.enter(owner,prepared).state,'entered');
    assert(!f.events.some(log=>log.event==='tcp_protocol_error'));
    assert.equal(pair.frames.slice(begin).filter(frame=>frame.commandId===10670).length,1);
    t.diagnostic(JSON.stringify({firstLobby:order,arena:options[0],policy,schedule,select,statusProbe,match},
        (_,value)=>typeof value==='bigint'?value.toString():value));
});

test('带进阶普通装备的一级野蛮人仍可切回普通并经原普通 Start 入场',win,async t=>{
    const f=await setup(t);
    const pair=await f.connect();
    const {owner}=await f.firstLobby(pair,f.equipBetterAxe);
    const base=f.gear(owner);
    assert(base.some(item=>item.payload.itemId.endsWith('BattleAxe_3001')));
    for(const selection of [arena,ruins,arena]) {
        assert.deepEqual(await pair.request('LOBBY_GAME_TYPE_SELECT',selection),{result:1,...selection,gearPoolIndex:0});
    }
    assert.equal(f.matches().length,0);
    assert.equal(await f.click(),1);
    const roguelike=f.read('prepared-source-1.json');
    assert.equal(roguelike.roundMode,'rglike');
    starterIds(roguelike);
    assert.deepEqual(f.gear(owner),base);
    assert.deepEqual(await pair.request('LOBBY_GAME_TYPE_SELECT',highRoller),{result:1,...highRoller,gearPoolIndex:0});
    assert.equal(await f.click(),2);
    const ordinary=f.read('prepared-source-2.json');
    assert.equal(ordinary.roundMode,undefined);
    assert.deepEqual(ordinary.items,base);
    assert.equal(f.enter(owner,ordinary).state,'entered');
    assert.deepEqual(f.gear(owner),base);
    assert(!f.events.some(log=>log.event==='tcp_protocol_error'));
});

test('OpenDungeonProbe 继续只公布哥布林洞穴探针',win,async t=>{
    const f=await setup(t,{openDungeonProbe:true});
    const pair=await f.connect();
    const {begin}=await f.firstLobby(pair);
    const {infos}=await pair.receive('OPEN_DUNGEON_INFO_NOT',begin);
    assert.deepEqual(infos.map(({dungeonIndex,gameType,dungeonIdTag})=>({dungeonIndex,gameType,dungeonIdTag})),
        [{dungeonIndex:0,gameType:3,dungeonIdTag:'Id.Dungeon.Goblin.Normal'}]);
    assert(!pair.frames.slice(begin).some(frame=>[10050,10670].includes(frame.commandId)));
});

test('CustomRoomUi 继续发送专用策略和房间选项并可创建房间',win,async t=>{
    const f=await setup(t,{customRoomUi:true});
    const pair=await f.connect();
    const {begin}=await f.firstLobby(pair);
    const directory=await pair.receive('OPEN_DUNGEON_INFO_NOT',begin);
    assert(!directory.infos.some(entry=>entry.gameType===8));
    assert.deepEqual(await pair.receive('SERVICE_POLICY_NOT',begin),{policyList:[{policyType:84,policyValue:1}]});
    const options=await pair.receive('CUSTOM_MATCH_ROOM_OPTIONS_NOT',begin);
    assert.deepEqual(options.options,[{gameType:1,dungeonIdTag:'Id.Dungeon.Goblin.Normal',customPlayType:1}]);
    const room=await pair.request('CUSTOM_MATCH_CREATE');
    assert.equal(room.result,f.app.generic.SUCCESS);
    assert.equal(room.roomInfo.settings.dungeonIdTag,'Id.Dungeon.Goblin.Normal');
    const order=pair.frames.slice(begin).map(frame=>frame.commandId);
    assert(order.indexOf(22)<order.indexOf(10050));
    assert.equal(order.filter(command=>command===10050).length,1);
    assert(!order.includes(10670));
});

test('普通 Squire 单身队列和当前竞技场类型的边界',win,async t=>{
    const f=await setup(t,{accountStatus:1});
    const pair=await f.connect();
    const {begin}=await f.firstLobby(pair);
    const status=await pair.receive('ACCOUNT_STATUS_NOT',begin);
    assert.equal(status.accountStatus,1);
    assert.deepEqual(await pair.request('LOBBY_GAME_TYPE_SELECT',arena),{result:1,...arena,gearPoolIndex:0});
    assert.equal((await pair.request('LOBBY_GAME_TYPE_SELECT',{...arena,gearPoolIndex:1})).result,f.app.generic.FAIL_GENERAL);
    assert.deepEqual(await pair.request('LOBBY_GAME_TYPE_SELECT',ruins),{result:1,...ruins,gearPoolIndex:0});
    const start=pair.frames.length;
    assert.equal((await pair.request('AUTO_MATCH_REG',{mode:1,gameType:1,dungeonIdTag:ruins.dungeonIdTag})).result,
        f.app.schema.enums['DC.Packet.SS2C_AUTO_MATCH_REG_RES.RESULT'].values.SUCCESS);
    const ordinary=await pair.receive('ENTER_GAME_SERVER_NOT',start);
    assert.equal(ordinary.ip,'127.0.0.1');
    assert.deepEqual(f.assignments,[ruins.dungeonIdTag]);
});

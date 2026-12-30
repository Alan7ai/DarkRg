'use strict';
const net=require('node:net');
const fs=require('node:fs');
const {once}=require('node:events');
const path=require('node:path');
const {createInterface}=require('node:readline');
const {setTimeout:delay}=require('node:timers/promises');
const assert=require('node:assert/strict');
const {createService}=require('../runtime/lower-floor-3744/backend/src/server.cjs');
const {recoverStopped}=require('../rglike/server/restart/recover.cjs');
const {controller,bind,inventory}=require('./controller.cjs');

async function play() {
    const parent=process.env.ADVENTURE_SESSION;
    assert(/^[0-9a-f]{64}$/.test(parent));
    delete process.env.ADVENTURE_SESSION;
    const connection=net.createConnection('\\\\.\\pipe\\Adventure_'+parent);
    await once(connection,'connect');
    connection.setDefaultEncoding('utf8');
    const stream=createInterface({input:connection,crlfDelay:Infinity});
    const messages=stream[Symbol.asyncIterator]();
    let closed=false;
    stream.on('close',()=>{closed=true;});
    const alive=()=>!closed && !connection.destroyed;
    const send=message=>connection.write(JSON.stringify(message)+'\n');
    async function receive(){
        const item=await messages.next();
        if(item.done) {closed=true;throw Error('closed');}
        assert(item.value.length<8388608);
        return JSON.parse(item.value);
    }
    let id=0;
    const native=async(command,payload)=>{
        const current=++id;
        send({command,id:current,...payload});
        const reply=await receive();
        assert.equal(reply.id,current);
        assert(reply.ok===true);
        return reply.result;
    };
    let service,phase='storage';
    try {
        const root=fs.realpathSync.native(process.cwd());
        const runs=path.join(root,'runtime','runs');
        const game=path.join(root,'runtime','lower-floor-3744');
        const saveDir=path.join(game,'client-profile','Saved','SaveGames');
        for (const place of [runs,saveDir,path.join(game,'backend','data')]) {
            fs.mkdirSync(place,{recursive:true});
            assert(fs.realpathSync.native(place).toLowerCase()===place.toLowerCase());
        }
        const database=path.join(game,'backend','data','local.sqlite');
        if(fs.existsSync(database)) await recoverStopped();
        let cfg=null,session;
        service=createService({database,affixRework:true,tutorialInventoryControlFactory:()=>{
            if (!cfg) throw Error('Not ready');
            return {...cfg,sourceDirectory:session};
        }});
        phase='backend';
        const addr=await service.start(18080);
        const lobby=service.lobby.server.address();
        assert(addr.address==='127.0.0.1' && addr.port===18080 && lobby.address==='127.0.0.1' && lobby.port===18081);
        send({command:'ready',pid:process.pid,port:addr.port,lobby:lobby.port});
        const start=await receive();
        assert.equal(start.command,'bind');
        assert(/^InventoryRoundtrip-\d{8}-\d{9}$/.test(start.session));
        assert(/^FirewallStartup-\d{8}-\d{6}$/.test(start.world));
        session=path.join(runs,start.session);
        const firewallRun=path.join(runs,start.world);
        for(const dir of [session,firewallRun]) {
            assert(fs.realpathSync.native(dir).toLowerCase()===dir.toLowerCase());
            assert(fs.lstatSync(dir).isDirectory());
        }
        phase='game';
        cfg=bind(session,firewallRun,start.pid,start.startUtc);
        send({command:'bound'});
        await controller({session,firewallRun,saveDir,cfg,native,alive,delay,post:inventory(addr.port,cfg.token)});
    } catch (err) {
        if(alive()) send({command:'error',code:err.code==='EADDRINUSE'?'busy':phase});
    } finally {
        if (service) await service.close();
        stream.close();
        connection.end();
    }
}
play().catch(()=>{process.exitCode=1;});

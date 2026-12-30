'use strict';

// One editor process, one long-lived C++ fixture, one staged SQLite lobby.
// Only our synthetic GVAS payloads cross the isolated test directory.
const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {setTimeout: delay} = require('node:timers/promises');
const {openLobby} = require('./lobby.cjs');
const {openBridge} = require('./bridge.cjs');
const {decodeSlot} = require('../../../framework/layout/slot.cjs');
const {selectedBoss} = require('../../controller/archive-evidence.cjs');
const {nativeAcknowledgement} = require('../../controller/Read-RglikeSettlement3745.cjs');
const branch = path.resolve(__dirname, '../../..');
const qa = path.join(branch, 'research/rgl-standalone-qa');
const work = path.join(qa, 'Saved/Package3744');
const runner = path.resolve(__dirname, '../standalone_world/launch.py');
const python = 'python';
const b64 = buf => buf.toString('base64');
const sha = buf => createHash('sha256').update(buf).digest('hex');
const cases = [['withdrawn',5,4],['death',2,2],['cleared',15,14]];

function bytes(data) {
    assert.equal(typeof data, 'string');
    assert(data.length > 64 && data.length < 500000);
    const buf = Buffer.from(data, 'base64');
    assert.equal(b64(buf), data);
    assert.equal(buf.subarray(0,4).toString(), 'GVAS');
    return buf;
}

function write(folder, name, data) {
    const file = path.join(folder, name + '.json');
    assert(!fs.existsSync(file));
    fs.writeFileSync(file+'.tmp', JSON.stringify(data), {flag:'wx'});
    fs.renameSync(file+'.tmp', file);
}

function start(folder) {
    const child = spawn(python, ['-B', runner, 'campaign'], {
        cwd: branch, windowsHide:true, stdio:['ignore','pipe','pipe'],
        env: {...process.env,RGL_QA_SESSION:path.basename(folder)}
    });
    let tail = '', done = false;
    function log(chunk) { tail = (tail + chunk).slice(-2450); }
    child.stdout.on('data', log);
    child.stderr.on('data', log);
    const closed = new Promise(resolve => {
        child.once('error', e=>{ done=true; log(e.message); resolve(false); });
        child.once('close', code=>{ done=true; resolve(code===0); });
    });
    let seq=0;
    async function read() {
        const number = ++seq;
        const file = path.join(folder, 'event-'+number+'.json');
        const deadline = Date.now()+120000;
        while(!fs.existsSync(file)) {
            if (done) throw new Error('Editor stopped before event '+number+'\n'+tail);
            if (Date.now() > deadline) throw new Error('No editor event '+number+' within 120s\n'+tail);
            await delay(20);
        }
        assert.equal(fs.realpathSync.native(file),file);
        assert(fs.statSync(file).size < 1500000);
        const data = JSON.parse(fs.readFileSync(file,'utf8'));
        assert.equal(data.seq,number);
        return data;
    }
    async function receive() {
        const message = await read();
        const number = seq;
        let sent = false;
        return [message, value=>{
            assert(!sent && number===seq, 'Only one reply is valid for the current editor event');
            write(folder,'reply-'+number,{seq:number,value});
            sent=true;
            return value;
        }];
    }
    async function exchange(handler) {
        const [message,send] = await receive();
        return send(await handler(message));
    }
    async function close(aborted) {
        if(aborted && !done) write(folder,'abort',{aborted:true});
        const ok = await closed;
        if(!ok && !aborted) throw new Error('Editor failed\n'+tail);
    }
    return {exchange,receive,close};
}

async function run() {
    assert.equal(path.basename(branch),'3745-rglike-1');
    assert.equal(fs.realpathSync.native(work),work);
    assert.equal(fs.readFileSync(path.join(qa,'.standalone-fixture'),'utf8').replaceAll('\r\n','\n'),
        'isolated UE commandlet fixture 3745-rglike-1\n');
    const cleanups=[];
    const temporary = fs.mkdtempDisposableSync(path.join(work,'qa-campaign-'));
    const folder = temporary.path;
    assert.equal(path.dirname(fs.realpathSync.native(folder)),work);
    const log = {success:false,client:false,playerData:false,fixtures:[
        'editor-only neutral actors, room geometry, attribute sets and portal',
        'C++ inventory adapter with simulated placement',
        'simulated native acceptance and end inventory observation'
    ],rounds:[]};
    let child, bridge;
    try {
        const lobby = await openLobby({after(fn){ cleanups.unshift(fn); }});
        bridge = await openBridge(folder);
        child = start(folder);
        for (const [index, [outcome, stage, grants]] of cases.entries()) {
            const row = {outcome,stage,observations:[],success:false};
            log.rounds.push(row);
            const input = await lobby.begin();
            const {identity,deck,mainBuffer,deckBuffer} = input;
            row.identity = identity;
            await bridge.begin(input);
            assert.deepEqual(await bridge.inventory(),[]);
            const expected = deck.stages[stage-1];
            await child.exchange(msg=>{
                assert.equal(msg.type,'begin');
                assert.equal(msg.round,index);
                return {outcome,stage,identity,deck,main:b64(mainBuffer),rgl:b64(deckBuffer)};
            });
            for (let i=1;i<=stage;i++) {
                for (const action of i<=grants ? ['floor','grant'] : ['floor']) {
                    await child.exchange(async msg=>{
                        assert.deepEqual([msg.round,msg.type,msg.stage],[index,action,i]);
                        const request = bytes(msg.packet);
                        const rows = decodeSlot(request);
                        assert.deepEqual(rows.slice(1,6),[identity.matchKey,String(identity.generation),
                            identity.planDigest,String(i),deck.stages[i-1].nonce]);
                        const ack = await bridge[action](request);
                        const inv = await bridge.inventory();
                        assert.equal(inv.length,action==='grant'?i:i-1);
                        if (i===1 || i===stage) {
                            // Simulate a lost reply followed by the *same bytes*, never a second grant.
                            assert.deepEqual(await bridge[action](request),ack);
                            assert.deepEqual(await bridge.inventory(),inv);
                        }
                        row.observations.push({action,stage:i,request:sha(request),ack:sha(ack),
                            held:inv.length,option:rows[6],value:rows[7]});
                        return b64(ack);
                    });
                }
            }
            let [msg,send] = await child.receive();
            const inventory = await bridge.inventory();
            assert.equal(inventory.length,grants);
            function finalHistory() {
                assert.deepEqual([msg.round,msg.type,msg.stage],[index,'settle',stage]);
                const historyBuffer = bytes(msg.history);
                row.history=sha(historyBuffer);
                row.ue=msg.summary;
                return historyBuffer;
            }
            if (outcome==='death') {
                const historyBuffer=finalHistory();
                assert(!msg.result);
                row.report=await lobby.settle({outcome,stage,inventory,historyBuffer,deathBuffer:bytes(msg.death)});
            } else {
                assert.deepEqual([msg.round,msg.type,msg.stage],[index,'intent',stage]);
                const intent=bytes(msg.packet);
                const historyBuffer=bytes(msg.history);
                const landing=row.observations.find(({action,stage:observedStage})=>action==='floor' && observedStage===stage);
                assert(landing);
                const completion=selectedBoss(expected,landing.value)?'boss':'kills';
                const reply=nativeAcknowledgement({matchKey:identity.matchKey,sourceGeneration:identity.generation,
                    planDigest:identity.planDigest,stage,stageNonce:expected.nonce,outcome,
                    completion});
                assert.deepEqual(decodeSlot(intent),['DND3745.RglResult.1',...reply.slice(1)]);
                row.intent=sha(intent);
                row.report=await lobby.settle({outcome,stage,inventory,historyBuffer,resultBuffer:intent,
                    async acceptPortal(ack) {
                        assert.deepEqual(decodeSlot(ack),reply);
                        row.controllerAck=sha(ack);
                        send(b64(ack));
                        [msg,send]=await child.receive();
                        const historyBuffer=finalHistory();
                        assert.deepEqual(bytes(msg.result),intent);
                        assert(!msg.death);
                        assert.deepEqual(await bridge.inventory(),inventory);
                        return historyBuffer;
                    }});
                assert(row.controllerAck);
            }
            row.success=true;
            console.log('round',index+1,outcome,'floors',stage,'grants',grants,'delivered',row.report.deliveredRewards);
            send({released:true});
        }
        await child.close(false);
        log.final=await lobby.finish();
        log.success=true;
        console.log('reclaimed',log.final.claimedRewards,'verified',log.final.claimReplay);
    } catch (e) {
        log.error=String(e.stack||e).slice(-3600);
        throw e;
    } finally {
        try { await child?.close(!log.success); }
        finally {
            try { await bridge?.close(); }
            finally {
                for (const cleanup of cleanups) await cleanup();
                assert.equal(path.dirname(fs.realpathSync.native(folder)),work);
                temporary.remove();
                const target = path.join(work,'qa-campaign-report.json');
                assert(!fs.existsSync(target) || fs.realpathSync.native(target)===target);
                fs.writeFileSync(target, JSON.stringify(log,null,2));
            }
        }
    }
}

if(require.main===module) run().catch(error=>{console.error(error);process.exitCode=1;});
module.exports = {run};

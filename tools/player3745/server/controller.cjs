'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {randomBytes, randomUUID} = require('node:crypto');
const http = require('node:http');
const {envelope} = require('../tools/Build-TutorialInventoryEnvelope3744.cjs');
const {readStarted, assertLayout, makeAbandon} = require('./round.cjs');
const {makeCourier} = require('./courier.cjs');
const {makeFinish} = require('./finish.cjs');

function bind(session, firewallRun, clientPid, clientStartUtc) {
    assert(Number.isSafeInteger(clientPid) && clientPid > 0);
    assert(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{7}(?:Z|\+00:00)$/.test(clientStartUtc));
    const nonce = randomBytes(32).toString('hex');
    const nativeNonce = BigInt('0x' + nonce.slice(0,16)).toString();
    assert(nativeNonce !== '0');
    const binding = {version:1, runId:path.basename(session), clientPid, clientStartUtc, nonce};
    const cfg = {version:3032, enabled:true, liveInputEnabled:true, repeatRounds:true,
        followSelection:true, token:randomBytes(32).toString('hex'), binding, nativeNonce,
        accountId:null, characterId:null, firewallRun, layoutInputEnabled:true, startOnClick:true};
    journal(firewallRun).save('owned-client-process.json', {ProcessId:clientPid,StartUtc:clientStartUtc});
    journal(session).save('controller-configuration.json', cfg);
    return cfg;
}

function journal(directory) {
    const write = (name, value, immutable) => {
        assert(/^[A-Za-z0-9_.-]+\.json$/.test(name));
        const file = path.join(directory, name);
        const pending = file + '.' + randomUUID() + '.tmp';
        if (immutable) assert(!fs.existsSync(file), 'Duplicate game record');
        const serialized = JSON.stringify(value);
        fs.writeFileSync(pending, serialized, {flag:'wx'});
        try { fs.renameSync(pending, file); }
        catch (err) { fs.rmSync(pending, {force:true}); throw err; }
    };
    return {save:(name,v)=>write(name,v,true), replace:(name,v)=>write(name,v,false)};
}

function inventory(port,token) {
    const agent = new http.Agent({keepAlive:true, maxSockets:1});
    return async (operation, data) => new Promise((resolve,reject)=>{
        assert(/^[a-z0-9-]+$/.test(operation));
        const body = Buffer.from(JSON.stringify(data),'utf8');
        const req = http.request({host:'127.0.0.1',port,method:'POST',agent,
            path:'/__local/tutorial-inventory/'+operation,headers:{
                'content-type':'application/json', 'content-length':body.length,
                'x-dnd-inventory-control':token}}, res=>{
            const parts = [];
            res.on('error',reject);
            res.on('data',chunk=>parts.push(chunk));
            res.on('end',()=>{
                try {
                    const parsed = JSON.parse(Buffer.concat(parts).toString('utf8'));
                    if (res.statusCode===200) resolve(parsed);
                    else reject(Object.assign(new Error(parsed.error || 'transaction failed'), {status:res.statusCode}));
                } catch(err) { reject(err); }
            });
        });
        req.setTimeout(60000,()=>req.destroy(new Error('transaction timeout')));
        req.on('error',reject);
        req.end(body);
    });
}

async function armLobby({cfg,post,native,alive,delay}) {
    while (alive()) {
        let selected;
        try {selected = await post('selection', {});}
        catch(err) {
            if (err.status!==400 || err.message!=='One authenticated current selection is required') throw err;
            await delay(180); continue;
        }
        const armed = await post('arm', selected);
        assert(!armed.matchId && !armed.sourceGeneration);
        assert(armed.accountId===selected.accountId && armed.characterId===selected.characterId);
        const {hash} = await native('publish', {armed,nonce:cfg.nativeNonce});
        assert(/^[0-9a-f]{64}$/i.test(hash));
        const ack = await post('route-ready', {accountId:armed.accountId, characterId:armed.characterId,
            runId:cfg.binding.runId,clientPid:cfg.binding.clientPid,roleRecordSHA256:hash});
        assert.equal(ack.ready,true);
        return armed.accountId;
    }
}

async function enter(ctx) {
    const {session,cfg,prepared,native,alive,delay,post,save} = ctx;
    const generation = prepared.sourceGeneration;
    while (alive()) {
        const source = await native('source', {generation});
        if (source.pending) {await delay(330); continue;}
        assert(source.status===100 && source.generation===generation);
        assert(source.characterRevision===prepared.characterRevision && source.equipmentRevision===prepared.equipmentRevision);
        assertLayout(session,generation);
        journal(session).save('source-consumed.json', {Source:source,Binding:cfg.binding,SourceGeneration:generation});
        break;
    }
    while (alive()) {
        const read = await native('entry', {});
        const snapshot = read.snapshot;
        assert(snapshot.status!=='native_capture_rejected');
        if (snapshot.complete) {
            const init=read.initialization;
            if (!init.complete) {
                assert([init.baseStatus,init.psStatus].every(x=>!x||x===100));
            } else {
                assert(init.basePawn===snapshot.pawn && init.enumPawn===snapshot.pawn);
                assert.equal(read.possessed,true,'Invalid player possession');
                save('entry-native.json',snapshot);
                const request = envelope(cfg,prepared,snapshot);
                save('entry-request.json',request);
                save('entry-receipt.json',await post('entry',request));
                return true;
            }
        }
        await delay(330);
    }
    return false;
}

async function finishRound(ctx) {
    const {cfg,round,prepared,post,alive,native,delay,save} = ctx;
    const rogue = prepared.roundMode==='rglike';
    const finish = makeFinish(ctx), abandon = makeAbandon(ctx);
    const courier = rogue ? null : makeCourier(ctx);
    let abandoned=false, complete=false;
    while (alive()) {
        const death = await finish.checkDeath();
        if (death) {
            await finish.completeDeath(death);
            complete=true;
            break;
        }
        const snapshot = await native('final',{});
        if (courier && !await courier(snapshot.complete)) {await delay(430); continue;}
        const edge = snapshot.escapeObservation;
        const archive = () => {
            if (edge?.status==='native_edge_returned' && !fs.existsSync(path.join(round,'escape-call-observation.json')))
                save('escape-call-observation.json',edge);
        };
        if (!rogue || !snapshot.complete) archive();
        assert(snapshot.status!=='native_capture_rejected');
        if (snapshot.complete) {
            if (rogue && edge?.status==='edge_in_progress') {await delay(125); continue;}
            save('final-native.json',snapshot);
            if (rogue) archive();
            const request = envelope(cfg,prepared,snapshot);
            if (rogue) await finish.completeRgl(request);
            else {
                save('final-request.json',request);
                save('final-receipt.json',await post('extract',request));
            }
            complete=true;
            break;
        }
        const leave = await abandon.candidate(snapshot);
        if (leave && abandon.empty(await native('final',{})) && !(await finish.checkDeath())) {
            await abandon.complete(leave);
            complete=abandoned=true;
            break;
        }
        await delay(460);
    }
    if (!complete || !alive()) return false;
    const {accountId,characterId,matchId,sourceGeneration}=prepared;
    const body = {accountId,characterId,matchId};
    const release=abandoned ? await abandon.release(body) :
        rogue ? await finish.releaseRgl(body) : await post('next-round',body);
    assert(release.releasedMatchId===matchId && release.sourceGeneration===sourceGeneration);
    return true;
}

async function controller(context) {
    const {session,cfg,alive,delay} = context;
    const account = await armLobby(context);
    let minimum=1, previous=null;
    while (alive()) {
        const prepared=readStarted(session,cfg.binding,cfg.nativeNonce,minimum,account);
        if (!prepared) {await delay(200);continue;}
        assert(/^[A-Za-z0-9_-]+$/.test(prepared.matchId) && prepared.matchId!==previous);
        const round=previous ? path.join(session,'round-'+prepared.matchId) : session;
        if(previous) fs.mkdirSync(round);
        const ctx={...context,round,prepared,...journal(round)};
        ctx.save('prepared.json',prepared);
        if (!await enter(ctx) || !await finishRound(ctx)) return;
        previous=prepared.matchId;
        minimum=prepared.sourceGeneration+1;
    }
}
module.exports={bind,journal,inventory,armLobby,enter,finishRound,controller};

'use strict';

const assert = require('node:assert/strict');
const {createHash, randomUUID} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const {DatabaseSync} = require('node:sqlite');
const {review,readDatabase} = require('./review-session.cjs');
const {encodeSlot,decodeSlot} = require('../../framework/layout/slot.cjs');
const {buildLayout,NATIVE_LAYOUT_3745} = require('../../framework/layout/publish.cjs');
const {createPlan} = require('../../framework/core/session.cjs');
const {eventsFor} = require('../../framework/core/bridge.cjs');
const {RoundDiagnostics} = require('../../framework/core/diagnostics.cjs');

const hash = input=>createHash('sha256').update(input).digest('hex');
const root = path.resolve(__dirname,'../../../..');

test('historical multi-round session preserves three consumed rounds and the actual second visit failure',()=>{
    const result = review(path.join(root,'runtime/runs/InventoryRoundtrip-20261219-103714399'));
    assert.equal(result.startEvidencePresent,false);
    assert.deepEqual(result.publications.map(p=>p.status),['consumed','no-publication-proof','consumed','consumed']);
    assert.deepEqual(result.rounds.map(r=>r.generation),[1,3,4]);
    assert.equal(result.rounds[0].outcome.deathCommitted,true);
    assert.equal(result.rounds[1].outcome.extractionCommitted,true);
    assert.equal(result.rounds[1].scenes.cryptArrival,true);
    const failed = result.rounds[2];
    assert.equal(failed.visits[0].sealed,true);
    assert.equal(failed.visits[0].sealedSlots,1);
    assert.equal(failed.visits[1].error,'grid-unverified');
    assert.equal(failed.visits[1].receipt,'pending');
    assert.equal(failed.visits[1].gridVerified,false);
    assert.equal(failed.visits[1].panel.filter(row=>row.stage==='prior-visit-inventory').length,4);
    assert.equal(failed.scenes.secondRoomArrival,true);
    assert.equal(failed.scenes.infernoArrival,null);
    assert.equal(failed.outcome.cleanup,'aborted');
    assert.equal(failed.visits[1].native.length,0); // Native trace did not yet exist in 3744.
    assert.equal(JSON.stringify(result).includes('0185af25-f642-4567-98e2-0b7e9645fd3f'),false);
});

function fixture(t, extracted=true) {
    const scratch=fs.mkdtempSync(path.join(__dirname,'.review-fixture-'));
    t.after(()=>{
        assert.equal(path.dirname(fs.realpathSync(scratch)),fs.realpathSync(__dirname));
        fs.rmSync(scratch,{recursive:true});
    });
    const runId='InventoryRoundtrip-20261219-123456789';
    const run=path.join(scratch,runId);
    fs.mkdirSync(run);
    const profile=path.join(run,'profile-at-exit'); fs.mkdirSync(profile);
    const matchId=randomUUID(), characterId='private-role-id', accountId='private-account-id';
    const matchKey=hash(matchId).slice(0,32), generation=1;
    const scope=path.join(run,'round-'+matchId); fs.mkdirSync(scope);
    const now=Date.now(), iso=offset=>new Date(now+offset).toISOString();
    const binding={version:1,runId,clientPid:123,clientStartUtc:iso(-90000),nonce:'private-session-token'};
    const prepared={sourceGeneration:generation,matchId,characterId,accountId,binding,characterRevision:7,equipmentRevision:3,nickname:'private-display-name'};
    const json=(file,value)=>fs.writeFileSync(file,JSON.stringify(value));
    const data=(file,rows,time=-5000)=>{fs.writeFileSync(file,encodeSlot(rows));fs.utimesSync(file,new Date(now+time),new Date(now+time));};
    const input=Buffer.alloc(64+608+0x9000);
    input.writeBigUInt64LE(0x31303533444e444cn,0); input.writeBigUInt64LE(123n,8);
    input.writeUInt32LE(input.length,16); input.writeUInt32LE(3053,20); input.writeBigUInt64LE(1n,24);
    input.writeBigUInt64LE(7n,32); input.writeBigUInt64LE(3n,40); Buffer.from(matchKey,'hex').copy(input,48);
    const built=buildLayout(input,undefined,NATIVE_LAYOUT_3745), plan=createPlan({published:built.plan});
    const check=new RoundDiagnostics(plan,matchKey).summary();
    json(path.join(run,'prepared-source-1.json'),prepared);
    json(path.join(run,'dungeon-plan-1.json'),built.plan);
    json(path.join(run,'scene-plan-1.json'),plan);
    json(path.join(run,'plan-check-1.json'),check);
    fs.writeFileSync(path.join(run,'native-current-input.bin'),input);
    const config={binding,nativeNonce:'123',firewallRun:path.join(scratch,'FirewallStartup-20261219-000000')};
    fs.mkdirSync(config.firewallRun);
    json(path.join(run,'controller-configuration.json'),config);
    const startRows=[{at:iso(-90000),event:'lobby-ready'},{at:iso(-85000),event:'start-requested',after:0},
        {at:iso(-84000),event:'refused',reason:'Previous round still settling',elapsed:1000},
        {at:iso(-83000),event:'start-requested',after:0},{at:iso(-82000),event:'published',generation:1,elapsed:1000},
        {at:iso(-81500),event:'published',generation:1,elapsed:100}];
    fs.writeFileSync(path.join(run,'start-events.jsonl'),startRows.map(row=>JSON.stringify(row)).join('\n'));
    json(path.join(run,'source-consumed.json'),{SourceGeneration:1,Binding:binding,Source:{status:100,generation:1,characterRevision:7,equipmentRevision:3}});
    json(path.join(run,'inventory-controller-status.json'),{Phase:'client_exited_in_lobby',Utc:iso(2000)});
    const entry={matchId,characterId,accountId,capture:{matchId,phase:'entry',binding,capturedAt:iso(-80000)}};
    json(path.join(scope,'entry-request.json'),entry); json(path.join(scope,'entry-receipt.json'),{id:matchId,state:'entered'});
    const planRows=eventsFor(plan,matchKey,1);
    data(path.join(profile,'DNDRoundPlan3744.sav'),planRows);
    data(path.join(profile,'DNDInfernoPlan3745.sav'),eventsFor(plan,matchKey,1,'inferno'));
    const rooms=[];
    for (const visit of [1,2]) {
        const prefix=path.join(scope,`courier-visit-${visit}-`), tags=[`PlanMatch=${matchKey}`,'PlanGeneration=1',`PlanDigest=${check.planHash}`,`PlanVisit=${visit}`];
        const owner=['Pawn=private-pawn','Controller=private-controller','PlayerState=private-playerstate'];
        const id=`private-item-${visit}`;
        const cargo=[{slot:0,item:{id,slot:-1,payload:{itemUniqueId:id,itemCount:1,slotId:0}}}];
        const receipt={matchId,characterId,roomVisit:visit,grid:{width:6,height:5},receiverKey:`private-receiver-${visit}`,inventoryKey:`private-inventory-${visit}`,
            nativeInventoryKey:`private-native-box-${visit}`,carriedIds:[],courier:cargo,pendingInventory:false,sealed:true,aborted:false,revision:1,
            deadline:now-5000-visit*100,sealedAt:now-5000-visit*100};
        rooms.push(receipt);
        data(prefix+'journal.sav',[`@room-arrive ${70*visit}`,...owner,...tags,`@room-open ${70*visit+3}`,...owner,...tags,
            `OpenedCourier=${receipt.receiverKey}`,`@room-expired ${70*visit+30}`,...owner,...tags,
            'CargoInventoryId=40','CargoWidth=6','CargoHeight=5',`CargoBox=${receipt.nativeInventoryKey}`,`CargoActor=${receipt.receiverKey}`]);
        json(prefix+'receipt.json',receipt);
        json(prefix+'status.json',{MatchId:matchId,RoomVisit:visit,Sealed:true,Error:null});
        data(path.join(profile,`DNDCourierSeal3744Visit${visit}.sav`),['DNDSEAL3744.1',matchKey,'1',check.planHash,String(visit)]);
    }
    data(path.join(scope,'crypt-transit-3744.sav'),['@ruins-leave 65','@room-arrive 70','@room-stable 70','@room-leave 102','@crypt-arrive 103',
        'CryptDownStairTouched=private-down','CryptTransitRequested=Inferno_DownRooms','CryptTransitLanded=private-room','CryptTransitSealed=visit-2',
        '@inferno-window-ready 173','@inferno-arrive 176']);
    const trace=Buffer.alloc(160);
    for(let i=0;i<2;++i){const off=i*80;trace.writeBigUInt64LE(1n,off+8);Buffer.from(matchKey,'hex').copy(trace,off+16);
        trace.writeUInt32LE(2,off+32);trace.writeUInt32LE(i===0?9:14,off+36);trace.writeUInt32LE(i===0?2:3,off+40);trace.writeUInt32LE(1,off+52);}
    fs.writeFileSync(path.join(profile,`DNDVisitTrace3744_${matchKey}.bin`),trace);
    fs.writeFileSync(path.join(config.firewallRun,'game.log'),`DND_VISIT_PANEL3744 visit=2 match=${matchKey} stage=interaction permit=true verified=false\nDND_VISIT_PANEL3744 visit=2 match=${matchKey} stage=mounted permit=true verified=true\n`);
    const final={matchId,characterId,courierVisits:rooms.map(r=>({roomVisit:r.roomVisit,deadline:r.deadline,sealedAt:r.sealedAt,aborted:false,itemCount:1}))};
    if (extracted) json(path.join(scope,'final-request.json'),{...entry,capture:{...entry.capture,phase:'final',capturedAt:iso(-1000)}});
    if (extracted) json(path.join(scope,'final-receipt.json'),final);
    if (extracted) json(path.join(scope,'escape-call-observation.json'),{status:'native_edge_returned',accepted:1,completed:1});
    json(path.join(run,'match-cleanup.json'),{matchId,state:extracted?'extracted':'aborted',characterUnchanged:true});
    const dbFile=path.join(scratch,'fixture.sqlite'),db=new DatabaseSync(dbFile);
    db.exec(`CREATE TABLE matches(id TEXT,character_id TEXT,state TEXT);
        CREATE TABLE settlements(match_id TEXT,receipt TEXT);
        CREATE TABLE express_items(ticket TEXT,match_id TEXT,native_id TEXT,claimed_id TEXT,payload TEXT);
        CREATE TABLE courier_room_visits(match_id TEXT,visit INTEGER,deadline INTEGER,sealed_at INTEGER,inventory TEXT);
        CREATE TABLE courier_visit_tickets(ticket TEXT,visit INTEGER,match_id TEXT);`);
    db.prepare('INSERT INTO matches VALUES(?,?,?)').run(matchId,characterId,extracted?'extracted':'aborted');
    if (extracted) db.prepare('INSERT INTO settlements VALUES(?,?)').run(matchId,JSON.stringify(final));
    for(const r of rooms){
        const ticket=`private-ticket-${r.roomVisit}`;
        const inventory={courier:r.courier,opening:{receiverKey:r.receiverKey,inventoryKey:r.inventoryKey},
            nativeInventoryKey:r.nativeInventoryKey,carriedIds:[],journal:['arrival','expired']};
        db.prepare('INSERT INTO courier_room_visits VALUES(?,?,?,?,?)').run(matchId,r.roomVisit,r.deadline,r.sealedAt,JSON.stringify(inventory));
        if (!extracted) continue;
        db.prepare('INSERT INTO express_items VALUES(?,?,?,?,?)').run(ticket,matchId,r.courier[0].item.id,
            r.roomVisit===2 ? 'private-claim-id' : null,JSON.stringify(r.courier[0].item.payload));
        db.prepare('INSERT INTO courier_visit_tickets VALUES(?,?,?)').run(ticket,r.roomVisit,matchId);
    }
    db.close();
    return {run,scope,dbFile,matchId,prepared,planRows,check,rooms,json,data};
}

test('tutorial abandonment must have a matching receipt, native transition and a separate next-round permit',t=>{
    const {scope,run,matchId,check,json,data}=fixture(t,false);
    const key=hash(matchId).slice(0,32);
    const inspect=()=>review(run).rounds[0];
    assert.ok(!inspect().outcome.abandonCommitted);
    json(path.join(scope,'abandon-receipt.json'),{matchId,outcome:'abandon',state:'aborted',
        characterUnchanged:true,matchKey:key,generation:1,planHash:check.planHash});
    assert.ok(!inspect().outcome.abandonCommitted);
    data(path.join(scope,'abandon-transition.sav'),['DND3745.Abandon.1',key,'1',check.planHash,'level-transition']);
    const pending=inspect();
    assert.equal(pending.outcome.abandonCommitted,true);
    assert.equal(pending.outcome.abandonReleased,false);
    assert.equal(pending.outcome.characterUnchanged,true);
    json(path.join(scope,'abandon-release.json'),{releasedMatchId:matchId,sourceGeneration:1});
    const permit=Buffer.alloc(40);
    permit.write('DNDQUIT1');permit.writeBigUInt64LE(123n,8);permit.writeBigUInt64LE(1n,16);
    fs.writeFileSync(path.join(scope,'abandon-permit.bin'),permit);
    assert.equal(inspect().outcome.abandonReleased,false);
    Buffer.from(key,'hex').copy(permit,24);
    fs.writeFileSync(path.join(scope,'abandon-permit.bin'),permit);
    assert.equal(inspect().outcome.abandonReleased,true);
    json(path.join(scope,'death-request.json'),{matchId});
    const conflict=inspect();
    assert.ok(!conflict.outcome.abandonCommitted);
    assert.ok(conflict.warnings.includes('abandon-terminal-conflict'));
});

test('three-floor fixture distinguishes refusals, same-generation publish replies, two seals, native failures, arrivals and settlement',t=>{
    const f=fixture(t);
    const before=hash(fs.readFileSync(f.dbFile));
    const db=readDatabase(f.dbFile);
    try{
        assert.throws(()=>db.exec('DELETE FROM matches'),/readonly|read-only/i);
        const report=review(f.run,{db});
        assert.deepEqual(report.startCounts,{requests:2,published:2,refused:1,distinctPublishedGenerations:1});
        assert.equal(report.startObservations.find(row=>row.event==='refused').reason,'previous-round-settling');
        assert.equal(report.publications[0].planCheck,'verified');
        assert.deepEqual(report.publications[0].floors.map(f=>f.floor),['ruins','crypt','inferno']);
        const round=report.rounds[0];
        assert.deepEqual(round.windows,{initial:'matching',inferno:'matching'});
        assert.equal(round.scenes.thirdWindowReady,true);
        assert.equal(round.scenes.infernoArrival,true);
        assert.equal(round.visits[1].sealMarker,'matching');
        assert.deepEqual(round.visits[1].native.map(x=>x.stage),['ForeignActive','Bound']);
        assert.equal(round.visitIsolation.status,'separate-seals');
        assert.equal(round.outcome.extractionCommitted,true);
        assert.equal(round.settlement.status,'settled-once');
        assert.equal(round.settlement.tickets,2);
        assert.equal(round.settlement.claimed,1);
        assert.deepEqual(round.settlement.visits.map(v=>[v.tickets,v.claimed]),[[1,0],[1,1]]);
        assert(!JSON.stringify(report).includes('private-'));
        assert(!JSON.stringify(report).includes(f.matchId));
    }finally{db.close();}
    assert.equal(hash(fs.readFileSync(f.dbFile)),before);
});

test('later rejected journal cannot inherit a sealed receipt, while an older rejection cannot override recovery',t=>{
    const f=fixture(t), prefix=path.join(f.scope,'courier-visit-2-');
    const rows=decodeSlot(fs.readFileSync(prefix+'journal.sav'));
    const rejected=rows.map(row=>row.startsWith('CargoBox=')?'CargoBox=private-stale-box':row);
    f.data(prefix+'rejected.sav',rejected,-4000);
    const round=review(f.run).rounds[0], visit=round.visits[1];
    assert.equal(visit.journal,'rejected');
    assert.equal(visit.receipt,'sealed'); // Keep the earlier acknowledgement visible.
    assert.equal(visit.receiptStageMatches,false);
    assert.equal(visit.sealed,false);
    assert.equal(visit.sealedSlots,null);
    assert.equal(round.visitIsolation.status,'not-observed');
    f.data(prefix+'journal.sav',rows,-3000);
    assert.equal(review(f.run).rounds[0].visitIsolation.status,'separate-seals');
    f.data(prefix+'rejected.sav',rows,-3000); // A successful retry preserves the source mtime.
    assert.equal(review(f.run).rounds[0].visitIsolation.status,'separate-seals');
    f.data(prefix+'rejected.sav',rejected,-2000);
    const recovered={MatchId:f.matchId,RoomVisit:2,Sealed:true,Error:null};
    f.json(prefix+'status.json',{...recovered,JournalSHA256:hash(fs.readFileSync(prefix+'journal.sav')).toUpperCase()});
    assert.equal(review(f.run).rounds[0].visitIsolation.status,'separate-seals');
    f.json(prefix+'status.json',{...recovered,JournalSHA256:'0'.repeat(64)});
    assert.equal(review(f.run).rounds[0].visits[1].receiptStageMatches,false);
});

test('a bound pending update supersedes an older acknowledgement, but a late foreign round does not',t=>{
    const f=fixture(t), prefix=path.join(f.scope,'courier-visit-2-');
    const rows=decodeSlot(fs.readFileSync(prefix+'journal.sav'));
    f.data(prefix+'pending.sav',rows.map(row=>row.startsWith('PlanMatch=')?'PlanMatch='+'b'.repeat(32):row),-4000);
    assert.equal(review(f.run).rounds[0].visitIsolation.status,'separate-seals');
    f.data(prefix+'pending.sav',rows,-5000);
    assert.equal(review(f.run).rounds[0].visits[1].journal,'pending');
    f.data(prefix+'pending.sav',rows.map(row=>row.replace('@room-expired ','@room-abort ')),-4000);
    const round=review(f.run).rounds[0];
    assert.equal(round.visits[1].journal,'pending');
    assert.equal(round.visits[1].receiptStageMatches,false);
    assert.equal(round.visits[1].sealed,false);
    assert.equal(round.visitIsolation.status,'not-observed');
});

test('an unopened, empty room may seal without a box and must not generate a claim',t=>{
    const f=fixture(t), prefix=path.join(f.scope,'courier-visit-2-');
    const rows=decodeSlot(fs.readFileSync(prefix+'journal.sav'));
    const where=kind=>rows.findIndex(row=>row.startsWith(kind));
    f.data(prefix+'journal.sav',[...rows.slice(0,where('@room-open')),...rows.slice(where('@room-expired'),where('CargoInventoryId=')),
        'CargoBox=None','CargoActor=None','CargoIds=[]','Cargo={}']);
    const {receiverKey,inventoryKey,nativeInventoryKey,...empty}=f.rooms[1];
    f.json(prefix+'receipt.json',{...empty,pendingInventory:true,courier:[]});
    const finalFile=path.join(f.scope,'final-receipt.json'), final=JSON.parse(fs.readFileSync(finalFile));
    final.courierVisits[1].itemCount=0;
    f.json(finalFile,final);
    const writable=new DatabaseSync(f.dbFile);
    try{
        writable.exec('DELETE FROM express_items WHERE claimed_id IS NOT NULL; DELETE FROM courier_visit_tickets WHERE visit=2');
        writable.prepare('UPDATE courier_room_visits SET inventory=? WHERE visit=2')
            .run(JSON.stringify({journal:['arrival','expired'],courier:[],carriedIds:[]}));
        writable.prepare('UPDATE settlements SET receipt=?').run(JSON.stringify(final));
    }finally{writable.close();}
    const db=readDatabase(f.dbFile);
    try{
        const round=review(f.run,{db}).rounds[0];
        assert.equal(round.visits[1].sealed,true);
        assert.equal(round.visits[1].sealedSlots,0);
        assert.equal(round.visitIsolation.status,'not-observed');
        assert.equal(round.settlement.status,'settled-once');
        assert.equal(round.settlement.visits[1].tickets,0);
    }finally{db.close();}
});

test('death after sealing both rooms leaves no shipment and a later stray ticket is a conflict',t=>{
    const f=fixture(t);
    for(const name of ['final-request.json','final-receipt.json','escape-call-observation.json'])
        fs.unlinkSync(path.join(f.scope,name));
    f.json(path.join(f.scope,'death-receipt.json'),{matchId:f.matchId,characterId:f.prepared.characterId,
        outcome:'death',state:'aborted',generation:1,matchKey:hash(f.matchId).slice(0,32),planHash:f.check.planHash});
    f.json(path.join(f.run,'match-cleanup.json'),{matchId:f.matchId,state:'aborted'});
    const writable=new DatabaseSync(f.dbFile);
    try{
        writable.exec("UPDATE matches SET state='aborted'; DELETE FROM settlements; DELETE FROM courier_visit_tickets; DELETE FROM express_items");
        const db=readDatabase(f.dbFile);
        try{
            const round=review(f.run,{db}).rounds[0];
            assert.equal(round.visitIsolation.status,'separate-seals');
            assert.equal(round.settlement.deathMatches,true);
            assert.equal(round.settlement.status,'no-extraction');
            assert.equal(round.settlement.tickets,0);
        }finally{db.close();}
        writable.prepare('INSERT INTO express_items(ticket,match_id) VALUES(?,?)').run('private-invalid-ticket',f.matchId);
    }finally{writable.close();}
    const db=readDatabase(f.dbFile);
    try{assert.equal(review(f.run,{db}).rounds[0].settlement.status,'conflict');}
    finally{db.close();}
});

test('archived transit from a different player cannot prove Inferno arrival',t=>{
    const f=fixture(t), transit=path.join(f.scope,'crypt-transit-3744.sav');
    const rows=decodeSlot(fs.readFileSync(transit));
    const identity=['Pawn=private-pawn','Controller=private-controller','PlayerState=private-playerstate'];
    rows.splice(2,0,...identity);
    f.data(transit,rows);
    assert.equal(review(f.run).rounds[0].scenes.infernoArrival,true);
    for(const field of identity) {
        f.data(transit,rows.map(row=>row===field?row+'-other':row));
        const round=review(f.run).rounds[0];
        assert.equal(round.scenes.infernoArrival,null);
        assert.equal(round.scenes.binding,null);
        assert(round.warnings.includes('foreign-transit-player'));
    }
});

test('three-floor journal needs plan tags, the correct terminal event and a consistent current receipt',t=>{
    const f=fixture(t), prefix=path.join(f.scope,'courier-visit-2-');
    const rows=decodeSlot(fs.readFileSync(prefix+'journal.sav'));
    f.data(prefix+'journal.sav',rows.filter(row=>!row.startsWith('Plan')));
    assert.equal(review(f.run).rounds[0].visits[1].journal,'unavailable');
    f.data(prefix+'journal.sav',rows.map(row=>row.replace('@room-expired ','@room-abort ')));
    assert.equal(review(f.run).rounds[0].visits[1].receiptStageMatches,false);
    f.data(prefix+'journal.sav',rows);
    for(const change of [{nativeInventoryKey:'private-other-box'},{revision:0},{aborted:true}]){
        f.json(prefix+'receipt.json',{...f.rooms[1],...change});
        const round=review(f.run).rounds[0];
        assert.equal(round.visits[1].receiptStageMatches,false);
        assert.equal(round.visitIsolation.status,'not-observed');
    }
    f.json(prefix+'receipt.json',f.rooms[1]);
    f.json(prefix+'status.json',{MatchId:f.matchId,RoomVisit:2,Sealed:true,Error:'Courier receipt belongs to a different room visit'});
    assert.equal(review(f.run).rounds[0].visitIsolation.status,'not-observed');
});

test('equal item counts cannot conceal swapped visit receipts, changed ticket payloads or missing final visits',t=>{
    const f=fixture(t), receipt=path.join(f.scope,'courier-visit-2-receipt.json');
    const check=()=>{
        const db=readDatabase(f.dbFile);
        try {
            const round=review(f.run,{db}).rounds[0];
            assert(!JSON.stringify(round).includes('private-'));
            return round.settlement;
        }finally{db.close();}
    };
    f.json(receipt,{...f.rooms[1],courier:f.rooms[0].courier});
    assert.equal(check().status,'conflict');
    assert.equal(check().visits[1].receiptMatches,false);
    f.json(receipt,f.rooms[1]);
    const file=path.join(f.scope,'final-receipt.json'),final=JSON.parse(fs.readFileSync(file));
    f.json(file,{...final,courierVisits:final.courierVisits.slice(0,1)});
    assert.equal(check().status,'conflict');
    f.json(file,final);
    const writable=new DatabaseSync(f.dbFile);
    try{writable.exec("UPDATE express_items SET payload=json_set(payload,'$.itemCount',2) WHERE claimed_id IS NOT NULL");}
    finally{writable.close();}
    assert.equal(check().status,'conflict');
});

test('foreign seal and inconsistent ticket association are diagnosed without assigning them to the current visit',t=>{
    const f=fixture(t);
    f.data(path.join(f.run,'profile-at-exit','DNDCourierSeal3744Visit2.sav'),['DNDSEAL3744.1','b'.repeat(32),'1',f.check.planHash,'2']);
    const journal=path.join(f.scope,'courier-visit-2-journal.sav');
    f.data(journal,decodeSlot(fs.readFileSync(journal)).map(row=>row.startsWith('PlanMatch=')?'PlanMatch='+'b'.repeat(32):row));
    const writable=new DatabaseSync(f.dbFile);
    writable.exec('UPDATE courier_visit_tickets SET visit=1 WHERE visit=2'); writable.close();
    const db=readDatabase(f.dbFile);
    try{
        const round=review(f.run,{db}).rounds[0];
        assert.equal(round.visits[1].sealMarker,'foreign-or-invalid');
        assert.equal(round.visits[1].journal,'unavailable');
        assert(round.warnings.includes('foreign-or-unbound-journal:2'));
        assert.equal(round.settlement.status,'conflict');
    }finally{db.close();}
});

'use strict';
const assert=require('node:assert/strict');
const test=require('node:test');
const fs=require('node:fs'), path=require('node:path');
const {select}=require('../../framework/server/Archive-Round3745.cjs');
const {encodeSlot}=require('../../framework/layout/slot.cjs');
const key='21'.repeat(16), generation=7, digest='08'.repeat(32);
const context={key,generation,digest,start:100,entered:140,end:2080};
const header=[key,'7',digest], actor=['Pawn=foo','PlayerState=fighter','Controller=primary'];
const trace='DNDVisitTrace3744_'+key+'.bin';
const transit='crypt-transit-3744.sav';
function fixture(){
    const records=new Map();
    const put=(name,rows,mtime=700)=>records.set(name,{bytes:Buffer.isBuffer(rows)?rows:encodeSlot(rows),mtime});
    put('DNDRoundPlan3744.sav',['DND3744.3',...header]);
    put('DNDInfernoPlan3745.sav',['DND3745.I',...header]);
    put('DNDCourierSeal3744Visit1.sav',['DNDSEAL3744.1',...header,'1']);
    put('DNDCourierSeal3744Visit2.sav',['DNDSEAL3744.1',...header,'2']);
    put('DNDCryptTransit3728.sav',['@room-arrive 43',...actor,'@inferno-arrive 160']);
    put('DNDCourierJournal3740.sav',['@room-arrive 43','PlanMatch='+key,'PlanGeneration=7',
        'PlanDigest='+digest,'PlanVisit=1',...actor]);
    const data=Buffer.alloc(160);
    for(const at of [0,80]){
        data.writeBigUInt64LE(BigInt(generation),at+8);
        Buffer.from(key,'hex').copy(data,at+16);
        data.writeUInt32LE(at?2:1,at+32);
    }
    put(trace,data);
    return {put,records,files:()=>select(context,name=>records.get(name)).map(r=>r[0])};
}
test('archive keeps the two active windows, bound native trace, seals and same-player transit',()=>{
    const {files,records}=fixture();
    assert.deepEqual(files(),['DNDRoundPlan3744.sav','DNDInfernoPlan3745.sav',trace,
        'DNDCourierSeal3744Visit1.sav','DNDCourierSeal3744Visit2.sav',transit]);
    records.get(trace).bytes.writeBigUInt64LE(6n,88);
    assert(!files().includes(trace));
    records.get('DNDCryptTransit3728.sav').mtime=135;
    assert(!files().includes(transit));
    records.get('DNDRoundPlan3744.sav').mtime=90;
    assert.deepEqual(files(),[]);
});
test('do not attribute previous visit markers and actor identity to the next round',()=>{
    const {put,files}=fixture();
    put('DNDInfernoPlan3745.sav',['DND3745.I',key,'8',digest]);
    put('DNDCourierSeal3744Visit2.sav',['DNDSEAL3744.1',...header,'1']);
    put('DNDCryptTransit3728.sav',['@room-arrive 43',...actor,'Pawn=foreign']);
    assert.deepEqual(files(),['DNDRoundPlan3744.sav',trace,'DNDCourierSeal3744Visit1.sav']);
    put('DNDRoundPlan3744.sav',['DND3744.3',key,'7','bb'.repeat(32)]);
    assert.deepEqual(files(),[]);
});

test('a damaged optional record excludes only evidence that depends on it',()=>{
    for(const [name,excluded] of [
        ['DNDInfernoPlan3745.sav'],[trace],['DNDCourierSeal3744Visit1.sav'],['DNDCourierSeal3744Visit2.sav'],
        ['DNDCourierJournal3740.sav',transit],['DNDCryptTransit3728.sav',transit]
    ]){
        const {records,files}=fixture(),warnings=[];
        const expected=files().filter(file=>file!==(excluded??name));
        const damaged=records.get(name);
        damaged.bytes=damaged.bytes.subarray(0,24);
        const kept=select(context,file=>records.get(file),warning=>warnings.push(warning));
        assert.deepEqual(kept.map(([file])=>file),expected,name);
        assert.equal(warnings.length,1);
        assert(warnings[0].includes(name),warnings[0]);
    }
});
test('a read failure skips one seal, but a broken primary plan never admits any evidence',()=>{
    const {records,files}=fixture(),warnings=[];
    const failed='DNDCourierSeal3744Visit1.sav';
    const kept=select(context,file=>{
        if(file===failed)throw new Error('Source changed');
        return records.get(file);
    },warning=>warnings.push(warning));
    assert.deepEqual(kept.map(([file])=>file),files().filter(file=>file!==failed));
    assert.deepEqual(warnings,['Read '+failed+' failed: Source changed']);
    const primary='DNDRoundPlan3744.sav';
    records.get(primary).bytes=Buffer.alloc(0);
    assert.throws(files,/Read DNDRoundPlan3744\.sav failed/);
    records.delete(primary);
    assert.deepEqual(files(),[]);
});
function replay(t){
    const {spawnSync}=require('node:child_process');
    const {createHash}=require('node:crypto');
    const temp=fs.mkdtempSync(path.join(__dirname,'.archive-replay-'));
    t.after(()=>{
        assert.equal(path.dirname(fs.realpathSync.native(temp)),fs.realpathSync.native(__dirname));
        fs.rmSync(temp,{force:true,recursive:true});
    });
    for(const code of ['framework/server/Archive-Round3745.cjs','framework/layout/slot.cjs','framework/layout/empty-plan.gvas']){
        const target=path.join(temp,code);
        fs.mkdirSync(path.dirname(target),{recursive:true});
        fs.copyFileSync(path.resolve(__dirname,'../..',code),target,fs.constants.COPYFILE_EXCL);
    }
    const runId='InventoryRoundtrip-20261219-120000000';
    const matchId='11111111-3333-4444-cccc-000000000001';
    const matchKey=createHash('sha256').update(matchId).digest('hex').slice(0,32);
    const profile=path.join(temp,'runtime/lower-floor-3744/client-profile/Saved/SaveGames');
    const session=path.join(temp,'runtime/runs',runId), round=path.join(session,'round-'+matchId);
    fs.mkdirSync(profile,{recursive:true});
    fs.mkdirSync(round,{recursive:true});
    const write=(name,obj)=>fs.writeFileSync(path.join(session,name),JSON.stringify(obj));
    const prep={sourceGeneration:generation,characterId:'player1',matchId,
        binding:{runId,clientStartUtc:new Date(Date.now()-20000).toISOString()}};
    write('prepared-source-7.json',prep);
    write('plan-check-7.json',{matchKey,planHash:digest});
    const entry=characterId=>write('round-'+matchId+'/entry-request.json',{
        matchId,characterId,capture:{capturedAt:new Date(Date.now()-10000).toISOString()}});
    const slot='DNDRoundPlan3744.sav';
    const original=encodeSlot(['DND3744.3',matchKey,'7',digest]);
    fs.writeFileSync(path.join(profile,slot),original);
    const execute=(...flags)=>spawnSync(process.execPath,[...flags,path.join(temp,'framework/server/Archive-Round3745.cjs'),round,'7'],{encoding:'utf8'});
    const copy=path.join(round,slot);
    return {temp,profile,round,entry,execute,prep,slot,copy,original,matchKey};
}
test('archive CLI binds admission and does not overwrite an earlier copy on repeat or mismatch',t=>{
    const {profile,entry,execute,prep,slot,copy,original,matchKey}=replay(t);
    entry('other');
    assert.notEqual(execute().status,0);
    assert(!fs.existsSync(copy));
    entry(prep.characterId);
    const first=execute();
    assert.equal(first.status,0,first.stderr);
    assert.deepEqual(fs.readFileSync(copy),original);
    fs.writeFileSync(path.join(profile,slot),encodeSlot(['DND3744.3',matchKey,'7',digest,'late']));
    const again=execute();
    assert.equal(again.status,0,again.stderr);
    assert.deepEqual(fs.readFileSync(copy),original);
});
test('archive CLI reports a truncated third plan and still keeps both receipts and the bound transit',t=>{
    const {profile,round,entry,execute,prep,copy,original,matchKey}=replay(t);
    entry(prep.characterId);
    const third='DNDInfernoPlan3745.sav';
    const write=(name,rows)=>fs.writeFileSync(path.join(profile,name),encodeSlot(rows));
    fs.writeFileSync(path.join(profile,third),original.subarray(0,24));
    for(const id of ['1','2'])write('DNDCourierSeal3744Visit'+id+'.sav',['DNDSEAL3744.1',matchKey,'7',digest,id]);
    write('DNDCourierJournal3740.sav',['@room-arrive 43','PlanMatch='+matchKey,'PlanGeneration=7',
        'PlanDigest='+digest,'PlanVisit=1',...actor]);
    write('DNDCryptTransit3728.sav',['@room-arrive 43',...actor,'CryptTransitSealed=visit-2']);
    const run=execute();
    assert.equal(run.status,1,run.stderr);
    assert.match(run.stderr,/Read DNDInfernoPlan3745\.sav failed: .*truncated field/);
    assert(!fs.existsSync(path.join(round,third)));
    assert.deepEqual(fs.readFileSync(copy),original);
    for(const id of ['1','2']){
        const seal='DNDCourierSeal3744Visit'+id+'.sav';
        assert.deepEqual(fs.readFileSync(path.join(round,seal)),fs.readFileSync(path.join(profile,seal)));
    }
    assert.deepEqual(fs.readFileSync(path.join(round,transit)),fs.readFileSync(path.join(profile,'DNDCryptTransit3728.sav')));
});
test('a failed write leaves no partial file, continues later copies and permits a retry',t=>{
    const {temp,profile,round,entry,execute,prep,copy,original,matchKey}=replay(t);
    entry(prep.characterId);
    const third='DNDInfernoPlan3745.sav',seal='DNDCourierSeal3744Visit2.sav';
    const plan=encodeSlot(['DND3745.I',matchKey,'7',digest]);
    const receipt=encodeSlot(['DNDSEAL3744.1',matchKey,'7',digest,'2']);
    fs.writeFileSync(path.join(profile,third),plan);
    fs.writeFileSync(path.join(profile,seal),receipt);
    // Simulate a partial write only in this isolated child process.
    const fault=path.join(temp,'fault.cjs');
    fs.writeFileSync(fault,`
        const fs=require('node:fs'),write=fs.writeFileSync;
        let writes=0;
        fs.writeFileSync=(fd,data,...args)=>{
            if(typeof fd==='number'&&++writes===2){
                write(fd,data.subarray(0,24));
                throw new Error('injected write failure');
            }
            return write(fd,data,...args);
        };`);
    const run=execute('--require',fault);
    assert.equal(run.status,1,run.stderr);
    assert.match(run.stderr,/Write DNDInfernoPlan3745\.sav failed: injected write failure/);
    assert.deepEqual(fs.readFileSync(copy),original);
    assert(!fs.existsSync(path.join(round,third)));
    assert(!fs.readdirSync(round).some(file=>file.endsWith('.tmp')));
    assert.deepEqual(fs.readFileSync(path.join(round,seal)),receipt);
    const retry=execute();
    assert.equal(retry.status,0,retry.stderr);
    assert.deepEqual(fs.readFileSync(path.join(round,third)),plan);
    assert.deepEqual(fs.readFileSync(path.join(round,seal)),receipt);
});

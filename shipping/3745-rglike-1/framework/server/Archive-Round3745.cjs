'use strict';
// Snapshot the current, already-bound diagnostic records before the next click.
// Never write to a save slot or read character inventory, credentials or the DB.
const fs=require('node:fs'),path=require('node:path'), assert=require('node:assert/strict');
const {createHash,randomUUID}=require('node:crypto');
const {decodeSlot}=require('../layout/slot.cjs');
const runtime=path.resolve(__dirname,'../../runtime');
const profile=path.join(runtime,'lower-floor-3744/client-profile/Saved/SaveGames');
const root=path.join(runtime,'runs');
function ordinary(p,dir=false){
    const stat=fs.lstatSync(p);
    assert(!stat.isSymbolicLink()&&(dir?stat.isDirectory():stat.isFile())&&
        fs.realpathSync.native(p).toLowerCase()===p.toLowerCase(),'Invalid diagnostic path');
    if(!dir)assert(stat.size>0&&stat.size<=8*1024*1024);
    return stat;
}
function read(file){
    const s=ordinary(file);
    const bytes=fs.readFileSync(file);
    const end=ordinary(file);
    assert(bytes.length===s.size&&end.size===s.size&&end.mtimeMs===s.mtimeMs&&s.ino===end.ino,'Source changed');
    return {bytes,mtime:s.mtimeMs};
}
function firstGroup(rows,stage){
    const at=rows.findIndex(row=>row.startsWith('@'+stage+' '));
    if(at<0)return {};
    const fields=Object.create(null);
    for(const row of rows.slice(at+1)){
        if(row.startsWith('@'))break;
        const key=row.indexOf('=');
        if(key>0)fields[row.slice(0,key)]=row.slice(key+1);
    }
    return fields;
}
function boundTrace(data,context){
    if(!data.length || data.length%80)return false;
    for(let i=0;i<data.length;i+=80){
        if(data.readBigUInt64LE(i+8)!==BigInt(context.generation)||
            data.subarray(i+16,i+32).toString('hex')!==context.key||data.readUInt32LE(i+32)>2)return false;
    }
    return true;
}
function select(context,load,warn=console.warn){
    const header=[context.key,String(context.generation),context.digest];
    const result=[];
    const primary='DNDRoundPlan3744.sav';
    const trace='DNDVisitTrace3744_'+context.key+'.bin';
    const get=(name,since=context.start)=>{
        try{
            const record=load(name);
            if(!record||!(record.mtime>=since&&record.mtime<=context.end+1000))return null;
            if(name===trace){
                assert(record.bytes.length>0&&record.bytes.length%80===0,'Incomplete trace record');
                return {record};
            }
            return {record,rows:decodeSlot(record.bytes)};
        }catch(error){
            const message='Read '+name+' failed: '+error.message;
            if(name===primary)throw new Error(message,{cause:error});
            warn(message);
            return null;
        }
    };
    const slot=(name,check)=>{
        const item=get(name);
        if(!item||!check(item.rows))return false;
        result.push([name,item.record]);
        return true;
    };
    const matches=(rows,tag)=>rows[0]===tag&&header.every((v,i)=>v===rows[i+1]);
    if(context.roundMode==='rglike'){
        const {selectRoguelike}=require('../../rglike/controller/archive-evidence.cjs');
        return selectRoguelike(context,get,matches,warn);
    }
    if(!slot(primary,rows=>matches(rows,'DND3744.3')))return result;
    const skill=get('DNDFirstFloorSkill3745_'+context.key+'.sav');
    if(skill&&matches(skill.rows,'DNDSKILL3745.1')&&skill.rows.length>4&&skill.rows.length<=516)
        result.push(['skill-trace-3745.sav',skill.record]);
    slot('DNDInfernoPlan3745.sav',rows=>matches(rows,'DND3745.I'));
    slot('DNDExitMap3745.sav',rows=>matches(rows,'DNDEXITS3745.1'));
    const data=get(trace);
    if(data&&boundTrace(data.record.bytes,context))result.push([trace,data.record]);
    for(const visit of ['1','2'])
        slot('DNDCourierSeal3744Visit'+visit+'.sav',r=>r.length===5&&r[4]===visit&&matches(r,'DNDSEAL3744.1'));
    // The historical transit slot has no match ID. Bind by a validated first
    // journal, same pawn/controller/state, and the actual admission interval.
    const journal=get('DNDCourierJournal3740.sav',context.entered);
    if(journal){
        const room=firstGroup(journal.rows,'room-arrive');
        if(room.PlanMatch===context.key&&room.PlanVisit==='1'&&room.PlanGeneration===header[1]&&room.PlanDigest===context.digest){
            const transit=get('DNDCryptTransit3728.sav',context.entered);
            if(transit){
                const travel=firstGroup(transit.rows,'room-arrive');
                if(['Pawn','PlayerState','Controller'].every(k=>travel[k]&&travel[k]!=='None'&&room[k]===travel[k]))
                    result.push(['crypt-transit-3744.sav',transit.record]);
            }
        }
    }
    return result;
}
function copyOnce(out,name,record){
    ordinary(out,true);
    const file=path.join(out,name);
    if(fs.existsSync(file)){ordinary(file);return;}
    // Publish a complete, timestamped copy without replacing an earlier one.
    const temp=path.join(out,'.archive-'+randomUUID()+'.tmp');
    const fd=fs.openSync(temp,'wx');
    try{
        try{
            fs.writeFileSync(fd,record.bytes);
            fs.futimesSync(fd,new Date(),new Date(record.mtime));
        }finally{fs.closeSync(fd);}
        ordinary(out,true);
        try{fs.linkSync(temp,file);}
        catch(error){
            if(error.code!=='EEXIST')throw error;
            ordinary(file);
        }
    }finally{fs.unlinkSync(temp);}
}
function archive(directory,generation){
    const out=path.resolve(directory);
    const session=path.basename(out).startsWith('round-')?path.dirname(out):out;
    assert(path.dirname(session)===root&&/^InventoryRoundtrip-[0-9-]+$/.test(path.basename(session)));
    assert(/^[1-9][0-9]{0,9}$/.test(generation));
    for(const folder of [session,out,profile])ordinary(folder,true);
    const parse=file=>JSON.parse(read(file).bytes.toString('utf8').replace(/^\uFEFF/,''));
    const prep=parse(path.join(session,'prepared-source-'+generation+'.json'));
    const plan=parse(path.join(session,'plan-check-'+generation+'.json'));
    assert(prep.binding.runId===path.basename(session)&&String(prep.sourceGeneration)===generation);
    assert(out===session||path.basename(out)==='round-'+prep.matchId);
    const key=createHash('sha256').update(prep.matchId).digest('hex').slice(0,32);
    assert.equal(plan.matchKey,key);
    assert(/^[0-9a-f]{64}$/.test(plan.planHash));
    const entry=['entry-request.json','entry-resume-request.json'].map(n=>path.join(out,n)).find(f=>fs.existsSync(f));
    const isRoguelike=prep.roundMode==='rglike';
    if(!entry&&!isRoguelike)return;
    const admitted=entry?parse(entry):null;
    if(admitted)assert(admitted.matchId===prep.matchId&&admitted.characterId===prep.characterId);
    if(isRoguelike){
        assert(prep.rglikePlan?.matchKey===key&&String(prep.rglikePlan.generation)===generation&&
            prep.rglikePlan.planDigest===plan.planHash,'Roguelike archive has a different published plan');
        if(admitted){
            const capture=admitted.capture;
            assert(admitted.accountId===prep.accountId&&capture?.phase==='entry'&&
                capture.matchId===prep.matchId&&capture.accountId===prep.accountId&&
                capture.characterId===prep.characterId,'Roguelike archive has a different admitted role');
            assert.deepEqual(capture.binding,prep.binding,'Roguelike archive has a different session binding');
        }
    }
    const context={key,generation,digest:plan.planHash,start:Date.parse(prep.binding.clientStartUtc),
        entered:admitted?Date.parse(admitted.capture.capturedAt):null,end:Date.now(),roundMode:prep.roundMode,
        deckMagic:prep.rglikePlan?.deckMagic,deckDigest:prep.rglikePlan?.deckDigest};
    assert(Number.isFinite(context.start)&&context.end>=context.start);
    if(admitted)assert(context.entered>=context.start&&context.end>=context.entered);
    // The controller forwards diagnostics only on nonzero exit. Finish all
    // independent copies first, then report any incomplete archive.
    const warnings=[];
    const rows=select(context,name=>{
        const file=path.join(profile,name);
        try{return read(file);}
        catch(error){if(error.code==='ENOENT')return null;throw error;}
    },message=>warnings.push(message));
    for(const [name,record] of rows){
        try{copyOnce(out,name,record);}
        catch(error){warnings.push('Write '+name+' failed: '+error.message);}
    }
    if(warnings.length){
        console.error(warnings.join('\n'));
        process.exitCode=1;
    }
}
if(require.main===module)archive(...process.argv.slice(2));
module.exports={select};

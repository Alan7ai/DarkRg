'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');
const {encodeSlot} = require('../../framework/layout/slot.cjs');
const {select} = require('../../framework/server/Archive-Round3745.cjs');
const {reviewSession,summarize} = require('./review-whirlwind.cjs');
const {skillEvidenceLines} = require('../playtest/review.cjs');

const key = 'ac'.repeat(16);
const digest = '21'.repeat(32);
const header = [key,'2',digest];
const context = {key,generation:2,digest,start:100,entered:150,end:500};
const source = 'DNDFirstFloorSkill3745_'+key+'.sav';
const archived = 'skill-trace-3745.sav';
const plan = 'DNDRoundPlan3744.sav';
const rows = [
    'SkillAction3745=captured | time=12.5 | object=Pkg.GA_Rupture_C_1',
    'SkillHealth3745=damage | time=12.5 | before=90.5 | after=0 | pawn=Pkg.DCRogue_1',
    'SkillHealth3745=coincident | time=12.5 | effect=Pkg.GE_Attack_C | instigator=Pkg.Pawn_1 | causer=Pkg.Weapon_1',
    'SkillAction3745=buff-active | time=13 | object=Pkg.GA_Hide_C_1',
    'Whirlwind3745=playing | time=14 | object=Pkg.AM_BattleAxe_Whirlwind',
    'Whirlwind3745=ended-local | time=15 | object=Pkg.GA_Whirlwind_C_1'
];

test('a concurrent effect needs prior damage at the same time and never establishes cause',()=>{
    assert.deepEqual(summarize([rows[2],rows[1]]).concurrentEffects,[]);
    assert.deepEqual(summarize([rows[1],rows[2].replace('12.5','12.51')]).concurrentEffects,[]);
    const result=summarize([rows[1],rows[2],rows[2].replace('GE_Attack','GE_Hide')]);
    assert.equal(result.concurrentEffects.length,2);
    assert.ok(result.concurrentEffects.every(e=>e.damageSequence===0 && e.causeConfirmed===false));
});

test('independent first-floor evidence survives without a transit or courier journal',()=>{
    const records = new Map([[plan,{bytes:encodeSlot(['DND3744.3',...header]),mtime:100}]]);
    const put = (contents,mtime=140)=>records.set(source,{bytes:encodeSlot(contents),mtime});
    const names = ()=>select(context,name=>records.get(name),()=>{}).map(([name])=>name);
    put(['DNDSKILL3745.1',...header,...rows]);
    assert.deepEqual(names(),[plan,archived]);
    put(['DNDSKILL3745.1',key,'3',digest,...rows]);
    assert.deepEqual(names(),[plan]);
    put(['DNDSKILL3745.1',key,'2','bc'.repeat(32),...rows]);
    assert.deepEqual(names(),[plan]);
    put(['DNDSKILL3745.1',...header,...rows],99);
    assert.deepEqual(names(),[plan]);
    put(['DNDSKILL3745.1',...header,...Array(513).fill(rows[0])]);
    assert.deepEqual(names(),[plan]);
    put(['DNDSKILL3745.1',...header]);
    assert.deepEqual(names(),[plan]);
    records.set(source,{bytes:Buffer.from('GVAS'),mtime:140});
    assert.deepEqual(names(),[plan]);
});

test('reviewer follows admissions and separates first-floor evidence from historical transit',t=>{
    const root = fs.mkdtempSync(path.join(os.tmpdir(),'dnd-skill-trace-'));
    t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
    const original = '00000000-0000-0000-0000-000000000001';
    const second = '00000000-0000-0000-0000-000000000002';
    const third = '00000000-0000-0000-0000-000000000003';
    const active = path.join(root,'round-'+second);
    const missing = path.join(root,'round-'+third);
    for (const directory of [active,missing]) fs.mkdirSync(directory);
    function admission(directory,matchId,minute) {
        fs.writeFileSync(path.join(directory,'entry-request.json'),JSON.stringify({matchId,
            capture:{capturedAt:`2026-12-26T07:${minute}:00Z`}}));
    }
    admission(root,original,'01');
    admission(active,second,'02');
    admission(missing,third,'03');
    fs.writeFileSync(path.join(root,'crypt-transit-3744.sav'),encodeSlot([rows[0]]));
    fs.writeFileSync(path.join(active,plan),encodeSlot(['DND3744.3',...header]));
    fs.writeFileSync(path.join(active,archived),encodeSlot(['DNDSKILL3745.1',...header,...rows]));

    const report = reviewSession(root).rounds;
    assert.deepEqual(report.map(round=>round.matchId),[original,second,third]);
    assert.equal(report[0].firstFloor,null);
    assert.equal(report[0].transit.skillActions[0].stage,'captured');
    assert.equal(report[1].transit,null);
    assert.equal(report[1].firstFloor.casts[0].transitions[0].stage,'ended-local');
    assert.equal(report[1].firstFloor.skillActions[1].object,'GA_Hide_C_1');
    assert.deepEqual(report[1].firstFloor.damage,[{time:12.5,sequence:1,before:90.5,after:0,pawn:'DCRogue_1'}]);
    assert.deepEqual(report[1].firstFloor.concurrentEffects,[{time:12.5,sequence:2,damageSequence:1,effect:'GE_Attack_C',
        instigator:'Pawn_1',causer:'Weapon_1',causeConfirmed:false}]);
    assert.equal(report[1].firstFloor.attackAndBlockVerified,false);
    assert.equal(report[2].firstFloor,null);
    const summary = skillEvidenceLines(report).join('\n');
    assert.match(summary,/第 1 局　中转技能/);
    assert.match(summary,/第 2 局　首层技能.*生命减少记录 1 条/);
    assert.match(summary,/同帧效果 1 条，尚不能判定伤害来源/);
    assert.match(summary,/第 3 局　无技能归档/);
    assert.doesNotMatch(summary,/蓝圈|封单/);

    fs.writeFileSync(path.join(active,'crypt-transit-3744.sav'),Buffer.from('GVAS'));
    const combined = reviewSession(root).rounds.find(round=>round.matchId===second);
    assert.equal(combined.firstFloor.skillActions[0].stage,'captured');
    assert.match(combined.transitError,/GVAS/);

    fs.writeFileSync(path.join(active,archived),encodeSlot(['DNDSKILL3745.1',key,'7',digest,...rows]));
    assert.match(reviewSession(root).rounds.find(round=>round.round==='round-'+second).error,/round plan/);
});

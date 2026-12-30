'use strict';
const test=require('node:test'), assert=require('node:assert/strict'),path=require('node:path');
const world=[
    'Protection3745=PhysicalShield | time=1.25 | before=0 | after=10',
    'GroundLantern3745 | time=1.5 | burning=true | intensity=8 | visible=false',
    'SpiderWeb3745 | time=2 | stage=slow-start | slow=true',
    'MonsterWeb3745 | actor=web1 | touch=true | slow=true',
];
for(const [branch,mode] of [['3745','DND3744.3'],['3745-rglike-1','DND3744.RGL1']]){
    const from=f=>require(path.resolve(__dirname,'../../../../candidates',branch,f));
    const {select}=from('framework/server/Archive-Round3745.cjs');
    const {encodeSlot}=from('framework/layout/slot.cjs');
    const {summarize}=from('qa/whirlwind/review-whirlwind.cjs');
    const ctx={key:'52'.repeat(16),generation:4,digest:'c7'.repeat(32),start:100,end:450,
        entered:110,roundMode:branch==='3745'?'ordinary':'rglike'};
    const header=[ctx.key,String(ctx.generation),ctx.digest],plan='DNDRoundPlan3744.sav';
    const decision=(fields,rows=world,mtime=175,gate=mode)=>{
        const files=new Map([[plan,{bytes:encodeSlot([gate,...header]),mtime:143}],
            ['DNDFirstFloorSkill3745_'+ctx.key+'.sav',{bytes:encodeSlot(['DNDSKILL3745.1',...fields,...rows]),mtime}]]);
        return select(ctx,n=>files.get(n),e=>{throw Error(e)}).map(([n])=>n);
    };
    test(branch+' accepts only bounded, version and session-bound skill records',()=>{
        const kept=n=>n.includes('skill-trace-3745.sav');
        assert(kept(decision(header)));
        for(let i=0;i<header.length;i++){
            const fields=header.slice();fields[i]+='0';assert(!kept(decision(fields)));
        }
        assert(!kept(decision(header,[])));
        assert(!kept(decision(header,Array(513).fill('bad'))));
        assert(!kept(decision(header,world,80)));
        assert(!kept(decision(header,world,1499)));
        assert(!kept(decision(header,world,178,'another-mode')));
    });
    test(branch+' bounded native interactions and fast hits retain distinct samples',()=>{
        const hit=i=>'SkillHealth3745=damage | time=7 | before=90 | after=70 | pawn=Pkg.Hero | sample='+i+' | devImmune=false',
            fx=i=>'SkillHealth3745=coincident | time=7 | effect=Pkg.Hit | instigator=Pkg.Foe | causer=Pkg.Axe | sample='+i+' | hasHit=true | bone=Chest | component=Mesh | specHealth=-20';
        const result=summarize([...world,hit(1),fx(1),hit(2),fx(1),fx(2)]);
        assert.deepEqual(result.damage.map(h=>[h.sample,h.pawn]),[[1,'Hero'],[2,'Hero']]);
        assert.deepEqual(result.concurrentEffects.map(e=>[e.sample,e.damageSequence,e.causeConfirmed,e.bone]),[[1,4,false,'Chest'],[2,6,false,'Chest']]);
        assert.equal(result.world.length,4);
        assert.equal(result.world[0].fields.after,'10');
        assert(!result.attackAndBlockVerified);
    });
}
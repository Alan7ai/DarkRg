'use strict';
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const assert=require('node:assert/strict'), test=require('node:test');
const {inspect,kit,review}=require('./review-world.cjs');
for(const [branch,mode] of [['3745','DND3744.3'],['3745-rglike-1','DND3744.RGL1']]){
  const tools=kit(branch);
  test(branch+' separates three drinks, identity logs and unrelated rounds',t=>{
    const d=fs.mkdtempDisposableSync(path.join(os.tmpdir(),'dnd-world-'));
    t.after(()=>d.remove());
    const put=(file,rows)=>fs.writeFileSync(path.join(d.path,file),tools.encodeSlot(rows));
    const key='ba'.repeat(16), gen='3', digest='bc'.repeat(32), header=[key,gen,digest];
    put('DNDRoundPlan3744.sav',[mode,...header]);
    const drinks=['Id.Item.ProtectionPotion','Id.Item.MagicProtectionPotion','Id.Item.HealingPotion'];
    const rows=drinks.map((id,i)=>'Protection3745=DrinkSuccess | time='+(i+1)+' | instigatorTags='+id);
    rows.push('Protection3745=MaxPhysicalShield | time=1.02 | before=0 | after=12',
      'Protection3745=PhysicalShield | time=1.03 | before=0 | after=12');
    const events=['GroundLantern3745 | component=Fixture.Light | burning=true | intensity=40',
      'SpiderWeb3745 | stage=prime | slow=false','MonsterWeb3745 | touch=true | move=false | immune=true'];
    if(mode==='DND3744.RGL1')rows.push(...events.map((r,i)=>r+' | time='+(i+4)));
    put('skill-trace-3745.sav',['DNDSKILL3745.1',...header,...rows]);
    const log=events.map((event,i)=>event+' | match='+key+' | generation=3 | worldSeconds='+(i+4));
    log.push(events[0]+' | match='+key+' | generation=1',events[1]+' | match=invalid | generation=3');
    put('actor-identity-3-'+key+'.sav',log);
    put('actor-identity-2-'+key+'.sav',log);
    const result=inspect(d.path,tools);
    assert.equal(result.sources.ignoredMismatchedIdentity,mode==='DND3744.3'?2:0);
    assert.equal(result.sources.actors,mode==='DND3744.3');
    assert.deepEqual(result.drinks.map(d=>d.item),drinks);
    assert.deepEqual(result.timeline.map(r=>r.at),[1,1.02,1.03,2,3,4,5,6]);
    assert.equal(result.timeline.at(-1).immune,'true');
    assert.equal(result.timeline.at(-2).stage,'prime');
    assert.equal(result.clientVisualsVerified,false);
    put('skill-trace-3745.sav',['DNDSKILL3745.1',key,gen,'a'.repeat(64),...rows]);
    assert.throws(()=>inspect(d.path,tools),/does not match/);
  });
  test(branch+' rejects arbitrary session paths',()=>{
    assert.throws(()=>review(branch,'../runs'));
    assert.throws(()=>kit(branch+'/../../'));
  });
}

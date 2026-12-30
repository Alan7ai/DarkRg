'use strict';

const fs=require('node:fs');
const path=require('node:path');
const os=require('node:os');
const assert=require('node:assert/strict');
const test=require('node:test');
const {createHash}=require('node:crypto');
const {format,buildDeck,readDeck,deckEvents,gearEvents,count,width,originFor,stageNonce,prepareRoguelikeSlot}=require('./plan.cjs');
const {decodeSlot,encodeSlot,publishSlot}=require('../../framework/layout/slot.cjs');
const {drawTraits,getTrait}=require('../traits/catalog.cjs');
const {drawItemHand}=require('../gear_pool/offers.cjs');
const {items:gearItems}=require('../gear_pool/catalog.json');
const {candidatesFor}=require('../gear_pool/consumables.cjs');
const nativeRooms=require('../rooms/rooms.json').floors;

function identity(matchId,generation) {
    return {matchKey:createHash('sha256').update(matchId).digest('hex').slice(0,32),
        planDigest:'c'.repeat(64),generation};
}
function prepare(t) {
    const profile=fs.realpathSync.native(fs.mkdtempSync(path.join(os.tmpdir(),'dnd-single-room-test-')));
    t.after(()=> {
        assert.equal(path.dirname(profile),fs.realpathSync.native(os.tmpdir()));
        assert.match(path.basename(profile),/^dnd-single-room-test-/);
        fs.rmSync(profile,{recursive:true,force:true});
    });
    const who=identity('test-match',4);
    const rows=['DND3744.3',who.matchKey,'4',who.planDigest,...Array(51).fill('0'),'door'];
    publishSlot(profile,rows);
    fs.writeFileSync(path.join(profile,'scene-plan-4.json'),JSON.stringify({sha256:who.planDigest,seed:'34'}));
    const publication={plan:{matchKey:who.matchKey,generation:4,seed:'34'}};
    const value={matchId:'test-match',roundMode:'rglike',sourceGeneration:4,rglike:{version:1,runId:'this-run'}};
    const allocated=deck=>({...who,version:3,deckDigest:deck.deckDigest,
        items:deck.stages.slice(0,14).flatMap(s=>[...s.rewards,...s.rerolls].map((item,card)=>({
            stage:s.index,stageNonce:s.nonce,card:card+1,itemId:item.id,
            uid:String(3000000000+s.index*18+card),wire44Hex:'1234'
        })))});
    return {profile,rows,publication,value,who,run:(prepareGear=allocated)=>prepareRoguelikeSlot(profile,publication,value,{slotDirectory:profile,prepareGear}),
        read:(filename='DNDRoundPlan3744.sav')=>decodeSlot(fs.readFileSync(path.join(profile,filename)))};
}

test('a frozen tier survives publication, keeps room and trait choices, and binds all fifteen floors',t=>{
    const f=prepare(t);
    const args={seed:f.publication.plan.seed,identity:f.who};
    const original=buildDeck(args);
    assert.deepEqual(deckEvents(buildDeck({...args,tier:1})),deckEvents(original));
    const digests=new Set([original.deckDigest]);
    for(const tier of [2,3]) {
        f.value.rglike.tier=tier;
        const txn=f.run();
        f.value.rglike.tier=1;
        txn.commit();
        const rows=f.read(format.name+'.sav');
        const deck=readDeck(rows);
        digests.add(deck.deckDigest);
        assert.equal(deck.tier,tier);
        assert.deepEqual(deck,buildDeck({...args,tier}));
        const roomPlan=({tier,rewards,rerolls,...rest})=>rest;
        assert.deepEqual(deck.stages.map(roomPlan),original.stages.map(roomPlan));
        assert.notDeepEqual(deck.stages[0].rewards,original.stages[0].rewards);
        assert.deepEqual(deck.stages[13].rewards,original.stages[13].rewards);
        for(const [i,stage] of deck.stages.entries()) {
            const offset=format.header.length+i*width+format.stage.indexOf('floor');
            assert.equal(rows[offset],stage.floor+':T'+tier);
            assert.throws(()=>readDeck(rows.with(offset,stage.floor)),/Mixed RGL tiers/);
        }
        assert.throws(()=>readDeck(rows.map(s=>s.replace(/:T[23]$/,''))),/Corrupt/);
        txn.rollback();
    }
    assert.equal(digests.size,3);
    for(const tier of [null,0,4,'2',false]) assert.throws(()=>buildDeck({...args,tier}),/Invalid RGL tier/);
});

test('stage five deals either boss arena in the third slot and stage fifteen pads the unused slots',()=>{
    const totals=new Map(nativeRooms.ruins.boss.map(room=>[room.id,0]));
    assert.equal(totals.size,2);
    for(let n=0;n<2048;n++){
        const args={seed:'rgl-boss-room-'+n,identity:identity('arena-'+n,n+1)};
        const deck=buildDeck(args);
        const floor=deck.stages[4];
        const room=floor.rooms[2];
        assert(totals.has(room.id));
        totals.set(room.id,totals.get(room.id)+1);
        if(n<16){
            const retried=buildDeck(args);
            assert.deepEqual(retried.stages[4],floor);
            const rows=deckEvents(deck);
            assert.deepEqual(readDeck(decodeSlot(encodeSlot(rows))).stages[4],floor);
            const firstChoice=6+4*width+7;
            const thirdChoice=firstChoice+2*format.room.length;
            const reordered=rows.slice();
            reordered.splice(firstChoice,format.room.length,...rows.slice(thirdChoice,thirdChoice+format.room.length));
            reordered.splice(thirdChoice,format.room.length,...rows.slice(firstChoice,firstChoice+format.room.length));
            assert.throws(()=>readDeck(reordered),/third room choice/);
            const extra=rows.slice();
            extra[6+14*width+7+format.room.length]=room.id;
            assert.throws(()=>readDeck(extra),/Extra boss room data/);
        }
    }
    for(const count of totals.values())assert(Math.abs(count-1024)<=110,'Unbalanced room distribution '+JSON.stringify([...totals]));
});

test('fifteen stages respect floors, single-room contracts, actual bosses, three paths and reward capacities',()=>{
    const samples=new Set(),gear=new Set(),traits=new Set();
    for (let n=0;n<128;n++) {
        const who=identity('run-'+n,n+1);
        const data=buildDeck({seed:String(n),identity:who});
        const rows=deckEvents(data);
        assert.equal(rows.length,count);
        const result=readDeck(decodeSlot(encodeSlot(rows)));
        assert.deepEqual(result,data);
        samples.add(result.stages[0].rooms.map(o=>o.id).join());
        const unique=new Set(),caps=new Map();
        const checkTrait=id=>{
            const trait=getTrait(id);
            assert(trait);
            traits.add(id);
            caps.set(id,(caps.get(id)??0)+1);
            assert(caps.get(id)<=trait.maxPicks);
        };
        for (const stage of result.stages) {
            const {index,kind,floor,nonce,rooms,rewards,rerolls}=stage;
            assert.equal(floor,['ruins','crypt','inferno'][Math.floor((index-1)/5)]);
            assert.equal(kind,index===15?'boss':index%5===0?'choice':'normal');
            assert.equal(nonce,stageNonce(who,index));
            assert.equal(rooms.length,kind==='boss'?1:3);
            for(const [slot,room] of rooms.entries()) {
                const boss=kind==='boss' || (kind==='choice' && slot===2);
                const actual=nativeRooms[floor][boss?'boss':'normal'].find(c=>c.id===room.id);
                assert(actual);
                assert.equal(actual.layers.D,room.pathD);
                if (kind!=='boss') {
                    assert(room.boon);
                    checkTrait(room.boon);
                    assert.equal(getTrait(room.boon).description,room.boonText);
                    assert.equal(getTrait(room.boon).label,room.boonLabel);
                } else assert(!room.boon);
                if (kind==='normal') {
                    assert(!unique.has(room.id));
                    unique.add(room.id);
                }
            }
            if (kind!=='boss') assert.equal(new Set(rooms.map(c=>getTrait(c.boon).buildId)).size,3);
            if (kind==='choice') {
                const earlier=result.stages.slice(index-5,index-2).flatMap(card=>card.rooms.map(room=>room.id));
                assert(rooms.slice(0,2).every(room=>earlier.includes(room.id)));
            }
            if(index===15) assert.deepEqual([rewards,rerolls],[[],[]]);
            else {
                assert.equal(rewards.length,3);
                assert.equal(rerolls.length,15);
                const cards=[...rewards,...rerolls];
                assert.equal(new Set(cards.map(c=>gearItems[c.id].family)).size,18);
                for (const item of cards) {
                    assert.equal(item.kind,'gear');
                    assert.match(item.id,/^DesignDataItem:Id_Item_/);
                    gear.add(item.id);
                }
            }
        }
        assert.equal(unique.size,36);
    }
    assert(samples.size>80 && gear.size>75 && traits.size>=9);
});

test('a saved v2 hand with consumables can be read and is rejected for new publication',()=>{
    const deck=buildDeck({seed:'legacy rewards',identity:identity('legacy',1)});
    deck.magic='DNDRGL3745.2';
    for (const stage of deck.stages) {
        stage.rerolls=stage.rerolls.slice(0,3);
        if (stage.kind==='choice') {
            stage.kind='boss';
            stage.rooms=[{...stage.rooms[2],boon:'',boonLabel:'',boonText:''}];
        }
    }
    const {rewards,rerolls}=deck.stages[0];
    const [original,replacement]=candidatesFor([2]);
    rewards[1]={...original.card};
    rerolls[1]={...replacement.card};
    deck.deckDigest=createHash('sha256').update(JSON.stringify(deck.stages)).digest('hex');
    const fields=(keys,record)=>keys.map(key=>String(record[key]));
    const empty=(length)=>Array(length).fill('');
    const rows=fields(format.header,{...deck,stages:deck.stages.length});
    for (const stage of deck.stages) {
        rows.push(...fields(format.stage,stage));
        rows.push(...stage.rooms.flatMap(room=>fields(format.room,room)));
        rows.push(...empty((3-stage.rooms.length)*format.room.length));
        rows.push(...[...stage.rewards,...stage.rerolls].flatMap(card=>fields(format.reward,card)));
        if (stage.index===15) rows.push(...empty(6*format.reward.length));
    }
    assert.deepEqual(readDeck(decodeSlot(encodeSlot(rows))),deck);
    assert.throws(()=>deckEvents(deck),/deck format/);
    assert.throws(()=>gearEvents(deck,null),/reward reservation/);
    assert.throws(()=>readDeck([format.magic,...rows.slice(1)]),/deck size/);
});

test('v3 saves retain a previously dealt hand after the reward rules change',()=>{
    const seed='rglike-continuity';
    const deck=buildDeck({seed,identity:identity('previous-rewards',1)});
    const oldRoundNames=[
        ['Gjermundbu','ReinforcedGloves','WarMaul'],
        ['HeavyLeatherLeggings','NorthernFullTunic','BattleAxe'],
        ['LightfootBoots','GrandBrigandine','FellingAxe'],
        ['DarkleafBoots','PaddedLeggings','DoubleAxe'],
        ['VikingHelm','LooseTrousers','VikingSword'],
        ['ScaledArmor','HeavyBoots','Bardiche'],
    ];
    const builds=['重击','重击','重击','坚守','重击','重击','疾攻','坚守','重击','疾攻','重击','重击','坚守','疾攻','疾攻','坚守','坚守','重击'];
    const previous=oldRoundNames.flat().map((family,index)=>{
        const id=`DesignDataItem:Id_Item_${family}_2001`;
        const {nameZh,cardDetail}=gearItems[id];
        const [caption,...attributes]=cardDetail.split('　');
        return {kind:'gear',id,label:nameZh,detail:`${caption}　${attributes.join('\n')}`,build:builds[index]};
    });
    assert.notDeepEqual(deck.stages[0].rewards,previous.slice(0,3));
    deck.stages[0].rewards=previous.slice(0,3);
    deck.stages[0].rerolls=previous.slice(3);
    deck.deckDigest=createHash('sha256').update(JSON.stringify(deck.stages)).digest('hex');
    assert.deepEqual(readDeck(decodeSlot(encodeSlot(deckEvents(deck)))),deck);
});

test('milestone choices prioritize newly available normal rooms when a floor has fourteen',()=>{
    const ruins=nativeRooms.ruins;
    const normal=[...ruins.normal,...ruins.normal.slice(0,2).map(room=>({...room,id:room.id+'_extra'}))];
    const floors={...nativeRooms,ruins:{...ruins,normal}};
    const deck=buildDeck({seed:'fourteen rooms',identity:identity('new-room-pool',1)},{floors,drawTraits,drawItemHand});
    const rooms=deck.stages.slice(0,5).flatMap(stage=>stage.rooms).slice(0,14);
    assert.equal(new Set(rooms.map(room=>room.id)).size,14);
});

test('all rotations of the same seed keep offers, but never reuse a session nonce',()=>{
    const a=buildDeck({seed:'88',identity:identity('a',1)});
    const b=buildDeck({seed:'88',identity:identity('b',1)});
    const c=buildDeck({seed:'88',identity:identity('a',2)});
    for(const [i,s] of a.stages.entries()){
        assert.deepEqual(s.rooms,b.stages[i].rooms);
        assert.deepEqual(s.rewards,c.stages[i].rewards);
        assert.deepEqual(s.rerolls,c.stages[i].rerolls);
        assert.notEqual(s.nonce,b.stages[i].nonce);
        assert.notEqual(s.nonce,c.stages[i].nonce);
    }
    const changed=deckEvents(a);
    changed[22]='mutated';
    assert.throws(()=>readDeck(changed),/offer list/);
    assert.throws(()=>readDeck(changed.slice(0,-5)),/deck size/);
});

test('fifteen unique origins stay inside existing Recast and far from the previous room',()=>{
    const seen=new Set();
    let prev;
    for(let i=1;i<=15;i++) {
        const {originX,originY}=originFor(i);
        const pos=[+originX,+originY];
        assert.equal(Math.max(...pos.map(Math.abs)),6400);
        assert(pos.every(c=>Math.abs(c)+1680<10000 && c%3200===0));
        if (prev) assert(Math.hypot(pos[0]-prev[0],pos[1]-prev[1])>13000);
        seen.add(pos.join());
        prev=pos;
    }
    assert.equal(seen.size,15);
});

test('entry gate is written last and rolls back together with the isolated deck',t=>{
    const {run,rows,read,profile,who}=prepare(t);
    const old=['stale marker'];
    publishSlot(profile,old,'DNDRglPlan3745.sav');
    const staged=run();
    const {deckMagic,deckDigest,...mapIdentity}=staged.identity;
    assert.deepEqual(mapIdentity,who);
    assert.equal(deckMagic,format.magic);
    assert.match(deckDigest,/^[a-f0-9]{64}$/);
    assert.deepEqual(read(),rows);
    staged.commit();
    staged.commit();
    assert.deepEqual(read(),['DND3744.RGL1',...rows.slice(1)]);
    const published=readDeck(read('DNDRglPlan3745.sav'));
    assert.equal(published.matchKey,who.matchKey);
    assert.equal(published.deckDigest,deckDigest);
    const gear=read('DNDRglGear3745.sav');
    assert.deepEqual([gear[0],gear[5],gear.length],['DND3745.RglGear.Plan.3','252',1518]);
    staged.rollback();
    staged.rollback();
    assert.deepEqual(read(),rows);
    assert.deepEqual(read('DNDRglPlan3745.sav'),old);
    assert.equal(fs.existsSync(path.join(profile,'DNDRglGear3745.sav')),false);
    assert.throws(()=>staged.commit());
});

test('malformed entry, different round or advancing publisher cannot convert a normal game',t=>{
    const {profile,read,value,rows,run}=prepare(t);
    assert.throws(()=>run(()=>({})),/reservation/);
    const staged=run();
    value.sourceGeneration=3;
    assert.throws(run);
    value.sourceGeneration=4;
    value.roundMode='normal';
    assert.throws(run);
    value.roundMode='rglike';
    value.matchId='another-character';
    assert.throws(run);
    assert.deepEqual(read(),rows);
    const later=['DND3744.3','2'.repeat(32),'5','a'.repeat(64)];
    publishSlot(profile,later);
    assert.throws(()=>staged.commit(),/Map changed/);
    assert.deepEqual(read(),later);
    assert.equal(fs.existsSync(path.join(profile,'DNDRglPlan3745.sav')),false);
});

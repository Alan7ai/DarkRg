'use strict';

// The gameplay manager can read a native SaveGame before the first menu.  All
// offers are prepared once, so retries, a full bag or a late stream callback
// cannot reroll rewards.  This module never modifies a character or starts UE.
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const format = require('./format.json');
const {decodeSlot,stageSlot} = require('../../framework/layout/slot.cjs');

const PROFILE = path.resolve(__dirname,'../../runtime/lower-floor-3744/client-profile/Saved/SaveGames');
const MAIN = 'DNDRoundPlan3744.sav';
const FLOORS = ['ruins','crypt','inferno'];
const LABELS = ['废墟','遗忘城堡','炼狱'];
const hex = fields => createHash('sha256').update(JSON.stringify(fields)).digest('hex');
const handSize = format.slots*format.rewardBanks;
// Two Unique helmets carry six native rows plus five additional affixes.
// Matches the bounded row storage in ue_gear/GearMailbox.hpp.
const maxRewardWireBytes = 1024;
const width = format.stage.length + format.slots*format.room.length + handSize*format.reward.length;
const count = format.header.length + width*format.stages;
const legacyMagic = 'DNDRGL3745.2';
const legacyRerolls = format.slots;
const legacyCount = count - (handSize - format.slots - legacyRerolls)*format.reward.length*format.stages;
const parse = name => JSON.parse(fs.readFileSync(name,'utf8').replace(/^\uFEFF/,''));

function ordered(pool, key) {
    return pool.map((card,index)=>({card,draw:hex([key,index,card.id])}))
        .sort((a,b)=>a.draw<b.draw?-1:a.draw>b.draw?1:0).map(c=>c.card);
}
function text(value,mayBeEmpty=false) {
    assert(typeof value==='string' && (mayBeEmpty || value.trim().length) &&
        value.isWellFormed() && !value.includes('\0') && value.length<=1024,'Malformed card field');
    return value;
}
function stageNonce(identity,stage) {
    assert(Number.isInteger(stage) && stage>0 && stage<=format.stages);
    return hex(['RGL1',identity.matchKey,identity.generation,identity.planDigest,stage]).slice(0,32);
}
function checkIdentity(key) {
    assert(/^[a-f0-9]{32}$/.test(key.matchKey) && /^[a-f0-9]{64}$/.test(key.planDigest) &&
        Number.isSafeInteger(key.generation) && key.generation>0,'Incomplete map identity');
}
// Fifteen non-reused centers inside the existing dynamic Recast volume.
// Consecutive rooms are at opposite ends of the perimeter. Never claim the
// native tutorial entry cell or attach a second room while retiring a stream.
function originFor(index) {
    assert(Number.isInteger(index) && index>=1 && index<=15);
    const i=((index-1)*7)%16;
    const along=(i%4-2)*3200;
    const [x,y]=[ [along,-6400],[6400,along],[-along,6400],[-6400,-along] ][Math.floor(i/4)];
    return {originX:String(x),originY:String(y)};
}
function roomCard(room,trait) {
    const {layers,spawnCandidates,encounter} = room;
    assert(room.size[0]===1 && room.size[1]===1 && room.footprint.length===1,'Multi-block room');
    const names = {A:[],D:[],S:[]};
    let point;
    for (const row of spawnCandidates) {
        if (row.kind==='playerStart') {
            assert(names[row.layer] && /^DCPlayerStart_\d+$/i.test(row.objectName),'Unrecognized room spawn');
            names[row.layer].push(row.objectName);
        } else if (row.kind==='observedFloor') {
            assert(!point && row.location?.length===3 && row.location.every(Number.isFinite),'Invalid floor candidate');
            point=row.location;
        } else throw Error('Unsupported spawn location');
    }
    assert(point || Object.values(names).some(arr=>arr.length),'No landing point in '+room.id);
    for (const role of ['A','D','S']) {
        assert(/^\/Game\/DungeonCrawler\/Maps\/Dungeon\/Modules\/[a-zA-Z0-9_/-]+$/.test(layers[role]),
            'Unknown native room asset '+layers[role]);
    }
    const boss=encounter.kind==='boss';
    assert(encounter.monsterSpawners?.length>0,'Invalid encounter '+room.id);
    const known=require('../rooms/preview/room-previews.json').rooms[room.id];
    const detail=text(known?.hint || (boss ? '击败首领' : '清剿至少 70% 的怪物'));
    const [x,y,z]=point??[0,0,0];
    return {id:text(room.id),label:text(room.label),detail,
        pathA:layers.A,pathD:layers.D,pathS:layers.S,pathNav:layers.Nav??'',
        namesA:names.A.join('|'),namesD:names.D.join('|'),namesS:names.S.join('|'),
        usePoint:point?'1':'0',x:String(x),y:String(y),z:String(z),
        boon:trait?text(trait.id):'',boonLabel:trait?text(trait.label):'',boonText:trait?text(trait.description):''};
}
function encounterKind(index,legacy=false) {
    if (index===format.stages) return 'boss';
    return index%5===0 ? (legacy?'boss':'choice') : 'normal';
}
function checkEncounter(stage,{legacy=false}={}) {
    const kind=encounterKind(stage.index,legacy);
    const boss=kind==='boss';
    assert.equal(stage.kind,kind,'Wrong stage kind');
    assert.equal(stage.floor,FLOORS[Math.floor((stage.index-1)/5)],'Wrong stage floor');
    assert.equal(stage.rooms.length,boss?1:3,'Wrong encounter room count');
    assert(stage.rooms.every(card=>card.id));
    if (boss) {
        const [room]=stage.rooms;
        assert(!room.boon && !room.boonLabel && !room.boonText,'Boss stages have no map enhancement');
    } else {
        const {getTrait}=require('../traits/catalog.cjs');
        assert.equal(new Set(stage.rooms.map(card=>card.id)).size,3,'Room choices must be distinct');
        const builds=stage.rooms.map(card=>{
            const trait=getTrait(card.boon);
            assert(trait && trait.minStage<=stage.index && trait.label===card.boonLabel &&
                trait.description===card.boonText,'Invalid map enhancement');
            return trait.buildId;
        });
        assert.equal(new Set(builds).size,3,'Each map must have a different build');
    }
    if (!legacy) {
        const nativeFloor=require('../rooms/rooms.json').floors[stage.floor];
        const bossIds=new Set(nativeFloor.boss.map(room=>room.id));
        assert.deepEqual(stage.rooms.map(card=>bossIds.has(card.id)),
            boss?[true]:[false,false,kind==='choice'],'Invalid terminal boss arena or third room choice');
    }
    const terminal=stage.index===format.stages;
    const offerCount=terminal?0:format.slots;
    const replacementCount=terminal?0:legacy?legacyRerolls:handSize-format.slots;
    assert.equal(stage.rewards.length,offerCount,'Invalid offer count');
    assert.equal(stage.rerolls.length,replacementCount,'Invalid replacement count');
    const items=[...stage.rewards,...stage.rerolls];
    const {items:catalogItems}=require('../gear_pool/catalog.json');
    const {isAllowedItem}=require('../gear_pool/offers.cjs');
    for(const card of items) {
        assert(card && (legacy || card.kind==='gear'),'New reward hands require equipment');
        assert(isAllowedItem(card.kind,card.id),'Unrecognized item');
        text(card.label); text(card.detail); text(card.build,true);
    }
    const itemKeys=items.map(card=>legacy?card.id:catalogItems[card.id].family);
    assert.equal(new Set(itemKeys).size,items.length,'Repeated item family in a reward hand');
}
function sources() {
    const {drawItemHand}=require('../gear_pool/offers.cjs');
    const {drawTraits}=require('../traits/catalog.cjs');
    return {floors:require('../rooms/rooms.json').floors,drawItemHand,drawTraits};
}
// Keep all native room and reward offsets, and the original T1 digest.
// StageGrade3745 reads the qualified floor before any room streams in.
function checkTier(tier) {
    assert([1,2,3].includes(tier),'Invalid RGL tier');
    return tier;
}
function buildDeck({seed,identity,tier=1},data=sources()) {
    checkTier(tier);
    checkIdentity(identity);
    text(seed);
    const stages=[];
    for (let f=0;f<3;f++) {
        const floor=FLOORS[f];
        const {normal,boss}=data.floors[floor];
        assert(normal.length>=12 && boss.length>=1,'Missing native rooms: '+floor);
        if (floor==='ruins') assert.equal(boss.length,2,'The first floor has exactly two boss rooms');
        assert(new Set([...normal,...boss].map(r=>r.id)).size===normal.length+boss.length);
        assert([...normal,...boss].every(r=>r.floor===floor));
        const pool=ordered(normal,[seed,'normal',floor]);
        for (let n=0;n<5;n++) {
            const index=f*5+n+1;
            const kind=encounterKind(index);
            let rooms;
            if (kind==='boss') {
                rooms=[roomCard(ordered(boss,[seed,'boss',floor])[0])];
            } else {
                const enhancements=data.drawTraits({seed,stage:index,count:3});
                assert.equal(enhancements.length,3);
                let choices=pool.slice(n*3,n*3+3);
                if (kind==='choice') {
                    // Fill with unused rooms first. When the floor has only twelve,
                    // reuse from its first three hands to avoid repeating stage four.
                    const fresh=choices.slice(0,2);
                    const recycled=ordered(pool.slice(0,9),[seed,'choice-normal',floor]).slice(0,2-fresh.length);
                    const [arena]=ordered(boss,[seed,'boss',floor]);
                    choices=[...fresh,...recycled,arena];
                }
                rooms=choices.map((room,i)=>roomCard(room,enhancements[i]));
            }
            const {rewards,rerolls}=data.drawItemHand({seed,stage:index,tier});
            const stage={nonce:stageNonce(identity,index),index,floor,kind,
                title:LABELS[f]+' · '+index+'/15'+(kind==='boss'?' · 首领':''),...originFor(index),rooms,rewards,rerolls};
            if(tier!==1) stage.tier=tier;
            checkEncounter(stage);
            stages.push(stage);
        }
    }
    const deckDigest=hex(stages);
    return {magic:format.magic,...identity,tier,deckDigest,stages};
}
function deckEvents(deck) {
    checkIdentity(deck);
    assert(deck.magic===format.magic && deck.stages.length===format.stages && hex(deck.stages)===deck.deckDigest,
        'Invalid deck format or digest');
    const tier=checkTier(deck.tier===undefined?1:deck.tier);
    const events=[];
    const append=(fields,record)=>fields.forEach(k=>{
        const value=record[k];
        assert(typeof value==='number' || typeof value==='string','Missing plan field '+k);
        events.push(text(String(value),true));
    });
    append(format.header,{...deck,stages:deck.stages.length});
    for (const [position,stage] of deck.stages.entries()) {
        assert(stage.index===position+1 && stage.nonce===stageNonce(deck,stage.index),'Invalid stage binding');
        checkEncounter(stage);
        assert.equal(stage.tier,tier===1?undefined:tier,'Mixed RGL tiers');
        append(format.stage,tier===1?stage:{...stage,floor:stage.floor+':T'+tier});
        stage.rooms.forEach(card=>append(format.room,card));
        // Keep native reward offsets stable. A boss has one real room. Its
        // two spare wire slots are empty, never two copies of that room.
        if(stage.kind==='boss') events.push(...Array(2*format.room.length).fill(''));
        for (const batch of [stage.rewards,stage.rerolls]) batch.forEach(card=>append(format.reward,card));
        if (stage.index===format.stages) events.push(...Array(handSize*format.reward.length).fill(''));
    }
    assert.equal(events.length,count);
    return events;
}
function readDeck(events) {
    assert(Array.isArray(events),'Unexpected deck size');
    const legacy=events[0]===legacyMagic;
    assert(events.length===(legacy?legacyCount:count),'Unexpected deck size');
    let offset=0;
    const read=fields=>Object.fromEntries(fields.map(key=>[key,text(events[offset++],true)]));
    const deck=read(format.header);
    assert(deck.magic===(legacy?legacyMagic:format.magic) && deck.stages===String(format.stages),'Unknown deck format');
    deck.generation=Number(deck.generation);
    checkIdentity(deck);
    deck.stages=[];
    for (let index=1;index<=format.stages;index++) {
        const record=read(format.stage);
        const suffix=!legacy && /:T([23])$/.exec(record.floor);
        const tier=suffix?Number(suffix[1]):1;
        if(index===1) deck.tier=tier;
        assert.equal(deck.tier,tier,'Mixed RGL tiers');
        if(suffix) record.floor=record.floor.slice(0,-suffix[0].length);
        assert(record.index===String(index) && record.nonce===stageNonce(deck,index),'Invalid stage binding');
        record.index=index;
        const boss=encounterKind(index,legacy)==='boss';
        record.rooms=Array.from({length:boss?1:format.slots},()=>read(format.room));
        if(boss){
            const padding=events.slice(offset,offset+2*format.room.length);
            assert(padding.length===2*format.room.length&&padding.every(v=>v===''),'Extra boss room data');
            offset+=padding.length;
        }
        record.rewards=Array.from({length:format.slots},()=>read(format.reward));
        record.rerolls=Array.from({length:legacy?legacyRerolls:handSize-format.slots},()=>read(format.reward));
        if (index===format.stages) {
            assert([...record.rewards,...record.rerolls].every(r=>Object.values(r).every(v=>!v)),'Terminal rewards are forbidden');
            record.rewards=[];
            record.rerolls=[];
        }
        if(tier!==1) record.tier=tier;
        checkEncounter(record,{legacy});
        deck.stages.push(record);
    }
    assert.equal(hex(deck.stages),deck.deckDigest,'Corrupt or incomplete offer list');
    return deck;
}
function gearEvents(deck,prepared) {
    checkIdentity(deck);
    const total=(format.stages-1)*handSize;
    assert(deck.magic===format.magic && prepared?.version===format.version && prepared.matchKey===deck.matchKey &&
        prepared.generation===deck.generation && prepared.planDigest===deck.planDigest &&
        prepared.deckDigest===deck.deckDigest && Array.isArray(prepared.items) &&
        prepared.items.length===total,'No matching reward reservation');
    const rows=['DND3745.RglGear.Plan.'+format.version,deck.matchKey,String(deck.generation),deck.planDigest,
        deck.deckDigest,String(total)];
    const ids=new Set();
    for (const [index,row] of prepared.items.entries()) {
        const stage=deck.stages[Math.floor(index/handSize)];
        assert(row.stage===stage.index && row.stageNonce===stage.nonce &&
            row.card===index%handSize+1,'Reward stage mismatch');
        const card=[...stage.rewards,...stage.rerolls][row.card-1];
        assert(card.kind==='gear' && card.id===row.itemId,'Reward item mismatch');
        assert(typeof row.uid==='string' && /^[1-9][0-9]{0,18}$/.test(row.uid) &&
            BigInt(row.uid)>0x7fffffffn && BigInt(row.uid)<=0x7fffffffffffffffn && !ids.has(row.uid),
        'Duplicate or invalid equipment id');
        assert(typeof row.wire44Hex==='string' && row.wire44Hex.length<=2*maxRewardWireBytes &&
            /^(?:[0-9a-f]{2})+$/.test(row.wire44Hex),'Malformed serialized reward');
        ids.add(row.uid);
        rows.push(String(row.stage),row.stageNonce,String(row.card),row.uid,row.itemId,row.wire44Hex);
    }
    return rows;
}
function prepareRoguelikeSlot(directory,publication,value,options={}) {
    const {plan}=publication;
    assert(value.roundMode==='rglike' && [1, 2].includes(value.rglike?.version) && value.rglike?.runId,'No active RGL loadout');
    assert.equal(value.sourceGeneration,plan.generation);
    const scene=parse(path.join(directory,'scene-plan-'+value.sourceGeneration+'.json'));
    const identity={matchKey:plan.matchKey,generation:plan.generation,planDigest:scene.sha256};
    checkIdentity(identity);
    assert.equal(plan.seed,scene.seed);
    assert.equal(createHash('sha256').update(value.matchId).digest('hex').slice(0,32),identity.matchKey);
    const profile=options.slotDirectory??PROFILE;
    const original=decodeSlot(fs.readFileSync(path.join(profile,MAIN)));
    assert.deepEqual(original.slice(0,4),['DND3744.3',identity.matchKey,String(identity.generation),identity.planDigest]);
    const deck=buildDeck({seed:String(plan.seed),identity,tier:value.rglike.tier},options.data);
    const events=deckEvents(deck);
    assert.equal(typeof options.prepareGear,'function','Missing local equipment allocator');
    const gear=gearEvents(deck,options.prepareGear(deck));
    // Both writes take part in the existing publishPlan transaction. Only the
    // main header enables the alternate manager, and it is always written last.
    const rollbackStack=[];
    let state='pending';
    function rollback() {
        if(state==='reverted') return;
        while(rollbackStack.length) rollbackStack.pop()();
        state='reverted';
    }
    return {identity:{...identity,deckMagic:deck.magic,deckDigest:deck.deckDigest},rollback,commit(){
        if(state==='committed') return;
        assert.equal(state,'pending');
        try {
            assert.deepEqual(decodeSlot(fs.readFileSync(path.join(profile,MAIN))),original,'Map changed while preparing RGL');
            rollbackStack.push(stageSlot(profile,gear,'DNDRglGear3745.sav'));
            rollbackStack.push(stageSlot(profile,events,format.name+'.sav'));
            rollbackStack.push(stageSlot(profile,[format.mode,...original.slice(1)],MAIN));
            state='committed';
        } catch (error) {
            rollback();
            throw error;
        }
    }};
}
module.exports={format,width,count,maxRewardWireBytes,buildDeck,deckEvents,readDeck,gearEvents,stageNonce,originFor,prepareRoguelikeSlot};

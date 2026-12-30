'use strict';
const assert = require('node:assert/strict');
const {test} = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const {initializationPlan} = require('../../runtime/lower-floor-3744/backend/src/app/character-defaults.cjs');
const {selectedPreparations, attachPreparations} = require('../../runtime/lower-floor-3744/backend/src/app/class-preparations.cjs');
const {record} = require('../../runtime/lower-floor-3744/backend/src/app/tutorial-live-input.cjs');
const original = require('../../backend/src/app/tutorial-live-input.cjs');
const offset = 64 + 608 + 0x8390;
const jobs = ['Bard','Fighter','Sorcerer','Ranger','Druid','Cleric','Warlock','Rogue','Wizard','Barbarian'];
const key = 'DesignDataPlayerCharacter:Id_PlayerCharacter_';

function create(job, change) {
    const role = initializationPlan(key + job);
    if (change) change(role);
    const p = {accountId:'local', characterId:'role-' + job, classId:role.classId, nickname:job,
        gender:job==='Rogue' ? 2 : 1, matchId:'fixture-' + job, level:role.level,
        characterRevision:0, equipmentRevision:1, wire44Hex:'ab'.repeat(32768),
        items:role.items, equips:role.equips, ...selectedPreparations(role.classId,role)};
    const bytes = record(p,123n,1);
    const old = original.record(p,123n,1);
    assert.equal(bytes.length,37536);
    assert(bytes.subarray(0,offset).equals(old.subarray(0,offset)));
    if (!p.classPreparations) assert(bytes.equals(old));
    else {
        assert.equal(bytes.toString('ascii',offset,offset+4),'CLS5');
        let at = offset + 24;
        for (const [i,[k,field]] of [['spells','spellId'],['musics','musicId'],['shapeShifts','shapeShiftId']].entries()) {
            const rows = role[k] ?? [];
            assert.equal(bytes.readUInt32LE(offset+12+i*4),rows.length);
            for(const row of rows) {
                assert.equal(bytes.readUInt32LE(at),row.slotIndex);
                assert.equal(bytes.readUInt32LE(at+4),row.sequenceIndex);
                const length = bytes.readUInt32LE(at+8);
                assert.equal(bytes.toString('utf16le',at+12,at+12+length*2),row[field]+'\0');
                at += 144;
            }
        }
        assert(bytes.subarray(at).every(b=>b===0));
    }
    return {bytes,p};
}

function fixtures() {
    const list = jobs.map(job=>create(job).bytes);
    list.push(create('Wizard',v=>{
        v.spells.splice(1,1);
        v.spells.forEach((s,i)=>s.sequenceIndex=v.spells.length-1-i);
    }).bytes);
    list.push(create('Druid',v=>{v.spells=[];v.shapeShifts=[];}).bytes);
    return list;
}

test('ten classes retain six slots, full 32 KiB payload, sparse positions, priority and intentional unequip',()=>{
    assert.equal(fixtures().length,12);
});
test('cross-class, duplicate, missing and malformed rows cannot be published',()=>{
    assert.throws(()=>create('Fighter',v=>{v.spells=initializationPlan(key+'Wizard').spells;}));
    for(const mutation of [
        v=>{v.spells[0].spellId='DesignDataSpell:Id_Spell_LesserHeal';},
        v=>{v.spells[0].spellId=v.spells[1].spellId;},
        v=>{v.spells[0].slotIndex=10;},
        v=>{v.spells[1].slotIndex=0;},
        v=>{v.spells[0].sequenceIndex=-1;},
        v=>{v.spells[0].sequenceIndex=1;},
        v=>{v.spells[0].spellId='';}
    ]) assert.throws(()=>create('Wizard',mutation));
    const {bytes,p}=create('Wizard');
    assert.throws(()=>attachPreparations(bytes,p));
    assert.throws(()=>record({...p,classId:key+'Ranger'},123n,1));
});
if(process.argv[2]==='--fixture') {
    const file=path.resolve(process.argv[3]);
    fs.writeFileSync(file,Buffer.concat(fixtures()),{flag:'wx'});
}

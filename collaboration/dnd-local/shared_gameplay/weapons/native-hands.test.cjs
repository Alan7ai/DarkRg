'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {inspectHandoff,message} = require('./native-hands.cjs');
const root = path.resolve(__dirname,'../../../..');
const catalog = require(path.join(root,'research/evidence/3094-native-all-item-catalog.json'));
const assets = catalog.records.filter(r => ['Type.Item.Slot.Primary','Type.Item.Slot.Secondary']
  .includes(r.decoded.Properties['SlotType[6]']?.TagName));
const id = family => 'DesignDataItem:Id_Item_'+family+'_1001';
const names = row => row.decoded.Properties['Abilities[38]'].map(a=>a.AssetPathName.split('.').at(-1).replace(/^Id_ItemAbility_/,''));
const actions = family => names(assets.find(a=>a.id===id(family)));
test('Native action grants, no invented combo ordering',()=>{
  assert.equal(assets.length,407);
  assert.equal(new Set(assets.flatMap(names)).size,348);
  for (const [family,keys] of Object.entries({
    BattleAxe:['Attack01','Attack02','AttackSecondary','DefenseMode','BlockReaction','RiposteAttack01'],
    Hatchet:['Attack01','Attack02','Attack03','DefenseMode','BlockReaction'],
    HorsemansAxe:['Attack01','Attack02','Attack03','DefenseMode','BlockReaction'],
    Longsword:['Riposte','BlockReaction','RiposteAttack01','RiposteAttack02'],
    RoundShield:['Guard','BlockReaction'], Buckler:['Guard','BlockReaction'],
    Pavise:['Guard','BlockReaction'],HeaterShield:['Guard','BlockReaction'],
    LanternShield:['Guard','BlockReaction','RiposteAttack01','RiposteAttack02']
  })) for (const key of keys) assert.ok(actions(family).includes(family+key),family+key);
});
for(const branch of ['3745','3745-rglike-1']){
  const dir = path.join(root,'candidates',branch,'runtime');
  const src = path.join(dir,'lower-floor-3744/backend/src');
  const {Codec} = require(path.join(src,'protocol/codec.cjs'));
  const {loadSchema} = require(path.join(src,'protocol/schema.cjs'));
  const rules = require(path.join(src,'store/inventory-rules.cjs'));
  const codec = new Codec(loadSchema(path.join(root,'candidates/3745/research/evidence/descriptors')));
  const handoff = list => {
    const items = list.map(([slot,itemId,inventoryId=3],i)=>{
      const uid=String(9007199254740993n+BigInt(i));
      return {id:uid,slot,payload:{slotId:slot,itemId,itemUniqueId:uid,inventoryId,itemCount:1}};
    });
    return {items,wire44Hex:codec.encode(message,{result:1,characterDataBase:{
      CharacterItemList:items.map(x=>x.payload)}}).toString('hex')};
  };
  const inspect = p=>inspectHandoff(p,codec,rules);
  test(branch+' full weapon catalog, both hand sets and native aliases',()=>{
    for(const {id,decoded:{Properties:p}} of assets){
      const primary = p['SlotType[6]'].TagName === 'Type.Item.Slot.Primary';
      const alias = 'ItemData:'+p.V1Data.AssetPathName.split('.').at(-1);
      for(const slot of primary?[10,12]:[11,13]) for(const key of [id,alias]){
        const actual = inspect(handoff([[slot,key]]));
        assert.equal(actual[slot].twoHanded,p['HandType[7]'].TagName==='Type.Item.Hand.TwoHanded');
        assert.equal(actual[slot].itemId,key);
      }
    }
  });
  test(branch+' paired hands, shield, invalid fields, bag separation',()=>{
    const pair=handoff([[10,id('HorsemansAxe')],[11,id('Hatchet')],[12,id('VikingSword')],[13,id('RoundShield')],[10,id('BattleAxe'),2]]);
    const saved=structuredClone(pair);
    assert.deepEqual(Object.keys(inspect(pair)),['10','11','12','13']);
    assert.deepEqual(pair,saved);
    pair.items[0].payload.itemId=id('VikingSword');
    assert.throws(()=>inspect(pair),/handoff changed/);
    assert.throws(()=>inspect(handoff([[10,id('BattleAxe')],[11,id('Hatchet')]])),/conflict/);
    assert.throws(()=>inspect(handoff([[12,id('Pavise')],[13,id('RoundShield')]])),/conflict/);
    assert.throws(()=>inspect(handoff([[11,id('BattleAxe')]])),/Incompatible/);
    assert.throws(()=>inspect(handoff([[13,id('Hatchet')],[13,id('RoundShield')]])),/Duplicate/);
    assert.equal(inspect(handoff([[10,id('BattleAxe')],[13,id('RoundShield')]]))[13].twoHanded,false);
  });
  test(branch+' historical handoff replay',{skip:!process.env.DND_HAND_REPLAY},()=>{
    const run = branch==='3745'?'20261226-095017310':'20261227-183614527';
    const base = path.join(dir,'runs','InventoryRoundtrip-'+run);
    const files=fs.readdirSync(base).filter(f=>/^prepared-source-\d+\.json$/.test(f));
    const {record,HEADER,ROLE}=require(path.join(src,'app/tutorial-live-input.cjs'));
    assert.equal(files.length,branch==='3745'?10:4);
    for (const file of files) {
      const source=JSON.parse(fs.readFileSync(path.join(base,file)));
      const actual=inspect(source);
      const payload=record(source,'1234',source.sourceGeneration).subarray(HEADER+ROLE);
      const size=payload.readUInt32LE(0x3c);
      assert.equal(payload.readUInt32LE(0x40),source.items.length);
      assert.equal(payload.subarray(0x390,0x390+size).toString('hex'),source.wire44Hex);
      if(branch!=='3745' && file!=='prepared-source-1.json')
        assert.deepEqual(actual,{10:{itemId:id('BattleAxe'),twoHanded:true}});
      else assert.deepEqual(actual,{10:{itemId:'ItemData:Id_Item_BattleAxe_8001',twoHanded:true},
        13:{itemId:'ItemData:Id_Item_Lantern_7001',twoHanded:false}});
    }
  });
}

'use strict';
const assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs');
const test=require('node:test'),Module=require('node:module');
const {transform}=require('./integrate.cjs');
const api=require('./index.cjs'),rules=require('./rules.json'),effects=require('./effects.json');
const root=path.resolve(__dirname,'../../../..');
function fixtureModule(file){
  let src=transform(file,fs.readFileSync(file,'utf8'));
  if(file.endsWith('/store.cjs')||file.endsWith('\\store.cjs')){
    assert(src.includes('new DatabaseSync(absolute)'));
    src=src.replace('new DatabaseSync(absolute)',"new DatabaseSync(':memory:')");
  }
  const mod=new Module(file,module);
  mod.filename=file;
  mod.paths=Module._nodeModulePaths(path.dirname(file));
  require.cache[file]=mod;
  mod._compile(src,file);
  return mod.exports;
}
for(const branch of ['3745','3745-rglike-1']){
 const project=path.join(root,'candidates',branch),base=path.join(project,'runtime/lower-floor-3744/backend');
 const file=name=>path.join(base,'src/store',name+'.cjs');
 const inv=fixtureModule(file('inventory-rules'));
 const {Store}=fixtureModule(file('store'));
 fixtureModule(file('courier-room'));
 const {initializationPlan}=require(path.join(base,'src/app/character-defaults.cjs'));
 const {classPerkChoices}=require(file('native-perk-catalog'));
 const {loadoutView}=require(file('loadout-rules'));
 const {record,HEADER,ROLE}=require(path.join(project,'backend/src/app/tutorial-live-input.cjs'));
 const shapes=require(path.join(base,'config/native-inventory-shapes.v5.json')).items;
 test(branch+' all class-qualified native perks, sparse slots and level gates',()=>{
   const seen=new Set();
   for(const asset of effects){
     const {classId,id}=asset;
     assert(asset.ability.length||asset.effect.length);
     assert(classPerkChoices(classId).includes(id));
     seen.add(id);
     for(const index of [1,2,3,4]){
       const level=[1,5,10,15][index-1];
       const equips=[1,2,3,4,5,6].map(n=>({index:n,type:n<=4?1:2,...(n===index?{equipId:id}:{})}));
       const initial={level,equips,perkChoices:classPerkChoices(classId),skillChoices:[]};
       const view=loadoutView(initial);
       assert.equal(view.status,'ready');
       if(index>1)assert.equal(loadoutView({...initial,level:level-1}).status,'invalid');
       const wire=record({classId,level,equips:view.state.equips,characterRevision:1,equipmentRevision:1,matchId:'test',accountId:'a',nickname:'n',characterId:'c',wire44Hex:'01',gender:1,items:[]},1,1);
       for(let n=1;n<=4;n++){
         const off=HEADER+ROLE+0x48+140*(n-1), units=wire.readUInt32LE(off+4);
         assert.equal(wire.readUInt32LE(off),n);
         assert.equal(wire.toString('utf16le',off+8,off+8+2*units),n===index?id+'\0':'');
       }
     }
   }
   assert.equal(seen.size,150);
 });
 for(const rule of rules)test(branch+' '+rule.id,()=>{
   const classId=rule.classId;
   const state={level:1,equips:[{type:1,index:1,equipId:rule.id,isAvailableSlot:1}]};
   let changes=0;
   for(const shape of Object.values(shapes)){
     const base=!shape.classRequirements.length || shape.classRequirements.includes(classId);
     const wanted=rule.hashes.includes(shape.sourceSHA256)?rule.allow:base;
     assert.equal(api.allowsEquipment(classId,shape,state),wanted);
     assert.equal(api.allowsEquipment(classId,shape,{...state,equips:[{...state.equips[0],index:2}]}),base);
     if(wanted!==base)changes++;
   }
   assert(changes>0);
   const itemId='DesignDataItem:Id_Item_'+(rule.id.endsWith('SpearProficiency')?'Spear':rule.id.endsWith('WeaponMastery')?'Bardiche':'Armet')+'_1001';
   const slotId=itemId.includes('Armet')?1:10;
   const item={id:'123',payload:{itemId,itemCount:1,inventoryId:3,slotId}};
   const character={class_id:classId,items:[item]};
   const place=(context,slot=slotId)=>inv.placement(character,item,3,slot,context);
   assert.throws(()=>place({state},20),/incompatible/);
   if(rule.allow){
     assert.throws(()=>place(),/class requirement/);
     place({state});
     assert.throws(()=>place({state:{...state,equips:[{...state.equips[0],isAvailableSlot:0}]}}),/class requirement/);
     assert.throws(()=>inv.placement({...character,class_id:'DesignDataPlayerCharacter:Id_PlayerCharacter_Wizard'},item,3,slotId,{state}),/class requirement/);
     if(slotId===10)assert.throws(()=>inv.placement({...character,items:[item,{id:'456',payload:{inventoryId:3,slotId:11}}]},item,3,10,{state}),/Two-handed/);
   }else{
     place();
     assert.throws(()=>place({state}),/class requirement/);
     place(api.worldEquipment(character,state));
     assert.throws(()=>place(api.worldEquipment({...character,items:[]},state)),/class requirement/);
   }
   const db=new Store(path.join(base,'src/store/never-opened.sqlite'));
   try{
     const account=db.account('test','test').id;
     const plan=initializationPlan(classId);
     const role=db.createInitializedCharacter(account,{nickname:'Test'},plan);
     db.db.prepare('DELETE FROM items WHERE character_id=?').run(role.id);
     const payload={itemId,itemCount:1,itemUniqueId:'123',inventoryId:2,slotId:0};
     db.db.prepare('INSERT INTO items VALUES(?,?,?,?)').run('123',role.id,inv.storageKey(2,0),JSON.stringify(payload));
     const read=()=>db.characterLoadout(account,role.id);
     const change=equipId=>db.changeClassEquip(account,role.id,{index:1,type:1,equipId,expectedEquipId:read().state.equips[0].equipId||''});
     const move=(a,b)=>db.moveInventoryItem(account,role.id,{srcInfo:{inventoryId:a,slotId:a===2?0:slotId,uniqueId:'123'},dstInventoryId:b,dstSlotId:b===2?0:slotId});
     change('');
     if(rule.allow){assert.throws(()=>move(2,3),/class requirement/);change(rule.id);}
     else{change(rule.id);assert.throws(()=>move(2,3),/class requirement/);change('');}
     move(2,3);
     const before=read();
     assert.throws(()=>change(rule.allow?'':rule.id),{code:'CLASS_MOVE_INVALID'});
     assert.deepEqual(read(),before);
     const round=db.prepareMatch(account,role.id);
     db.enterMatch(account,round.id);
     const final=before.character.items;
     const receipt=db.extract(account,round.id,final);
     assert.equal(receipt.itemCount,1);
     assert.deepEqual(db.extract(account,round.id,final),receipt);
     assert.deepEqual(read().character.items,final);
     move(3,2);
     change(rule.allow?'':rule.id);
   }finally{db.close();}
 });
}


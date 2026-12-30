'use strict';
// Generate a compact, auditable lookup from the two original resource tables.
// This is build-time only. No reference to the research workspace in the game.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const root=path.resolve(__dirname,'../../../..'),sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const source={},load=(key,file)=>{
  const raw=fs.readFileSync(path.join(root,file));source[key]=sha(raw);return JSON.parse(raw);
};
const base='candidates/3745/runtime/lower-floor-3744/backend/config/';
const items=load('items','research/evidence/3094-native-all-item-catalog.json'),
      primary=load('primary','research/evidence/craft-stones-3712/backend/native-primary-assets.json'),
      jewelry=load('properties',base+'native-jeweler-affixes.v1.json'),
      slots=load('inventory',base+'native-inventory-shapes.v5.json');
assert.equal(slots.sourceSHA256,source.items);
for(const file of ['native-inventory-shapes.v5.json','native-jeweler-affixes.v1.json']){
  const ordinary=path.join(root,base+file),rogue=ordinary.replace('3745'+path.sep,'3745-rglike-1'+path.sep);
  assert(fs.readFileSync(ordinary).equals(fs.readFileSync(rogue)));
}
const {rules}=require('./index.cjs').createAudit(items,primary,jewelry);
const refs=[],types=[],names={},excluded=[];
function index(arr,v){let n=arr.indexOf(v);if(n===-1){n=arr.length;arr.push(v)}return n}
for(const {id,sha256,decoded} of items.records){
  const shape=slots.items[id], name=decoded.Name;
  if(!shape){excluded.push(name);continue}
  assert.equal(shape.sourceSHA256,sha256);
  assert.equal(id,'DesignDataItem:'+name);
  assert(!Object.hasOwn(names,name));
  const rows=rules.get(id)?.rows??[];
  assert.equal(new Set(rows.map(r=>r[0])).size,rows.length);
  const compact=rows.map(([type,lo,hi])=>{
    assert(type.startsWith('DesignDataItemPropertyType:Id_ItemPropertyType_'));
    assert(Number.isSafeInteger(lo)&&Number.isSafeInteger(hi)&&lo<=hi);
    return [index(types,type),lo,hi]
  });
  names[name]=index(refs,JSON.stringify(compact));
}
assert.deepEqual(excluded.sort(),['Id_Item_BareHandRight','Id_Item_BareHands']);
assert.equal(Object.keys(names).length,2465);
const value={version:1,source,types,groups:refs.map(row=>JSON.parse(row)),items:names};
const blob=Buffer.from(JSON.stringify(value)+'\n');
const target=path.join(__dirname,'native-attributes.json');
if(process.argv[2]==='--generate')fs.writeFileSync(target,blob);
assert(fs.readFileSync(target).equals(blob),'Primary descriptors differ from verified input');
console.log({items:Object.keys(names).length,groups:refs.length,types:types.length,bytes:blob.length,sha256:sha(blob)});

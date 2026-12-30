'use strict';
const assert=require('node:assert/strict'),test=require('node:test');
const data=require('./native-attributes.json');
const binding={version:1,runId:'fixture',clientPid:1,clientStartUtc:'2026-01-01T00:00:00Z',nonce:'a'.repeat(32)};
const context={binding,accountId:'fixture',characterId:'hero',matchId:'sample',phase:'entry'};
const row=(itemId,extra={})=>({id:'5000000001',slot:0,payload:{inventoryId:2,slotId:0,itemCount:1,itemId,...extra}});
for(const mode of ['3745','3745-rglike-1']){
  const store='../../../../candidates/'+mode+'/runtime/lower-floor-3744/backend/src/store/';
  const mat=require(store+'native-item-materialization.cjs');
  const {capture,itemFingerprint}=require(store+'match-inventory-capture.cjs');
  function accept(expected,actual) {
    const items=[actual];
    const event={...context,version:1,playerKey:'hero',worldKey:'room',sequence:1,capturedAt:binding.clientStartUtc,
        errors:[],items,itemsSHA256:itemFingerprint(items),inventories:[2,3].map((inventoryId,i)=>
          ({inventoryId,complete:true,expectedCount:1-i,readCount:1-i}))};
    const snapshot=JSON.stringify(expected);
    assert.deepEqual(capture(event,{...context,items:[expected]}).items,items);
    assert.equal(snapshot,JSON.stringify(expected));
  }
  function deny(expected,actual){assert.throws(()=>accept(expected,actual),/native entry differs/)}
  test(mode+' native property coverage and resource bounds',t=>{
    let primary=0,fixed=0;
    for(const [name,group] of Object.entries(data.items)){
      const id='DesignDataItem:'+name,native='ItemData:'+name,rows=data.groups[group];
      assert.equal(mat.designId(native),id);
      const expected=row(id);
      const fakeValue=[{propertyTypeId:data.types[0],propertyValue:9}];
      if(!rows.length){
        accept(expected,row(native));
        deny(expected,row(native,{primaryPropertyArray:fakeValue}));
        continue;
      }
      primary++;
      const make=k=>rows.map(r=>({propertyTypeId:data.types[r[0]],propertyValue:r[k]}));
      const lo=make(1),hi=make(2);
      const withProps=primaryPropertyArray=>row(native,{primaryPropertyArray});
      accept(expected,withProps(lo));
      accept(expected,withProps(hi.toReversed()));
      const low=make(1),high=make(2);
      low[0].propertyValue--;high[0].propertyValue++;
      deny(expected,withProps(low));deny(expected,withProps(high));
      deny(expected,withProps(lo.concat(lo[0])));
      if(rows.length>1)deny(expected,withProps([lo[0],...lo.slice(0,-1)]));
      if(!mat.fillsEmptyPrimary(id))deny(row(id,{primaryPropertyArray:[]}),withProps(lo));
      if(rows.every(r=>r[1]===r[2]))fixed++;
      else deny(row(id,{primaryPropertyArray:lo}),withProps(hi));
    }
    assert.equal(Object.keys(data.items).length,2465);
    assert.equal(primary,1875);
    assert.equal(fixed,1099);
    t.diagnostic(JSON.stringify({primary,fixed,ranged:primary-fixed,noPrimary:2465-primary}));
  });
  test(mode+' UID, type, count, secondary rolls and slot must be identical',()=>{
    const [name,group]=Object.entries(data.items).find(([,g])=>data.groups[g].length);
    const id='DesignDataItem:'+name, native='ItemData:'+name;
    const primaryPropertyArray=data.groups[group].map(([t,lo])=>({propertyTypeId:data.types[t],propertyValue:lo}));
    const a=row(id),b=row(native,{primaryPropertyArray});
    accept(a,b);
    for(const changes of [{itemCount:2},{itemId:'ItemData:Id_Item_Ale_1001'},{itemUniqueId:'5000000002'},
        {slotId:1},{secondaryPropertyArray:primaryPropertyArray},{secondaryEnchantArray:[{propertyIndex:1}]},
        {primaryPropertyArray:primaryPropertyArray.map(p=>({...p,unknown:true}))}]){
      deny(a,{...b,payload:{...b.payload,...changes}});
    }
    deny(a,{...b,id:'5000000002'});deny(a,{...b,slot:1});
    for (const rogue of [null,{}, {length:0}, '', false, 0]) {
      deny(a,row(native,{primaryPropertyArray:rogue}));
    }
    for (const name of ['__proto__','constructor','toString',null,{}]) {
      assert.equal(mat.primaryMatches(name,primaryPropertyArray),false);
      assert.equal(mat.fillsEmptyPrimary(name),false);
    }
    for(const name of ['Id_Item_BareHands','Id_Item_BareHandRight','Id_Item__Bad','Id_Item_Ale_1001 ']){
      const raw='ItemData:'+name;
      assert.equal(mat.designId(raw),raw);
      deny(row('DesignDataItem:'+name),row(raw));
    }
  });
}

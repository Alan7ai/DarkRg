'use strict';
// Standalone release regression. Damage only in-memory copies of the readback.
const path=require('node:path'),fs=require('node:fs'),assert=require('node:assert/strict');
const {targets,schedule}=require('./sync.cjs');
schedule('check');
function without(bytes,term){
  const copy=Buffer.from(bytes);
  let removed=0;
  for(const encoding of ['utf8','utf16le']){
    const needle=Buffer.from(term,encoding);
    for(let at=copy.indexOf(needle);at>=0;at=copy.indexOf(needle,at+needle.length)){
      copy.fill(0,at,at+needle.length);
      removed++;
    }
  }
  assert(removed,'No symbol '+term);
  return copy;
}
for(const branch of targets){
  const base=path.resolve(__dirname,'../../../candidates',branch);
  const dir=path.join(base,'research/lower-floor-3744/Saved/Package3744/runtime/readback');
  const {common,verifyCooked}=require(path.join(base,'framework/verify-shared.cjs'));
  const chunks=Object.entries(JSON.parse(fs.readFileSync(path.join(dir,'manifest.json'))).chunk_paths);
  const asset=name=>{
    const ids=chunks.filter(([id,f])=>/^[a-f0-9]+$/i.test(id)&&f.endsWith('/'+name+'.uasset'));
    assert.equal(ids.length,1,'Ambiguous '+name);
    return fs.readFileSync(path.join(dir,'chunks',ids[0][0]));
  };
  const range=asset('BP_DNDIdleSleep');
  const modes=[['ordinary','BP_DNDTransit3723','ObserveMapSwitches3745']];
  if(branch.endsWith('-rglike-1'))modes.push(['roguelike','BP_DNDRglRun3745','RglRestoreNativeRoomLinks']);
  for(const [mode,name,adapter] of modes){
    const manager=asset(name);
    const result=verifyCooked(manager,range,mode);
    for(const symbol of [...common,adapter]){
      const bad=without(manager,symbol);
      assert.throws(()=>verifyCooked(bad,range,mode),/Missing shared gameplay|switch adapter/);
    }
    const wrong=mode==='ordinary'?'roguelike':'ordinary';
    assert.throws(()=>verifyCooked(manager,range,wrong),/Wrong map switch adapter/);
    const noFocus=without(range,'GetFocusActor');
    assert.throws(()=>verifyCooked(manager,noFocus,mode),/active target observation/);
    console.log({branch,...result,rejected:common.length+3});
  }
}

'use strict';
// Frozen copies are self-contained. Never load code from a different build.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict');
function verify(base){
  const {schema,source}=JSON.parse(fs.readFileSync(path.join(base,'framework/shared-gameplay.json')));
  assert.equal(schema,1);
  const seen=new Set();
  for(const {file,sha256} of source){
    assert(!seen.has(file)&&!file.includes('..')&&!file.includes('\\')&&/^(framework\/|qa\/(?:shrine-groups|whirlwind)\/|runtime\/lower-floor-3744\/backend\/src\/(?:store\/|app\/class-preparations\.cjs$))/.test(file));
    seen.add(file);
    const found=crypto.createHash('sha256').update(fs.readFileSync(path.join(base,file))).digest('hex');
    assert.equal(found,sha256,'Stale shared gameplay file '+file)
  }
  return [...seen]
}
// Verify source parity and the actual compiled content independently.
const common=Object.freeze([
  'AttachRoundHealth','SharedTraceHealth3745','CheckSpawnGuardShield3745',
  'CheckGroundLanterns3745','GroundLantern3745','PrepareProtection3745',
  'Protection3745=','PhysicalShieldTrace3745','MaxPhysicalShieldTrace3745',
  'MagicalShieldTrace3745','MaxMagicalShieldTrace3745',
  'State.ActorStatus.Buff.Protection.Potion','State.ActorStatus.Buff.MagicProtection.Potion',
  'PollSpiderWeb3745','PrimeSpiderWeb3745','ObserveMonsterWeb3745','State.Character.Act.Drink.Success','State.ActorStatus.Debuff.ActionSpeed.SpiderWeb',
  'MapSwitchClass3745','MapSwitchActors3745','State.ActorStatus.Buff.IntenseFocus',
  'State.ActorStatus.Buff.Rupture'
]);
function verifyCooked(manager,range,mode){
  assert(mode==='ordinary'||mode==='roguelike');
  const has=(bytes,name)=>bytes.includes(Buffer.from(name))||bytes.includes(Buffer.from(name,'utf16le'));
  for(const name of common)assert(has(manager,name),'Missing shared gameplay symbol '+name);
  assert(has(range,'GetFocusActor'),'Missing active target observation in range manager');
  assert.equal(has(manager,'ObserveMapSwitches3745'),mode==='ordinary','Wrong map switch adapter');
  if(mode==='roguelike')assert(has(manager,'RglRestoreNativeRoomLinks'),'Missing single-room switch adapter');
  return {mode,common:common.length,focusChecked:true};
}
module.exports={verify,verifyCooked,common};

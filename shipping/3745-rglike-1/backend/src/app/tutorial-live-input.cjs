'use strict';
// A single run-local immutable file handoff. It reuses the748/1031 records and
// native44 codec; no extra gameplay protocol, socket or worker is introduced.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const MAGIC=0x31303533444e444cn,HEADER=64,ROLE=608,LOADOUT=0x9000;
function record(prepared,nonce,generation){
 if(!prepared||!Number.isSafeInteger(generation)||generation<1||!Number.isSafeInteger(prepared.characterRevision)||!Number.isSafeInteger(prepared.equipmentRevision))throw Error('Complete live source revisions required');
 const out=Buffer.alloc(HEADER+ROLE+LOADOUT),role=out.subarray(HEADER,HEADER+ROLE),input=out.subarray(HEADER+ROLE);
 out.writeBigUInt64LE(MAGIC,0);out.writeBigUInt64LE(BigInt(nonce),8);out.writeUInt32LE(out.length,16);out.writeUInt32LE(3053,20);out.writeBigUInt64LE(BigInt(generation),24);out.writeBigUInt64LE(BigInt(prepared.characterRevision),32);out.writeBigUInt64LE(BigInt(prepared.equipmentRevision),40);
 crypto.createHash('sha256').update(prepared.matchId).digest().copy(out,48,0,16);
 role.writeBigUInt64LE(1n,0);role.writeBigUInt64LE(BigInt(nonce),8);
 if(!Number.isInteger(prepared.level)||prepared.level<1||prepared.level>0x7fffffff)throw Error('Native source level unavailable');
 role.writeUInt32LE(prepared.level,64);
 const text=(target,offset,value,max=64)=>{if(typeof value!=='string'||!value.length||value.length>max||/[\u0000-\u001f\u007f]/.test(value))throw Error('Native source text unavailable');target.writeUInt32LE(value.length+1,offset);return Buffer.from(value+'\0','utf16le');};
 [prepared.accountId,prepared.nickname,prepared.characterId,prepared.classId].forEach((value,i)=>text(role,68+i*4,value).copy(role,84+i*130));
 const wire=Buffer.from(prepared.wire44Hex,'hex');
 if(wire.length<1||wire.length>32768||![1,2].includes(prepared.gender)||!Array.isArray(prepared.items)||prepared.items.length>64)throw Error('Native full loadout unavailable');
 input.writeBigUInt64LE(1n,0);input.writeBigUInt64LE(BigInt(nonce),8);input.writeUInt32LE(prepared.gender,0x38);input.writeUInt32LE(wire.length,0x3c);input.writeUInt32LE(prepared.items.length,0x40);input.writeUInt32LE(1031,0x44);
 const slots=[...prepared.equips].sort((a,b)=>a.index-b.index);
 if(slots.length!==6)throw Error('Six native choice slots required');
 slots.forEach((slot,i)=>{if(slot.index!==i+1||slot.type!==(i<4?1:2))throw Error('Native choice slot mismatch');const at=0x48+i*140;input.writeUInt32LE(slot.index,at);if(slot.equipId){if(!slot.equipId.startsWith(i<4?'DesignDataPerk:Id_Perk_':'DesignDataSkill:Id_Skill_'))throw Error('Native ability kind mismatch');text(input,at+4,slot.equipId).copy(input,at+8);}});
 wire.copy(input,0x390);return out;
}
class TutorialLiveInput{
 constructor({directory,binding,nativeNonce,layoutInputEnabled=false,layoutReplay}){
  const runs=path.resolve(__dirname,'../../../runtime/runs'),expected=path.join(runs,binding.runId);
  if(path.resolve(directory)!==expected||!/^[1-9][0-9]{0,19}$/.test(nativeNonce)||BigInt(nativeNonce)>0xffffffffffffffffn)throw Error('Controlled live source directory/nonce required');
  if(fs.lstatSync(expected).isSymbolicLink())throw Error('Live source reparse path refused');
  this.directory=expected;this.nonce=nativeNonce;this.generation=0;this.lastDigest=null;
  this.layoutInputEnabled=layoutInputEnabled===true;
  if(layoutReplay!==undefined&&!this.layoutInputEnabled)throw Error('Layout replay requires enabled layout publication');
  this.layoutReplay=layoutReplay;
 }
 invalidatePublication(matchId){
  if(this.lastPrepared?.matchId!==matchId)return;
  fs.rmSync(path.join(this.directory,'native-current-input.bin'),{force:true});
  this.lastPrepared=null;
  this.lastDigest=null;
 }
 releaseCompletedRound(matchId){
  if(!this.lastPrepared||this.lastPrepared.matchId!==matchId)throw Error('Previous round is not the current published match');
  const marker=path.join(this.directory,'source-consumed.json');
  const archive=path.join(this.directory,`source-consumed-${matchId}.json`);
  if(fs.existsSync(archive)){
   if(fs.existsSync(marker))throw Error('Unexpected consumption marker after release');
   return;
  }
  const consumed=JSON.parse(fs.readFileSync(marker,'utf8').replace(/^\uFEFF/,''));
  if(consumed.SourceGeneration!==this.lastPrepared.sourceGeneration)throw Error('Previous round consumption generation mismatch');
  fs.renameSync(marker,archive);
  this.layoutReplay=undefined;
 }
 consumed(){return fs.existsSync(path.join(this.directory,'source-consumed.json'));}
 publish(prepared){
  if(this.consumed())return null;
  const digest=crypto.createHash('sha256').update(JSON.stringify(prepared)).digest('hex');
  if(digest===this.lastDigest)return{...prepared,sourceGeneration:this.generation};
  const generation=this.generation+1,value={...prepared,sourceGeneration:generation},bytes=record(prepared,this.nonce,generation);
  if(this.layoutInputEnabled)require('../../../tools/map-ui-3701-publish-layout.cjs').publishLayout(this.directory,bytes,this.layoutReplay);
  // Publish immutable JSON first; once the binary is visible the controller
  // can always identify the exact generation consumed by the GameThread.
  fs.writeFileSync(path.join(this.directory,`prepared-source-${generation}.json`),JSON.stringify(value),{flag:'wx'});
  const temporary=path.join(this.directory,`native-current-input.${generation}.tmp`);
  fs.writeFileSync(temporary,bytes,{flag:'wx'});fs.renameSync(temporary,path.join(this.directory,'native-current-input.bin'));
  this.generation=generation;this.lastDigest=digest;this.lastPrepared=value;return value;
 }
}
module.exports={TutorialLiveInput,record,MAGIC,HEADER,ROLE,LOADOUT};



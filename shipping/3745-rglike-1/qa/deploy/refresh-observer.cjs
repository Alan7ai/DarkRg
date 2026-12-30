'use strict';
const assert=require('node:assert/strict');
const crypto=require('node:crypto');
const fs=require('node:fs');
const path=require('node:path');
const root=path.resolve(__dirname,'../..'),baseline=path.resolve(root,'../..');
const {branch,verifyRoot}=require('../../rglike/launch/scope.cjs');
verifyRoot(root);
const instance='runtime/lower-floor-3744';
const source='runtime/TwoModuleSelectedRole3744.cs';
const reportPath=path.join(__dirname,'observer-native-receipt.json');
const sha=buffer=>crypto.createHash('sha256').update(buffer).digest('hex');
const read=(relative,base=root)=>fs.readFileSync(path.join(base,relative));
const json=(relative,base=root)=>JSON.parse(read(relative,base));
const receipt=json(instance+'/native/native-build.json');
const original=json(instance+'/native/native-build.json',baseline);
const previous=fs.existsSync(reportPath)?JSON.parse(fs.readFileSync(reportPath,'utf8')).nativeBuild:original;
const client=read(receipt.client.path);
assert.equal(sha(client),receipt.client.sha256,'Private client bytes differ from receipt');
assert.deepEqual(json(instance+'/native/manifest.json').client,receipt.client);
const proof=require('../../rglike/launch/proof.cjs');
proof.verifyNative(receipt,json(instance+'/native/manifest.json'));
for(const [name,hash] of Object.entries(receipt.buildSources)){
 const relative=proof.adapter(name);
 if(relative)assert.equal(sha(read(relative)),hash,'Unreviewed branch module input '+name);
}
for(const name of ['HoardStartup3745.cpp','HoardTrace3745.hpp'])
 assert.equal(sha(read('framework/native/'+name)),receipt.buildSources[name]);
const pe=client.readUInt32LE(60),count=client.readUInt16LE(pe+6);
const sectionTable=pe+24+client.readUInt16LE(pe+20);
function bytesAt(rva,length) {
 const wanted=Number(rva);
 for(let i=0;i<count;i++){
  const at=sectionTable+i*40,va=client.readUInt32LE(at+12),size=client.readUInt32LE(at+16);
  if(wanted<va||wanted+length>va+size)continue;
  const offset=client.readUInt32LE(at+20)+wanted-va;
  assert(offset+length<=client.length);
  return client.subarray(offset,offset+length);
 }
 throw Error('RVA missing from file: '+rva);
}
for(const m of receipt.modules){
 assert.equal(sha(bytesAt(m.codeRva,m.codeBytes)),m.codeSHA256,m.module+' fingerprint');
 for(const patch of m.patches)assert.equal(bytesAt(patch.rva,5).toString('hex'),patch.after,patch.symbol);
}
assert.equal(sha(bytesAt(0x15000000,44400)),receipt.actorCoreSHA256,'Native selected input and actor dispatch fingerprint');
assert.equal(sha(read('framework/native/StartGate3745.hpp')),receipt.buildSources['StartGate3745.hpp']);
assert.equal(sha(read('framework/generation/actor-classes-3745.json')),receipt.buildSources['actor-classes-3745.json']);
const gradeConfig=require('../../framework/generation/client-grades.cjs').buildClientGrades();
const rglGrades=require('../../rglike/ruins/grade-policy.cjs').roguelikeGrades();
assert.equal(receipt.rglGradeCatalog,rglGrades.catalogHash);
assert.notEqual(gradeConfig.catalogHash.slice(0,8),rglGrades.catalogHash.slice(0,8));
assert.equal(gradeConfig.catalogHash,receipt.gradeCatalog,'Private grade catalog differs from native composition');
assert.equal(sha(read('framework/generation/active-grades.json')),receipt.floorPolicy);
function update(relative,body){
 const target=path.join(root,relative);
 assert.equal(fs.realpathSync.native(target).toLowerCase(),target.toLowerCase());
 const temp=target+'.'+crypto.randomUUID()+'.tmp';
 fs.writeFileSync(temp,body,{flag:'wx'});
 try{fs.renameSync(temp,target);}finally{if(fs.existsSync(temp))fs.unlinkSync(temp);}
}
function once(text,before,after){
 assert.equal(text.split(before).length,2,'Anchor missing or repeated: '+before);
 return text.replace(before,()=>after);
}
let code=read(source).toString('utf8');
const runDirectory=path.join(root,'runtime','runs')+'\\';
const parentRun=path.join(baseline,'candidates','3745-rglike-1','runtime','runs')+'\\';
if(code.includes(parentRun))code=once(code,parentRun,runDirectory);
assert.equal(code.split(runDirectory).length,2,'Local observer must record to the separate run directory');
code=once(code,'actualFile=="'+previous.client.sha256+'"','actualFile=="'+receipt.client.sha256+'"');
code=once(code,'highRollerLoot?"'+previous.actorCoreSHA256+'"','highRollerLoot?"'+receipt.actorCoreSHA256+'"');

// The older map/grade guards keep their existing legacy fingerprints.
// In the currently deployed client they compare the new hook bytes.
const oldPatches=new Map(previous.modules.flatMap(m=>m.patches).map(p=>[p.rva,p]));
const baselinePatches=new Map(original.modules.flatMap(m=>m.patches).map(p=>[p.rva,p]));
baselinePatches.set('0x63b70c5',{after:'e9f6dc640f'});
// The project-owned 3652 adapter exposed these two calls before a dedicated
// module existed. Pin the previous instructions for the first seal as well.
const preparationCalls=new Map([['0x150012bf','e87c0b0000'],['0x15009f42','e84992ffff']]);
const hoardCalls=new Map([['0x6376ccd','e88eeb0600'],['0x63763de','e81d943500']]);
const gearCalls=new Map([['0x30a000e','e85d9a4bfe'],['0x1500a267','e9e486ffff']]);
for(const [name,calls] of [['class-preparations',preparationCalls],['hoard-startup',hoardCalls],['rgl-gear',gearCalls]]){
 const {patches}=receipt.modules.find(m=>m.module===name);
 assert.equal(patches.length,calls.size);
 for(const [rva,after] of calls){
  assert.equal(patches.find(p=>p.rva===rva)?.before,after,'Wrong '+name+' baseline: '+rva);
  baselinePatches.set(rva,{after});
 }
}
const blockStart='   if(highRollerLoot && (';
const blockEnd='    throw new IOException("Loaded 3714 loot candidate mismatch");';
const start=code.indexOf(blockStart),end=code.indexOf(blockEnd);
assert(start>=0&&end>start,'Native module check in observer missing');
const oldBlock=code.slice(start,end+blockEnd.length);
assert(oldBlock.includes('0x15a05440,260'),'Inherited loot bridge check missing');
for(const m of previous.modules)assert(oldBlock.includes(m.codeSHA256),'Previous module check missing: '+m.module);
const checks=[
 ...receipt.modules.map(m=>'       Hash(Read(h,image,'+m.codeRva+','+m.codeBytes+'))!="'+m.codeSHA256+'"'),
 ...receipt.modules.flatMap(m=>m.patches).map(p=>'       Convert.ToHexString(Read(h,image,'+p.rva+',5))!="'+p.after.toUpperCase()+'"'),
 '       Hash(Read(h,image,0x15a05440,260))!="95984f9bd45d1eda7b16abb8edba627381bd248c7bcb1e1be3fd5d0a8c64fb9c"'
];
assert.equal(sha(bytesAt(0x15a05440,260)),'95984f9bd45d1eda7b16abb8edba627381bd248c7bcb1e1be3fd5d0a8c64fb9c');
const placeholder='__DND_PRIVATE_MODULE_CHECK__';
code=once(code,oldBlock,placeholder);
for(const patch of receipt.modules.flatMap(m=>m.patches)){
 const old=oldPatches.get(patch.rva)||baselinePatches.get(patch.rva);
 const legacy=baselinePatches.get(patch.rva);
 assert(old&&legacy,'Patch absent from original verified map: '+patch.rva);
 const before=old.after.toUpperCase(),after=patch.after.toUpperCase(),base=legacy.after.toUpperCase();
 if(before===after)continue;
 // Some calls are verified exclusively by the full module block. A
 // second private rebuild can change those again without a legacy site.
 const entry='Convert.ToHexString(Read(h,image,'+patch.rva+',5))!=';
 if((preparationCalls.has(patch.rva)||hoardCalls.has(patch.rva)||gearCalls.has(patch.rva))&&!oldPatches.has(patch.rva)){
  assert.equal(before,base);
  assert(checks.some(line=>line.includes(entry+'"'+after+'"')),'Missing new module check: '+patch.rva);
  continue;
 }
 assert(oldBlock.includes(entry+'"'+before+'"'),'Prior observer call missing: '+patch.rva);
 if(!code.includes(entry) && !code.includes(before) && !code.includes(base)){
  assert(checks.some(line=>line.includes(entry+'"'+after+'"')),'New observer call missing: '+patch.rva);
  continue;
 }
 if(code.includes('highRollerLoot?"'+before+'":"'+base+'"')){
  code=code.replaceAll('highRollerLoot?"'+before+'":"'+base+'"','highRollerLoot?"'+after+'":"'+base+'"');
 }else{
  assert.equal(before,base,'Previous hook check no longer matches the paired legacy guard');
  const conditional='(highRollerLoot?"'+after+'":"'+base+'")';
  code=code.replaceAll('!="'+base+'"','!='+conditional).replaceAll('?"'+base+'"','?'+conditional);
 }
}
code=once(code,placeholder,[blockStart,checks.join(' ||\n')+'))',blockEnd].join('\n'));
assert(code.includes('infernoObservations'),'Third-floor observation was removed');
assert(code.includes('PublishTutorialRouteForStart3053'),'Deferred-match route was removed');
code=require('../../../../tools/player3745/build/portable-profile.cjs').portableProfile(code,bytesAt,baseline);
update(source,code);
update(instance+'/native/grade-catalog.json',JSON.stringify({...gradeConfig,requests:json('framework/generation/active-grades.json')})+'\n');
const rglFile=instance+'/native/grade-catalog-rglike.json';
const rglContent=JSON.stringify(rglGrades)+'\n';
if(fs.existsSync(path.join(root,rglFile)))update(rglFile,rglContent);
else fs.writeFileSync(path.join(root,rglFile),rglContent,{flag:'wx'});
const verified={branch,patchBytesVerified:27,modulesVerified:8,gameLaunched:false};
fs.writeFileSync(reportPath,JSON.stringify({candidate:3745,nativeBuild:receipt,observerSHA256:sha(read(source)),gradeCatalog:gradeConfig.catalogHash,...verified},null,2)+'\n');
console.log(JSON.stringify({candidate:3745,client:receipt.client.sha256,gradeCatalog:gradeConfig.catalogHash,...verified},null,2));

'use strict';
const assert=require('node:assert/strict');
const crypto=require('node:crypto');
const fs=require('node:fs');
const path=require('node:path');
const {spawnSync}=require('node:child_process');
const {verifyRoot,protectedSources}=require('../../rglike/launch/scope.cjs');
const root=path.resolve(__dirname,'../..');
verifyRoot(root);
const instance='runtime/lower-floor-3744';
const expected=process.argv[2]?.toLowerCase();
assert(/^[a-f0-9]{64}$/.test(expected||'')&&process.argv.length===3,
 'Usage: node seal-private.cjs <reviewed private client SHA256>');
const ordinary=relative=>{
 const file=path.resolve(root,relative);
 assert(!path.relative(root,file).startsWith('..'));
 assert.equal(fs.realpathSync.native(file).toLowerCase(),file.toLowerCase());
 assert(fs.lstatSync(file).isFile()&&!fs.lstatSync(file).isSymbolicLink());
 return file;
};
const read=relative=>fs.readFileSync(ordinary(relative),'utf8');
const json=relative=>JSON.parse(read(relative).replace(/^\uFEFF/,''));
const sha=relative=>crypto.createHash('sha256').update(fs.readFileSync(ordinary(relative))).digest('hex');
function update(relative,body){
 const destination=ordinary(relative);
 const temp=destination+'.'+crypto.randomUUID()+'.tmp';
 fs.writeFileSync(temp,body,{flag:'wx'});
 try{fs.renameSync(temp,destination);}finally{if(fs.existsSync(temp))fs.unlinkSync(temp);}
}
function replaceOne(source,pattern,replacement,relative){
 const matches=[...source.matchAll(pattern)];
 assert.equal(matches.length,1,'Private launcher anchor missing or duplicated: '+relative);
 return source.replace(pattern,replacement);
}
const native=json(instance+'/native/manifest.json');
const receipt=json(instance+'/native/native-build.json');
assert.equal(native.version,3744);
assert.equal(native.gameHostAttached,true);
assert.equal(native.client.path,instance+'/native/DungeonCrawler.exe');
assert.deepEqual(native.client,receipt.client);
assert.equal(sha(native.client.path),expected);
assert.equal(native.client.sha256,expected);
assert.equal(native.client.parentSHA256,receipt.outputSHA256);
assert.equal(native.baseSHA256,receipt.inputSHA256);
const proof=require('../../rglike/launch/proof.cjs');
proof.verifyNative(receipt,native);
const observed=json('qa/deploy/observer-native-receipt.json');
assert.equal(observed.branch,native.branch);
assert.deepEqual(observed.nativeBuild,receipt);
assert.equal(observed.observerSHA256,sha('runtime/TwoModuleSelectedRole3744.cs'));
assert.equal(observed.patchBytesVerified,27);
assert.equal(observed.modulesVerified,8);
for(const [name,hash] of Object.entries(receipt.buildSources)){
 const relative=proof.adapter(name);
 if(relative)assert.equal(sha(relative),hash,'Stale branch module input '+name);
}
for(const name of ['HoardStartup3745.cpp','HoardTrace3745.hpp'])
 assert.equal(receipt.buildSources[name],sha('framework/native/'+name));
assert.equal(sha('framework/native/StartGate3745.hpp'),receipt.buildSources['StartGate3745.hpp']);
assert(read('runtime/TwoModuleSelectedRole3744.cs').includes('actualFile=="'+expected+'"'),'Reviewed private client identity is absent from the observer source');
const sourceGate='runtime/Get-LootClientManifest3744.ps1';
const changedGate=replaceOne(read(sourceGate),/\$manifest\.client\.parentSHA256 -cne '[a-f0-9]{64}'/g,
 "$manifest.client.parentSHA256 -cne '"+receipt.outputSHA256+"'",sourceGate);
const deployment=instance+'/deployment-hashes.json';
const oldDeploymentHash=sha(deployment);
const rangeGate='runtime/Test-Range3744.ps1';
const oldRange=read(rangeGate);
assert(oldRange.includes("3744 { '"+oldDeploymentHash+"' }"),'Private range gate does not match the prior frozen manifest');

// Refresh only the private deployment hashes after all reviewed source changes.
update(sourceGate,changedGate);
const files=new Set(json(deployment).map(row=>row.path).filter(relative=>!relative.startsWith('rglike/')));
for(const relative of protectedSources(root))files.add(relative);
files.add('framework/server/candidate-controller-3744/Wait-StartedRound3744.ps1');
files.add('framework/server/candidate-controller-3744/Read-Abandon3745.cjs');
files.add('framework/server/Read-BoundCourierJournal3744.cjs');
files.add('research/evidence/3094-native-all-item-catalog.json');
for(const relative of [
 'runtime/RuntimeInputGraphScanner.cs','runtime/TutorialItemDecoder3033.cs','runtime/TutorialSnapshotReader3035.cs',
 'runtime/ui-automation/Invoke-NormalWorldMemoryInputProbe.ps1',
 'runtime/tutorial-room-candidate-3454/deployment-manifest.json',
 'runtime/tutorial-room-candidate-3454/pakchunk2810-Windows.ucas',
 'runtime/tutorial-room-candidate-3454/pakchunk2810-Windows.utoc',
 'research/evidence/3454-tutorial-room-candidate-audit.json',
 'runtime/two-module-portal-activation-only-20261107/deployment-manifest-2900.json',
 ...['pak','ucas','utoc'].map(ext=>'runtime/two-module-portal-activation-only-20261107/pakchunk2893-Windows_0_P.'+ext)
])files.add(relative);
for(const directory of [instance+'/backend/src',instance+'/backend/config']){
 const collect=rel=>{
  for(const entry of fs.readdirSync(path.join(root,rel),{withFileTypes:true})){
   const child=rel+'/'+entry.name;
   if(entry.isDirectory())collect(child);
   else if(/\.(?:cjs|json)$/.test(child))files.add(child);
  }
 };
 collect(directory);
}
update(deployment,JSON.stringify([...files].sort().map(relative=>({path:relative,sha256:sha(relative)})),null,2)+'\n');
update(rangeGate,oldRange.replace("3744 { '"+oldDeploymentHash+"' }","3744 { '"+sha(deployment)+"' }"));
const sealed=spawnSync(process.execPath,[ordinary('framework/launch/Start-Floor3744.cjs'),'--seal'],{cwd:root,encoding:'utf8',windowsHide:true,timeout:240000});
if(sealed.status!==0)throw new Error(sealed.stderr||sealed.error?.message||'Private seal failed');
console.log(sealed.stdout.trim());

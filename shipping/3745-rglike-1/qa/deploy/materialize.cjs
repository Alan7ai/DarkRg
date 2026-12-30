'use strict';
const assert=require('node:assert/strict');
const crypto=require('node:crypto');
const fs=require('node:fs');
const path=require('node:path');

const staging=path.resolve(__dirname,'../..');
const original=path.resolve(staging,'../..');
const manifestPath='runtime/lower-floor-3744/launcher-hashes.json';
const reportFile=path.join(__dirname,'materialization-receipt.json');
const prior=fs.existsSync(reportFile)?JSON.parse(fs.readFileSync(reportFile,'utf8')):{};
const report={candidate:3745,sourceCandidate:3744,copied:[],retained:[],preservedModified:[],deferred:[],controllerUpdates:[],controllerHashes:{}};
const comparable=p=>process.platform==='win32'?p.toLowerCase():p;
function digest(p){return crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');}
function ordinary(root, relative, directory=false){
 const target=path.resolve(root,relative);
 assert(!path.relative(root,target).startsWith('..'),'Path outside project');
 const stat=fs.lstatSync(target);
 assert(!stat.isSymbolicLink()&&comparable(fs.realpathSync.native(target))===comparable(target),'Reparse point refused: '+target);
 assert(directory?stat.isDirectory():stat.isFile(),'Unexpected path type: '+target);
 return target;
}
function ensureDirectory(relative){
 const target=path.resolve(staging,relative);
 assert(!path.relative(staging,target).startsWith('..'),'Directory outside staging');
 const parent=path.dirname(target);
 if(target!==staging&&!fs.existsSync(parent))ensureDirectory(path.relative(staging,parent));
 if(!fs.existsSync(target))fs.mkdirSync(target);
 ordinary(staging,path.relative(staging,target),true);
}
const manifest=JSON.parse(fs.readFileSync(ordinary(original,manifestPath),'utf8'));
assert.equal(manifest.candidate,3744);
const hashes=new Map(manifest.files.map(entry=>[entry.path,entry.sha256]));
assert.equal(hashes.size,manifest.files.length);
report.baselineManifestHash=digest(ordinary(original,manifestPath));

function transfer(relative,hash){
 assert(!/\.(?:exe|dll|sqlite(?:-wal|-shm)?|sav|log)$/i.test(relative)&&!/(?:^|\/)(?:runs|logs|role-backup|client-profile)(?:\/|$)/i.test(relative),'Private/runtime artifact refused: '+relative);
 const src=ordinary(original,relative);
 if(hash)assert.equal(digest(src),hash,'Original frozen dependency changed: '+relative);
 const dest=path.resolve(staging,relative);
 ensureDirectory(path.dirname(path.relative(staging,dest)));
 if(fs.existsSync(dest)){
  ordinary(staging,relative);
  if(digest(dest)===(hash||digest(src)))report.retained.push(relative);
  else report.preservedModified.push(relative);
  return;
 }
 fs.copyFileSync(src,dest,fs.constants.COPYFILE_EXCL);
 assert.equal(digest(dest),hash||digest(src),'Copied dependency checksum mismatch: '+relative);
 report.copied.push(relative);
}
for(const entry of manifest.files){
 if(/\.exe$/i.test(entry.path)){
  report.deferred.push({path:entry.path,ownership:'private build'});
  continue;
 }
 transfer(entry.path,entry.sha256);
}
// This build-source hash is referenced dynamically by native-build.json.
const nativeReceipt=JSON.parse(fs.readFileSync(ordinary(original,'runtime/lower-floor-3744/native/native-build.json'),'utf8'));
transfer('research/lower-floor-3740/build_native.py',nativeReceipt.buildSources['build_native.py']);

// The original check reads the exact two cooked assets and their containers.
// Supply the readback evidence only, without copying the UE project or builds.
const cook='research/lower-floor-3744/Saved/Package3744/runtime';
const readback=cook+'/readback';
const chunks=JSON.parse(fs.readFileSync(ordinary(original,readback+'/manifest.json'),'utf8')).chunk_paths;
const cookedAssets=Object.entries(chunks).filter(([,name])=>name.endsWith('/Performance/BP_DNDIdleSleep.uasset')||path.posix.basename(name)==='BP_DNDTransit3723.uasset');
assert.equal(cookedAssets.length,2);
transfer(readback+'/manifest.json');
for(const [id] of cookedAssets){
 assert(/^[a-f0-9]+$/i.test(id),'Invalid cooked asset ID');
 transfer(readback+'/chunks/'+id);
}
for(const extension of ['utoc','ucas'])transfer(cook+'/pakchunk3744-Windows_22_P.'+extension,hashes.get('runtime/lower-floor-3744/gameplay/pakchunk3744-Windows_22_P.'+extension));
for(const name of ['RuntimeInputGraphScanner.cs','TutorialItemDecoder3033.cs','TutorialSnapshotReader3035.cs'])
 transfer('runtime/'+name);
const room='runtime/tutorial-room-candidate-3454';
const roomManifest=JSON.parse(fs.readFileSync(ordinary(original,room+'/deployment-manifest.json'),'utf8'));
transfer(room+'/deployment-manifest.json');
for(const file of roomManifest.Files)transfer(room+'/'+file.Name,file.CandidateSHA256.toLowerCase());
transfer('research/evidence/'+roomManifest.OfflineResourceAudit);
const portal='runtime/two-module-portal-activation-only-20261107';
const portalManifest=JSON.parse(fs.readFileSync(ordinary(original,portal+'/deployment-manifest-2900.json'),'utf8'));
transfer(portal+'/deployment-manifest-2900.json');
for(const file of portalManifest.Files)transfer(portal+'/'+file.Name,file.SHA256.toLowerCase());

// Move the independently prepared observer edits into the actual launch path.
// A competing edit is preserved and must be reconciled before sealing.
for(const name of ['Watch-TwoModuleObservation3744-3715.ps1','Watch-TwoModuleObservation3744-3724.ps1','Wait-StartedRound3744.ps1']){
 const source=ordinary(staging,'runtime/candidate-controller-3744/'+name);
 const relative='framework/server/candidate-controller-3744/'+name;
 const destination=path.join(staging,relative);
 report.controllerHashes[relative]=digest(source);
 if(fs.existsSync(destination)){
  ordinary(staging,relative);
  if(digest(destination)===digest(source))continue;
  assert([hashes.get(relative),prior.controllerHashes?.[relative]].includes(digest(destination)),
   'Candidate observer contains independent edits: '+relative);
  const temporary=destination+'.'+crypto.randomUUID()+'.tmp';
  fs.copyFileSync(source,temporary,fs.constants.COPYFILE_EXCL);
  fs.renameSync(temporary,destination);
 }else{
  fs.copyFileSync(source,destination,fs.constants.COPYFILE_EXCL);
 }
 assert.equal(digest(destination),digest(source),'Observer copy differs: '+relative);
 report.controllerUpdates.push(relative);
}
for(const relative of [
 'runtime/TwoModuleSelectedRole3744.cs',
 'framework/launch/Start-Floor3744.cjs'
])ordinary(staging,relative);

for(const relative of [
 'runtime/runs','runtime/lower-floor-3744/backend/data','runtime/lower-floor-3744/backend/logs',
 'runtime/lower-floor-3744/client-profile/Saved/SaveGames','runtime/lower-floor-3744/role-backup'
])ensureDirectory(relative);
report.gameLaunched=false;
report.filesCopied=report.copied.length;
fs.writeFileSync(reportFile,JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify({candidate:report.candidate,copied:report.copied.length,retained:report.retained.length,preservedModified:report.preservedModified.length,deferred:report.deferred,controllerUpdates:report.controllerUpdates,gameLaunched:false},null,2));

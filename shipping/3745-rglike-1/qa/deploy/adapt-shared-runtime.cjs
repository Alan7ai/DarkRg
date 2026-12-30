'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto'),path=require('node:path');
const root=path.resolve(__dirname,'../..'),reference=path.resolve(root,'../..');
assert.equal(path.basename(root),'3745');
const referenceRuntime=path.join(reference,'runtime').replace(/\\/g,'/'),referenceRoot=reference.replace(/\\/g,'/');
const sha=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const reportPath=path.join(__dirname,'shared-runtime-receipt.json');
const prior=fs.existsSync(reportPath)?JSON.parse(fs.readFileSync(reportPath,'utf8')).files:[];
const preflight=JSON.parse(fs.readFileSync(path.join(__dirname,'shared-preflight-receipt.json'),'utf8')).files;
const reports=[];
function once(s,before,after){assert.equal(s.split(before).length,2,'Runtime adapter anchor missing: '+before);return s.replace(before,()=>after);}
function adapt(relative,transform){
 const target=path.join(root,relative),original=path.join(reference,relative);
 assert.equal(fs.realpathSync.native(target).toLowerCase(),target.toLowerCase());
 let current=fs.readFileSync(target,'utf8');
 const old=prior.find(f=>f.path===relative);
 if(old){
  assert.equal(sha(current),old.sha256,'Independent runtime adapter changes: '+relative);
  reports.push(old);return;
 }
 const expected=preflight.find(f=>f.path===relative)?.adaptedSHA256||sha(fs.readFileSync(original));
 assert.equal(sha(current),expected,'Private runtime source changed: '+relative);
 const updated=transform(current);
 const temp=target+'.'+crypto.randomUUID()+'.tmp';
 fs.writeFileSync(temp,updated,{flag:'wx'});fs.renameSync(temp,target);
 reports.push({path:relative,sha256:sha(updated)});
}
const q=s=>"'"+s.replace(/'/g,"''")+"'";
const borrowed=['FirewallGuard.ps1','WorldProbeArguments.ps1','ProbeProfile.ps1','ServerProbeGuard.ps1','SubsystemDiagnostics.ps1',
 'HostLifecycleV72.ps1','Manage-HostLifecycleV72Firewall.ps1','BluePedestalOverlay.ps1','MemoryGuard.ps1','JewelerFeatureCandidate.ps1',
 'TcpObservation.cs','MemoryObservation.cs','WindowEvidence.cs','MemoryEvidence.ps1','RuntimeNameScanner.cs','firewall-test-approval.json','firewall-isolation-validation.json'];
function useReference(s,names){
 for(const name of names)s=s.replaceAll("Join-Path $PSScriptRoot '"+name+"'","Join-Path "+q(referenceRuntime)+" '"+name+"'");
 return s;
}
adapt('runtime/Test-FirewallCopy3744.ps1',s=>{
 s=useReference(s,borrowed)
  .replace(/Join-Path \$PSScriptRoot 'client(?=[/'\\])/g,'Join-Path '+q(referenceRuntime)+" 'client")
  .replaceAll("Join-Path $PSScriptRoot 'patches\\","Join-Path "+q(referenceRuntime)+" 'patches\\")
  .replaceAll("Join-Path $project 'tools\\","Join-Path "+q(referenceRoot)+" 'tools\\")
  .replaceAll("Join-Path $project 'verify\\","Join-Path "+q(referenceRoot)+" 'verify\\");
 // This private entry is only for manual local play, using the exact old
 // firewall gate. Diagnostic and input-automation paths are inaccessible.
 return once(s,"$ErrorActionPreference='Stop'","$ErrorActionPreference='Stop'\nif($Run -and (-not $SelfServiceSession -or -not $InteractiveUI -or -not $TutorialInventory3032)){throw 'Private 3745 launch requires the manual inventory session'}");
});
adapt('runtime/Start-LocalGame3744.ps1',s=>useReference(s,['FirewallGuard.ps1','wfp-boot-state.json'])
 .replace("Join-Path $project 'tools/WfpGate/bin/Release/net8.0/WfpGate.exe'","Join-Path "+q(referenceRoot)+" 'tools/WfpGate/bin/Release/net8.0/WfpGate.exe'"));
adapt('runtime/Start-Floor3744.ps1',s=>{
 s=once(s,'$initial = Get-Content -Raw -LiteralPath $statePath | ConvertFrom-Json',
  '$initial = if(Test-Path -LiteralPath $statePath){Get-Content -Raw -LiteralPath $statePath | ConvertFrom-Json}');
 s=once(s,'$defaultWasRunning = -not $initial.floorCandidate -and [bool](Get-Process -Id $initial.pid -ErrorAction SilentlyContinue)',
  '$defaultWasRunning = $initial -and -not $initial.floorCandidate -and [bool](Get-Process -Id $initial.pid -ErrorAction SilentlyContinue)\n    if($defaultWasRunning){throw "Unsupported ordinary backend ownership in private candidate"}');
 return once(s,'$current = Get-Content -Raw -LiteralPath $statePath | ConvertFrom-Json',
  '$current = if(Test-Path -LiteralPath $statePath){Get-Content -Raw -LiteralPath $statePath | ConvertFrom-Json}');
});
adapt('backend/Restart-Floor3744Backend.ps1',s=>{
 s=once(s,"$state=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'run-state.json') -Raw | ConvertFrom-Json",
  "$statePath=Join-Path $PSScriptRoot 'run-state.json'\n$state=if(Test-Path -LiteralPath $statePath){Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json}");
 s=once(s,'$owned=Get-Process -Id $state.pid -ErrorAction SilentlyContinue',
  '$owned=if($state -and $state.pid){Get-Process -Id $state.pid -ErrorAction SilentlyContinue}');
 s=once(s,"if($owned){\n if($owned.ProcessName",[
  "if($owned){",
  " $entry=Get-CimInstance Win32_Process -Filter ('ProcessId='+$owned.Id)",
  " if($state.floorCandidate -ne 3744 -or -not $entry.CommandLine -or $entry.CommandLine.IndexOf($server,[StringComparison]::OrdinalIgnoreCase) -lt 0){throw 'Private backend command identity mismatch'}",
  " if($owned.ProcessName"
 ].join('\n'));
 s=once(s,'if($RetireFloor3744){return}',[
  'if($RetireFloor3744){return}',
  " if(@(Get-NetTCPConnection -State Listen -ErrorAction Stop | Where-Object {$_.LocalPort -in 18080,18081}).Count){throw 'Unowned lobby or discovery listener; private service was not started'}"
 ].join('\n'));
 return s;
});
adapt('tools/Build-TutorialInventoryEnvelope3744.cjs',s=>once(once(once(s,
 "function abortBoundMatch(store,config,prepared){\n config=roundConfig(config,prepared);",
 "function abortBoundMatch(store,config,prepared){\n config=roundConfig(config,prepared);\n if(!config.binding||JSON.stringify(prepared.binding)!==JSON.stringify(config.binding))throw Error('Prepared cleanup binding mismatch');"),
 "'../backend/src/store/match-inventory-capture.cjs'",
 "'../runtime/lower-floor-3744/backend/src/store/match-inventory-capture.cjs'"),
 "  const registry=read(path.join(root,'runtime/playable-loop-test-character.json'));\n  if(config.followSelection!==true&&(!registry.registeredCharacters.some(x=>x.accountId===config.accountId&&x.characterId===config.characterId)||config.characterId===registry.protectedCharacterId))throw Error('Cleanup role is not a registered test role');",
 "  if(config.followSelection!==true){\n   const registry=read(path.join(root,'runtime/playable-loop-test-character.json'));\n   if(!registry.registeredCharacters.some(x=>x.accountId===config.accountId&&x.characterId===config.characterId)||config.characterId===registry.protectedCharacterId)throw Error('Cleanup role is not a registered test role');\n  }"));
// Copy only the reviewed game settings file; no session/SaveGame data.
const settings='runtime/lower-floor-3744/client-profile/Saved/Config/Windows/GameUserSettings.ini';
if(!fs.existsSync(path.join(root,settings))){
 fs.mkdirSync(path.dirname(path.join(root,settings)),{recursive:true});
 fs.copyFileSync(path.join(reference,settings),path.join(root,settings),fs.constants.COPYFILE_EXCL);
}
fs.writeFileSync(reportPath,JSON.stringify({candidate:3745,files:reports,gameLaunched:false},null,2)+'\n');
console.log(JSON.stringify({candidate:3745,updated:reports.length,gameLaunched:false},null,2));

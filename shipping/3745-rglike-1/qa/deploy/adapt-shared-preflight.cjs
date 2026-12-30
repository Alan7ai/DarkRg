'use strict';
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const crypto=require('node:crypto');
const root=path.resolve(__dirname,'../..');
const reference=path.resolve(root,'../..');
assert.equal(path.basename(root),'3745');
const sharedRuntime=path.join(reference,'runtime').replace(/\\/g,'/');
const sharedRoot=reference.replace(/\\/g,'/');
const q=s=>"'"+s.replace(/'/g,"''")+"'";
const reports=[];
function sha(data){return crypto.createHash('sha256').update(data).digest('hex');}
function edit(relative,transform){
 const source=path.join(reference,relative),target=path.join(root,relative);
 assert.equal(fs.realpathSync.native(source).toLowerCase(),source.toLowerCase());
 const original=fs.readFileSync(source,'utf8');
 const changed=transform(original);
 assert.notEqual(changed,original,'No source edits for '+relative);
 if(fs.existsSync(target)){
  assert.equal(fs.realpathSync.native(target).toLowerCase(),target.toLowerCase());
  const current=fs.readFileSync(target,'utf8');
  if(current===changed){reports.push({path:relative,originalSHA256:sha(original),adaptedSHA256:sha(changed)});return;}
  assert.equal(current,original,'Private script has independent changes: '+relative);
 }
 fs.mkdirSync(path.dirname(target),{recursive:true});
 const temp=target+'.'+crypto.randomUUID()+'.tmp';
 fs.writeFileSync(temp,changed,{flag:'wx'});
 fs.renameSync(temp,target);
 reports.push({path:relative,originalSHA256:sha(original),adaptedSHA256:sha(changed)});
}
const client=s=>s.replace(/Join-Path \$PSScriptRoot 'client(?=[/'\\])/g,'Join-Path '+q(sharedRuntime)+" 'client");
const jeweler=s=>s.replace("Join-Path $PSScriptRoot 'JewelerFeatureCandidate.ps1'","Join-Path "+q(sharedRuntime)+" 'JewelerFeatureCandidate.ps1'");
const pedestal=s=>s.replace("Join-Path $PSScriptRoot 'BluePedestalOverlay.ps1'","Join-Path "+q(sharedRuntime)+" 'BluePedestalOverlay.ps1'");

edit('runtime/Test-Range3744.ps1',s=>client(s)
 .replace("Join-Path $PSScriptRoot 'lower-floor-3724/launcher-hashes.json'","Join-Path "+q(sharedRuntime)+" 'lower-floor-3724/launcher-hashes.json'")
 .replace('Join-Path $PSScriptRoot $script.name','Join-Path '+q(sharedRuntime)+' $script.name'));
edit('runtime/Test-AffixRework3744.ps1',s=>jeweler(s)
 .replace('Join-Path $project $file.path','Join-Path '+q(sharedRoot)+' $file.path'));
edit('runtime/Test-ArmFitFootmanOverlay3744.ps1',s=>jeweler(client(s))
 .replace(/Join-Path \$PSScriptRoot ("\.\.\/research\/[^"]+"|'\.\.\/research\/[^']+'|'(?:jeweler-socket-transaction-3710|tutorial-complete-hidden-20261108|ruins-cull-distance-host-3692|ruins-nav-bounds-host-3691|ruins-sky-host-3680)[^']*')/g,
  (_,resource)=>'Join-Path '+q(sharedRuntime)+' '+resource));
edit('runtime/Start-TwoModuleObservation3744.ps1',s=>jeweler(client(s))
 .replace("Join-Path $PSScriptRoot 'GuardedFileReplacement.ps1'","Join-Path "+q(sharedRuntime)+" 'GuardedFileReplacement.ps1'")
 .replace('After ready_for_manual_tutorial_entry','After lobby_ready')
 .replace('$monsterLod3715,$affixRework,$craftStones);','$monsterLod3715,$affixRework,$craftStones,$highRollerEntry);$env:DND_LOCAL_HIGHROLLER_ENTRY_3713=$highRollerEntry;')
 .replace('$env:DND_LOCAL_AFFIX_REWORK_3711,$env:DND_LOCAL_CRAFT_STONES_3712\n','$env:DND_LOCAL_AFFIX_REWORK_3711,$env:DND_LOCAL_CRAFT_STONES_3712,$env:DND_LOCAL_HIGHROLLER_ENTRY_3713\n'));
edit('runtime/Start-RefectoryPortals3744.ps1',client);
edit('runtime/Start-TutorialRoomCandidate3744.ps1',pedestal);
edit('runtime/Use-TutorialRoomCandidate3744.ps1',client);
edit('runtime/Start-LocalGame3744.ps1',client);
edit('runtime/TutorialInventoryCandidate3744.ps1',client);

// Entry possession is still proved by the original read-only scanner.
// Keep its run and ownership receipts in staging while checking the shared
// client's real executable path and the original manual-control authority.
edit('runtime/ui-automation/Invoke-NormalWorldMemoryInputProbe.ps1',s=>s
 .replace("Join-Path $PSScriptRoot 'manual-control.json'","Join-Path "+q(sharedRuntime+"/ui-automation")+" 'manual-control.json'")
 .replace("Join-Path $project 'runtime\\client\\DungeonCrawler\\Binaries\\Win64\\DungeonCrawler.exe'",
  "Join-Path "+q(sharedRuntime)+" 'client\\DungeonCrawler\\Binaries\\Win64\\DungeonCrawler.exe'"));
fs.writeFileSync(path.join(__dirname,'shared-preflight-receipt.json'),JSON.stringify({candidate:3745,gameLaunched:false,files:reports},null,2)+'\n');
console.log(JSON.stringify({candidate:3745,updatedScripts:reports.length,gameLaunched:false},null,2));

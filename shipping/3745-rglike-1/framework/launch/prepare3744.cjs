'use strict';
// Derive a private deployment chain. Never rewrite a frozen launcher or save.
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const ROOT=path.resolve(__dirname,'../..');
const instance='runtime/lower-floor-3744';
const absolute=s=>path.join(ROOT,s);
const read=s=>fs.readFileSync(absolute(s),'utf8').replace(/^\uFEFF/,'').replaceAll('\r\n','\n');
const json=s=>JSON.parse(read(s));
const hash=s=>createHash('sha256').update(fs.readFileSync(absolute(s))).digest('hex');
const baseline='runtime/lower-floor-3743/launcher-hashes.json';
const frozen=json(baseline);
assert.equal(hash(baseline),'8542d3f5c4611fd2f3c202316c7c9ee4c58b20de4a5437de0fd1461fcc6858f3');
for (const f of frozen) assert.equal(hash(f.path),f.sha256,f.path);
const old=json('runtime/lower-floor-3740/native/manifest.json').client;
const manifest=instance+'/native/manifest.json';
const {client}=json(manifest);
assert.equal(hash(client.path),client.sha256);
const build=instance+'/native/native-build.json';
const gradeConfig=require('../generation/client-grades.cjs').buildClientGrades();
assert.equal(json(build).gradeCatalog,gradeConfig.catalogHash,'3744 native grade catalog is stale');
assert.equal(json(build).outputSHA256,client.parentSHA256);
assert.equal(json(build).inputSHA256,old.parentSHA256);
const generated=new Set([manifest,build,client.path,'framework/launch/Read-TutorialBackendPublication3744.cjs',
  instance+'/backend/src/app/tutorial-death.cjs','framework/server/Watch-Death3744.ps1','framework/server/Read-Death3744.cjs',
  'framework/server/Watch-CourierJournal3744.ps1','framework/server/Publish-CourierSeal3744.cjs']);
const gradeFile=instance+'/native/grade-catalog.json';
write(gradeFile,JSON.stringify({...gradeConfig,requests:json('framework/generation/active-grades.json')})+'\n');
generated.add(gradeFile);
function write(relative,body) {
    assert(relative.includes('3744') && !relative.includes('..'));
    const file=absolute(relative);
    assert(!fs.lstatSync(file,{throwIfNoEntry:false})?.isSymbolicLink());
    if(fs.existsSync(file) && fs.readFileSync(file,'utf8')===body)return;
    fs.writeFileSync(file+'.new',body,{flag:'wx'});
    fs.renameSync(file+'.new',file);
}
function once(src,from,to) {
    assert.equal(src.split(from).length,2,from);
    return src.replace(from,()=>to);
}
const rename=s=>s.replaceAll('3743','3744').replaceAll('3740','3744');
for (const {path:file} of frozen) {
    if (file.includes('/lower-floor-3743/backend/')) {
        generated.add(rename(file));
        continue;
    }
    if (/^(runtime\/(Save-Floor|Watch-(Courier|TwoModule)|lower-floor-|Start-Floor.*cmd)|tools\/Read-TutorialBackendPublication)/.test(file)) continue;
    if (!/374[03]/.test(file)||file.includes('Read-Courier')) {generated.add(file);continue;}
    const dest=rename(file);
    let src=read(file);
    if (file.endsWith('3740.cs')) src=once(src,old.sha256,'CLIENT_DIGEST');
    if (file.endsWith('Get-LootClientManifest3740.ps1')) src=once(src,old.parentSHA256,'PARENT_DIGEST');
    src=rename(src).replace('CLIENT_DIGEST',client.sha256).replace('PARENT_DIGEST',client.parentSHA256);
    if(dest==='runtime/TwoModuleSelectedRole3744.cs'){
        // Every older core check stays in place. Derive the expected gameplay
        // module identities from this build, checking all modules in full.
        const {modules,actorCoreSHA256}=json(build);
        assert.deepEqual(modules.map(m=>m.module),['world-map','highroller-grade','highroller-loot','actor-catalog']);
        assert.equal(modules.flatMap(m=>m.patches).length,20);
        const fingerprints=modules.slice(0,-1).flatMap(m=>m.patches);
        for(const change of fingerprints){
            const before='"'+change.before.toUpperCase()+'"';
            const after='"'+change.after.toUpperCase()+'"';
            assert(src.includes(before) && after.length===before.length,change.symbol);
            src=src.replaceAll(before,after);
        }
        const actorPatches=modules.at(-1).patches;
        assert.deepEqual(actorPatches.map(p=>[p.rva,p.symbol,p.before]),[
            ['0x1500595d','DndFixedResourceActorCatalog3744','e82e460000'],
            ['0x15005d74','DndFixedConfiguredSpawnFamily3744','e8a7efffff'],
            ['0x15007f14','DndFixedConfiguredSpawnFamily3744','e807ceffff']
        ]);
        for (const patch of actorPatches) assert(/^e8[a-f\d]{8}$/.test(patch.after));
        assert(/^[a-f\d]{64}$/.test(actorCoreSHA256));
        src=once(src,'!=(ruinsMonster512?', '!=(highRollerLoot?"'+actorCoreSHA256+'":ruinsMonster512?');
        const verify=modules.map(m=>{
            assert(/^0x[a-f\d]+$/i.test(m.codeRva)&&Number.isSafeInteger(m.codeBytes)&&m.codeBytes>0);
            assert(/^[a-f\d]{64}$/.test(m.codeSHA256));
            return '       Hash(Read(h,image,'+m.codeRva+','+m.codeBytes+'))!="'+m.codeSHA256+'" ||';
        });
        const checkActors=actorPatches.map(p=>'       Convert.ToHexString(Read(h,image,'+p.rva+',5))!="'+p.after.toUpperCase()+'" ||');
        src=once(src,'   if(highRollerLoot && (',['   if(highRollerLoot && (',...verify,...checkActors].join('\n'));
        src=once(src,'public static class SelectedRoleRecord748 {',
            'public static class SelectedRoleRecord748 {\n'+read('framework/launch/GradeSample3744.cs.inc'));
        src=once(src,'try{return reader(h,unchecked((ulong)image.ToInt64()),expanded);}finally{CloseHandle(h);}',[
            'try{var result=reader(h,unchecked((ulong)image.ToInt64()),expanded);',
            '   if(expanded && result is System.Collections.Generic.Dictionary<string,object> row && row.ContainsKey("actors")){',
            '    try{row["grades"]=GradeSample3744(h,image);}catch(IOException){row["grades"]=null;}',
            '   }return result;}finally{CloseHandle(h);}'
        ].join('\n'));
    }
    if(dest==='runtime/Watch-CryptMonsterRegistry3744.ps1'){
        src=once(src,'NextCheckUtc = [DateTime]::MinValue',
            'NextCheckUtc = [DateTime]::MinValue\n        NextRegistryUtc = [DateTime]::MinValue\n        LastIdentityUtc = [DateTime]::MinValue');
        src=read('framework/launch/Save-ActorIdentity3744.ps1')+'\n'+src;
        src=once(src,' -or $State.Recorded.Count -eq 4','');
        const anchor="        $slot = Join-Path $PSScriptRoot 'lower-floor-3744/client-profile/Saved/SaveGames/DNDCryptTransit3728.sav'";
        src=once(src,anchor,[
          "        $identity = Join-Path $PSScriptRoot 'lower-floor-3744/client-profile/Saved/SaveGames/DNDActorIdentity3744.sav'",
          '        Save-DndActorIdentity3744 $RoundDirectory $identity $State',
          '        if ($now -ge $State.NextRegistryUtc) {',
          '            $State.NextRegistryUtc = $now.AddSeconds(10)',
          '            $sample = [TutorialSnapshotReader3035]::ReadAllSword3350($ClientId, $ClientStartTicks)',
          '            $incomplete = 0; $behavior = @{}; $phase = @{}',
          '            foreach ($actor in $sample.actors) {',
          '                if ($actor.nativeInitCompleted -ne 1) { $incomplete++ }',
          '                $behavior[[string]$actor.behaviorStatus]++',
          '                $phase[[string]$actor.phaseStatus]++',
          '            }',
          '            $timeline = [ordered]@{matchId=$State.Entry.MatchId;capturedUtc=$now.ToString("o");round=$sample.round;',
          '                count=$sample.count;capacity=$sample.capacity;overflow=$sample.overflow;invalidated=$sample.invalidated;',
          '                incomplete=$incomplete;behavior=$behavior;phase=$phase;grades=$sample["grades"]}',
          '            $gradePath=Join-Path $RoundDirectory "grade-catalog.json"',
          '            if ($null -ne $sample["grades"] -and -not [IO.File]::Exists($gradePath)) {',
          '                [IO.File]::Copy((Join-Path $PSScriptRoot "lower-floor-3744/native/grade-catalog.json"),$gradePath,$false)',
          '            }',
          '            $line=$timeline | ConvertTo-Json -Compress -Depth 4',
          '            [IO.File]::AppendAllText((Join-Path $RoundDirectory "registry-timeline.jsonl"), $line + [Environment]::NewLine)',
          '        }',anchor
        ].join('\n'));
    }
    if(dest==='backend/Restart-Floor3744Backend.ps1'){
        // The server writes a private readiness receipt. Only after checking
        // this child and its configuration publish ownership for normal cleanup.
        src=once(src,"$receipt=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'run-state.json') -Raw | ConvertFrom-Json",
            "$receipt=Get-Content -LiteralPath (Join-Path $instance 'run-state.json') -Raw | ConvertFrom-Json");
        src=once(src,"  $health | ConvertTo-Json",[
            "  if($receipt.event -cne 'service_ready' -or $receipt.address.address -cne '127.0.0.1' -or $receipt.address.port -ne 18080 -or $receipt.lobbyAddress.address -cne '127.0.0.1' -or $receipt.lobbyAddress.port -ne 18081){throw 'Unexpected 3744 service receipt'}",
            "  $ownerPath=Join-Path $PSScriptRoot 'run-state.json'",
            "  $pending=$ownerPath+'.'+[Guid]::NewGuid().ToString('N')+'.tmp'",
            "  try {",
            "   [IO.File]::WriteAllText($pending,($receipt | ConvertTo-Json -Depth 6))",
            "   [IO.File]::Move($pending,$ownerPath,$true)",
            "  } finally { if([IO.File]::Exists($pending)){[IO.File]::Delete($pending)} }",
            "  $health | ConvertTo-Json"
        ].join('\n'));
    }
    if(dest==='runtime/Use-TutorialRoomCandidate3744.ps1'){
        // An exiting process can still have a name but no path. Keep the
        // existing five-second limit and refuse deployment if still unknown.
        const unknown="throw 'Game process identity unavailable; resource files were not changed'";
        src=once(src,unknown,'if($watch.Elapsed.TotalSeconds -ge 5){'+unknown+'};$blocking+=,$p');
    }
    if(dest==='runtime/Start-Floor3744.ps1') src=once(src,'Test-Range3721.ps1','Test-Range3744.ps1');
    if(dest==='runtime/Start-TwoModuleObservation3744.ps1'){
        src=once(src,'$watch=Join-Path $PSScriptRoot $(', "$watch=Join-Path (Join-Path $PSScriptRoot '../framework/server/candidate-controller-3744') $(");
        src=once(src,'& $script -SessionDirectory','& $script -CourierBackendPort 18080 -SessionDirectory');
    }
    if(dest==='tools/LocalFloorProfile3744.cjs')
        src=once(src,"if (candidate && !['3739', '3744', '3744'].includes(candidate))","if (candidate !== '3744')");
    write(dest,src);
    generated.add(dest);
}
for (const file of require('../server/install-courier-controller.cjs').installController())
    generated.add(path.relative(ROOT,file).replaceAll('\\','/'));
const config='client-profile/Saved/Config/Windows/GameUserSettings.ini';
fs.mkdirSync(path.dirname(absolute(instance+'/'+config)),{recursive:true});
fs.mkdirSync(absolute(instance+'/backend/logs'),{recursive:true});
if(!fs.existsSync(absolute(instance+'/'+config))) fs.copyFileSync(absolute('runtime/lower-floor-3743/'+config),absolute(instance+'/'+config),fs.constants.COPYFILE_EXCL);
const hashes=instance+'/deployment-hashes.json';
write(hashes,JSON.stringify([...generated].sort().map(file=>({path:file,sha256:hash(file)})),null,2)+'\n');
let entry=read('runtime/Test-Range3721.ps1');
entry=once(entry,"'idle-sleep-3721/map' = 'pakchunk3716-Windows_3_P'",
    "'lower-floor-3744/map' = 'pakchunk3716-Windows_3_P'");
entry=once(entry,hash(baseline),'DEPLOYMENT_DIGEST').replaceAll('3743','3744');
entry=once(entry,'DEPLOYMENT_DIGEST',hash(hashes));
entry=once(entry,'3739,3740,3741,3742,3744','3739,3740,3741,3742,3743,3744');
entry=once(entry,'lower-floor-$candidate/launcher-hashes.json','lower-floor-$candidate/deployment-hashes.json');
entry=once(entry,"        $packs['lower-floor-3725/spawn'] = 'pakchunk4725-Windows_4_P'","        # Portal colors are supplied by the active round.");
entry=once(entry,'Get-LootClientManifest3740.ps1','Get-LootClientManifest3744.ps1');
entry=once(entry,"$ErrorActionPreference = 'Stop'","$ErrorActionPreference = 'Stop'\nif (-not $LowerFloor3744) { throw 'Private 3744 entry only' }");
write('runtime/Test-Range3744.ps1',entry);
console.log('3744 deployment files',generated.size);

'use strict';
// Non-interactive acceptance. The UE commandlets operate only on the local
// editor project. Neither restore nor client launch is part of this runner.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {spawnSync}=require('node:child_process');
const assert=require('node:assert/strict');
const {root,check,digest}=require('./evidence/baselines.cjs');
const out=path.resolve(root,'research/lower-floor-3744/Saved/Acceptance');
const runtime='runtime/lower-floor-3744';
const candidate=path.join(root,runtime);
const packDir=path.join(root,'research/lower-floor-3744/Saved/Package3744');
const python='python';
const zig=path.join(root,'tools/portable/zig-x86_64-windows-0.14.1/zig.exe');
const checks=[];
fs.mkdirSync(out,{recursive:true});
function run(name,program,args,env={}){
    const log=path.join(out,name+'.log');
    const result=spawnSync(program,args,{cwd:root,windowsHide:true,encoding:'utf8',
        env:{...process.env,...env},maxBuffer:32*1024*1024});
    const body=(result.stdout||'')+'\n'+(result.stderr||'')+(result.error?.stack??'');
    fs.writeFileSync(log,body);
    checks.push({name,pass:result.status===0,status:result.status,log:path.relative(root,log)});
    console.log(name,result.status===0?'passed':'failed');
    if(result.status!==0)console.error(body.slice(-1600));
    return result.stdout;
}
function list(dir) {
    const items=[];
    for(const f of fs.readdirSync(dir,{withFileTypes:true})){
        const full=path.join(dir,f.name);
        if(f.isSymbolicLink())throw new Error('Unexpected link '+full);
        if(f.isDirectory()){
            if(!f.name.startsWith('.')&&f.name!=='__pycache__')items.push(...list(full));
        }else if(f.isFile())items.push(path.relative(root,full).replaceAll('\\','/'));
    }
    return items.sort();
}
const before=check();
const scratch=fs.mkdtempSync(path.join(os.tmpdir(),'framework3744-'));
const staging={ZIG_GLOBAL_CACHE_DIR:path.join(scratch,'global'),ZIG_LOCAL_CACHE_DIR:path.join(scratch,'local')};
try{
    const node=run('node',process.execPath,['--test','--test-concurrency=2','--test-reporter=spec',
        ...list(__dirname).filter(p=>p.endsWith('.test.cjs')), 'tools/qa3744/audit.test.cjs']);
    run('archived-rounds',python,['-B','framework/evidence/replay.py','--self-test']);
    const evidence=run('archived-evidence',python,['-B','framework/evidence/replay.py']);
    run('registry','pwsh',['-NoProfile','-File','framework/actors/Run-ActorRegistryTests.ps1']);
    run('native-objects',python,['-B','framework/native/compile_gameplay.py']);
    const nativeDir=path.join(root,'research/lower-floor-3744/Saved/Native');
    const linkApp=path.join(scratch,'GameplayLinkTests.exe');
    run('native-publisher',process.execPath,['framework/native/portal-fixtures.cjs',path.join(scratch,'PortalFixtures.generated.hpp')]);
    run('native-link',zig,['c++','-target','x86_64-windows-gnu','-std=c++17','-O2','-Wall','-Wextra','-Werror',
        '-I',scratch,'-I','framework/native','framework/native/GameplayLinkTests.cpp',
        path.join(candidate,'native/DungeonGameplay3744.lib'),'-o',linkApp],
        {ZIG_GLOBAL_CACHE_DIR:path.join(root,'tools/zig-global-cache'),ZIG_LOCAL_CACHE_DIR:path.join(nativeDir,'cache')});
    run('native-link-test',linkApp,[]);
    const testApp=path.join(scratch,'courier.exe');
    run('box-compile',zig,['c++','-std=c++17','-Wall','-Wextra','-Werror','-pedantic','-O2','framework/actors/CourierRoomsTests.cpp','-o',testApp],staging);
    run('box',testApp,[]);
    run('journals','pwsh',['-NoProfile','-File','framework/server/Watch-CourierJournal3744.test.ps1']);
    if(process.argv.includes('--rebuild-ue'))run('ue',python,['-B','framework/ue/build.py']);
    run('ue-sources',python,['-B','-c',[
        'import sys,pathlib',
        'sys.path.insert(0,"framework/ue")',
        'import room_adapter',
        'target=pathlib.Path("research/lower-floor-3744/Saved/Package3744/room_graph_3744.py")',
        'assert room_adapter.generate()==target.read_text(encoding="utf-8"),"UE graph source changed; rebuild required"'
    ].join('\n')]);
    const fixtures=JSON.parse(run('ue-inputs',process.execPath,['framework/core/bridge.cjs']));
    assert(JSON.stringify(fixtures)===JSON.stringify(JSON.parse(fs.readFileSync(path.join(packDir,'plan-fixtures.json'),'utf8'))),
        'Plan serialization changed since the last UE check. Rebuild required.');
    const doors=fixtures.fixtures.reduce((n,p)=>n+p.events.length-55,0);
    assert(doors>0);
    run('controller',process.execPath,['framework/server/install-courier-controller.cjs']);
    const pwsh=path.join(root,'tools/portable/powershell-7.6.9/pwsh.exe');
    run('launcher-controller',pwsh,['-NoProfile','-File','framework/launch/Test-Controller3744.ps1']);
    run('client-modules',python,['-B','framework/native/test_production.py']);
    const launch=run('candidate-deployment',process.execPath,['framework/launch/Start-Floor3744.cjs','--backend-check']);
    const status=launch?.trim()?JSON.parse(launch):{};
    assert(status.preflightPassed && status.readyForClientLaunch && status.gameDeployment.verified && status.gameHostAttached);
    assert.equal(status.gameLaunched,false);
    assert.equal(status.gameDeployment.files,24);
    fs.writeFileSync(path.join(out,'preflight.json'),JSON.stringify(status,null,2)+'\n');
    const after=check();
    assert.deepEqual(before,after);
    const profile=JSON.parse(fs.readFileSync(path.join(candidate,'role-backup/validation.json'),'utf8'));
    digest(runtime+'/role-backup/before-3744.sqlite',profile.backup);
    assert.equal(profile.integrity,'ok');
    assert.equal(profile.foreignKeyViolations,0);
    assert.equal(profile.dataUnchanged,true);
    assert.deepEqual(profile.checkedTables,['characters','items','matches','settlements','express_items']);
    const logs=fs.readFileSync(path.join(packDir,'check.log'),'utf8');
    assert(!/DoesSaveGameExist\s+was pruned/.test(logs),'Courier permit or receipt lookup has no execution input');
    const ue=[
        '3744 timed room graph validation passed',
        '3744 verified shared inventory receiver, visit isolation, closing status and equipment socket',
        '3744 UE checked mounted item actor visibility and rejected all eight invalid cases',
        '3744 verified independent Ruins slots, Crypt door frame checks and tutorial identity observer',
        '3744 UE exercised two Ruins doors with reversed order, interrupted waits and an ambiguous third marker',
        '3744 UE validated round-bound player death records and rejected nonlethal changes',
        '3744 UE tested 10 native death playback, settle, fade and travel decisions',
        '3744 verified opening and closing visit 1 in the editor',
        '3744 verified opening and closing visit 2 in the editor',
        '3744 verified 2 GVAS round plans with 100 cells, 2200 values and stale plan clearing',
        '3744 UE verified room-aware 16m and 8m range decisions on both floors and reset',
        '3744 UE verified all four rotations of the Hallways probe against streamed navigation endpoints',
        '3744 UE verified both map projections, markers and rotated 2x2 rooms in two round plans',
        '3744 UE verified Crypt room outlines when a map texture is unavailable',
        '3744 UE accepted both matching visit receipts and rejected stale, absent and wrong-room receipts',
        '3744 UE verified '+doors+' paired doors across two Crypt plans',
        '3744 UE stream handles verified for A/D/S, multi-cell reuse and release request',
        '3744 UE retained both rooms across revisits and deferred the next plan until release'
    ];
    for(const msg of ue)assert(logs.includes(msg),msg);
    fixtures.fixtures.forEach((fixture,index)=>{
        const receipt=require('./layout/slot.cjs').decodeSlot(fs.readFileSync(path.join(packDir,'editor-death-'+index+'.sav')));
        assert.deepEqual(receipt,['DND3744.Death.1',...fixture.events.slice(1,4),'12.5','0.0']);
        const view=require('./layout/slot.cjs').decodeSlot(fs.readFileSync(path.join(packDir,'editor-death-view-'+index+'.sav')));
        assert.equal(view.length,10);
        assert.deepEqual(view.slice(0,5),['DND3744.DeathView.1',...fixture.events.slice(1,4),'settled']);
        assert(view.slice(7).every(v=>v.length && Number.isFinite(Number(v))));
    });
    assert.equal(digest(runtime+'/backend/src/app/tutorial-death.cjs'),digest('framework/server/tutorial-death.cjs'));
    assert(fs.readFileSync(path.join(packDir,'author.log'),'utf8').includes('Transit3723 receiver compiled and saved.'));
    const cooked=JSON.parse(fs.readFileSync(path.join(candidate,'gameplay/checkpoint-hashes.json'),'utf8'));
    assert.equal(cooked.length,3);
    for(const p of cooked)digest(runtime+'/gameplay/'+p.File,p.Hash);
    const toc=cooked.find(x=>x.File.endsWith('.utoc'));
    run('container',path.join(root,'tools/retoc-v0.1.5/retoc.exe'),['verify',path.join(candidate,'gameplay',toc.File)]);
    run('range-instance',python,['-B','framework/ue/build.py','verify-host']);
    const chunks=JSON.parse(fs.readFileSync(path.join(packDir,'runtime/readback/manifest.json'),'utf8')).chunk_paths;
    assert.deepEqual(Object.values(chunks).sort(),['LowerFloor/BP_DNDTransit3723.uasset','LowerFloor/L_CryptHallwayNav3742.umap',
        'LowerFloor/WBP_DNDCryptMap3744.uasset','Performance/BP_DNDIdleSleep.uasset']
        .map(file=>'../../../DungeonCrawler/Content/DNDLocal/'+file));
    assert.equal(digest(runtime+'/backend/src/app/tutorial-live-input.cjs'),digest('framework/layout/tutorial-live-input-3744.cjs'));
    assert.equal(digest(runtime+'/backend/src/store/courier-visit.cjs'),digest('framework/server/courier-visit.cjs'));
    const files=[...list(__dirname),...['backend/src','backend/config','gameplay','map','native'].flatMap(d=>list(path.join(candidate,d)))];
    const report={candidate:3744,createdUTC:new Date().toISOString(),baseline:after,checks,
        nodePass:Number(node?.match(/pass (\d+)/)?.[1]??0),ue,packages:cooked,
        history:checks.find(x=>x.name==='archived-evidence').pass?JSON.parse(evidence):null,
        profileAtCreation:{integrity:profile.integrity,verifiedTables:profile.checkedTables,backup:profile.backup},
        humanAcceptance:null,liveClientConnected:false,
        deployment:status.gameDeployment,readyForClientLaunch:status.readyForClientLaunch,
        unresolved:['live actor reclamation and both courier visits','DLAYOUT2 in-game spawner binding','real navigation and maps','runtime grade observations','end-to-end client gameplay']};
    fs.writeFileSync(path.join(out,'verification.json'),JSON.stringify(report,null,2)+'\n');
    if(!checks.every(x=>x.pass)||!report.nodePass)throw new Error('Check failed. See '+out);
    const filesManifest=files.map(file=>({path:file,sha256:digest(file)}));
    fs.writeFileSync(path.join(candidate,'component-hashes.json'),JSON.stringify(filesManifest,null,2)+'\n');
    console.log('Node passed:',report.nodePass,'Component files:',filesManifest.length,'Baseline:',after.results[0].dependencies);
}finally{
    if(path.dirname(scratch)===os.tmpdir()&&path.basename(scratch).startsWith('framework3744-'))fs.rmSync(scratch,{recursive:true,force:true});
}

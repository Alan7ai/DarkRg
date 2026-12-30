'use strict';

const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {createRequire} = require('node:module');
const {spawnSync} = require('node:child_process');
const {branch, candidate, compatibility, verifyRoot, protectedSources} = require('../../rglike/launch/scope.cjs');
const rglProof = require('../../rglike/launch/proof.cjs');

const root = path.resolve(__dirname, '../..');
const referenceRoot = path.resolve(root, '../..');
verifyRoot(root);
const instance = 'runtime/lower-floor-3744';
const backend = instance + '/backend';
const database = backend + '/data/local.sqlite';
const databaseBackup = instance + '/role-backup/before-3744.sqlite';
const saved = instance + '/client-profile/Saved/SaveGames';
const controller = 'framework/server/candidate-controller-3744';
const server = backend + '/src/server.cjs';
const nativeManifest = instance + '/native/manifest.json';
const nativeBuild = 'research/lower-floor-3744/Saved/Native';
const nativeUnits = ['DungeonActors3744.obj', 'DungeonCourier3744.obj', 'DungeonRuins3744.obj'];
const actorClasses = 'framework/generation/actor-classes-3745.json';
const release = instance + '/launcher-hashes.json';
const backendPort = 18444;
const planReader = 'framework/ue/plan_graph.py';
const cookOutput = 'research/lower-floor-3744/Saved/Package3744/runtime';
const packageName = 'pakchunk3744-Windows_22_P';

const overlays = [
    [instance+'/map', 'pakchunk3716-Windows_3_P'],
    ['runtime/map-markers-3722/overlay', 'pakchunk3722-Windows_3_P'],
    ['runtime/lower-floor-3723/gameplay', 'pakchunk3723-Windows_3_P'],
    ['runtime/lower-floor-3724/gameplay', 'pakchunk3724-Windows_4_P'],
    ['runtime/lower-floor-3726/material', 'pakchunk4726-Windows_5_P'],
    ['runtime/lower-floor-3728/gameplay', 'pakchunk3728-Windows_6_P'],
    ['runtime/lower-floor-3731/gameplay', 'pakchunk3731-Windows_9_P'],
    [instance + '/gameplay', packageName]
];

const dependencies = [
    'runtime/Start-Floor3744.cmd',
    'framework/launch/Start-Floor3744.cjs',
    'framework/launch/Start-Floor3745.cjs',
    'framework/launch/Start-Floor3745.cmd',
    'framework/launch/Test-SharedRuntime3745.ps1',
    'framework/launch/Read-TutorialBackendPublication3744.cjs',
    'framework/server/Watch-CourierJournal3744.ps1',
    'framework/server/Archive-Round3745.cjs',
    'framework/server/Read-BoundCourierJournal3744.cjs',
    'framework/server/Watch-Death3744.ps1',
    'framework/server/Read-Death3744.cjs',
    'framework/server/Publish-CourierSeal3744.cjs',
    controller + '/Save-Floor3744TransitEvidence.ps1',
    controller + '/Watch-TwoModuleObservation3744-3715.ps1',
    controller + '/Watch-TwoModuleObservation3744-3724.ps1',
    controller + '/Wait-StartedRound3744.ps1',
    controller + '/Read-Abandon3745.cjs',
    'qa/deploy/materialize.cjs',
    'qa/deploy/adapt-shared-preflight.cjs',
    'qa/deploy/adapt-shared-runtime.cjs',
    'qa/deploy/seal-private.cjs',
    'qa/deploy/refresh-observer.cjs',
    'qa/deploy/Test-ObserverFingerprints3745.ps1',
    'qa/deploy/Test-StartFlag3745.ps1',
    'runtime/Read-CourierJournal3740.cjs',
    'runtime/Watch-CryptMonsterRegistry3744.ps1',
    'runtime/RuntimeInputGraphScanner.cs',
    'runtime/TutorialItemDecoder3033.cs',
    'runtime/TutorialSnapshotReader3035.cs',
    'runtime/ui-automation/Invoke-NormalWorldMemoryInputProbe.ps1',
    'runtime/tutorial-room-candidate-3454/deployment-manifest.json',
    'runtime/tutorial-room-candidate-3454/pakchunk2810-Windows.ucas',
    'runtime/tutorial-room-candidate-3454/pakchunk2810-Windows.utoc',
    'research/evidence/3454-tutorial-room-candidate-audit.json',
    'runtime/two-module-portal-activation-only-20261107/deployment-manifest-2900.json',
    ...['pak','ucas','utoc'].map(ext=>'runtime/two-module-portal-activation-only-20261107/pakchunk2893-Windows_0_P.'+ext),
    'tools/Build-TutorialInventoryEnvelope3744.cjs',
    'runtime/Test-Range3744.ps1',
    'framework/launch/prepare3744.cjs',
    'framework/launch/GradeSample3744.cs.inc',
    'framework/generation/client-grades.cjs',
    instance+'/native/grade-catalog.json',
    instance+'/native/grade-catalog-rglike.json',
    instance+'/map/range-binding.json',
    'framework/ue/range_host.py',
    actorClasses,
    instance+'/deployment-hashes.json',
    'tools/Read-TutorialBackendPublication3743.cjs',
    'framework/layout/empty-plan.gvas',
    planReader,
    'research/evidence/asset-index.tsv',
    'research/evidence/3094-native-all-item-catalog.json',
    'research/evidence/ruins-5x5-20261108/generator/catalog.json',
    'research/evidence/ruins-3x3-20261108/assets/asset-exports.json',
    'research/evidence/lower-floors-3722/stair-placed-ruins.json',
    'research/evidence/map-generation-audit-20261107/Module-assets.json',
    'framework/layout/crypt-markers.json',
    'framework/layout/inferno-markers.json'
];

function ordinaryAt(base,relative,directory=false) {
    const absolute = path.resolve(base, relative);
    const projectRelative = path.relative(base, absolute);
    assert(!projectRelative.startsWith('..') && !path.isAbsolute(projectRelative), 'Path escapes the project: ' + relative);
    const entry = fs.lstatSync(absolute);
    const canonical = fs.realpathSync.native(absolute);
    const samePath = process.platform === 'win32'
        ? canonical.toLowerCase() === absolute.toLowerCase() : canonical === absolute;
    assert(!entry.isSymbolicLink() && samePath && (directory ? entry.isDirectory() : entry.isFile()),
        'Expected ordinary ' + (directory ? 'directory: ' : 'file: ') + relative);
    return absolute;
}
function ordinary(relative, directory = false) {
    return ordinaryAt(root,relative,directory);
}
function reference(relative,directory=false) {
    return ordinaryAt(referenceRoot,relative,directory);
}

function json(relative) {
    return JSON.parse(fs.readFileSync(ordinary(relative), 'utf8').replace(/^\uFEFF/, ''));
}

function digest(relative) {
    return crypto.createHash('sha256').update(fs.readFileSync(ordinary(relative))).digest('hex');
}

function fileTree(directory, pattern) {
    return fs.readdirSync(ordinary(directory, true), {withFileTypes: true}).flatMap(entry => {
        const child = directory + '/' + entry.name;
        if (entry.isDirectory()) return fileTree(child, pattern);
        return pattern.test(entry.name) ? [child] : [];
    });
}

function packageFiles() {
    const binding=json(instance+'/map/range-binding.json');
    assert.equal(digest(instance+'/map/pakchunk3716-Windows_3_P.ucas'),binding.mapContainerSHA256,
        '3744 entry level is not the one cooked with its range manager');
    assert.equal(digest(instance+'/gameplay/'+packageName+'.ucas'),binding.gameplayContainerSHA256,
        '3744 gameplay changed without rechecking its placed actor');
    return overlays.flatMap(([directory, basename]) => {
        const checkpoint = directory + '/checkpoint-hashes.json';
        const expected = json(checkpoint);
        const files = ['.pak', '.ucas', '.utoc'].map(extension => {
            const name = basename + extension;
            const file = directory + '/' + name;
            const rows = expected.filter(row => row.File === name);
            assert(rows.length === 1 && digest(file) === rows[0].Hash.toLowerCase(),
                'Overlay differs from its checkpoint: ' + file);
            return file;
        });
        return [checkpoint, ...files];
    });
}

function commonJsClosure(roots) {
    const files = new Set(roots);
    for (const relative of files) {
        if (!relative.endsWith('.cjs') && !relative.endsWith('.js')) continue;
        const file = ordinary(relative);
        const resolve = createRequire(file).resolve;
        const code = fs.readFileSync(file, 'utf8');
        for (const match of code.matchAll(/\brequire(?:\.resolve)?\(\s*(['"])(\.[^'"]+)\1\s*\)/g)) {
            files.add(path.relative(root, resolve(match[2])).split(path.sep).join('/'));
        }
    }
    return [...files];
}

function candidateManifest() {
    const native = fs.existsSync(path.join(root, nativeManifest)) ? json(nativeManifest) : null;
    const inputs = json(nativeBuild + '/sources.json');
    const deploymentFiles = json(instance+'/deployment-hashes.json').map(item => item.path);
    assert.equal(inputs.archive, instance + '/native/DungeonGameplay3744.lib');
    assert.equal(digest(inputs.archive), inputs.archiveSha256, 'Native library differs from compiled sources');
    assert.deepEqual(Object.keys(inputs.objects).sort(), nativeUnits);
    for (const name of nativeUnits) {
        assert.equal(digest(nativeBuild + '/' + name), inputs.objects[name], 'Stale native build: ' + name);
    }
    const paths = commonJsClosure([
        ...dependencies,
        'framework/shared-gameplay.json',
        ...require('../verify-shared.cjs').verify(root),
        ...deploymentFiles.filter(file => !file.startsWith('rglike/')),
        nativeBuild + '/sources.json',
        inputs.archive,
        nativeBuild + '/source/framework/native/RuinsCatalog3744.generated.hpp',
        ...nativeUnits.map(name => nativeBuild + '/' + name),
        ...fileTree('framework/native', /\.(?:cpp|hpp|py)$/),
        ...fileTree('framework/ue', /\.py(?:\.inc)?$/),
        'framework/ue/cooldown/whirlwind-v2.json',
        ...fileTree(backend + '/src', /\.cjs$/),
        ...fileTree(backend + '/config', /\.json$/),
        ...fileTree('research/evidence/descriptors', /\.descriptor\.bin$/),
        'research/lower-floor-3740/build_native.py',
        cookOutput + '/readback/manifest.json',
        ...Object.entries(json(cookOutput+'/readback/manifest.json').chunk_paths)
            .filter(([,name])=>name.endsWith('/Performance/BP_DNDIdleSleep.uasset')||
                name.endsWith('/Statue/Meshes/SM_Cursed_Shrine_Fortune_01.uasset')||
                name.endsWith('/DungeonCrawler/UI/DCUIFunctionLibrary.uasset')||
                name.includes('/DungeonCrawler/Data/Generated/V2/Spawner/Spawner/')||
                /\/DungeonCrawler\/UI\/Widgets\/Meta\/Lobby\/Play\/WB_(?:DungeonSelectV2(?:Slot)?Arena|DungeonSlot_TheArena|BtnDungeonList)\.uasset$/.test(name)||
                /\/DungeonCrawler\/UI\/Resources\/(?:Worldmap\/WorldMap_TheArena_BG|IconDungeon\/Icon_Dungeon_Arena)\.uasset$/.test(name)||
                name.includes('/DNDLocal/Roguelike/')||
                name.endsWith('/DNDLocal/LowerFloor/GE_DNDRglFinish3745.uasset')||
                /\/DNDLocal\/LowerFloor\/(?:WBP|BP|IA|IMC)_DNDRgl[^/]*\.uasset$/.test(name)||
                /\/DNDLocal\/Shrine\/M_GPT(Ivory|Limestone|Basalt)\.uasset$/.test(name)||
                ['BP_DNDTransit3723.uasset','WBP_DNDDevTools3745.uasset','WBP_DNDCryptMap3744.uasset',
                    'IA_DNDDevF13745.uasset','IMC_DNDDevF13745.uasset'].includes(path.posix.basename(name)))
            .map(([id])=>cookOutput+'/readback/chunks/'+id),
        ...['utoc','ucas'].map(ext=>cookOutput+'/'+packageName+'.'+ext),
        ...(native ? [nativeManifest, native.source, native.test, ...fileTree('framework/actors', /\.(?:cpp|hpp)$/)] : []),
        ...packageFiles()
    ]);
    // The installers contain source templates with require() calls resolved
    // by their destination modules. Hash the installers as files, separately.
    const protectedFiles = new Set([...paths, ...deploymentFiles, ...protectedSources(root)]);
    return {
        candidate,
        branch,
        compatibility,
        schema: 1,
        overlays: overlays.map(([directory, basename]) => ({directory, basename})),
        files: [...protectedFiles].sort().map(file => ({path: file, sha256: digest(file)}))
    };
}

function seal() {
    const manifest = candidateManifest();
    const directory = ordinary(instance, true);
    const destination = path.join(root, release);
    if (fs.existsSync(destination)) ordinary(release);
    const temporary = path.join(directory, '.launcher-' + crypto.randomUUID() + '.json');
    fs.writeFileSync(temporary, JSON.stringify(manifest, null, 2) + '\n', {flag: 'wx'});
    try {
        fs.renameSync(temporary, destination);
    } finally {
        if (fs.existsSync(temporary)) fs.unlinkSync(temporary);
    }
    return {candidate, branch, compatibility, manifest: release, entries: manifest.files.length};
}

function expectPlanSchema() {
    const reader = fs.readFileSync(ordinary(planReader), 'utf8');
    const versions = [...reader.matchAll(/B="(DND3744\.\d+)"/g)];
    assert.equal(versions.length, 1, 'Expected one plan schema in the UE reader');
    return versions[0][1];
}

function cookedPlan() {
    const expectedSchema = expectPlanSchema();
    const infernoSchema='DND3745.I';
    assert(fs.readFileSync(ordinary(planReader),'utf8').includes('B="'+infernoSchema+'"'),'Third-floor plan reader schema missing');
    const readback = cookOutput + '/readback';
    const asset = 'BP_DNDTransit3723.uasset';
    if (!fs.existsSync(path.join(root, readback, 'manifest.json'))) {
        return {asset, expectedSchema, sameContainer: false, schemaFound: false};
    }
    const matches = Object.entries(json(readback + '/manifest.json').chunk_paths)
        .filter(([id, name]) => /^[a-f0-9]+$/i.test(id) && path.posix.basename(name) === asset);
    assert.equal(matches.length, 1, 'Expected one cooked transition manager');
    const bytes = fs.readFileSync(ordinary(readback + '/chunks/' + matches[0][0]));
    const chunks = Object.entries(json(readback + '/manifest.json').chunk_paths);
    const mapChunks = chunks.filter(([, file]) => file.endsWith('/DNDLocal/LowerFloor/WBP_DNDCryptMap3744.uasset'));
    assert.equal(mapChunks.length, 1, 'Expected one map widget');
    const mapBytes = fs.readFileSync(ordinary(readback + '/chunks/' + mapChunks[0][0]));
    const exitSchema = 'DNDEXITS3745.1';
    assert(bytes.includes(Buffer.from(exitSchema)) && bytes.includes(Buffer.from('ReadExitMap3745')),
        'Missing round-bound exit map reader');
    for (const icon of ['PedestalPortal_Solo','PedestalPortal_Down_Solo','FixedStairEscape','FixedStairDown']) {
        assert(mapBytes.includes(Buffer.from('T_MinimapIcon_' + icon)), 'Missing native exit icon: ' + icon);
    }
    for (const name of ['IA_DNDDevF13745','IMC_DNDDevF13745']) {
        const inputs = chunks.filter(([id, file]) => /^[a-f0-9]+$/i.test(id) &&
            file.endsWith('/DNDLocal/LowerFloor/' + name + '.uasset'));
        assert.equal(inputs.length, 1, 'Expected one cooked developer input asset: ' + name);
        const assetBytes = fs.readFileSync(ordinary(readback + '/chunks/' + inputs[0][0]));
        assert(assetBytes.includes(Buffer.from(name)), 'Missing input asset identity: ' + name);
        if (name.startsWith('IMC_')) {
            assert(assetBytes.includes(Buffer.from('IA_DNDDevF13745')) && assetBytes.includes(Buffer.from('F1')),
                'Developer mapping must contain its F1 action');
        }
    }
    const sameContainer = ['.utoc', '.ucas'].every(extension =>
        digest(cookOutput + '/' + packageName + extension) === digest(instance + '/gameplay/' + packageName + extension));
    const schemaFound = bytes.includes(Buffer.from(expectedSchema + '\0')) ||
        bytes.includes(Buffer.from(expectedSchema + '\0', 'utf16le'));
    const infernoSchemaFound = bytes.includes(Buffer.from(infernoSchema+'\0')) ||
        bytes.includes(Buffer.from(infernoSchema+'\0','utf16le'));
    const ranges=Object.entries(json(readback+'/manifest.json').chunk_paths)
        .filter(([,name])=>name.endsWith('/Performance/BP_DNDIdleSleep.uasset'));
    assert.equal(ranges.length,1,'Expected room-aware range manager');
    const range=fs.readFileSync(ordinary(readback+'/chunks/'+ranges[0][0]));
    require('../verify-shared.cjs').verifyCooked(bytes,range,'ordinary');
    const binding=json(instance+'/map/range-binding.json');
    assert.equal(crypto.createHash('sha256').update(range).digest('hex'),binding.managerSHA256,
        'Range class differs from the class used to serialize the entry actor');
    for(const symbol of ['RangeTransit3744','PlanRoomOwners3744','RefreshRange3744'])
        assert(range.includes(Buffer.from(symbol)),'Missing room owner lookup '+symbol);
    const roguelike = rglProof.verifyCooked({chunks,range,ordinaryManager:bytes,
        read:id=>fs.readFileSync(ordinary(readback+'/chunks/'+id))});
    return {asset, expectedSchema, infernoSchema, exitSchema, sameContainer, schemaFound,infernoSchemaFound,roomOwners:true,rangeActorFields:binding.fields,roguelike};
}

function deployment(native) {
    const receipt = json(instance+'/native/native-build.json');
    assert.deepEqual(receipt.client,native.client);
    assert.equal(receipt.outputSHA256,native.client.parentSHA256);
    assert.equal(receipt.inputSHA256,native.baseSHA256);
    const stash = require(ordinary(backend+'/src/store/stash-pages.cjs'));
    assert.deepEqual([receipt.stashUI.initial,...receipt.stashUI.purchased],stash.pageIds,'Personal stash page mismatch');
    assert.deepEqual([0,...receipt.stashUI.prices],stash.prices,'Personal stash cost mismatch');
    assert.equal(receipt.buildSources['stash_ui.py'],digest('framework/native/stash_ui.py'),'Stale stash UI');
    assert.equal(receipt.buildSources['audio_entries.py'],digest('framework/native/audio_entries.py'),'Stale audio entry check');
    assert.deepEqual([receipt.audioEntries?.nullResult,receipt.audioEntries?.emptyResult],[false,true]);
    assert.equal(receipt.buildSources['ClassPreparations3745.cpp'],digest('framework/native/ClassPreparations3745.cpp'));
    const classDefaults=require(ordinary(backend+'/src/app/character-defaults.cjs'));
    const roster=['Barbarian','Bard','Cleric','Druid','Fighter','Ranger','Rogue','Sorcerer','Warlock','Wizard']
        .map(name=>'Id_PlayerCharacter_'+name);
    assert.deepEqual(classDefaults.supportedClasses().sort(),roster,'Missing playable class');
    const preparations=require(ordinary(backend+'/src/app/class-preparations.cjs'));
    for (const name of roster) {
        const initial=classDefaults.initializationPlan(name);
        preparations.selectedPreparations(initial.classId,initial);
    }
    rglProof.verifyNative(receipt,native);
    assert.deepEqual(receipt.modules.find(m=>m.module==='hoard-startup').patches.map(p=>[p.rva,p.before,p.symbol]),[
        ['0x6376ccd','e88eeb0600','DndFixedHoardBegin3745'],
        ['0x63763de','e81d943500','DndFixedHoardReading3745']
    ]);
    for(const name of ['HoardStartup3745.cpp','HoardTrace3745.hpp'])
        assert.equal(receipt.buildSources[name],digest('framework/native/'+name));
    assert(/^[a-f\d]{64}$/.test(receipt.buildSources['StartGate3745.hpp']),'Start gate source missing from native receipt');
    assert(/^[a-f\d]{64}$/.test(receipt.actorCoreSHA256));
    assert.equal(receipt.floorPolicy,digest('framework/generation/active-grades.json'));
    const grades=require('../generation/client-grades.cjs').buildClientGrades();
    assert.equal(receipt.gradeCatalog,grades.catalogHash,'3744 native grade catalog is stale');
    assert.deepEqual(json(instance+'/native/grade-catalog-rglike.json'),
        require('../../rglike/ruins/grade-policy.cjs').roguelikeGrades());
    assert.deepEqual(json(instance+'/native/grade-catalog.json'),{
        ...grades,
        requests:json('framework/generation/active-grades.json')
    });
    assert.equal(native.client.path,instance+'/native/DungeonCrawler.exe');
    assert.equal(native.client.sha256,digest(native.client.path),'Wrong 3744 client file');
    for(const [name,value] of Object.entries(receipt.buildSources)){
        const folder=name==='build_native.py'?'research/lower-floor-3740/':'framework/native/';
        const source=rglProof.adapter(name)??(name===path.basename(actorClasses)?actorClasses:folder+name);
        assert.equal(digest(source),value,'Stale native source '+name);
    }
    // Reuse the original read-only PowerShell chain from the private root.
    // Its shared client targets remain the original approved local copy.
    const shell=reference('tools/portable/powershell-7.6.9/pwsh.exe');
    const observerChecks={};
    for(const [key,test] of [['fingerprints','Test-ObserverFingerprints3745.ps1'],['startFlag','Test-StartFlag3745.ps1']]){
        const probe=spawnSync(shell,['-NoProfile','-File',ordinary('qa/deploy/'+test)],
            {cwd:root,encoding:'utf8',windowsHide:true,timeout:60000});
        if(probe.status!==0)throw Error(probe.stderr||probe.error?.message||test+' failed');
        const value=JSON.parse(probe.stdout.trim());
        assert.equal(value.Passed,true);
        assert.equal(value.GameLaunched,false);
        observerChecks[key]=value;
    }
    const result=spawnSync(shell,['-NoProfile','-File',ordinary('runtime/Start-Floor3744.ps1'),'-CheckOnly'],
        {cwd:root,encoding:'utf8',windowsHide:true,timeout:240000});
    if(result.status!==0)throw new Error(result.stderr||result.error?.message||'Deployment check failed');
    const info=JSON.parse(result.stdout.trim());
    assert.equal(info.Candidate,3744);
    assert.equal(info.ReadyForControlledDeployment,true);
    assert.equal(info.GameLaunched,false);
    assert.equal(info.ClientSHA256.toLowerCase(),native.client.sha256);
    assert.equal(info.Backend.Database,ordinary(database));
    assert.equal(info.Backend.Http,18080);
    assert.equal(info.Backend.Lobby,18081);
    assert.equal(info.Backend.Restarted,false);
    assert.equal(info.ClientProfile,ordinary(instance+'/client-profile',true));
    assert.deepEqual(info.Files.map(f=>f.Source),overlays.flatMap(([folder,name])=>
        ['ucas','pak','utoc'].map(ext=>ordinary(folder+'/'+name+'.'+ext))));
    const sharedPakRoot=reference('runtime/client/DungeonCrawler/Content/Paks',true);
    assert.deepEqual(info.Files.map(f=>f.Target),overlays.flatMap(([,name])=>
       ['ucas','pak','utoc'].map(ext=>path.join(sharedPakRoot,name+'.'+ext))));
    for(const [folder,name] of overlays){
        // The candidate's map/gameplay are revised and have their own
        // checkpoint hashes and cooked class/range-binding validation above.
        if(folder===instance+'/map'||folder===instance+'/gameplay')continue;
        for(const ext of ['ucas','pak','utoc'])
            assert.equal(digest(folder+'/'+name+'.'+ext),crypto.createHash('sha256').update(fs.readFileSync(reference(folder+'/'+name+'.'+ext))).digest('hex'),'Candidate overlay differs from baseline');
    }
    return {verified:true,client:native.client.path,clientSHA256:native.client.sha256,
        files:info.Files.length,http:info.Backend.Http,lobby:info.Backend.Lobby,observerChecks};
}

function runtimeReadiness() {
    const shell=reference('tools/portable/powershell-7.6.9/pwsh.exe');
    const result=spawnSync(shell,['-NoProfile','-File',ordinary('framework/launch/Test-SharedRuntime3745.ps1')],
        {cwd:root,encoding:'utf8',windowsHide:true,timeout:60000});
    if(result.status!==0)throw new Error(result.stderr||result.error?.message||'Private runtime preflight failed');
    const status=JSON.parse(result.stdout.trim());
    assert.equal(status.GameLaunched,false);
    assert.equal(status.ServicesStopped,false);
    return status;
}

function check() {
    const required=[
        [release,'Private launcher manifest has not been sealed.'],
        [instance+'/native/DungeonCrawler.exe','Private native client build is missing.'],
        [database,'Private player database is missing.'],
        [databaseBackup,'Independent player database backup is missing.']
    ];
    const blockers=required.filter(([file])=>!fs.existsSync(path.join(root,file))).map(([,reason])=>reason);
    if(blockers.length){
        packageFiles();
        return {candidate,branch,compatibility,preflightPassed:false,
            packagedPlan:cookedPlan(),readyForClientLaunch:false,blockers,gameLaunched:false};
    }
    const manifest = json(release);
    const current = candidateManifest();
    assert.equal(manifest.candidate, current.candidate, 'Unexpected candidate manifest');
    assert.equal(manifest.branch, current.branch, 'Roguelike branch has not been sealed with its own launcher manifest');
    assert.equal(manifest.compatibility,current.compatibility,'Unexpected wire compatibility');
    assert.equal(manifest.schema, current.schema, 'Unsupported launcher manifest schema');
    assert.deepEqual(manifest.overlays, current.overlays, 'Overlay order changed');
    const frozen = new Map(manifest.files.map(entry => [entry.path, entry.sha256]));
    assert.equal(manifest.files.length, frozen.size, 'Duplicate launcher manifest file');
    const changed = current.files.filter(entry => frozen.get(entry.path) !== entry.sha256);
    const omitted = new Set(current.files.map(entry => entry.path));
    const removed = manifest.files.filter(entry => !omitted.has(entry.path));
    assert(!changed.length && !removed.length, 'Changed launcher dependencies: ' +
        [...changed, ...removed].map(entry => entry.path).join(', '));

    // Loading the real capture helper also validates the runtime item catalog.
    // The static require() closure cannot see JSON files read through fs.
    const capture = require(ordinary('tools/Build-TutorialInventoryEnvelope3744.cjs'));
    assert.equal(typeof capture.envelope, 'function');
    assert.equal(typeof capture.abortBoundMatch, 'function');

    const db = ordinary(database);
    const backup = ordinary(databaseBackup);
    const olderProfiles = ['backend/data/local.sqlite', 'runtime/lower-floor-3743/backend/data/local.sqlite', database];
    const baselineDatabase = path.join(path.dirname(root), String(candidate), database);
    const identity = fs.statSync(db, {bigint: true});
    for (const other of [backup, baselineDatabase, ...olderProfiles.map(relative => path.join(referenceRoot, relative))]) {
        const stat = fs.statSync(other, {bigint: true, throwIfNoEntry: false});
        assert(!stat || identity.ino !== stat.ino || identity.dev !== stat.dev, 'Database shares file identity: ' + other);
    }
    const dbHeader = Buffer.alloc(16);
    const fd = fs.openSync(db, 'r');
    try {
        assert.equal(fs.readSync(fd, dbHeader), dbHeader.length, 'Missing SQLite header');
    } finally {
        fs.closeSync(fd);
    }
    assert.equal(dbHeader.toString('ascii'), 'SQLite format 3\0');
    ordinary(saved, true);
    const planSlot = saved + '/DNDRoundPlan3744.sav';
    const rooms = [
        {visit: 1, journal: saved + '/DNDCourierJournal3740.sav'},
        {visit: 2, journal: saved + '/DNDCourierJournal3744Visit2.sav'}
    ];
    for (const file of [planSlot, saved+'/DNDDeath3744.sav', ...rooms.map(room => room.journal)]) {
        if (fs.existsSync(path.join(root, file))) ordinary(file);
    }

    const native = fs.existsSync(path.join(root, nativeManifest)) ? json(nativeManifest) : null;
    if (native) {
        assert.equal(native.version, 3744, 'Unexpected native manifest version');
        assert.equal(native.kind, 'offline-gameplay', 'Unexpected native output type');
        assert.equal(native.archive, instance + '/native/DungeonGameplay3744.lib');
        assert.equal(native.nativeFormat, 'DLAYOUT2');
        assert.equal(typeof native.gameHostAttached, 'boolean', 'Native manifest lacks its host attachment status');
    }
    const packagedPlan = cookedPlan();
    const launchBlockers = [];
    if (!native?.gameHostAttached) launchBlockers.push('Ruins portal selection, actor registration and both courier inventories are compiled but not linked into a game client.');
    if (!native?.client?.path) launchBlockers.push('No supported 3744 client host entry has been verified.');
    const gameDeployment = native?.client && native.gameHostAttached ? deployment(native) : null;
    if (!packagedPlan.sameContainer || !packagedPlan.schemaFound || !packagedPlan.infernoSchemaFound) {
        launchBlockers.push('The cooked transition manager has not been verified against the current plan schema.');
    }
    const runtime=runtimeReadiness();
    if(!runtime.Ready)launchBlockers.push(...runtime.Blockers);
    return {
        candidate,
        branch,
        compatibility,
        preflightPassed: true,
        immutableDependencies: manifest.files.length,
        overlayContainers: manifest.overlays.map(entry => entry.basename),
        backend: {
            entry: server, database, httpPort: backendPort,
            lobbyPort: backendPort + 1, worldReceipt: backend + '/world-receipt.json'
        },
        clientProfile: instance + '/client-profile',
        planSlot,
        packagedPlan,
        rooms,
        controllers: [3715, 3724].map(variant => controller + '/Watch-TwoModuleObservation3744-' + variant + '.ps1'),
        nativeManifest: native ? nativeManifest : null,
        gameDeployment,
        runtime,
        referenceArchive: native?.archive,
        nativeObjects: nativeUnits,
        gameHostAttached: native?.gameHostAttached === true,
        readyForClientLaunch: !launchBlockers.length,
        blockers:launchBlockers,
        gameLaunched: false
    };
}

function createBackend(databasePath, log, worldReceipt, tcpPort) {
    const {createService} = require(ordinary(server));
    const {WorldService} = require(ordinary(backend + '/src/app/world-service.cjs'));
    return createService({
        database: databasePath, log, tcpPort,
        worldService: new WorldService({manifestPath: worldReceipt})
    });
}

async function runBackend(signal) {
    const result = check();
    assert(result.preflightPassed,'Seal and verify the complete private profile before starting a persistent backend');
    // The server's command entry derives the lobby port itself. Use the
    // library so the candidate can coexist with the ordinary local service.
    for (const file of [database + '-shm', database + '-wal', result.backend.worldReceipt, backend + '/logs/service.jsonl']) {
        if (fs.existsSync(path.join(root, file))) ordinary(file);
    }
    const logs = path.join(root, backend, 'logs');
    if (fs.existsSync(logs)) ordinary(logs, true);
    signal.throwIfAborted();
    const service = createBackend(ordinary(database), path.join(logs, 'service.jsonl'),
        path.join(root, result.backend.worldReceipt), result.backend.lobbyPort);
    try {
        const http = await service.start(backendPort);
        signal.throwIfAborted();
        const lobby = service.lobby.server.address();
        console.log(JSON.stringify({
            candidate, branch, compatibility, pid: process.pid, http, lobby,
            database, planSlot: result.planSlot, gameLaunched: false
        }, null, 2));
        await new Promise(resolve => {
            signal.addEventListener('abort', resolve, {once: true});
            process.once('SIGINT', resolve);
            process.once('SIGTERM', resolve);
        });
    } finally {
        await service.close();
    }
}

async function backendCheck() {
    // A fixture probe remains available while the private native image and
    // profile are being assembled. It never opens an existing player database.
    const preflight = check();
    packageFiles();
    const parent = ordinary(instance, true);
    const directory = fs.mkdtempSync(path.join(parent, '.backend-check-'));
    let service;
    try {
        service = createBackend(path.join(directory, 'test.sqlite'), path.join(directory, 'test.log'),
            path.join(directory, 'world-receipt.json'), 0);
        const http = await service.start(0);
        const lobby = service.lobby.server.address();
        assert.equal(http.address, '127.0.0.1');
        assert.equal(lobby.address, '127.0.0.1');
        const get = async route => {
            const response = await fetch('http://127.0.0.1:' + http.port + route, {signal: AbortSignal.timeout(5000)});
            assert(response.ok, 'Backend probe failed: ' + route);
            return response.json();
        };
        const status = await get('/__local/status');
        const discovery = await get('/dc/helloWorld');
        assert.equal(status.lobbyPort, lobby.port);
        assert.equal(discovery.port, lobby.port);
        assert.equal(status.worldAvailable, false);
        const {createPlan} = require('../core/session.cjs');
        const {eventsFor,exitMapEvents} = require('../core/bridge.cjs');
        const {encodeSlot, decodeSlot} = require('../layout/slot.cjs');
        const {record} = require(ordinary(backend + '/src/app/tutorial-live-input.cjs'));
        const {buildLayout, NATIVE_LAYOUT_3745} = require('../layout/publish.cjs');
        const source = record({matchId:'3744-preflight', accountId:'fixture', characterId:'test',
            nickname:'Test', classId:'Id_PlayerCharacter_Fighter', gender:1, level:1,
            characterRevision:1, equipmentRevision:1, wire44Hex:'01', items:[],
            equips:Array.from({length:6}, (_,i) => ({index:i+1,type:i<4?1:2}))}, '3744', 1);
        const built = buildLayout(source, undefined, NATIVE_LAYOUT_3745);
        const schema = built.out.subarray(0,8).toString('ascii');
        assert.equal(schema,json(nativeManifest).nativeFormat);
        const plan = createPlan({published:built.plan});
        const events = eventsFor(plan, built.plan.matchKey, built.generation);
        const infernoEvents = eventsFor(plan,built.plan.matchKey,built.generation,'inferno');
        const exits = exitMapEvents(plan,built.plan.matchKey,built.generation);
        assert.deepEqual(decodeSlot(encodeSlot(exits)),exits);
        assert.deepEqual(exits.slice(0,4),[preflight.packagedPlan.exitSchema,...events.slice(1,4)]);
        const exitCounts = Object.fromEntries(Object.keys(plan.floors).map(floor =>
            [floor, exits.slice(4).filter(row=>row.startsWith(floor+'|')).length]));
        assert(Object.values(exitCounts).every(n => n > 0 && n <= 50), 'Invalid map marker count');
        assert.deepEqual(decodeSlot(encodeSlot(events)), events);
        assert.deepEqual(decodeSlot(encodeSlot(infernoEvents)),infernoEvents);
        assert.equal(events[0], preflight.packagedPlan.expectedSchema, 'Published plan and UE reader use different schemas');
        assert.equal(infernoEvents[0],preflight.packagedPlan.infernoSchema,'Published third floor and UE reader use different schemas');
        const cells=Object.fromEntries(Object.entries(plan.floors).map(([floor,layout])=>[floor,layout.grid[0]*layout.grid[1]]));
        assert.deepEqual(cells,{ruins:25,crypt:25,inferno:25});
        const planProbe={schema:events[0],infernoSchema:infernoEvents[0],exitSchema:exits[0],exitCounts,
            nativeLayout:schema,cells,doorways:{crypt:Number(events[54]),inferno:Number(infernoEvents[54])}};
        planProbe.roguelike=rglProof.verifyRun(source,{matchKey:events[1],
            generation:Number(built.generation),planDigest:events[3]},plan.seed,preflight.packagedPlan.roguelike);
        return {...preflight, backendProbe: {http, lobby, temporaryDatabase: true}, planProbe};
    } finally {
        try {
            if (service) await service.close();
        } finally {
            const relative = path.relative(root, directory);
            assert.equal(path.dirname(ordinary(relative, true)), parent);
            fs.rmSync(directory, {recursive: true, force: true});
        }
    }
}

async function main([command, ...other]) {
    const usage = 'Usage: Start-Floor3745.cjs [--check | --backend-check | --backend | --seal-preview | --seal | --run | --restore]';
    if (other.length) throw new Error(usage);
    let result;
    switch (command ?? '--check') {
        case '--seal-preview': result = candidateManifest(); break;
        case '--seal': result = seal(); break;
        case '--check': result = check(); break;
        case '--backend-check': result = await backendCheck(); break;
        case '--backend': {
            const {withProfileLock} = require('../../rglike/launch/profile-lock.cjs');
            await withProfileLock(reference('tools/portable/powershell-7.6.9/pwsh.exe'), runBackend);
            return;
        }
        case '--run': {
            const status=check();
            if(!status.readyForClientLaunch)throw new Error(status.blockers.join('\n'));
            // The menu and the local match accept the same session's choice only.
            // Rotate this temporary selector after preflight, never a character save.
            const selection=saved + '/DNDRglTier3745.sav';
            if(fs.existsSync(path.join(root,selection))){
                const slot=ordinary(selection);
                const old=selection+'.previous';
                if(fs.existsSync(path.join(root,old)))ordinary(old);
                fs.renameSync(slot,path.join(root,old));
            }
            const launch=spawnSync(reference('tools/portable/powershell-7.6.9/pwsh.exe'),
                ['-NoProfile','-File',ordinary('runtime/Start-Floor3744.ps1'),'-Run'],
                {cwd:path.join(root,'runtime'),stdio:'inherit',windowsHide:true});
            if(launch.error)throw launch.error;
            process.exitCode=launch.status??1;
            return;
        }
        case '--restore': {
            // Restoration checks the sealed private source and delegates to
            // the original closed-client, exact-overlay-hash restore path.
            // A normal launch preflight would reject those staged overlays.
            assert.deepEqual(json(release),candidateManifest(),'Private restoration dependencies differ from seal');
            const restore=spawnSync(reference('tools/portable/powershell-7.6.9/pwsh.exe'),
                ['-NoProfile','-File',ordinary('runtime/Start-Floor3744.ps1'),'-Restore'],
                {cwd:path.join(root,'runtime'),stdio:'inherit',windowsHide:true});
            if(restore.error)throw restore.error;
            process.exitCode=restore.status??1;
            return;
        }
        default: throw new Error(usage);
    }
    console.log(JSON.stringify(result, null, 2));
}

main(process.argv.slice(2)).catch(error => {
    console.error(error.message);
    process.exitCode = 1;
});

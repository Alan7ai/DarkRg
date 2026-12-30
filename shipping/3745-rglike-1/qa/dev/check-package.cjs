'use strict';

// Read-only verification of the cooked developer tools and private launch seal.
// This script runs retoc get against existing containers without starting UE.
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');

const root = path.resolve(__dirname, '../..');
assert.equal(path.basename(root), '3745');
assert.equal(path.basename(path.dirname(root)), 'candidates');
const instance = 'runtime/lower-floor-3744';
const cook = 'research/lower-floor-3744/Saved/Package3744/runtime';
const gameplay = `${instance}/gameplay/pakchunk3744-Windows_22_P`;
const entry = `${instance}/map/pakchunk3716-Windows_3_P`;
const deployedClient = `${instance}/native/DungeonCrawler.exe`;
const deploymentSeal = `${instance}/deployment-hashes.json`;
// 3745 native hoard startup and count observations, reviewed against e9dbc8f6.
const originalClientSHA256 = '93573af4802a7964ecfdc60fffb177cc1c4e291ac2066a2533a9e5681f42496c';
const originalDeploymentSHA256 = 'd0dfb81d209b0e0a3054aa8925ae90a1cf133a3aebb2d119adb7962148c83cd1';
const hostChunk = 'e7f85a26470a8dd400000001';
const retoc = path.resolve(root, '../../tools/retoc-v0.1.5/retoc.exe');

function ordinary(relative) {
    const absolute = path.resolve(root, relative);
    const local = path.relative(root, absolute);
    assert(!local.startsWith('..') && !path.isAbsolute(local), `Path escapes candidate: ${relative}`);
    const canonical = fs.realpathSync.native(absolute);
    const samePath = process.platform === 'win32'
        ? canonical.toLowerCase() === absolute.toLowerCase() : canonical === absolute;
    assert(samePath && fs.lstatSync(absolute).isFile(), `Expected ordinary file: ${relative}`);
    return absolute;
}

const read = relative => fs.readFileSync(ordinary(relative));
const json = relative => JSON.parse(read(relative).toString('utf8').replace(/^\uFEFF/, ''));
const sha = data => crypto.createHash('sha256').update(data).digest('hex');
const digests = new Map();
function digest(relative) {
    if (!digests.has(relative)) digests.set(relative, sha(read(relative)));
    return digests.get(relative);
}

function containerChunk(stem, id) {
    assert.match(id, /^[a-f0-9]{24}$/i, 'Invalid IoStore chunk id');
    ordinary(`${stem}.ucas`);
    return execFileSync(retoc, ['get', ordinary(`${stem}.utoc`), id], {
        windowsHide: true, timeout: 30000, maxBuffer: 64 * 1024 * 1024
    });
}

function cookedAsset(name) {
    const manifest = json(`${cook}/readback/manifest.json`);
    const matches = Object.entries(manifest.chunk_paths).filter(([, target]) =>
        target === `../../../DungeonCrawler/Content/DNDLocal/${name}.uasset`);
    assert.equal(matches.length, 1, `Cooked asset missing or duplicated: ${name}`);
    const [[id]] = matches;
    const relative = `${cook}/readback/chunks/${id}`;
    const bytes = read(relative);
    const hash = sha(bytes);
    assert(bytes.length > 0, `Empty readback chunk: ${name}`);
    assert.equal(sha(containerChunk(gameplay, id)), hash, `Published gameplay chunk differs from readback: ${name}`);
    return {relative, bytes, hash};
}

function verifySymbols(asset, symbols) {
    const missing = symbols.filter(symbol => !asset.bytes.includes(Buffer.from(symbol, 'utf8')) &&
        !asset.bytes.includes(Buffer.from(symbol, 'utf16le')));
    assert.equal(missing.length, 0, `Cooked chunk ${asset.relative} lacks: ${missing.join(', ')}`);
}

function verifyOverlay(stem) {
    const checkpoint = json(`${path.posix.dirname(stem)}/checkpoint-hashes.json`);
    for (const extension of ['pak', 'ucas', 'utoc']) {
        const relative = `${stem}.${extension}`;
        const rows = checkpoint.filter(row => row.File === path.posix.basename(relative));
        assert.equal(rows.length, 1, `Expected one checkpoint entry: ${relative}`);
        assert.equal(digest(relative), rows[0].Hash.toLowerCase(), `Invalid checkpoint: ${relative}`);
    }
}

function verifyPair() {
    verifyOverlay(gameplay);
    verifyOverlay(entry);
    for (const extension of ['utoc', 'ucas']) {
        assert.equal(digest(`${cook}/${path.posix.basename(gameplay)}.${extension}`),
            digest(`${gameplay}.${extension}`), `Published package differs from build: ${extension}`);
    }
    const binding = json(`${instance}/map/range-binding.json`);
    const manager = cookedAsset('Performance/BP_DNDIdleSleep');
    assert.equal(binding.managerSHA256, manager.hash, 'Entry actor references a different manager class');
    assert.equal(binding.gameplayContainerSHA256, digest(`${gameplay}.ucas`));
    assert.equal(binding.mapContainerSHA256, digest(`${entry}.ucas`));
    assert.equal(binding.hostSHA256, sha(containerChunk(entry, hostChunk)), 'Published entry host differs from binding');
    return {gameplaySHA256: binding.gameplayContainerSHA256, mapSHA256: binding.mapContainerSHA256,
        managerSHA256: manager.hash, managerFields: binding.fields};
}

function verifyNative() {
    const manifest = json(`${instance}/native/manifest.json`);
    const receipt = json(`${instance}/native/native-build.json`);
    assert.deepEqual(receipt.client, manifest.client, 'Native manifest and receipt disagree');
    assert.equal(manifest.client.path, deployedClient);
    assert.equal(manifest.client.sha256, originalClientSHA256, 'Original native client manifest changed');
    assert.equal(digest(deployedClient), originalClientSHA256, 'Original private native client changed');
    assert.equal(digest(deploymentSeal), originalDeploymentSHA256, 'Original inner deployment dependencies changed');
    const entries = json(deploymentSeal);
    for (const {path: relative, sha256} of entries) {
        assert.equal(digest(relative), sha256, `Original deployment dependency changed: ${relative}`);
    }
    return {nativeSHA256: originalClientSHA256, deploymentSHA256: originalDeploymentSHA256,
        dependencies: entries.length};
}

function verifyLaunchSeal() {
    const manifest = json(`${instance}/launcher-hashes.json`);
    assert.equal(manifest.candidate, 3745);
    assert.equal(manifest.compatibility, 3744);
    assert.equal(manifest.schema, 1);
    const files = new Map(manifest.files.map(row => [row.path, row.sha256]));
    assert.equal(files.size, manifest.files.length, 'Duplicate launcher dependency');
    for (const [relative, expected] of files) {
        assert.match(expected, /^[a-f0-9]{64}$/i, `Invalid launcher digest: ${relative}`);
        assert.equal(digest(relative), expected, `Launcher dependency differs from seal: ${relative}`);
    }
    // Pin the existing launch wrappers and inner range gate. The outer manifest
    // implementation can be extended to seal the new readback, as usual.
    const originalGates = {
        'framework/launch/Start-Floor3745.cjs': '5eab6c0e090cc824bdcd36f28f78195df80cd542ff6a80fff90c69510f146dd2',
        'framework/launch/Start-Floor3745.cmd': '85f980294198e8b19ccc9b15708c32dea61555b53692560616e3168778eeafe7',
        'runtime/Start-Floor3744.ps1': '05a70892ddde4aaf88f5b49b2ad1345fe06e751c1631979f52eb0a62ce25df65',
        'runtime/Test-Range3744.ps1': '6e7afc7673a25f8fa6101cdf4ae6d14c4255ed47835cf58cb4c6acff10c7947f',
        'framework/launch/Test-SharedRuntime3745.ps1': '805d60d51c7a9cd51fa25548efa56cc4119a83fd7ef63f20986766658cb673e1'
    };
    for (const [relative, original] of Object.entries(originalGates)) {
        assert.equal(files.get(relative), original, `Original launch gate differs: ${relative}`);
    }
    const originalOverlayOrder = [entry, 'runtime/map-markers-3722/overlay/pakchunk3722-Windows_3_P',
        'runtime/lower-floor-3723/gameplay/pakchunk3723-Windows_3_P',
        'runtime/lower-floor-3724/gameplay/pakchunk3724-Windows_4_P',
        'runtime/lower-floor-3726/material/pakchunk4726-Windows_5_P',
        'runtime/lower-floor-3728/gameplay/pakchunk3728-Windows_6_P',
        'runtime/lower-floor-3731/gameplay/pakchunk3731-Windows_9_P', gameplay];
    assert.deepEqual(manifest.overlays.map(row => `${row.directory}/${row.basename}`), originalOverlayOrder);
    const required = [deployedClient, deploymentSeal, 'framework/launch/Start-Floor3744.cjs',
        'framework/ue/plan_graph.py', 'framework/ue/range_host.py', `${instance}/map/range-binding.json`,
        'framework/ue/whirlwind.py', 'framework/ue/whirlwind_graph.py', 'framework/ue/skill_trace.py',
        'framework/ue/abandon.py', 'framework/native/DeathRound3744.hpp', 'framework/server/Archive-Round3745.cjs',
        'framework/server/candidate-controller-3744/Read-Abandon3745.cjs',
        `${instance}/backend/src/app/tutorial-abandon.cjs`,
        `${cook}/readback/manifest.json`,
        cookedAsset('Performance/BP_DNDIdleSleep').relative,
        cookedAsset('LowerFloor/BP_DNDTransit3723').relative,
        cookedAsset('LowerFloor/WBP_DNDDevTools3745').relative,
        cookedAsset('LowerFloor/IA_DNDDevF13745').relative,
        cookedAsset('LowerFloor/IMC_DNDDevF13745').relative,
        ...originalOverlayOrder.flatMap(stem => [`${path.posix.dirname(stem)}/checkpoint-hashes.json`,
            ...['pak', 'ucas', 'utoc'].map(extension => `${stem}.${extension}`)]),
        ...['utoc', 'ucas'].map(extension => `${cook}/${path.posix.basename(gameplay)}.${extension}`)];
    for (const relative of required) assert(files.has(relative), `Missing required launch dependency: ${relative}`);
    return {dependencies: files.size, overlayCount: manifest.overlays.length};
}

const results = {};
for (const [name, check] of Object.entries({
    entryAndGameplay: verifyPair,
    native: verifyNative,
    rogueAndTutorialExit() {
        const manager = cookedAsset('LowerFloor/BP_DNDTransit3723');
        verifySymbols(manager, [
            'BindRogueActions3745', 'RetireRogueActions3745', 'GA_Rupture_C', 'GA_Hide_C',
            'State.Character.Act.Skill.Activate', 'State.Character.Act.Skill.Animating',
            'GetActiveEffects', 'RemoveActiveGameplayEffect', 'GE_Inf_TagOnly_C',
            'AttachSkillEffects3745', 'ObserveSkillEffect3745', 'StopSkillEffects3745',
            'WaitGameplayEffectAppliedToActor', 'GetGrantedTags', 'EffectContextGetInstigatorActor',
            'EffectContextGetEffectCauser', 'ObserveSkillTraceHealth3745', 'FlushSkillTrace3745',
            'DNDSKILL3745.1', 'SkillHealth3745=coincident', 'SkillTraceHitEffects3745',
            'BindAbandonRound3745', 'RecordAbandon3745', 'DND3745.Abandon.1', 'level-transition'
        ]);
        verifySymbols({relative: deployedClient, bytes: read(deployedClient)}, ['DNDQUIT1', 'abandon-ready.bin']);
        return {sha256: manager.hash};
    },
    exitMap() {
        const asset = cookedAsset('LowerFloor/WBP_DNDCryptMap3744');
        verifySymbols(asset, ['ExitCount', 'ExitFloor', 'ExitIcons',
            'T_MinimapIcon_PedestalPortal_Solo', 'T_MinimapIcon_PedestalPortal_Down_Solo',
            'T_MinimapIcon_FixedStairEscape', 'T_MinimapIcon_FixedStairDown']);
        return {sha256: asset.hash};
    },
    widget() {
        const asset = cookedAsset('LowerFloor/WBP_DNDDevTools3745');
        verifySymbols(asset, ['RefreshTools', '开发者工具', 'Home  收起', '无敌模式', '已开启',
            '已关闭', 'F1 切换无敌状态', '无敌已开启 · Home']);
        assert(!asset.bytes.includes(Buffer.from('End 切换无敌状态','utf16le')));
        return {sha256: asset.hash};
    },
    input() {
        const action = cookedAsset('LowerFloor/IA_DNDDevF13745');
        const mapping = cookedAsset('LowerFloor/IMC_DNDDevF13745');
        verifySymbols(action, ['IA_DNDDevF13745']);
        verifySymbols(mapping, ['IMC_DNDDevF13745', 'IA_DNDDevF13745', 'F1']);
        return {action: action.hash, mapping: mapping.hash};
    },
    transition() {
        const asset = cookedAsset('LowerFloor/BP_DNDTransit3723');
        verifySymbols(asset, ['ReadExitMap3745', 'DNDExitMap3745', 'DNDEXITS3745.1',
            'UpdateRuinsMap3745', 'CheckGroup3745', 'ChooseCryptBoss3745', 'FilterCryptGroup3745',
            'FilterInfernoGroups3745', 'ChooseInfernoGroup3745', 'ObserveDominionHoard3745',
            'CheckTreasureExit3745', 'TreasureExitAccepted3745', 'WatchWhirlwind3745',
            'FinishWhirlwind3745', 'TriggerBossScene3745']);
        verifySymbols(asset, ['WBP_DNDDevTools3745', 'RefreshTools', 'PollDevTools3745',
            'SetDevImmunity3745', 'AddLooseGameplayTags', 'RemoveLooseGameplayTags', 'State.Immune.Damage',
            'ProcessDevKeys3745', 'StopDevTools3745', 'Home', 'IsInputKeyDown', 'GetGameplayTagCount',
            'CaptureDevF13745','ReleaseDevF13745','IMC_DNDDevF13745','IA_DNDDevF13745',
            'ShowNextFloor3745', '正在进入第二层…', '正在进入第三层…',
            'ScanFloorConnectors3745','BP_InfernoModuleConnector','Id_Props_InfernoModuleConnector',
            'CompleteCourierInteraction3745','prior-visit-inventory','activating-page']);
        return {sha256: asset.hash};
    },
    launchSeal: verifyLaunchSeal
})) {
    try {
        results[name] = {passed: true, ...check()};
    } catch (error) {
        results[name] = {passed: false, error: error.message};
    }
}
const passed = Object.values(results).every(result => result.passed);
console.log(JSON.stringify({candidate: 3745, passed, gameLaunched: false, results}, null, 2));
process.exitCode = passed ? 0 : 1;

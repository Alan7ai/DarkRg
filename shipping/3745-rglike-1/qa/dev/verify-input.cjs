'use strict';

// Check archived default mappings and candidate source without launching the game.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const candidate = path.resolve(__dirname, '../..');
const workspace = path.resolve(candidate, '../..');
assert.equal(path.basename(candidate), '3745');
const evidenceDirectory = 'runtime/runs/FirewallStartup-20261106-193614';
const defaultsPath = `${evidenceDirectory}/normal-world-player-raw-latest.json`;
const bindingsPath = `${evidenceDirectory}/normal-world-readonly-input-binding-probe.json`;

function readJson(relative) {
    return JSON.parse(fs.readFileSync(path.join(workspace, relative), 'utf8').replace(/^\uFEFF/, ''));
}

const defaults = readJson(defaultsPath);
const observed = readJson(bindingsPath);
assert.equal(observed.Mode, 'observe_only');
assert.equal(observed.WorldStage, 'Dungeon');
const contexts = defaults.DirectControllers.flatMap(controller => controller.ActiveContextDetails);
const recorded = contexts.map(context => context.DefaultMappingEvidence).filter(Boolean);
const effective = observed.EffectiveMappingEvidence;
const bindings = observed.InputBindingEvidence;
assert.equal(effective.Mappings.length, effective.Count);
assert.equal(bindings.Bindings.length, bindings.Count);

const defaultRows = recorded.flatMap(context => {
    assert.equal(context.Status, 'default_mapping_snapshot');
    assert.equal(context.Mappings.length, context.Count);
    return context.Mappings.map(mapping => ({context: context.ContextName, mapping}));
});

function actionName(row) {
    const matches = bindings.Bindings.filter(binding => binding.Action === row.Action &&
        binding.ReferenceStatus === 'weak_index_serial_validated');
    const names = [...new Set(matches.map(binding => binding.ActionName))];
    assert.equal(names.length, 1, `Expected one resolved action for ${row.KeyName}`);
    return names[0];
}

const originalBindings = Object.entries({F6: 'IA_TestCmd', F7: 'IA_TestItemInjection'}).map(([key, expected]) => {
    const original = defaultRows.filter(row => row.mapping.KeyName === key);
    const candidateRows = effective.Mappings.filter(row => row.KeyName === key);
    assert.equal(original.length, 1, `Expected one default mapping for ${key}`);
    assert.equal(candidateRows.length, 1, `Expected one effective mapping candidate for ${key}`);
    assert.equal(original[0].context, 'IMC_KBM_PlayerController');
    assert.equal(actionName(original[0].mapping), expected);
    assert.equal(actionName(candidateRows[0]), expected);
    return {
        key, action: expected, defaultContext: original[0].context,
        defaultIndex: original[0].mapping.Index, effectiveCandidateIndex: candidateRows[0].Index
    };
});

const keyAvailability = ['Home', 'F1', 'End'].map(key => {
    const defaultMatches = defaultRows.filter(row => row.mapping.KeyName === key).length;
    const effectiveCandidateMatches = effective.Mappings.filter(row => row.KeyName === key).length;
    assert.equal(defaultMatches, 0, `${key} already mapped in archived defaults`);
    assert.equal(effectiveCandidateMatches, 0, `${key} mapped in the archived effective candidate snapshot`);
    return {key, defaultMatches, effectiveCandidateMatches};
});

function candidateSource(file) {
    return fs.readFileSync(path.join(candidate, 'framework/ue', file), 'utf8');
}

const graph = candidateSource('dev_graph.py').replace(/^\s*#.*$/gm, '');
const tools = candidateSource('dev_tools.py');
const sections = new Map();
for (const block of graph.split(/^g\s*=\s*u\.BlueprintGraphEditor\.get_graph_editor_by_name\(bp,\s*"/m).slice(1)) {
    const [name, ...body] = block.split('"');
    sections.set(name, body.join('"').replace(/\s+/g, ''));
}
function expectGraph(name, ...parts) {
    const body = sections.get(name);
    assert(body, `Missing graph ${name}`);
    for (const part of parts) assert(body.includes(part), `${name} missing ${part}`);
}

// Only Home is sampled. F1 arrives on the Started edge of a temporary action.
const polling = [...graph.matchAll(/(\w+)\s*=\s*value\("PlayerController",\s*"IsInputKeyDown",\s*self=dev_controller,\s*Key="([^"]+)"\)/g)]
    .map(match => ({parameter: match[1], key: match[2]}));
assert.deepEqual(polling, [{parameter: 'HomeDown', key: 'Home'}]);
assert.deepEqual([...graph.matchAll(/\bKey\s*=\s*"([^"]+)"/g)].map(m => m[1]), ['Home']);
assert.deepEqual([...graph.matchAll(/\(dev_action,\s*"([^"]+)"\)/g)].map(m => m[1]), ['Started']);
assert.equal(graph.match(/"AddMappingContext"/g)?.length, 1);
assert.equal(graph.match(/"RemoveMappingContext"/g)?.length, 1);
assert(!/EndDown|DevEndHeld3745|ClearAllMappings|SetInputMode|SetGamePaused/.test(graph + tools));
assert.match(tools, /set_editor_property\("block_input",\s*False\)/);
assert.match(graph, /bIgnoreAllPressedKeysUntilRelease=True,bForceImmediately=True,bNotifyUserSettings=False/);
expectGraph('EventGraph', 'branch((dev_action,"Started"),get("DevExpanded3745"))',
    '"IsInViewport"', '"K2_GetPawn"', 'store(dev_pressed,"DevF1Queued3745","true")');
expectGraph('CaptureDevF13745', 'branch(entry(),get("DevExpanded3745"))', '"IsInViewport"',
    '"K2_GetPawn"', '"HasMappingContext"', '"EnableInput"', '"AddMappingContext"',
    'MappingContext=dev_context,Priority="2147483647",Options=dev_options');
expectGraph('ReleaseDevF13745', 'store(entry(),"DevF1Queued3745","false")',
    '"RemoveMappingContext"', 'MappingContext=dev_context,Options=dev_options',
    '"DisableInput"', 'reset_ref(dev_release,"DevInput3745")');
expectGraph('RefreshDevTools3745', 'dev_run(dev_expanded,"CaptureDevF13745")',
    'dev_run(dev_collapsed,"ReleaseDevF13745")');
expectGraph('PollDevTools3745', 'dev_run(dev_detached,"ReleaseDevF13745")',
    'F1Down=get("DevF1Queued3745")', 'store(dev_processed,"DevF1Queued3745","false")');
expectGraph('StopDevTools3745', 'dev_run(dev_stop,"ReleaseDevF13745")');

const widget = candidateSource('dev_widget.py');
const expectedCaptions = ['Home  收起', 'F1', 'F1 切换无敌状态', '无敌已开启 · Home'];
for (const caption of expectedCaptions) {
    assert(widget.includes(`"${caption}"`), `Missing developer overlay caption: ${caption}`);
}
assert(!/\b(?:End|F[67])\b/.test(widget), 'Overlay still shows an old or occupied key');
assert.match(widget, /text\("GodShortcut",[^\n]+"F1"/);
assert.deepEqual([...widget.matchAll(/key\.import_text\("([^"]+)"\)/g)].map(m => m[1]), ['F1']);
assert.equal(widget.match(/\.map_key\(/g)?.length, 1);
assert.match(widget, /mapping\.map_key\(action, key\)/);

const report = {
    passed: true,
    historicalEvidence: {
        date: '2026-11-06', worldStage: observed.WorldStage,
        defaultSource: defaultsPath, effectiveCandidateSource: bindingsPath,
        activeContexts: contexts.length, contextsWithDefaultMappings: recorded.length,
        defaultMappingRows: defaultRows.length, effectiveCandidateRows: effective.Count,
        effectiveMappingAcceptedByOriginalProbe: effective.EffectiveMappingAccepted,
        originalBindings, keyAvailability
    },
    candidateSource: {polling, captions: expectedCaptions, temporaryMapping: {
        key: 'F1', event: 'Started', priority: 2147483647, blockOtherInputs: false,
        releaseOn: ['collapse', 'detach', 'stop']
    }},
    limitation: '只核对 2026-11-06 历史键位和 3745 源脚本。一个历史活动映射上下文缺少默认映射记录，历史探针未确认运行时有效映射。无法据此判定当前自定义键位、客户端其他输入路径或 F1 实际拦截和恢复效果。'
};

const json = JSON.stringify(report, null, 2) + '\n';
if (process.argv.includes('--stdout')) process.stdout.write(json);
else {
    fs.writeFileSync(path.join(__dirname, 'input-bindings-f1.json'), json, 'utf8');
    console.log('3745 historical F6/F7 bindings and Home/F1 overlay source verified.');
}

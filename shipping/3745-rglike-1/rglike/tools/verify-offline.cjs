'use strict';

const fs = require('node:fs');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
const {parseArgs} = require('node:util');
const {performance} = require('node:perf_hooks');

const root = path.resolve(__dirname, '..');
const project = path.resolve(root, '../../..');
const defaultPython = 'python';
const zig = path.join(project, 'tools/portable/zig-x86_64-windows-0.14.1/zig.exe');

function files(kind, list) {
    return list.trim().split(/\s+/).map(file => ({file, kind, tier: 'light'}));
}

// Reviewed entry points. Discovery compares this list to the source tree on every run.
const suites = [
    ...files('python', `
    arena/test_arena_entry.py
    fatal/manager_test.py
    shop/lodge_test.py
    shop/shelf_test.py
    shop/spawn_test.py
    tests/standalone_world/fatal_watcher_check.py
    tests/builds_integrity/test_traits.py
    tests/builds_integrity/test_trait_owner.py
    tests/choice_access/test_interaction.py
    tests/choice_access/test_modal.py
    tests/director/test_director.py
    tests/escape_path/test_escape_path.py
    tests/map_visibility/test_manager.py
    tests/map_visibility/test_surface.py
    tests/play_timer/test_long_director.py
    tests/room_risk/test_inferno_population.py
    tests/room_risk/test_room_transfer.py
    tests/room_risk/test_verified_start.py
    tests/room_risk/test_early_start.py
    tests/stage_targets/test_actor_lifecycle.py
    tests/stage_targets/test_boundary_return.py
    tests/stage_targets/test_stage_targets.py
    tests/surface_safety/test_surface_safety.py
    tests/threshold_edges/test_threshold_edges.py
    tests/threshold_edges/test_observed_identity.py
    ue_boundary/test_boundary.py
    ue_combat/test_boss_loot.py
    ue_combat/test_combat_graph.py
    ue_input/test_author_input.py
    ue_rooms/test_room_capture.py
    ue_secrets/test_native_links.py
    ue_shield/test_adapter.py
    ue_treasure/test_final_vault.py
    ue_navigation/test_nav_sampling.py
    ue_traits/test_traits_author.py
    ue_ui/test_author_ui.py
    `),
    ...files('node', `
    controller/archive-evidence.test.cjs
    controller/controller.test.cjs
    controller/terminal-arbitration.test.cjs
    core/plan.test.cjs
    entry/barbarian-entry.test.cjs
    entry/gear-prepare.test.cjs
    entry/item-allocator.test.cjs
    gear_pool/catalog.test.cjs
    gear_pool/affix_text.test.cjs
    gear_pool/rolls/rolls.test.cjs
    gear_pool/offers.test.cjs
    rooms/catalog.test.cjs
    ruins/layout.test.cjs
    server/arena-backend.test.cjs
    shop/catalog.test.cjs
    shop/offer_rows.test.cjs
    settlement/settle-run.test.cjs
    tests/arena_availability/replay.test.cjs
    tests/arena_availability/selector.test.cjs
    tests/carry_check/carry.test.cjs
    tests/extended_carry/extended-carry.test.cjs
    tests/first_capture/first-capture.test.cjs
    tests/grade_readback/readback.test.cjs
    tests/history/summarize.test.cjs
    tests/map_visibility/visibility.test.cjs
    tests/play_timer/reconnect.test.cjs
    tests/play_timer/settlement.test.cjs
    tests/publication/read-publication.test.cjs
    tests/recovery_runner/cleanup.test.cjs
    tests/restart_scope/decision.test.cjs
    tests/restart_scope/profile-lock.test.cjs
    tests/restart_scope/restart.test.cjs
    tests/role_cycle/role-cycle.test.cjs
    tests/role_cycle/terminal-body.test.cjs
    tests/encounter_inputs/spawn_chain.test.cjs
    traits/catalog.test.cjs
    ue_exit/read-result.test.cjs
    ue_gear/prepare.test.cjs
    tests/reward_evidence/audit.test.cjs
    `),
    {file: 'tests/choice_access/replay_input_edges.py', kind: 'python', tier: 'light'},
    {file: 'ue_exit/check_author.py', kind: 'python', tier: 'light'},
    {file: 'ue_rooms/check_room_graph.py', kind: 'python-script', tier: 'light'},
    {file: 'tests/choice_access/check-layout.ps1', kind: 'powershell', tier: 'light'},
    {file: 'tests/text_fit/check.ps1', kind: 'powershell', tier: 'light'},
    {file: 'tests/recovery_runner/check.ps1', kind: 'powershell', tier: 'light'},
    {file: 'tests/band_proof/owner.test.ps1', kind: 'powershell', tier: 'light'},
    {file: 'tests/encounter_inputs/test_observer.py', kind: 'python', tier: 'light',
        unitTests: ['test_initial_death_tagged_actor_can_enter_roster_when_it_wakes',
            'test_revival_after_seal_preserves_clear_only_new_actor_counts_as_late',
            'test_persistent_spider_outside_bounds_can_be_recovered_before_empty_fault']
            .map(name => 'test_observer.EncounterInputs.' + name),
        omitted: [{test: 'test_inferno_group_choices_match_the_production_ordinary_table',
            reason: 'Its audit imports a historical live-round actor archive.'}]},
    {file: 'tests/arena_availability/selection-evidence.test.cjs', kind: 'node', tier: 'light',
        testNamePattern: '^(recorded native Arena mode/types are distinct from the untyped 80/81 fields|branch emits the same UTC duration on a weekday and weekend without a timer on selection)$',
        omitted: [{test: 'historical Tuesday ArenaTrio selection packet had no preceding 80/81 exchange',
            reason: 'Reads historical backend event logs from a live run.'}]},
    {file: 'tests/campaign/terminal.test.cjs', kind: 'node', tier: 'light', needsPython: true},
    {file: 'tests/journey/journey.test.cjs', kind: 'node', tier: 'heavy', needsPython: true},
    {file: 'tests/carry_frames/frames.test.cjs', kind: 'node', tier: 'heavy'},
    {file: 'tests/reward_roundtrip/simulate.test.cjs', kind: 'node', tier: 'heavy'},
    {file: 'tests/band_proof/run.py', kind: 'python-script', tier: 'heavy'},
    {file: 'ue_gear/verify.cjs', kind: 'node-script', tier: 'heavy', needsPython: true},
    {file: 'tests/shop_inventory/verify.cjs', kind: 'node-script', tier: 'heavy'},
    {file: 'tests/merchant_session/verify.cjs', kind: 'node-script', tier: 'heavy'},
    {file: 'tests/balance/gear.cjs', kind: 'node-script', tier: 'light'},
    {file: 'tests/builds_integrity/decks.cjs', kind: 'node-script', tier: 'light'},
    {file: 'tests/spawn_coordinates/audit.cjs', kind: 'node-script', tier: 'light', args: ['--verify']},
];

const excluded = {
    'shop/verify-stock.ps1': 'Validates the generated UE stock assets inside build.py pack.',
    'tests/merchant_session/test.cpp': 'Compiled and run by tests/merchant_session/verify.cjs.',
    'tests/shop_inventory/test.cpp': 'Compiled and run by tests/shop_inventory/verify.cjs.',
    'rooms/check-extra-boss-packages.ps1': 'Manual package audit with staged asset inputs.',
    'rooms/preview/check-textures.ps1': 'Manual texture audit with external asset inputs and an evidence-writing option.',
    'tests/arrival_editor/editor_arrival.py': 'Requires a running Unreal Editor.',
    'tests/gear_editor/send.py': 'Creates request packets inside the isolated UE commandlet.',
    'tests/gear_editor/receive.py': 'Reads native receipts inside the isolated UE commandlet.',
    'tests/gear_editor/ue_mailbox.py': 'UE side of tools/editor.py mailbox, not a stand-alone offline test.',
    'tests/reward_evidence/audit.cjs': 'Archive CLI needs a round directory. Exercised by tests/reward_evidence/audit.test.cjs.',
    'tests/reward_roundtrip/editor_mailbox.cjs': 'Requires the real request packets written by the editor commandlet.',
    'tests/band_proof/native.test.cpp': 'Compiled and executed by tests/band_proof/run.py.',
    'tests/builds_integrity/editor_effects.py': 'Requires a running Unreal Editor.',
    'tests/builds_integrity/inspect_editor.py': 'Requires a running Unreal Editor.',
    'tests/carry_frames/check_reader.ps1': 'Executed by tests/carry_frames/frames.test.cjs.',
    'tests/carry_frames/check_scope.cpp': 'Compiled and executed by tests/carry_frames/frames.test.cjs.',
    'tests/encounter_inputs/audit.cjs': 'Imports a historical live-round actor archive.',
    'tests/grade_readback/review.cjs': 'Archive analysis CLI. Its synthetic fixtures are covered by readback.test.cjs.',
    'tests/stage_targets/audit.cjs': 'Diagnostic generator for design evidence and asset coverage.',
    'tools/editor.py': 'Starts Unreal Editor or an Unreal commandlet.',
    'tools/verify-offline.cjs': 'The suite runner and inventory, rather than a test.',
    'ue/check.py': 'Requires a running Unreal Editor and writes Unreal check evidence.',
    'ue_gear/native_compile_check.cpp': 'Compiled by ue_gear/verify.cjs.',
    'ue_gear/test_backpack.cpp': 'Compiled and executed by ue_gear/verify.cjs.',
    'ue_gear/test_mailbox.cpp': 'Compiled and executed by ue_gear/verify.cjs.',
    'ue_input/check_input.py': 'Requires Unreal APIs.',
    'ue_traits/traits_ue_check.py': 'Requires Unreal APIs.',
    'ue_ui/check_ui.py': 'Requires Unreal APIs.',
};

const known = new Set([...suites.map(suite => suite.file), ...Object.keys(excluded)]);
const testName = /^(?:test[_-].+\.(?:py|cjs|mjs|js|ps1|cpp)|.+\.(?:test|spec)\.(?:py|cjs|mjs|js|ts|ps1|cpp)|(?:check|verify|replay|editor|inspect_editor|audit)(?:[_-].+)?\.(?:py|cjs|mjs|js|ps1|cpp)|run\.py)$/i;
const byType = ['python', 'python-script', 'node', 'node-script', 'powershell'];

function ignoredDirectory(relative, name) {
    return name.startsWith('.') || ['__pycache__', 'node_modules'].includes(name) ||
        ['baseline', 'logs'].includes(relative) ||
        /^(?:tests\/arena_availability\/replay-|tests\/band_proof\/run-|tests\/grade_readback\/fixture-|ue_exit\/result-test-)[^/]+$/.test(relative);
}

function inventory() {
    const found = new Set();
    const ignoredDirectories = [];
    const problems = [];
    function visit(directory, parent) {
        let entries;
        try {
            entries = fs.readdirSync(directory, {withFileTypes: true});
        } catch (error) {
            problems.push({file: parent || '.', state: 'unreadable', reason: error.message});
            return;
        }
        for (const entry of entries) {
            const relative = parent ? parent + '/' + entry.name : entry.name;
            const absolute = path.join(directory, entry.name);
            if (entry.isSymbolicLink()) {
                problems.push({file: relative, state: 'linked', reason: 'Source tree contains a link; not followed.'});
            } else if (entry.isDirectory()) {
                if (ignoredDirectory(relative, entry.name)) ignoredDirectories.push(relative);
                else visit(absolute, relative);
            } else if (known.has(relative) || testName.test(entry.name)) {
                if (entry.isFile()) found.add(relative);
                else problems.push({file: relative, state: 'unsupported', reason: 'Expected a regular file.'});
            }
        }
    }
    visit(root, '');
    return {
        missing: [...known].filter(file => !found.has(file)).sort(),
        unreviewed: [...found].filter(file => !known.has(file)).sort(),
        ignoredDirectories: ignoredDirectories.sort(),
        problems,
    };
}

function samePath(left, right) {
    return process.platform === 'win32' ? left.toLowerCase() === right.toLowerCase() : left === right;
}

function ordinaryDirectory(directory) {
    if (!fs.existsSync(directory)) fs.mkdirSync(directory);
    const st = fs.lstatSync(directory);
    if (!st.isDirectory() || st.isSymbolicLink() || !samePath(fs.realpathSync.native(directory), directory)) {
        throw new Error('Output directory is redirected: ' + directory);
    }
    return directory;
}

function makeRunDirectory() {
    const logs = ordinaryDirectory(path.join(root, 'logs'));
    const parent = ordinaryDirectory(path.join(logs, 'offline-suite'));
    const stamp = new Date().toISOString().replace(/[:.]/g, '-');
    return fs.mkdtempSync(path.join(parent, stamp + '-'));
}

function selectOptions(args) {
    const {values} = parseArgs({args, options: {
        tier: {type: 'string', default: 'light'},
        only: {type: 'string', multiple: true, default: []},
        python: {type: 'string'},
        list: {type: 'boolean'},
        'dry-run': {type: 'boolean'},
        help: {type: 'boolean'},
    }});
    if (!['light', 'heavy', 'all'].includes(values.tier)) throw new Error('--tier expects light, heavy or all.');
    const prefixes = values.only.map(raw => raw.replaceAll('\\', '/').replace(/\/$/, ''));
    for (const prefix of prefixes) {
        if (!prefix || prefix.split('/').some(part => !part || part === '.' || part === '..') ||
            ![...known].some(file => file === prefix || file.startsWith(prefix + '/'))) {
            throw new Error('No reviewed entry matches --only ' + prefix);
        }
    }
    return {
        tier: values.tier,
        prefixes,
        python: path.resolve(values.python || process.env.DND_UE_PYTHON || defaultPython),
        inspectOnly: values.list || values['dry-run'],
        help: values.help,
    };
}

function planSuites(options, scan) {
    const relevant = file => !options.prefixes.length ||
        options.prefixes.some(prefix => file === prefix || file.startsWith(prefix + '/'));
    const ordered = [...suites].sort((left, right) =>
        Number(left.tier === 'heavy') - Number(right.tier === 'heavy') ||
        byType.indexOf(left.kind) - byType.indexOf(right.kind) || left.file.localeCompare(right.file, 'en'));
    return [
        ...ordered.map(suite => ({
            ...suite, state: scan.missing.includes(suite.file) ? 'missing' :
                relevant(suite.file) && (options.tier === 'all' || suite.tier === options.tier) ? 'selected' : 'not-selected',
        })),
        ...Object.entries(excluded).sort(([left], [right]) => left.localeCompare(right, 'en')).map(([file, reason]) => ({
            file, state: scan.missing.includes(file) ? 'missing' : 'excluded', reason,
        })),
        ...scan.unreviewed.map(file => ({file, state: 'unreviewed', reason: 'Inspect before adding or excluding it.'})),
        ...scan.problems,
    ];
}

function showPlan(rows, scan) {
    for (const row of rows) {
        const group = row.kind ? ' [' + row.tier + '/' + row.kind + ']' : '';
        console.log(row.state.padEnd(12) + group + ' ' + row.file + (row.reason ? '  ' + row.reason : ''));
        for (const omission of row.omitted || []) console.log('  omitted ' + omission.test + '  ' + omission.reason);
    }
    if (scan.ignoredDirectories.length) console.log('Skipped directories: ' + scan.ignoredDirectories.join(', '));
}

function fileExists(file) {
    try { return fs.statSync(file).isFile(); }
    catch (error) {
        if (error.code !== 'ENOENT') throw error;
        return false;
    }
}

function commandFor(suite, python) {
    const file = path.join(root, suite.file);
    if (suite.kind === 'python') {
        const args = suite.unitTests ? ['-v', ...suite.unitTests] :
            ['discover', '-v', '-s', path.dirname(file), '-p', path.basename(file)];
        return {exe: python, args: ['-B', '-m', 'unittest', ...args],
            cwd: suite.unitTests ? path.dirname(file) : root};
    }
    if (suite.kind === 'python-script') return {exe: python, args: ['-B', file], cwd: root};
    if (suite.kind === 'powershell') {
        return {exe: 'pwsh', args: ['-NoLogo', '-NoProfile', '-NonInteractive', '-File', file], cwd: root};
    }
    if (suite.kind === 'node-script') return {exe: process.execPath, args: [file, ...(suite.args || [])], cwd: root};
    const filters = suite.testNamePattern ? ['--test-name-pattern=' + suite.testNamePattern] : [];
    return {exe: process.execPath,
        args: ['--test', '--test-concurrency=1', '--test-reporter=tap', ...filters, file], cwd: root};
}

function counts(kind, output) {
    if (kind === 'node') {
        const labels = {tests: 'total', pass: 'passed', fail: 'failed', cancelled: 'cancelled', skipped: 'skipped', todo: 'todo'};
        const result = {};
        for (const line of output.split(/\r?\n/)) {
            const match = /^# (tests|pass|fail|cancelled|skipped|todo) (\d+)$/.exec(line);
            if (match) result[labels[match[1]]] = Number(match[2]);
        }
        return Number.isInteger(result.total) ? result : null;
    }
    if (kind === 'python') {
        const match = /^Ran (\d+) tests? in /m.exec(output);
        if (!match) return null;
        const total = Number(match[1]);
        const footer = /^(?:OK|FAILED)(?: \(([^)]*)\))?\r?$/m.exec(output);
        if (!footer) return {total};
        const count = label => Number(new RegExp('(?:^|, )' + label + '=(\\d+)').exec(footer[1] || '')?.[1] || 0);
        const failed = count('failures') + count('errors') + count('unexpected successes');
        const skipped = count('skipped');
        const todo = count('expected failures');
        return {total, passed: Math.max(0, total - failed - skipped - todo), failed, skipped, todo, cancelled: 0};
    }
    return null;
}

function runSuite(suite, directory, python, env, index) {
    let missing;
    if ((suite.kind.startsWith('python') || suite.needsPython) && !fileExists(python)) missing = python;
    if (suite.tier === 'heavy' && !fileExists(zig)) missing ||= zig;
    const command = commandFor(suite, python);
    const log = String(index).padStart(3, '0') + '-' + suite.file.replaceAll('/', '-') + '.log';
    const output = path.join(directory, log);
    const fd = fs.openSync(output, 'wx');
    const started = performance.now();
    let result;
    try {
        if (missing) {
            fs.writeSync(fd, 'Required executable is missing: ' + missing + '\n');
        } else {
            result = spawnSync(command.exe, command.args, {
                cwd: command.cwd, env, shell: false, windowsHide: true, stdio: ['ignore', fd, fd],
            });
            if (result.error) fs.writeSync(fd, '\nLaunch error: ' + result.error.message + '\n');
        }
    } finally {
        fs.closeSync(fd);
    }
    const elapsedMs = Math.round(performance.now() - started);
    const stats = counts(suite.kind, fs.readFileSync(output, 'utf8'));
    const noTests = ['node', 'python'].includes(suite.kind) && (!stats || !stats.total);
    const state = missing || result?.error?.code === 'ENOENT' ? 'missing-runtime' :
        result.error || result.status !== 0 ? 'failed' :
        noTests ? 'no-tests' : stats?.total === stats?.skipped && stats ? 'skipped' : 'passed';
    return {...suite, state, command, elapsedMs, exitCode: result?.status ?? null,
        signal: result?.signal ?? null, stats, log, error: missing ? 'Missing ' + missing : result?.error?.message};
}

function suiteEnvironment(python) {
    const env = {...process.env, DND_UE_PYTHON: python, PYTHONUTF8: '1', PYTHONDONTWRITEBYTECODE: '1'};
    for (const key of Object.keys(env)) {
        if (['NODE_OPTIONS', 'NODE_V8_COVERAGE', 'PYTHONHOME', 'PYTHONPATH', 'PYTHONSTARTUP',
            'PYTHONPYCACHEPREFIX'].includes(key.toUpperCase())) delete env[key];
    }
    return env;
}

function reportState(report) {
    const selectedStates = ['selected', 'running', 'blocked', 'skipped', 'missing-runtime', 'no-tests', 'failed', 'passed'];
    const caseCounts = ['total', 'passed', 'failed', 'cancelled', 'skipped', 'todo'];
    report.fileCounts = Object.fromEntries([...new Set(report.entries.map(row => row.state))]
        .sort().map(state => [state, report.entries.filter(row => row.state === state).length]));
    report.testCounts = Object.fromEntries(caseCounts.map(key => [key,
        report.entries.reduce((sum, row) => sum + (row.stats?.[key] || 0), 0)]));
    report.withoutAssertionCounts = report.entries
        .filter(row => selectedStates.includes(row.state) && !row.stats).map(row => row.file);
}

function writeReport(directory, report) {
    reportState(report);
    const next = path.join(directory, 'summary.next.json');
    fs.writeFileSync(next, JSON.stringify(report, null, 2) + '\n', {flag: 'wx'});
    fs.renameSync(next, path.join(directory, 'summary.json'));
}

function main(args) {
    const options = selectOptions(args);
    if (options.help) {
        console.log('Usage: node verify-offline.cjs [--list|--dry-run] [--tier light|heavy|all] [--only RELATIVE_PATH_OR_DIR ...] [--python EXE]');
        return 0;
    }
    if (path.basename(root) !== 'rglike' || path.basename(path.dirname(root)) !== '3745-rglike-1' ||
        !samePath(fs.realpathSync.native(root), root)) throw new Error('Use the isolated 3745-rglike-1 source tree.');
    if (known.size !== suites.length + Object.keys(excluded).length) throw new Error('Duplicate suite registration.');
    const scan = inventory();
    const entries = planSuites(options, scan);
    const selection = entries.flatMap((row, index) => row.state === 'selected' ? [index] : []);
    const inventoryFailed = !!(scan.missing.length || scan.unreviewed.length || scan.problems.length);
    if (options.inspectOnly) {
        showPlan(entries, scan);
        console.log('Selected ' + selection.length + ' file(s); no commands run.');
        return inventoryFailed || !selection.length ? 2 : 0;
    }

    const directory = makeRunDirectory();
    const report = {format: 1, startedUtc: new Date().toISOString(), tier: options.tier,
        only: options.prefixes, python: options.python, inventory: scan, entries};
    if (inventoryFailed || !selection.length) {
        report.status = inventoryFailed ? 'inventory-blocked' : 'empty-selection';
        for (const index of selection) entries[index].state = 'blocked';
        report.finishedUtc = new Date().toISOString();
        writeReport(directory, report);
        showPlan(entries, scan);
        console.error('No tests ran. See ' + path.join(directory, 'summary.json'));
        return 2;
    }

    report.status = 'running';
    const env = suiteEnvironment(options.python);
    for (const [number, index] of selection.entries()) {
        const row = entries[index];
        row.state = 'running';
        writeReport(directory, report);
        console.log('[' + (number + 1) + '/' + selection.length + '] ' + row.file);
        entries[index] = runSuite(row, directory, options.python, env, number + 1);
        console.log('  ' + entries[index].state + ' (' + entries[index].elapsedMs + ' ms)');
        writeReport(directory, report);
    }
    const failed = selection.some(index => !['passed', 'skipped'].includes(entries[index].state));
    report.status = failed ? 'failed' : 'finished';
    report.finishedUtc = new Date().toISOString();
    writeReport(directory, report);
    console.log('Summary: ' + path.join(directory, 'summary.json'));
    console.log(JSON.stringify({files: report.fileCounts, reportedTests: report.testCounts}));
    return failed ? 1 : 0;
}

try { process.exitCode = main(process.argv.slice(2)); }
catch (error) {
    console.error(error.message);
    process.exitCode = 2;
}

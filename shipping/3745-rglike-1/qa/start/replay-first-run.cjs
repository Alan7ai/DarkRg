'use strict';
// Rebuild each archived input with both project planners. No publication, live
// profile access or database connection. Never include the source bytes in errors.
const fs = require('node:fs');
const path = require('node:path');
const {isDeepStrictEqual: same} = require('node:util');
const root = path.resolve(__dirname, '../../../..');
const archive = path.join(root, 'research/evidence/3745-start-crash-20261219-214119');
const oldRun = path.join(root, 'runtime/runs/InventoryRoundtrip-20261219-103714399');
const runs = [
    {version: 3744, generation: 4, run: oldRun, slots: path.join(oldRun, 'profile-at-exit')},
    {version: 3745, generation: 1, run: path.join(archive, 'runs/InventoryRoundtrip-20261219-133933198'),
        slots: path.join(archive, 'lower-floor-3744/client-profile/Saved/SaveGames')}
];
const read = (dir, file) => fs.readFileSync(path.join(dir, file));
const check = (ok, label) => { if (!ok) throw new Error(label); };

// Same GVAS field conventions as layout/slot.cjs, restricted to the seven
// numeric arrays in our own BP_DNDFloorCountLog3723 diagnostic record.
function countLog(bytes) {
    let pos = 0;
    function take(size) {
        check(size >= 0 && pos + size <= bytes.length, 'Truncated count record');
        pos += size;
        return bytes.subarray(pos - size, pos);
    }
    const int = () => take(4).readInt32LE();
    function string() {
        const field = take(int());
        check(field.at(-1) === 0, 'Invalid name');
        return field.subarray(0, -1).toString('latin1');
    }
    check(take(4).toString() === 'GVAS' && int() === 3, 'Invalid count header');
    take(18);
    string();
    check(int() === 3, 'Unsupported custom version format');
    take(20 * int());
    check(string() === '/Game/DNDLocal/LowerFloor/BP_DNDFloorCountLog3723.BP_DNDFloorCountLog3723_C' &&
        take(1)[0] === 0, 'Unexpected count class');
    const first = {};
    let samples;
    for (const key of ['NativePortals', 'ObservedBlueSites', 'ClaimedRedSites', 'RegisteredStairs',
        'ScheduledStairs', 'TransitPhase', 'WorldSeconds']) {
        const time = key === 'WorldSeconds';
        check(string() === key && string() === 'ArrayProperty' && int() === 1 &&
            string() === (time ? 'DoubleProperty' : 'IntProperty') && int() === 0, key);
        const size = int(), flags = take(1)[0], count = int();
        samples ??= count;
        check([0, 8].includes(flags) && count > 0 && count === samples &&
            size === 4 + count * (time ? 8 : 4), 'Invalid array ' + key);
        const payload = take(size - 4);
        if (time) {
            const seconds = payload.readDoubleLE();
            check(Number.isFinite(seconds) && seconds >= 0 && string() === 'None' && int() === 0 &&
                pos === bytes.length, 'Invalid count trailer or time');
            return {samples, seconds, first};
        }
        first[key] = payload.readInt32LE();
    }
}

function regenerate(source, version) {
    const base = version === 3744 ? path.join(root, 'framework') : path.resolve(__dirname, '../../framework');
    const load = name => require(path.join(base, name + '.cjs'));
    const layout = load('layout/publish');
    const built = layout.buildLayout(source, undefined, layout['NATIVE_LAYOUT_' + version]);
    const scene = load('core/session').createPlan({published: built.plan});
    const report = new (load('core/diagnostics').RoundDiagnostics)(scene, built.plan.matchKey).summary();
    const events = lower => load('core/bridge').eventsFor(scene, built.plan.matchKey, built.generation, lower);
    return {built, scene, report, rows: events('crypt'), events, codec: load('layout/slot')};
}

function replay({version, generation, run, slots}) {
    const source = read(run, 'native-current-input.bin');
    const old = regenerate(source, 3744), current = regenerate(source, 3745);
    const {built, scene, report, rows, events, codec} = version === 3744 ? old : current;
    check(built.generation === BigInt(generation) &&
        built.out.equals(read(run, 'layout-source-' + generation + '.bin')), 'Layout mismatch');
    for (const [name, value] of [['dungeon-plan', built.plan], ['scene-plan', scene], ['plan-check', report]]) {
        const bytes = Buffer.from(JSON.stringify(value, null, name === 'plan-check' ? 2 : 0) + '\n');
        check(bytes.equals(read(run, name + '-' + generation + '.json')), name + ' mismatch');
    }
    const windows = {'DNDRoundPlan3744.sav': rows};
    if (version === 3745) windows['DNDInfernoPlan3745.sav'] = events('inferno');
    for (const [file, values] of Object.entries(windows)) {
        const saved = read(slots, file);
        check(codec.encodeSlot(values).equals(saved) && same(codec.decodeSlot(saved), values), file);
        check(same(values.slice(1, 29), rows.slice(1, 29)), 'Round binding or Ruins window mismatch');
    }
    const firstFloorEqual = old.built.out.equals(current.built.out) &&
        same(old.scene.floors.ruins, current.scene.floors.ruins);
    const primaryDiff = old.rows.flatMap((row, i) => row === current.rows[i] ? [] : [i]);
    check(firstFloorEqual && old.rows.length === current.rows.length && same(primaryDiff, [3]),
        'Unexpected planner change outside the scene digest');
    const observed = countLog(read(slots, 'DNDLowerFloor3723.sav'));
    const {red, blue, stairs} = report.floors.ruins.planned;
    check(observed.first.NativePortals === red + blue && observed.first.RegisteredStairs === stairs,
        'Initial counts disagree with plan');
    return {version, generation, exactPlanFiles: 4 + Object.keys(windows).length,
        firstFloorEqual, primaryDiff, planned: {red, blue, stairs}, ...observed};
}

const results = runs.map(replay);
console.log(JSON.stringify({results, firstCountersEqual: same(results[0].first, results[1].first)}, null, 2));

'use strict';
// node candidates/3745/qa/spawn-replay/replay.cjs [InventoryRoundtrip-YYYYMMDD-hhmmssfff]
// Only archived plans and traces. No player records. No writes unless refreshing the two fixtures.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {decodeSlot} = require('../../framework/layout/slot.cjs');
const {gradeReport} = require('../../framework/evidence/grades3744.cjs');
const markers = require('../../framework/layout/inferno-markers.json');
const runs = path.resolve(__dirname, '../../runtime/runs');
const sessions = ['152313952', '163111083'].map(s => 'InventoryRoundtrip-20261219-' + s);
const group = (rows, key) => {
    const groups = new Map();
    for (const row of rows) {
        const k = key(row);
        if (!groups.has(k)) groups.set(k, []);
        groups.get(k).push(row);
    }
    return groups;
};
const tally = (rows, key) => Object.fromEntries([...group(rows, key)].map(([k, a]) => [k, a.length]));
const round = n => +n.toFixed(3);
function xyz(text) {
    const m = /^X=(-?[\d.]+) Y=(-?[\d.]+) Z=(-?[\d.]+)$/.exec(text);
    assert(m && m.slice(1).every(s => Number.isFinite(+s)));
    return m.slice(1).map(Number);
}
function parse(text) {
    return Object.fromEntries(text.split(' | ').map(pair => {
        const i = pair.indexOf('=');
        return i < 0 ? ['kind', pair] : [pair.slice(0, i), pair.slice(i + 1)];
    }));
}
function checked(p, directory = false) {
    const stat = fs.lstatSync(p);
    assert(directory ? stat.isDirectory() : stat.isFile() && stat.size > 0 && stat.size <= 16 * 1024 * 1024);
    assert.equal(fs.realpathSync.native(p).toLowerCase(), p.toLowerCase());
    return stat;
}
function load(session) {
    assert(/^InventoryRoundtrip-\d{8}-\d{9}$/.test(session));
    const dir = path.join(runs, session);
    checked(dir, true);
    const read = name => {
        const p = path.join(dir, name), stat = checked(p), bytes = fs.readFileSync(p);
        assert.equal(bytes.length, stat.size);
        assert.equal(checked(p).mtimeMs, stat.mtimeMs);
        return bytes;
    };
    const jsonl = name => read(name).toString().trim().split(/\r?\n/).map(s => JSON.parse(s));
    const base = decodeSlot(read('DNDRoundPlan3744.sav'));
    const third = decodeSlot(read('DNDInfernoPlan3745.sav'));
    const [, key, generation] = base;
    assert(base[0] === 'DND3744.3' && third[0] === 'DND3745.I' && /^[a-f0-9]{32}$/.test(key) &&
        /^[1-9]\d{0,9}$/.test(generation) && base.slice(1, 29).every((v, i) => third[i + 1] === v));
    const plan = JSON.parse(read('dungeon-plan-' + generation + '.json'));
    assert(plan.matchKey === key && plan.generation === +generation);
    const identity = decodeSlot(read('actor-identity-' + generation + '-' + key + '.sav')).map(parse);
    assert(identity.every(f => f.match === key && f.generation === generation));
    const trace = decodeSlot(read('crypt-transit-3744.sav'));
    const milestones = jsonl('crypt-monster-registry.jsonl');
    const timeline = jsonl('registry-timeline.jsonl');
    assert(timeline.length && timeline.every(t => t.matchId === milestones[0].matchId && t.round === +generation &&
        t.grades?.matchKey === key && t.grades.generation === +generation));
    assert(milestones.every(e => e.matchId === milestones[0].matchId && e.registry.round === +generation));
    const catalog = JSON.parse(read('grade-catalog.json'));
    const grades = gradeReport(plan, timeline, catalog, true);
    assert.equal(grades.samples, timeline.length);
    return {plan, identity, trace, milestones, timeline, catalog, grades};
}

function samples(identity, trace) {
    const rows = [];
    function add(source, actor, f) {
        const cls = f.class;
        assert(/^BP_\w+_C$/.test(cls) && actor.includes(':PersistentLevel.' + cls + '_'));
        const level = actor.split('.')[0].split('/').at(-1);
        assert(/^\w+$/.test(level));
        const time = Number(f.worldSeconds ?? f.time);
        assert(Number.isFinite(time));
        rows.push({source, actor, cls, level, time, xyz: xyz(f.location), fields: f});
    }
    for (const f of identity) if (f.kind === 'ActorEquipment3744' && f.phase === '6') {
        assert(['summary', 'attached', 'display'].includes(f.state));
        add(f.state, f.actor, f);
    }
    for (const s of trace) if (s.startsWith('CryptMonsterAppearance=')) {
        const f = parse(s);
        add('appearance', f.CryptMonsterAppearance, f);
    }
    return rows.sort((a, b) => a.time - b.time);
}

function instances(modules, text) {
    const result = {};
    for (const m of modules) {
        const layers = {};
        for (const [layer, p] of Object.entries(m.layers)) {
            const numbers = [...new Set(text.split(p + '_LevelInstance_').slice(1)
                .map(s => /^(\d+)\./.exec(s)?.[1]).filter(Boolean).map(Number))];
            if (numbers.length) layers[layer] = numbers;
        }
        if (Object.keys(layers).length) {
            assert(/^Id_DungeonModule_\w+$/.test(m.moduleId));
            result[m.moduleId.slice(17)] = layers;
        }
    }
    return result;
}

function cryptReport({plan, identity, trace, grades}, rows, seen) {
    const room = plan.crypt.modules.find(m => m.boss);
    const isHere = s => s?.startsWith(room.layers.D + '_LevelInstance_');
    const bosses = rows.filter(s => isHere(s.actor) && /^BP_(GhostKing|SkeletonWarlord|Lich)_\w+_C$/.test(s.cls));
    const actors = group(bosses, r => r.actor);
    const summons = rows.filter(s => isHere(s.actor) && s.cls.endsWith('_Summoned_C'));
    const bound = identity.filter(f => f.kind === 'BossReward3745' && isHere(f.actor));
    const nav = [], pawn = [];
    // ProbeCryptGround reports player feet while recast builds. Successful ground projections
    // are within 40 cm of the feet. Event order brackets the sample, not the instant of entry.
    const clock = trace.map(s => Number(/\|\s*(?:time|worldSeconds)=([\d.]+)/.exec(s)?.[1]));
    const stop = trace.findIndex(s => s.startsWith('@inferno-window-ready '));
    for (let i = 0; i < stop; i++) {
        const player = /^CryptDownStair\w+=.+\|pawn=(X=[^|]+)\|/.exec(trace[i]);
        if (player && Number.isFinite(clock[i])) {
            const location = xyz(player[1]);
            if ([0, 1].every(j => Math.abs(room.world.location[j] - location[j]) < plan.crypt.cellPitch / 2)) {
                pawn.push({traceLine: i + 1, time: clock[i], xyz: location});
            }
        }
        const m = /^CryptNavigation=ground-(recast-building|projected|projection-failed) (X=.+)$/.exec(trace[i]);
        if (!m) continue;
        const pos = xyz(m[2]);
        if ([0, 1].some(j => Math.abs(room.world.location[j] - pos[j]) >= plan.crypt.cellPitch / 2)) continue;
        nav.push({traceLine: i + 1, mode: m[1], xyz: pos, bracket: [
            clock.slice(0, i).filter(Number.isFinite).at(-1) ?? null, clock.slice(i + 1, stop).find(Number.isFinite) ?? null]});
    }
    return {room: room.moduleId.slice(17), center: room.world.location, levels: seen[room.moduleId.slice(17)] ?? {},
        classifiedBossCalls: grades.floors.crypt.sources.boss.selectorCalls, nav, pawn,
        bosses: [...actors].map(([actor, sightings]) => ({
            cls: sightings[0].cls, instance: sightings[0].level,
            reward: bound.filter(f => f.actor === actor).map(f => {
                assert(/^[a-z-]+$/.test(f.stage));
                return [Number(f.worldSeconds), f.stage];
            }),
            observations: [...group(sightings, s => s.time)].map(([time, list]) => {
                const f = list[0].fields;
                const montage = f.montage?.split('.').at(-1) ?? 'None';
                assert(/^\w+$/.test(montage) && /^\w+$/.test(f.controllerClass));
                return {time, xyz: list[0].xyz, montage, controller: f.controllerClass, sources: list.map(s => s.source)};
            })
        })),
        summons: [...group(summons, r => r.time)].map(([time, at]) => {
            const distinct = [...group(at, s => s.actor).values()].map(a => a[0]);
            return {time, actors: tally(distinct, s => s.cls), locations: tally(distinct, s => s.xyz.join(','))};
        })};
}

// The four Bloodyfalls dog exports have a shared parent. Compare offsets to the
// rotated component coordinates, without pretending the component is world space.
function bloodyfalls(plan, first) {
    const module = plan.inferno.modules.find(m => m.moduleId === 'Id_DungeonModule_Bloodyfalls');
    if (!module) return null;
    const layer = markers[module.moduleId].D;
    assert(layer.path === module.layers.D && layer.sha256 === module.layerSha256.D);
    const points = layer.actors.filter(a => a.kind === 'Id_Spawner_New_Monster_DemonDog').map(a => {
        const b = Buffer.from(a.components[0].body, 'hex');
        assert(b[0] === 0x68 && b.subarray(6, 12).toString('hex') === '2b03ffff6045');
        let [x, y, z] = [16, 24, 32].map(offset => b.readDoubleLE(offset));
        for (let j = 0; j < module.rotation; j++) [x, y] = [-y, x];
        return {index: a.index, reference: [x, y, z].map((v, j) => round(v + module.world.location[j]))};
    });
    const dogs = first.filter(f => f.actor.startsWith(layer.path + '_LevelInstance_') && /^BP_DemonDog_/.test(f.cls));
    const offsets = new Map();
    for (const dog of dogs) for (const p of points) {
        const delta = dog.xyz.map((v, j) => round(v - p.reference[j]));
        const key = delta.join(',');
        if (!offsets.has(key)) offsets.set(key, {delta, indices: new Set(), times: []});
        const candidate = offsets.get(key);
        candidate.indices.add(p.index);
        candidate.times.push(dog.time);
    }
    const best = [...offsets.values()].sort((a, b) => b.indices.size - a.indices.size)[0];
    return {exports: points.map(p => p.index), dogs: dogs.map(d => ({time: d.time, xyz: d.xyz, cls: d.cls,
        controllerPresent: /^BP_\w+Controller_C$/.test(d.fields.controllerClass),
        meshHidden: ['false','true'].includes(d.fields.hidden) ? d.fields.hidden === 'true' : null})),
        commonOffset: best?.indices.size >= 2 ? {delta: best.delta, indices: [...best.indices], times: best.times} : null};
}

function review(session) {
    const data = load(session);
    const {plan, trace, identity, timeline, milestones, catalog} = data;
    const arrival = +trace.find(s => s.startsWith('@inferno-arrive ')).split(' ')[1];
    const arrivalCount = milestones.find(m => m.milestones.includes('InfernoArrival'));
    const epochs = timeline.filter(t => t.capturedUtc >= arrivalCount.capturedUtc && t.grades.infernoObservations);
    assert(epochs.length);
    const clocks = [];
    for (const item of epochs) {
        const g = gradeReport(plan, [item], catalog, true).floors.inferno;
        const counts = [item.count, g.sources.monster.selectorCalls, g.sources.boss.selectorCalls];
        if (clocks.at(-1)?.slice(1).join() !== counts.join()) clocks.push([item.capturedUtc.slice(11, 19), ...counts]);
    }
    const text = trace.concat(identity.map(f => f.actor ?? '')).join('\n');
    const seen = instances(plan.inferno.modules, text);
    const all = samples(identity, trace), rows = all.filter(f => f.time >= arrival);
    const summary = rows.filter(f => f.source === 'summary');
    const first = [...group(rows, f => f.actor).values()].map(a => a[0]);
    const persistent = first.filter(s => s.actor.includes('/Modules/Tutorial/'));
    const moduleRows = first.filter(s => s.actor.includes('/Modules/Inferno/'));
    const gate = identity.filter(f => f.kind === 'ActorEquipment3744' && ['summary', 'attached'].includes(f.state));
    const inferno = {arrival, registryAtArrival: arrivalCount.registry.count,
        peakRegistry: Math.max(...epochs.map(t => t.count)), peakOverflow: Math.max(...epochs.map(t => t.overflow)),
        peakInvalidated: Math.max(...epochs.map(t => t.invalidated)),
        changesUtcRegistryMonsterCallsBossCalls: clocks, moduleCount: Object.keys(seen).length, instances: seen,
        repeatedLayerInstances: Object.values(seen).flatMap(Object.values).filter(a => a.length > 1).length,
        sourceRows: tally(rows, s => s.source), summaryDistinct: group(summary, s => s.actor).size,
        sampledDistinct: first.length, moduleActors: moduleRows.length,
        persistentClasses: tally(persistent, s => s.cls),
        persistentFirstSeen: [...group(persistent, s => s.time)].map(([t, a]) => [t, a.length]),
        samePointDifferentActors: [...group(first, s => s.xyz.join(',')).values()].filter(a => a.length > 1).length,
        bloodyfalls: bloodyfalls(plan, first),
        observationsByLevel: Object.fromEntries([...group(moduleRows, f => f.level)].map(([level, list]) =>
            [level, tally(list, f => f.cls)]))};
    return {session, generation: plan.generation, appearanceRows: all.filter(s => s.source === 'appearance').length,
        summaryAndAttachmentRows: gate.length, lastSummaryOrAttachment: Number(gate.at(-1)?.worldSeconds),
        crypt: cryptReport(data, all.filter(s => s.time < arrival), instances(plan.crypt.modules, text)), inferno};
}
if (require.main === module) {
    try {
        const arg = process.argv[2];
        const out = JSON.stringify((arg && arg !== '--write' ? [arg] : sessions).map(review), null, 2) + '\n';
        if (arg === '--write') {
            const file = path.join(__dirname, 'evidence.json');
            if (fs.existsSync(file)) checked(file);
            fs.writeFileSync(file, out);
        } else process.stdout.write(out);
    } catch {
        console.error('Could not verify the complete archived three-floor round.');
        process.exitCode = 1;
    }
}
module.exports = {review, sessions};

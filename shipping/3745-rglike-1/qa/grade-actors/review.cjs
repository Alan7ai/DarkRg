'use strict';
// Read only the named archived observations and plans. Return no raw actor paths or match keys.
const fs = require('node:fs');
const crypto = require('node:crypto');
const path = require('node:path');
const assert = require('node:assert/strict');
const {decodeSlot} = require('../../framework/layout/slot.cjs');
const {gradeReport} = require('../../framework/evidence/grades3744.cjs');
const {placements, resources} = require('../../framework/generation/spawner-grades.json');
const actorClasses = require('../../framework/generation/actor-classes-3745.json');
const targets = {ruins: 3021, crypt: 3022, inferno: 3023};
const {targets: normalTargets, roguelikeCatalog} = require('../../rglike/tests/grade_readback/catalog.cjs');
const {wholeFloorPlan} = require('../../rglike/tests/grade_readback/review.cjs');
const {format} = require('../../rglike/core/plan.cjs');
const root = path.resolve(__dirname, '../../runtime/runs');
const sessionRE = /^InventoryRoundtrip-\d{8}-\d{9}$/;
const roundRE = /^round-[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i;
const bossRE = /^BP_(Lich|SkeletonWarlord|GhostKing|DemonOverseer|Banshee|SpectralKnight)_/;
const tierRE = /_(Common|Elite|Nightmare|Unique)_C$/;
const byClass = new Map();
for (const [id, resource] of Object.entries(resources)) {
    for (const row of resource.rows) {
        const monster = row.resources.MonsterId;
        if (!monster) continue;
        const cls = actorClasses[monster]?.split('.').at(-1);
        assert(cls);
        if (!byClass.has(cls)) byClass.set(cls, new Set());
        byClass.get(cls).add(id);
    }
}
const distinct = a => [...new Set(a)];
const histogram = a => Object.fromEntries(distinct(a).sort().map(k => [k, a.filter(v => v === k).length]));
const typeOf = r => actorClasses[r.resources.MonsterId]?.split('.').at(-1);
function check(p, dir = false) {
    const s = fs.lstatSync(p);
    assert(dir ? s.isDirectory() : s.isFile() && s.size > 0 && s.size <= 16 * 1024 * 1024);
    assert.equal(fs.realpathSync.native(p).toLowerCase(), p.toLowerCase());
    return s;
}
function read(dir, name) {
    const file = path.join(dir, name), before = check(file);
    const b = fs.readFileSync(file), after = check(file);
    assert(before.size === b.length && after.size === b.length &&
        before.mtimeMs === after.mtimeMs && before.ino === after.ino);
    return b;
}

function load(dir, session) {
    check(dir, true);
    const slot = name => decodeSlot(read(dir, name));
    const base = slot('DNDRoundPlan3744.sav');
    if (base[0] === format.mode) return null;
    const third = slot('DNDInfernoPlan3745.sav');
    const [schema, key, serial] = base;
    assert(schema === 'DND3744.3' && third[0] === 'DND3745.I' && /^[a-f0-9]{32}$/.test(key) &&
        /^[1-9]\d{0,9}$/.test(serial) && base.slice(1, 29).every((s, i) => third[i + 1] === s));
    // A second start retains the numbered plan at the session root. Only
    // its own match can supply the subdirectory's plan and floor identity.
    const file = 'dungeon-plan-' + serial + '.json';
    let source = dir;
    if (dir !== session && !fs.existsSync(path.join(dir, file))) {
        const id = path.basename(dir).slice('round-'.length);
        const prepared = JSON.parse(read(session,'prepared-source-' + serial + '.json'));
        const seal = JSON.parse(read(session,'plan-check-' + serial + '.json'));
        assert(prepared.matchId === id && prepared.binding.runId === path.basename(session));
        assert.equal(crypto.createHash('sha256').update(id).digest('hex').slice(0,32),key);
        assert(seal.matchKey === key && seal.planHash === base[3]);
        source = session;
    }
    const plan = JSON.parse(read(source,file));
    assert(plan.matchKey === key && plan.generation === +serial);
    for (const [floor, rows] of [['ruins', base.slice(4, 29)], ['crypt', base.slice(29, 54)], ['inferno', third.slice(29, 54)]]) {
        const cells = histogram(rows.map(s => s.split('|')[0]));
        assert(rows.length === 25 && plan[floor].modules.every(m => cells[m.instanceId] === m.cells.length));
        for (const s of rows) {
            const [instance, a, d, sound] = s.split('|');
            const module = plan[floor].modules.find(m => m.instanceId === instance);
            assert(module && module.moduleId === instance.split(':').at(-1) &&
                a === module.layers.A && d === module.layers.D && sound === (module.layers.S ?? ''));
        }
    }
    // Early exit has no transit archive. Only phase-zero actors can then
    // contribute, and no lower floor can be inferred from the plan.
    const transit = 'crypt-transit-3744.sav';
    const trace = fs.existsSync(path.join(dir, transit)) ? slot(transit) : [];
    const identity = slot('actor-identity-' + serial + '-' + key + '.sav');
    const catalog = JSON.parse(read(dir, 'grade-catalog.json'));
    const normal = wholeFloorPlan(dir, base);
    assert(Boolean(normal) === (plan.dungeonDifficulty === 'normal'));
    if (normal) assert.equal(catalog.catalogHash, roguelikeCatalog().catalogHash);
    const timeline = read(dir, 'registry-timeline.jsonl').toString().trim().split(/\r?\n/).map(s => JSON.parse(s));
    const reports = gradeReport(plan, timeline, catalog, true);
    assert(reports.samples > 0 && reports.samples === timeline.length);
    return {plan, identity, trace, reports, catalog};
}

function fields(text) {
    const result = Object.create(null);
    for (const s of text.split(' | ')) {
        const i = s.indexOf('=');
        const key = i < 0 ? 'kind' : s.slice(0, i);
        assert(!Object.hasOwn(result, key));
        result[key] = s.slice(i + 1);
    }
    return result;
}

function observations({plan, identity, trace}) {
    const clock = k => {
        const rows = trace.filter(s => s.startsWith('@' + k + ' '));
        if (!rows.length) return Infinity;
        const t = Number(rows[0].split(' ')[1]);
        assert(rows.length === 1 && Number.isFinite(t));
        return t;
    };
    const crypt = clock('crypt-arrive'), inferno = clock('inferno-arrive');
    assert(crypt < inferno || !Number.isFinite(inferno));
    const active = new Map([['ruins', new Map()]]);
    if (Number.isFinite(crypt)) active.set('crypt', new Map());
    if (Number.isFinite(inferno)) active.set('inferno', new Map());
    let unresolvedRows = 0;
    function add(actor, source, f) {
        if (!trace.length && f.phase !== '0') { unresolvedRows++; return; }
        const time = Number(f.worldSeconds ?? f.time);
        const match = /^(.+)\.(\w+):PersistentLevel\.(BP_\w+_C)(?:_\d+)?$/.exec(actor);
        if (!match || !Number.isFinite(time) || (f.class && match[3] !== f.class)) { unresolvedRows++; return; }
        const [, level, mapName, cls] = match;
        const floor = time < crypt ? 'ruins' : time < inferno ? 'crypt' : 'inferno';
        if (f.phase !== undefined && f.phase !== (floor === 'ruins' ? '0' : '6')) { unresolvedRows++; return; }
        const actors = active.get(floor);
        if (!actors.has(actor)) actors.set(actor, {level, mapName, cls, times: [], sources: []});
        const r = actors.get(actor);
        r.times.push(time);
        r.sources.push(source);
    }
    for (const line of identity) {
        const f = fields(line);
        assert(f.match === plan.matchKey && f.generation === String(plan.generation));
        if (f.kind === 'ActorEquipment3744' && ['display', 'attached', 'summary'].includes(f.state)) {
            add(f.actor, f.state, f);
        } else if (f.kind === 'BossReward3745' && ['observed-alive', 'confirmed-death',
            'first-seen-dead', 'missing-ability-system', 'missing-boss-tag'].includes(f.stage)) {
            add(f.actor, 'boss', f);
        }
    }
    for (const text of trace) {
        if (text.startsWith('CryptMonsterAppearance=')) {
            const f = fields(text);
            add(f.CryptMonsterAppearance, 'appearance', f);
        } else if (text.startsWith('ActionMontage3744=monster | ')) {
            const f = fields(text);
            add(f.actor, 'montage', f);
        }
    }
    return {active, unresolvedRows};
}

function location(row, floorPlan) {
    const {level, mapName} = row;
    const p = level.includes('/DCLayout_') ? level.slice(0, level.lastIndexOf('/') + 1) + mapName :
        level.replace(/_LevelInstance_\d+$/, '');
    if (path.posix.basename(p) !== mapName) return null;
    for (const m of floorPlan.modules) for (const [layer, packagePath] of Object.entries(m.layers)) {
        if (p === packagePath) return {moduleId: m.moduleId, layer};
    }
    return null;
}

function classify(floor, cls, location, persistent = false, target = targets[floor]) {
    const tier = tierRE.exec(cls)?.[1];
    const base = {cls};
    if (/_Summoned(?:_|$)/.test(cls)) return {...base, status: 'summoned'};
    if (/^BP_(?:AOE_|Aoe_)|_(?:Aoe|DebuffArea|DelayedMine|FlameWave)(?:_|$)/.test(cls)) return {...base, status: 'effect'};
    if (/^BP_(?:GoblinSmuggler|TrainingDummy_CharacterBase)_C$/.test(cls)) return {...base, status: 'npc'};
    if (!tier || !byClass.has(cls)) return {...base, status: 'unknown'};
    base.tier = tier;
    const known = [...byClass.get(cls)];
    const pool = location && placements[floor][location.moduleId]?.layers[location.layer];
    const inLayer = known.filter(id => pool?.includes(id));
    const ids = inLayer.length ? inLayer : known;
    const tables = ids.map(id => {
        const rows = resources[id].rows;
        const fixed = rows.every(r => r.grades.every(g => g === 0));
        const available = rows.filter(r => fixed || r.grades.includes(target));
        const allowed = distinct(available.map(typeOf).filter(Boolean)).sort();
        return {id, fixed, available: available.length > 0, allowed};
    });
    const possible = tables.filter(t => t.allowed.includes(cls));
    const scope = inLayer.length ? 'layer' : persistent ? 'persistent' : 'unattributed';
    let status = possible.length ? (possible.every(t => t.fixed) ? 'fixed' : 'compatible') :
        tables.some(t => !t.available) ? 'unknown' : 'conflict';
    if (scope !== 'layer') status = scope;
    return {...base, status, candidates: ids, allowed: distinct(tables.flatMap(t => t.allowed)).sort(),
        referenceCompatible: possible.length > 0};
}

function reviewRound(data, detail = false) {
    const {plan, reports, catalog} = data;
    const {active, unresolvedRows} = observations(data);
    const floors = {};
    for (const [floor, actors] of active) {
        const target = (plan.dungeonDifficulty === 'normal' ? normalTargets : targets)[floor];
        const report = reports.floors[floor];
        const list = [...actors.values()].map((a, i) => {
            const site = location(a, plan[floor]);
            const result = classify(floor, a.cls, site, a.level.includes('/Modules/Tutorial/'), target);
            return {n: i + 1, ...result, module: site?.moduleId, layer: site?.layer, first: Math.min(...a.times),
                last: Math.max(...a.times), observations: histogram(a.sources)};
        });
        const graded = list.filter(a => a.tier);
        const unbound = graded.filter(a => ['persistent', 'unattributed'].includes(a.status));
        const sources = Object.fromEntries(Object.entries(report?.sources ?? {}).map(([s, r]) =>
            [s, {configured: r.resolved, calls: r.selectorCalls, fixed: r.fixedCalls, actual: r.actual, mismatches: r.mismatches}]));
        // Only report grades that the selector actually received. A missing
        // rule in an old archive and a named rule with zero calls are distinct.
        const spawners = {};
        for (const rule of catalog.resources[floor].filter(r => /^Id_Spawner_/i.test(r.id))) {
            const sample = report?.resources.find(r => r.id === rule.id);
            spawners[rule.id] = {configured: rule.grade, calls: report ? (sample?.calls ?? 0) : null,
                actual: sample?.actual ?? null};
        }
        const tracked = {};
        for (const id of ['Id_Spawner_New_Monster_SpiderMummy', 'Id_Spawner_New_Props_SpiderPot',
            'Id_LootDropGroup_SpiderPot', 'Id_Spawner_New_Monster_LivingStatue', 'Id_Spawner_New_Monster_LivingArmor']) {
            const entry = report?.resources.find(r => r.id === id);
            tracked[id] = report && catalog.resources[floor].some(r => r.id === id) ? (entry?.calls ?? 0) : null;
        }
        floors[floor] = {
            target, observations: [...actors.values()].reduce((n, a) => n + a.times.length, 0),
            distinct: actors.size, graded: graded.length, tiers: histogram(graded.map(a => a.tier)),
            status: histogram(list.map(a => a.status)), unboundClasses: histogram(unbound.map(a => a.cls)),
            unresolvedClasses: histogram(list.filter(a => a.status === 'unknown').map(a => a.cls)),
            referenceIncompatibleUnbound: histogram(unbound.filter(a => !a.referenceCompatible).map(a => a.cls)),
            bossesAndConflicts: list.filter(a => a.status === 'conflict' || (a.tier && bossRE.test(a.cls))),
            selectors: {sources, tracked, spawners, unclassified: report?.unclassified ?? null},
            ...(detail ? {actors: list} : {})
        };
    }
    return {generation: plan.generation, unresolvedRows, floors};
}

function review(session, detail = false) {
    return reviewIn(root, session, detail);
}

// Both branches replay the same explicit ordinary-mode observations in QA.
// Live reports and CLI selection stay rooted in this branch's own archive.
function reviewOrdinaryFixture(session, detail = false) {
    return reviewIn(path.resolve(__dirname, '../../../3745/runtime/runs'), session, detail);
}

function reviewIn(archive, session, detail) {
    assert(sessionRE.test(session));
    const dir = path.join(archive, session);
    check(dir, true);
    const dirs = [dir, ...fs.readdirSync(dir).filter(n => roundRE.test(n)).map(n => path.join(dir, n))];
    const rounds = dirs.filter(d => fs.existsSync(path.join(d, 'DNDRoundPlan3744.sav')))
        .map(d => load(d,dir)).filter(Boolean).map(data => reviewRound(data, detail))
        .sort((a, b) => a.generation - b.generation);
    assert(rounds.length && distinct(rounds.map(r => r.generation)).length === rounds.length);
    return {session, rounds};
}

if (require.main === module) {
    try {
        const args = process.argv.slice(2), mode = args.find(a => a !== '--detail') ?? 'latest';
        const sessions = fs.readdirSync(root).filter(s => sessionRE.test(s) &&
            fs.existsSync(path.join(root, s, 'DNDRoundPlan3744.sav'))).sort();
        const selected = mode === 'all' ? sessions : [mode === 'latest' ? sessions.at(-1) : mode];
        assert(selected.length);
        console.log(JSON.stringify(selected.map(s => review(s, args.includes('--detail'))), null, 2));
    } catch {
        console.error('Unable to verify the selected archived round. Use latest, all, or an InventoryRoundtrip session name.');
        process.exitCode = 1;
    }
}
module.exports = {classify, observations, reviewRound, review, reviewOrdinaryFixture};

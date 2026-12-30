'use strict';
// Read only. Never launch the private executable or refresh the asset snapshot.
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const {readFileSync} = require('node:fs');
const {resolve} = require('node:path');
const root = resolve(__dirname, '../..');
const before = resolve(root, '../../research/evidence/3745-before-chests-bb1a05f6/before/candidates/3745');
const runtime = 'runtime/lower-floor-3744';
const native = runtime + '/native/';
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const read = (file, dir = root) => readFileSync(resolve(dir, file));
const json = (file, dir) => JSON.parse(read(file, dir).toString('utf8').replace(/^\uFEFF/, ''));
const baseline = 'bb1a05f60c143189cc1fb12805ad7a620762209ae042b5d2d5d8be21981fb96a';
const seal = runtime + '/launcher-hashes.json';
assert.equal(sha(read(seal, before)), baseline);
const sealed = new Map(json(seal, before).files.map(r => [r.path, r.sha256]));
const unchanged = [
    'framework/layout/sources.json', 'framework/native/FloorGrades3744.hpp', 'framework/native/GradeResource3744.hpp',
    ...['active-grades.json', 'grades.cjs', 'client-grades.cjs', 'loot-grades.json', 'spawner-grades.json',
        'actor-classes-3745.json'].map(f => 'framework/generation/' + f),
    native + 'grade-catalog.json',
    ...['pak', 'utoc', 'ucas'].map(ext => runtime + '/gameplay/pakchunk3744-Windows_22_P.' + ext)
];
for (const file of unchanged) {
    assert.equal(sha(read(file, before)), sealed.get(file), 'Backup ' + file);
    assert.equal(sha(read(file)), sealed.get(file), file);
}

function modules() {
    const file = native + 'native-build.json';
    assert.equal(sha(read(file, before)), sealed.get(file));
    const old = json(file, before), current = json(file);
    const exe = native + 'DungeonCrawler.exe';
    assert.equal(old.client.sha256, sealed.get(exe));
    assert.equal(current.client.path, exe);
    assert.deepEqual(current.client, json(native + 'manifest.json').client);
    const bytes = read(exe);
    assert.equal(sha(bytes), current.client.sha256);
    // Check each installed module at its own build address, as in qa/deploy/refresh-observer.cjs.
    const pe = bytes.readUInt32LE(60), sections = bytes.readUInt16LE(pe + 6);
    const table = pe + 24 + bytes.readUInt16LE(pe + 20);
    function sectionBytes({codeRva, codeBytes}) {
        for (let i = 0; i < sections; i++) {
            const at = table + 40*i, offset = Number(codeRva) - bytes.readUInt32LE(at + 12);
            if (offset < 0 || offset + codeBytes > bytes.readUInt32LE(at + 16)) continue;
            const start = bytes.readUInt32LE(at + 20) + offset;
            assert(start + codeBytes <= bytes.length);
            return bytes.subarray(start, start + codeBytes);
        }
        assert.fail('Missing module at ' + codeRva);
    }
    const names = ['world-map','highroller-grade','highroller-loot','actor-catalog','highroller-entry'];
    for (const receipt of [old, current]) assert.deepEqual(receipt.modules.map(m => m.module), names);
    for (const key of ['inputSHA256','gradeCatalog','gradeHeader','floorPolicy','courierSHA256'])
        assert.equal(current[key], old[key], key);
    for (const [i, m] of current.modules.entries()) {
        assert.equal(sha(sectionBytes(m)), m.codeSHA256, m.module);
        if (i) for (const key of ['codeSHA256','sourceSHA256','codeBytes'])
            assert.equal(m[key], old.modules[i][key], m.module + ' ' + key);
    }
    // The larger map shifts later modules. Verify all relative destinations,
    // then compare the entire dispatch range with the old sealed digest at
    // the old layout. Operate on a separate in-memory copy only.
    const start = 0x15000000;
    const core = Buffer.from(sectionBytes({codeRva:start, codeBytes:44400}));
    assert.equal(sha(core),current.actorCoreSHA256);
    for (let i=1; i<names.length; ++i) {
        const before=old.modules[i], after=current.modules[i];
        assert.equal(after.patches.length,before.patches.length);
        for (const [j,p] of after.patches.entries()) {
            const b=before.patches[j];
            for (const key of ['rva','fileOffset','before','symbol']) assert.equal(p[key],b[key]);
            assert.equal(p.entryRva-after.codeRva,b.entryRva-before.codeRva);
            const offset=Number(p.rva);
            const code=sectionBytes({codeRva:offset,codeBytes:5});
            assert.equal(code.toString('hex'),p.after);
            assert.equal(p.after.slice(0,2),b.after.slice(0,2));
            assert.equal(offset+5+code.readInt32LE(1),Number(p.entryRva));
            if (after.module==='actor-catalog') {
                assert(offset>=start && offset+5<=start+core.length);
                Buffer.from(b.after,'hex').copy(core,offset-start);
            }
        }
    }
    assert.equal(sha(core),old.actorCoreSHA256);
    const worldMapChanged = current.modules[0].codeSHA256 !== old.modules[0].codeSHA256;
    assert.equal(worldMapChanged, current.client.sha256 !== old.client.sha256, 'Client and world-map change mismatch');
    if (process.argv.includes('--rebuilt')) assert(worldMapChanged, 'Still using the previous world-map');
    return {client: current.client.sha256, worldMapChanged, unchangedModules: names.slice(1),
        gradeCatalog: current.gradeCatalog, gameplay: sealed.get(unchanged.at(-1))};
}

const build = modules();
// The archived placement index records objects, loot assignments and grades, but omits SpawnRate.
// Pin the pre-build snapshot separately and verify it against the mounted offline mirror.
const snapshot = 'qa/grade-rows/grade-rows.json';
const snapshotHash = sha(read(snapshot));
assert.equal(snapshotHash, '57399c8c01aa1c993b13af379300995235843526cc51681f9d1b52984f422fbb');
const verified = execFileSync('pwsh', ['-NoProfile', '-File', resolve(root, 'qa/grade-rows/Read-GradeRows.ps1')],
    {windowsHide: true, encoding: 'utf8'}).trim();
const raw = json(snapshot);
const archived = json('framework/generation/spawner-grades.json', before);
const catalog = json(native + 'grade-catalog.json');
const loot = require('../grade-loot-table/audit.cjs').audit({deployed: true});
assert.equal(loot.hash, build.gradeCatalog);
const prefix = 'Id_Spawner_New_Props_';
const kinds = new Set(), floors = {}, choices = {};
for (const [floor, grade, expectedCount] of [['ruins',3021,15],['crypt',3022,13],['inferno',3023,14]]) {
    const rules = new Map(catalog.resources[floor].map(r => [r.id.toLowerCase(),r]));
    assert.equal(loot.floors[floor].high, grade);
    const chests = ids => [...new Set(ids.filter(id => /Chest/i.test(id)))].sort();
    const ids = chests(Object.values(raw.moduleImports[floor]).flat());
    assert.deepEqual(ids, chests(Object.values(archived.placements[floor]).flatMap(r => Object.values(r.layers).flat())));
    assert.equal(ids.length, expectedCount);
    const groups = {chest: new Set(), drop: new Set()};
    let selected = 0, locked = 0, mimics = 0;
    for (const id of ids) {
        kinds.add(id);
        const data = raw.resources[id], name = id.slice(prefix.length);
        assert(id.startsWith(prefix));
        assert.deepEqual(data.emptyRows, []);
        assert.equal(data.rowCount, data.rows.length);
        assert.deepEqual(data.rows.map(r => ({grades: r.grades, resources: {
            [r.monster ? 'MonsterId' : 'PropsId']: r.monster || r.props, LootDropGroupId: r.loot
        }})), archived.resources[id].rows, id);
        const rule = rules.get(id.toLowerCase());
        if (name === 'GoldChest' || name === 'ChestSpecial') assert.deepEqual(rule, {id,source:'chest',grade});
        else assert.equal(rule, undefined, id);
        const eligible = data.rows.filter(r => rule ? r.grades.includes(grade) : !r.grades.length);
        assert(eligible.length, id);
        const weights = {};
        for (const row of eligible) {
            const {monster,props,rate,loot} = row;
            assert(!row.lookup && !row.holder && !!monster !== !!props && rate > 0, id);
            const source = monster ? 'drop' : 'chest';
            const group = rules.get(loot.toLowerCase());
            assert.equal(group?.source, source, loot);
            assert.equal(group.grade, grade, loot);
            groups[source].add(loot);
            const object = monster || props;
            assert(!Object.hasOwn(weights, object), object);
            weights[object] = rate;
            if (monster) { assert.match(monster, /^Id_Monster_Mimic_/); mimics++; }
            if (props?.endsWith('_Locked')) locked++;
            selected++;
        }
        assert.equal(Object.values(weights).reduce((n,x) => n+x, 0), /^Chest(Large|Medium|Small)$/.test(name) ? 1000000 : 10000, id);
        if (choices[name]) assert.deepEqual(choices[name], weights, id);
        choices[name] = weights;
    }
    assert.deepEqual([groups.chest.size,groups.drop.size], [14,4]);
    floors[floor] = {grade, generators: ids.length, eligibleRows: selected, locked, mimics,
        chestLootGroups: groups.chest.size, mimicLootGroups: groups.drop.size};
}
const rows = [...kinds].flatMap(id => raw.resources[id].rows);
assert.deepEqual([kinds.size, rows.length, rows.filter(r => r.monster).length], [15,49,14]);
console.log(JSON.stringify({baseline, build, verified, snapshotHash, lootHash: json('framework/generation/loot-grades.json').sha256,
    floors, choices}, null, 2));

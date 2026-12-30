'use strict';

const assert = require('node:assert/strict');
const {spawnSync} = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {DatabaseSync} = require('node:sqlite');
const test = require('node:test');
const {record} = require('../../../backend/src/app/tutorial-live-input.cjs');
const {buildLayout, NATIVE_LAYOUT_3745} = require('../../../framework/layout/publish.cjs');
const {createPlan} = require('../../../framework/core/session.cjs');
const {encodeRglLayout} = require('../../ruins/layout.cjs');

const root = path.resolve(__dirname, '../../..');
const reader = 'framework/launch/Read-TutorialBackendPublication3744.cjs';

function fixture(t) {
    const parent = fs.realpathSync.native(os.tmpdir());
    const project = fs.mkdtempSync(path.join(parent, 'dnd-rgl-publication-'));
    t.after(() => {
        const resolved = fs.realpathSync.native(project);
        assert.equal(path.dirname(resolved), parent);
        assert(path.basename(resolved).startsWith('dnd-rgl-publication-'));
        fs.rmSync(resolved, {recursive: true});
    });
    for (const file of [reader, 'framework/layout', 'framework/core', 'framework/generation',
        'tools/Read-TutorialBackendPublication3743.cjs', 'tools/LocalFloorProfile3743.cjs',
        'backend/src/app/tutorial-live-input.cjs', 'rglike/ruins/layout.cjs',
        'research/evidence/ruins-5x5-20261108/generator/catalog.json',
        'research/evidence/ruins-3x3-20261108/assets/asset-exports.json',
        'research/evidence/lower-floors-3722/stair-placed-ruins.json',
        'research/evidence/map-generation-audit-20261107/Module-assets.json']) {
        const destination = path.join(project, file);
        fs.mkdirSync(path.dirname(destination), {recursive: true});
        fs.cpSync(path.join(root, file), destination, {recursive: true});
    }
    const directory = path.join(project, 'runtime/runs/publication-fixture');
    fs.mkdirSync(directory, {recursive: true});
    const database = path.join(project, 'runtime/lower-floor-3744/backend/data/local.sqlite');
    fs.mkdirSync(path.dirname(database), {recursive: true});

    const write = (name, data) => fs.writeFileSync(path.join(directory, name),
        Buffer.isBuffer(data) ? data : JSON.stringify(data));
    const binding = {version: 1, runId: 'publication-fixture', clientPid: 123,
        clientStartUtc: '2026-12-26T12:00:00.000Z', nonce: 'b'.repeat(32)};
    const nativeNonce = '123456789';
    write('controller-configuration.json', {binding, nativeNonce, layoutInputEnabled: true});

    return {
        write,
        publish(generation, roundMode, dungeonDifficulty) {
            const prepared = {matchId: `fixture-match-${generation}`, binding, accountId: 'test-account',
                characterId: 'test-character', nickname: 'Fixture', classId: 'Id_PlayerCharacter_Barbarian',
                gender: 1, level: 1, characterRevision: 1, equipmentRevision: 1, items: [], wire44Hex: '01',
                equips: Array.from({length: 6}, (_, index) => ({index: index + 1, type: index < 4 ? 1 : 2})),
                sourceGeneration: generation, roundMode, dungeonDifficulty};
            const source = record(prepared, nativeNonce, generation);
            const {plan, out} = buildLayout(source, undefined, {...NATIVE_LAYOUT_3745,dungeonDifficulty});
            const scene = createPlan({published: plan});
            if (roundMode === 'rglike') {
                prepared.rglikePlan = {generation, matchKey: plan.matchKey, planDigest: scene.sha256};
            }
            const bytes = roundMode === 'rglike' ? encodeRglLayout(source, {...plan, roundMode}) : out;
            write(`prepared-source-${generation}.json`, prepared);
            write(`dungeon-plan-${generation}.json`, plan);
            write(`scene-plan-${generation}.json`, scene);
            write(`layout-source-${generation}.bin`, bytes);
            write('native-current-input.bin', source);
            const db = new DatabaseSync(database);
            try {
                db.exec('CREATE TABLE IF NOT EXISTS matches(id, state, entry_revision, snapshot, character_id)');
                db.exec('DELETE FROM matches');
                db.prepare('INSERT INTO matches VALUES (?, ?, ?, ?, ?)').run(prepared.matchId, 'prepared',
                    1, JSON.stringify({inventoryCaptureBinding: binding}), prepared.characterId);
            } finally {
                db.close();
            }
            return {prepared, bytes, ordinary: out};
        },
        read(generation) {
            const extra = generation === undefined ? [] : [String(generation)];
            return spawnSync(process.execPath, ['--disable-warning=ExperimentalWarning', path.join(project, reader),
                directory, ...extra], {encoding: 'utf8'});
        },
    };
}

function accepts(reader, generation) {
    for (const query of [generation, undefined]) {
        const result = reader.read(query);
        assert.equal(result.status, 0, result.stderr);
        assert.equal(result.stdout, String(generation));
    }
}

function rejects(reader, generation, message) {
    for (const query of [generation, undefined]) {
        const result = reader.read(query);
        assert.equal(result.status, 1, result.stderr);
        assert.match(result.stderr, message);
    }
}

test('both reader entry points accept a Roguelike opening and the following ordinary generation', t => {
    const reader = fixture(t);
    reader.publish(1, 'rglike');
    accepts(reader, 1);
    reader.publish(2);
    accepts(reader, 2);
});

test('both publication readers bind Normal to the selected round and grade marker', t => {
    const reader=fixture(t);
    const {prepared,bytes}=reader.publish(1,undefined,'normal');
    accepts(reader,1);
    reader.write('prepared-source-1.json',{...prepared,dungeonDifficulty:undefined});
    rejects(reader,1,/difficulty differs/);
    reader.write('prepared-source-1.json',prepared);
    bytes.writeUInt32LE(0,52);
    reader.write('layout-source-1.bin',bytes);
    rejects(reader,1,/binary header or shape differs/);
    reader.publish(2,'rglike');
    accepts(reader,2);
    reader.publish(3,undefined,'normal');
    accepts(reader,3);
});

test('reader rejects stale plan identity, old room bytes and a Roguelike layout without its mode', t => {
    const reader = fixture(t);
    const generation = 1;
    const {prepared, bytes, ordinary} = reader.publish(generation, 'rglike');
    const plan = `prepared-source-${generation}.json`;
    const layout = `layout-source-${generation}.bin`;
    for (const stale of [{generation: 2}, {matchKey: 'a'.repeat(32)}, {planDigest: 'f'.repeat(64)}]) {
        reader.write(plan, {...prepared, rglikePlan: {...prepared.rglikePlan, ...stale}});
        rejects(reader, generation, /Roguelike plan does not match/);
    }
    reader.write(plan, prepared);
    reader.write(layout, ordinary);
    rejects(reader, generation, /Roguelike opening does not match/);
    reader.write(layout, bytes);
    reader.write(plan, {...prepared, roundMode: undefined, rglikePlan: undefined});
    rejects(reader, generation, /Layout binary header or shape differs/);
});

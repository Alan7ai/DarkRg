'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const {buildCatalog} = require('./catalog.cjs');
const {version, pitch, floors} = buildCatalog();

test('committed room reference data matches the offline evidence builder', () => {
    assert.equal(version, 1);
    assert.equal(pitch, 3200);
    assert.equal(fs.readFileSync(path.join(__dirname, 'rooms.json'), 'utf8'),
        JSON.stringify(buildCatalog(), null, 2) + '\n');
});

test('each floor can offer three fresh rooms after three previous room choices', () => {
    assert.deepEqual(Object.keys(floors), ['ruins', 'crypt', 'inferno']);
    const ids = [];
    const packages = [];
    for (const [floor, data] of Object.entries(floors)) {
        assert(data.normal.length >= 6);
        for (const room of [...data.normal, ...data.boss]) {
            ids.push(room.id);
            assert.equal(room.floor, floor);
            assert.match(room.label, /\p{Script=Han}/u);
            assert.deepEqual(room.footprint, [[0, 0]]);
            assert.deepEqual(room.size, [1, 1]);
            const roomLayers = Object.entries(room.layers).sort();
            assert.deepEqual(roomLayers.map(([layer]) => layer), ['A', 'D', 'S']);
            for (const [layer, reference] of roomLayers) {
                assert.match(reference, new RegExp('^/Game/DungeonCrawler/Maps/Dungeon/Modules/.+_' + layer + '$'));
                assert.match(room.layerSha256[layer], /^[0-9A-F]{64}$/i);
                packages.push(reference);
            }
            assert(room.encounter.monsterSpawners.length > 0);
            assert.equal(room.encounter.monsterSpawners.length, new Set(room.encounter.monsterSpawners).size);
            for (const marker of room.spawnCandidates) {
                if (marker.location) assert(marker.location.slice(0, 2).every(axis => Math.abs(axis) < pitch / 2));
                if (marker.kind === 'playerStart') {
                    assert.equal(marker.objectName, marker.actorNumber === 0 ? 'DCPlayerStart' : 'DCPlayerStart_' + (marker.actorNumber - 1));
                    assert(Object.hasOwn(room.layers, marker.layer));
                } else {
                    assert.equal(room.encounter.kind, 'boss');
                    assert.equal(marker.kind, 'observedFloor');
                    assert(marker.source);
                }
            }
        }
        assert(data.normal.every(room => room.encounter.kind === 'normal' &&
            room.spawnCandidates.length > 0 && room.spawnCandidates.every(marker => marker.kind === 'playerStart')));
    }
    assert.equal(ids.length, new Set(ids).size);
    assert.equal(packages.length, new Set(packages).size);
});

test('boss choices are distinct native rooms and the Crypt variants form one encounter', () => {
    assert.deepEqual(Object.values(floors).map(floor => floor.boss.length), [2, 1, 1]);
    const rooms = Object.values(floors).flatMap(floor => floor.boss);
    assert(rooms.every(room => room.encounter.kind === 'boss' && room.encounter.expectedBosses === 1));
    const [crypt] = floors.crypt.boss;
    assert.equal(crypt.encounter.bosses.length, 3);
    assert(crypt.encounter.nativeGroup);
    assert.deepEqual(crypt.spawnCandidates[0].location, [-679.388, 868.272, 10]);
    assert.deepEqual(floors.inferno.boss[0].spawnCandidates[0].location, [549.831, -520.219, 250]);
});

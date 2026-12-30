'use strict';

const fs = require('node:fs');
const path = require('node:path');

const base = path.resolve(__dirname, '..');
const {floors} = require('../rooms/rooms.json');
const rooms = Object.values(floors).flatMap(floor => [...floor.normal, ...floor.boss]);
const selectedRooms = process.argv.includes('--refectory')
    ? rooms.filter(room => room.id.endsWith('_Refectory')) : rooms;
const packagePath = (gamePath, extension) =>
    gamePath.replace(/^\/Game\//, 'DungeonCrawler/Content/') + extension;

const packages = new Set(selectedRooms.flatMap(room => Object.values(room.layers)
    .map(layer => packagePath(layer, '.umap'))));
const mapDirs = new Set([...packages].map(name => name.slice(0, name.lastIndexOf('/'))));
const index = path.join(base, '..', 'research', 'evidence', 'asset-index.tsv');
const indexedAssets = new Set();
for (const line of fs.readFileSync(index, 'utf8').split(/\r?\n/)) {
    const indexed = line.split('\t')[1]?.replace(/^\.\.\/\.\.\/\.\.\//, '');
    if (!indexed || !indexed.endsWith('.uasset')) continue;
    indexedAssets.add(indexed);
    const slash = indexed.lastIndexOf('/');
    const name = indexed.slice(slash + 1);
    if (!mapDirs.has(indexed.slice(0, slash))) continue;
    if (/LevelSequence|Hidden|Secret|Door|Lever|Switch|Button|Ruins_Refevtory_Floor/i.test(name)) packages.add(indexed);
}
if (process.argv.includes('--augment')) {
    const packageDump = require('../logs/secret-audit/packages.raw.json');
    for (const map of packageDump) {
        if (!packages.has(map.path) || !map.path.endsWith('.umap') || map.error) continue;
        const assets = new Map((map.importedPackages ?? []).filter(name => name?.includes('/Maps/Dungeon/'))
            .map(name => [name.split('/').at(-1), packagePath(name, '.uasset')])
            .filter(([, indexed]) => indexedAssets.has(indexed)));
        const imports = new Map(map.imports
            .filter(entry => assets.has(entry.name)).map(entry => [entry.index, assets.get(entry.name)]));
        for (const actor of map.exports.filter(entry => /LevelSequenceActor/i.test(entry.cls))) {
            const payload = Buffer.from(actor.body?.hex ?? '', 'hex');
            for (let offset = 0; offset + 4 <= payload.length; offset++) {
                const candidate = imports.get(payload.readInt32LE(offset));
                if (candidate) packages.add(candidate);
            }
        }
    }
}
console.log(JSON.stringify([...packages].sort(), null, 2));

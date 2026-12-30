'use strict';

const path = require('node:path');
const {readFileSync} = require('node:fs');

const root = path.resolve(__dirname, '../..');
const ruinsSource = 'research/evidence/ruins-5x5-20261108/generator/catalog.json';
const ruinsExports = 'research/evidence/ruins-3x3-20261108/assets/asset-exports.json';
const ruinsStairs = 'research/evidence/lower-floors-3722/stair-placed-ruins.json';
const cryptMetadata = 'research/evidence/map-generation-audit-20261107/Module-assets.json';
const cryptMarkers = 'framework/layout/crypt-markers.json';
const infernoMarkers = 'framework/layout/inferno-markers.json';
const doorOwners = require('./door-owners-3744.json');
const doorSource = 'framework/layout/door-owners-3744.json';

function read(source) {
    return JSON.parse(readFileSync(path.join(root, source), 'utf8').replace(/^\uFEFF/, ''));
}

function property(properties, label) {
    const name = Object.keys(properties).find(key => key === label || key.startsWith(label + '['));
    return properties[name];
}

function assetPath(value) {
    return value?.AssetPathName?.split('.')[0] ?? null;
}

function marker(layer, name, actorNumber, location = null, exportIndex = null) {
    return {layer, actorClass: name, actorNumber, exportIndex, location};
}

function loadRuins() {
    const {modules, excluded} = read(ruinsSource);
    const metadata = new Map(read(ruinsExports).map(item => [item.moduleId, item]));
    const stairs = read(ruinsStairs).placements;
    const normalized = modules.map(module => normalizeRuins(module, metadata.get(module.moduleId), stairs));
    const unavailable = [];
    for (const {moduleId, reasons} of excluded) {
        // The previous planner incorrectly required every room to supply both a portal and a spawn.
        const raw = metadata.get(moduleId);
        const optional = ['No native DCPlayerStart export', 'No decoded in-footprint A/D FloorPortal reference'];
        if (!raw || raw.size.join(',') !== '1,1' || reasons.some(reason => !optional.includes(reason))) {
            unavailable.push({moduleId, reasons});
            continue;
        }
        const layers = Object.fromEntries(Object.entries(raw.layers).map(([layer, item]) => [layer, item.packagePath]));
        const layerSha256 = Object.fromEntries(Object.entries(raw.layers).map(([layer, item]) => [layer, item.sha256]));
        const candidate = normalizeRuins({
            moduleId, size: raw.size, layers, layerSha256, footprint: [[0, 0]],
            cornerOnly: Boolean(raw.cornerOnly), edgeOnly: Boolean(raw.edgeOnly),
            nativeFlags: booleanFlags(raw.assetRestrictions)
        }, raw, stairs);
        if (candidate.connectors.length) normalized.push(candidate);
        else unavailable.push({moduleId, reasons: ['No decoded boundary connector']});
    }
    return {
        sources: [ruinsSource, ruinsExports, ruinsStairs, doorSource],
        excluded: unavailable,
        modules: normalized
    };
}

function booleanFlags(properties) {
    return Object.entries(properties).filter(([key, value]) => key.startsWith('b') && value === true)
        .map(([key]) => key.split('[')[0]);
}

function normalizeRuins(module, raw, stairs) {
    const actors = Object.entries(raw.layers).flatMap(([layer, item]) => item.interestingActors.map(actor => {
        const parts = (actor.sceneComponents ?? []).map(component => componentLocation({body: component.bodyHex})).filter(Boolean);
        return {
            ...marker(layer, actor.baseName, actor.number, parts.length === 1 ? parts[0] : null, actor.index),
            spawner: actor.rawRef42Package?.split('/').at(-1) ?? null
        };
    }));
    const portals = module.portalPoints?.map(point => marker(point.layer, 'BP_GameSpawner_C',
        point.actorNumber, point.location, point.exportIndex));
    const nativeConnectors = actors.filter(item => item.layer === 'A' && item.actorClass === 'BP_RuinsModuleConnector_C');
    const connectors = ownedConnectors('ruins', module.moduleId, raw.layers.A.sha256, module.footprint, nativeConnectors);
    return {
        ...module, connectors,
        boss: module.nativeFlags.includes('bHasBoss'),
        rotations: [0, 1, 2, 3],
        mapImage: assetPath(property(raw.assetRestrictions, 'MapImage')),
        portalPoints: portals ?? actors.filter(actor => actor.spawner === 'Id_Spawner_New_Props_FloorPortal' &&
            actor.actorNumber > 0 && ['A', 'D'].includes(actor.layer) &&
            actor.location && actor.location.slice(0, 2).every(axis => Math.abs(axis) <= 1600)),
        spawnPoints: actors.filter(actor => actor.actorClass === 'DCPlayerStart'),
        exits: Object.entries(module.layers).flatMap(([layer, packagePath]) => stairs
            .filter(row => row.package === 'DungeonCrawler/Content/' + packagePath.slice(6) + '.umap' &&
                row.packageSha256 === module.layerSha256[layer])
            .map(row => ({
                ...marker(layer, row.actorClass, null, null, row.exportIndex),
                kind: row.actorClass === 'BP_DownStair_C' ? 'down' : 'escape'
            })))
    };
}

function componentLocation(component) {
    const bytes = Buffer.from(component.body, 'hex');
    let offset;
    if (bytes[0] === 0x68 && bytes.subarray(4, 10).toString('hex') === '2b03ffff6045') offset = 10;
    if (bytes[0] === 0x68 && bytes.subarray(6, 12).toString('hex') === '2b03ffff6045') offset = 16;
    if (/^05(?:029a|0499)04070301/.test(component.body.toLowerCase())) offset = 7;
    if (offset === undefined || bytes.length < offset + 24) return null;
    const point = [0, 8, 16].map(delta => (Math.round(bytes.readDoubleLE(offset + delta) * 1000) / 1000) + 0);
    return point.every(Number.isFinite) ? point : null;
}

function coordinates(actor) {
    const roots = actor.components.filter(component => component.name !== 'Sphere');
    return roots.length === 1 ? componentLocation(roots[0]) : null;
}

function edgeFacing([x, y, z], [x0, x1, y0, y1]) {
    if (Math.abs(z) > 0.1) return null;
    if ((x === x0 || x === x1) && y >= y0 + 800 && y < y1 && (y - y0 - 800) % 1600 === 0) {
        return [x === x0 ? -1 : 1, 0];
    }
    if ((y === y0 || y === y1) && x >= x0 + 800 && x < x1 && (x - x0 - 800) % 1600 === 0) {
        return [0, y === y0 ? -1 : 1];
    }
    return null;
}

// IoStore FPackageObjectIndex::FromExportIndex stores the zero-based index.
// The child SceneComponent owns the transform. Never use an adjacent export's
// component or infer a door just because a room has no decoded locations.
function ownedConnectors(floor, moduleId, sha256, footprint, actors) {
    const evidence = doorOwners[floor][moduleId];
    const byExport = new Map(actors.map(actor => [actor.exportIndex, actor]));
    if (doorOwners.schema !== 1 || evidence?.sha256 !== sha256.toUpperCase() ||
        evidence.rows.length !== actors.length) throw Error('Unverified door package ' + moduleId);
    const xs = footprint.map(([x,y]) => (floor === 'ruins' ? -y : x) * 3200);
    const ys = footprint.map(([x,y]) => (floor === 'ruins' ? x : y) * 3200);
    const bounds = [Math.min(...xs) - 1600, Math.max(...xs) + 1600,
        Math.min(...ys) - 1600, Math.max(...ys) + 1600];
    const slots = new Set();
    return evidence.rows.map(([owner, child, number, x, y, z]) => {
        const actor = byExport.get(owner);
        if (!actor || actor.actorNumber !== number || !Number.isInteger(child) || child === owner)
            throw Error('Unverified door actor ' + moduleId + ' ' + owner);
        byExport.delete(owner);
        // Allow the small authored displacement of a marker from its nominal
        // slot (at most 3 cm in the measured packages). Keep the real transform
        // for lookup. Ruins uses its measured position, Crypt uses integer slots.
        const nominal = [x,y,z].map(v => Math.round(v / 800) * 800 + 0);
        const facing = edgeFacing(nominal, bounds);
        if (!facing || Math.hypot(x-nominal[0], y-nominal[1], z-nominal[2]) > 3 || slots.has(nominal.join(',')))
            throw Error('Ambiguous door position ' + moduleId + ' ' + [x,y,z]);
        slots.add(nominal.join(','));
        return {...marker('A', actor.actorClass, number, floor === 'crypt' ? nominal : [x,y,z], owner), facing};
    });
}

function loadCrypt() {
    const raw = read(cryptMarkers);
    const metadata = read(cryptMetadata).map(row => row.data)
        .filter(row => row && property(row.Properties, 'ModuleType') === 1);
    const modules = [];
    const excluded = [];
    for (const {Name: moduleId, Properties: properties} of metadata) {
        const layers = raw[moduleId];
        const size = property(properties, 'Size');
        if (!layers || !['A', 'D', 'S'].every(layer => layers[layer]?.path && layers[layer]?.sha256)) {
            excluded.push({moduleId, reason: 'missing A/D/S package evidence'});
            continue;
        }
        if (size.X !== 1 || size.Y !== 1) {
            if (moduleId !== 'Id_DungeonModule_CenterTower' || size.X !== 2 || size.Y !== 2) {
                excluded.push({moduleId, reason: 'unknown authored anchor for multi-cell footprint'});
                continue;
            }
        }
        const footprint = size.X === 1 ? [[0, 0]] : [[-1, 0], [-1, 1], [0, 0], [0, 1]];
        const connectors = ownedConnectors('crypt', moduleId, layers.A.sha256, footprint,
            layers.A.actors.filter(actor => actor.kind === 'Id_Spawner_New_Props_CryptModuleConnector')
                .map(a => marker('A', a.name, a.number, null, a.index)));
        if (!connectors.length || new Set(connectors.map(point => point.location.join(','))).size !== connectors.length) {
            excluded.push({moduleId, reason: 'missing or ambiguous boundary connector evidence'});
            continue;
        }
        const indexedActors = Object.entries(layers).flatMap(([layer, evidence]) => evidence.actors.map(actor => ({
            ...marker(layer, actor.name, actor.number, coordinates(actor), actor.index), kind: actor.kind
        })));
        const nativeFlags = booleanFlags(properties);
        modules.push({
            moduleId, footprint, size: [size.X, size.Y], nativeFlags, connectors,
            layers: Object.fromEntries(Object.entries(layers).map(([layer, evidence]) => [layer, evidence.path])),
            layerSha256: Object.fromEntries(Object.entries(layers).map(([layer, evidence]) => [layer, evidence.sha256])),
            rotations: [0, 1, 2, 3],
            mapImage: assetPath(property(properties, 'MapImage')),
            boss: nativeFlags.includes('bHasBoss'),
            edgeOnly: nativeFlags.includes('bEdgeOnly'),
            cornerOnly: nativeFlags.includes('bCornerOnly'),
            portalPoints: indexedActors.filter(actor => actor.actorClass === 'BP_FloorPortal_C' ||
                actor.kind === 'Id_Spawner_New_Props_FloorPortal'),
            spawnPoints: indexedActors.filter(actor => actor.actorClass === 'DCPlayerStart'),
            exits: indexedActors.filter(actor => /^BP_FixedStair(Escape|Down)_C$/.test(actor.actorClass))
                .map(actor => {
                    const down = actor.actorClass === 'BP_FixedStairDown_C';
                    return {...actor, nativeActorClass: down ? 'BP_DownStair_C' : 'BP_EscapeStair_C',
                        kind: down ? 'down' : 'escape'};
                })
        });
    }
    return {sources: [cryptMetadata, cryptMarkers, doorSource], modules, excluded};
}

function infernoSpawnLocation(actor) {
    // A DCPlayerStart's owned CollisionCapsule is its scene root. The other
    // child (HostileOverlapSphere) is a relative collision component.
    const capsule = actor.components.filter(component => component.name === 'CollisionCapsule');
    if (capsule.length !== 1) return null;
    const bytes = Buffer.from(capsule[0].body, 'hex');
    let offset;
    if (/^7f00030[35]/i.test(capsule[0].body)) offset = 4;
    if (/^0704790[35]00[0-9a-f]{2}ffffff/i.test(capsule[0].body)) offset = 9;
    if (offset === undefined || bytes.length < offset + 24) return null;
    return [0,8,16].map(delta => Math.round(bytes.readDoubleLE(offset + delta) * 1000) / 1000);
}

function loadInferno() {
    const raw = read(infernoMarkers);
    const metadata = read(cryptMetadata).map(row => row.data)
        .filter(row => row && assetPath(property(row.Properties, 'SubLevelAssetA'))?.includes('/Inferno/'));
    const modules = [];
    const excluded = [];
    for (const {Name: moduleId, Properties: properties} of metadata) {
        if (property(properties,'ModuleType') !== 6) {
            excluded.push({moduleId, reason: 'not registered as Inferno ModuleType 6'});
            continue;
        }
        const layers = raw[moduleId];
        const size = property(properties, 'Size');
        if (!layers || !['A','D','S'].every(layer => layers[layer]?.path && /^[A-F0-9]{64}$/.test(layers[layer]?.sha256))) {
            excluded.push({moduleId, reason: 'missing authored A/D/S package evidence'});
            continue;
        }
        if (size.X !== 1 || size.Y !== 1) {
            excluded.push({moduleId, reason: 'unknown authored anchor for multi-cell footprint'});
            continue;
        }
        const expected = {
            A: assetPath(property(properties,'SubLevelAssetA')),
            D: assetPath(property(properties,'SubLevelAssetD_HR')) ?? assetPath(property(properties,'SubLevelAssetD')),
            S: assetPath(property(properties,'SubLevelAssetS'))
        };
        if (!Object.entries(expected).every(([layer,path]) => layers[layer].path === path)) {
            throw Error('Inferno layer package does not match metadata ' + moduleId);
        }
        const inModule = location => location?.every(Number.isFinite) &&
            location.slice(0,2).every(axis => Math.abs(axis) < 1600);
        const indexed = Object.entries(layers).flatMap(([layer,evidence]) => evidence.actors.map(actor => ({
            ...marker(layer,actor.name,actor.number,actor.name === 'DCPlayerStart' ?
                infernoSpawnLocation(actor) : coordinates(actor),actor.index),
            kind: actor.kind
        })));
        const connectors = [];
        const slots = new Set();
        for (const actor of indexed.filter(a => a.layer === 'A' && a.kind === 'Id_Spawner_New_Props_InfernoModuleConnector')) {
            // The boss map has an owned, origin-positioned connector export.
            // It cannot represent a room boundary and remains in the raw census.
            if (moduleId === 'Id_DungeonModule_DemonOverseersDominion' && actor.exportIndex === 65 &&
                actor.location?.every(axis => axis === 0)) continue;
            const facing = actor.location && edgeFacing(actor.location,[-1600,1600,-1600,1600]);
            if (!facing || slots.has(actor.location.join(','))) {
                throw Error('Unverified Inferno boundary connector ' + moduleId + ' ' + actor.exportIndex);
            }
            slots.add(actor.location.join(','));
            connectors.push({...actor,facing});
        }
        if (!connectors.length) {
            excluded.push({moduleId,reason:'no authored boundary connector evidence'});
            continue;
        }
        const nativeFlags = booleanFlags(properties);
        modules.push({
            moduleId, footprint:[[0,0]], size:[1,1], nativeFlags, connectors,
            layers:expected,
            layerSha256:Object.fromEntries(Object.entries(layers).map(([layer,evidence]) => [layer,evidence.sha256])),
            rotations:[0,1,2,3], mapImage:assetPath(property(properties,'MapImage')),
            boss:nativeFlags.includes('bHasBoss'),
            edgeOnly:nativeFlags.includes('bEdgeOnly'), cornerOnly:nativeFlags.includes('bCornerOnly'),
            portalPoints:indexed.filter(actor => ['A','D'].includes(actor.layer) &&
                actor.actorNumber > 0 && inModule(actor.location) &&
                (actor.actorClass === 'BP_FloorPortal_C' || actor.kind === 'Id_Spawner_New_Props_FloorPortal')),
            spawnPoints:indexed.filter(actor => actor.actorClass === 'DCPlayerStart' && inModule(actor.location)),
            exits:[]
        });
    }
    return {sources:[cryptMetadata,infernoMarkers],modules,excluded};
}

const suppliers = {ruins: loadRuins, crypt: loadCrypt, inferno: loadInferno};
const catalogs = new Map();

function getCatalog(floor) {
    if (!Object.hasOwn(suppliers, floor)) throw new RangeError('Unknown floor catalog ' + floor);
    if (!catalogs.has(floor)) catalogs.set(floor, suppliers[floor]());
    return structuredClone(catalogs.get(floor));
}

module.exports = {getCatalog};

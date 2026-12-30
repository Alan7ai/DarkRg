'use strict';

const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {floors} = require('../rooms/rooms.json');
const logs = path.resolve(__dirname, '../logs/secret-audit');
const assetPath = gamePath => gamePath.replace(/^\/Game\//, 'DungeonCrawler/Content/');
const gamePath = filename => filename.replace(/^DungeonCrawler\/Content\//, '/Game/').replace(/\.(?:umap|uasset)$/, '');
const packages = JSON.parse(fs.readFileSync(path.join(logs, 'packages.raw.json'), 'utf8'));
const byPath = new Map(packages.map(asset => [asset.path, asset]));
const mechanism = /(?:hidden|secret|lever|switch|button|portcullis|trapdoor|floorplate|pressureplate|bookshelf)/i;
const gate = /Door|Gate|Portcullis|SequenceActor|Blockout_Box|Bookshelf/i;
const round = value => Number(value.toFixed(3));
const inRoom = location => location.slice(0, 2).every(value => Math.abs(value) < 1600)
    && location[2] > -2400 && location[2] < 4800;
const resourceName = actor => Buffer.from(actor.body?.hex ?? '', 'hex').toString('latin1')
    .match(/GameSpawner_(Id_Spawner_[a-zA-Z0-9_]+)\0/)?.[1] ?? null;
const ownerIdentity = ({index, name, cls}) => ({index, name, cls});
const field = (fields, index) => fields.some(ordinal => ordinal.index === index && ordinal.nonzero);

function pose(component) {
    const fields = component.body?.fields ?? [];
    const body = Buffer.from(component.body?.hex ?? '', 'hex');
    let positionOffset;
    let parentOffset;
    let rotationPresent;
    let scalePresent;
    if (component.cls === 'SceneComponent' && field(fields, 5)
        && fields.filter(value => value.index < 5 && value.nonzero).every(value => value.index === 1)) {
        parentOffset = field(fields, 1) ? 0 : null;
        positionOffset = parentOffset === null ? 0 : 4;
        rotationPresent = field(fields, 6);
        scalePresent = field(fields, 7);
    } else if (component.cls === 'SphereComponent' && component.name === 'SceneComponent'
        && field(fields, 104) && field(fields, 129)
        && fields.filter(value => value.nonzero).every(value => [104, 125, 129, 130, 131].includes(value.index))) {
        parentOffset = field(fields, 125) ? 6 : null;
        positionOffset = parentOffset === null ? 6 : 10;
        rotationPresent = field(fields, 130);
        scalePresent = field(fields, 131);
    } else {
        return null;
    }
    const scaleOffset = positionOffset + (rotationPresent ? 48 : 24);
    if (body.length < scaleOffset + (scalePresent ? 24 : 0)) return null;
    const vector = offset => [0, 8, 16].map(axis => body.readDoubleLE(offset + axis));
    const location = vector(positionOffset);
    const rotation = rotationPresent ? vector(positionOffset + 24) : [0, 0, 0];
    const scale = scalePresent ? vector(scaleOffset) : [1, 1, 1];
    if (!location.every(value => Number.isFinite(value) && Math.abs(value) < 100000)
        || !rotation.every(value => Number.isFinite(value) && Math.abs(value) <= 360)
        || !scale.every(value => Number.isFinite(value) && Math.abs(value) < 100)) return null;
    return {component: component.index, componentName: component.name, location, rotation, scale,
        attachment: parentOffset === null ? null : body.readInt32LE(parentOffset) - 1};
}

function sequenceRecords(asset, actor) {
    const payload = Buffer.from(actor.body?.hex ?? '', 'hex');
    const imported = new Map(asset.imports.map(record => [record.index, record.name]));
    const available = Map.groupBy(asset.importedPackages.filter(name => name?.startsWith('/Game/'))
        .map(name => byPath.get(assetPath(name) + '.uasset'))
        .filter(record => record?.exports?.some(item => item.cls === 'LevelSequence')),
        record => path.basename(record.path, '.uasset'));
    const refs = new Set();
    for (let offset = 0; offset + 4 <= payload.length; offset++) {
        const name = imported.get(payload.readInt32LE(offset));
        const targets = available.get(name) ?? [];
        if (targets.length === 1) refs.add(targets[0]);
    }
    return [...refs].map(record => {
        const sequences = record.exports.filter(item => item.cls === 'LevelSequence');
        const scenes = record.exports.filter(item => item.cls === 'MovieScene')
            .map(item => Buffer.from(item.body?.hex ?? '', 'hex'));
        const linkedPaths = new Map();
        for (const item of sequences) {
            const data = Buffer.from(item.body?.hex ?? '', 'hex');
            for (const match of data.toString('latin1').matchAll(/PersistentLevel\./g)) {
                const offset = match.index;
                if (offset < 20) continue;
                const size = data.readInt32LE(offset - 4);
                if (size < match[0].length + 1 || size > 256 || offset + size > data.length) continue;
                const objectName = data.toString('ascii', offset + match[0].length, offset + size);
                if (!/^[A-Za-z0-9_]+$/.test(objectName)) continue;
                const worldPackage = record.names[data.readInt32LE(offset - 20)];
                const worldObject = record.names[data.readInt32LE(offset - 12)];
                const world = worldPackage?.startsWith('/Game/') && worldPackage.endsWith('/' + worldObject)
                    && data.readInt32LE(offset - 16) === 0 && data.readInt32LE(offset - 8) === 0
                    ? worldPackage : null;
                const encodedGuid = offset >= 52 ? data.subarray(offset - 52, offset - 36) : null;
                const guid = encodedGuid?.some(value => value !== 0) && scenes.some(scene => scene.includes(encodedGuid))
                    ? [0, 4, 8, 12].map(part => encodedGuid.readUInt32LE(part).toString(16).padStart(8, '0')) : null;
                linkedPaths.set(world + '.' + objectName, {world, name: objectName, guid});
            }
        }
        return {package: record.path, bindings: [...linkedPaths.values()]};
    });
}

function sequenceTriggerConfig(asset, actor) {
    const fields = actor.body?.fields ?? [];
    const body = Buffer.from(actor.body?.hex ?? '', 'hex');
    if (!field(fields, 1) || !field(fields, 2) || [0, 3, 7, 8].some(index => field(fields, index))) return null;
    let offset = 8;
    const tags = [];
    for (const ordinal of [4, 5]) {
        if (!field(fields, ordinal)) continue;
        if (body.length < offset + 10 || body[offset] !== 0 || body[offset + 1] !== 3
            || body.readInt32LE(offset + 6) !== 0) return null;
        const name = asset.names[body.readInt32LE(offset + 2)];
        if (!name?.startsWith('Event.')) return null;
        tags.push({ordinal, offset: offset + 2, name});
        offset += 10;
    }
    const ordinalSixBool = field(fields, 6) && body.length > offset && body[offset] <= 1
        ? body[offset] === 1 : null;
    return {tags, ordinalSixBool, otherExplicitTag: null};
}

function inventory(asset, packageLayer) {
    const actors = asset.exports.filter(record => record.outer === 'PersistentLevel');
    const byOwner = Map.groupBy(asset.exports, record => record.outer);
    const roots = actors.map(actor => {
        const resource = resourceName(actor);
        const components = (byOwner.get(actor.name) ?? []);
        const transform = components.map(pose).find(Boolean) ?? null;
        const isLinker = /GameObjectLinker/i.test(actor.cls);
        const explicitMechanism = mechanism.test([actor.name, actor.cls, resource].join(' '));
        const nativeLink = components.find(component => component.cls === 'DCGameObjectLinkComponent');
        return {
            ...ownerIdentity(actor), resource, transform,
            linkComponent: nativeLink?.index ?? null, isLinker, explicitMechanism,
            sequences: /LevelSequenceActor/i.test(actor.cls) ? sequenceRecords(asset, actor) : [],
            sequenceTrigger: /LevelSequenceActor/i.test(actor.cls) ? sequenceTriggerConfig(asset, actor) : null,
        };
    });
    const actorByComponent = new Map(roots.filter(actor => actor.transform)
        .map(actor => [actor.transform.component, actor]));
    function locate(actor, ancestors = new Set()) {
        if (!actor.transform || ancestors.has(actor.name)) return null;
        const {location, attachment} = actor.transform;
        if (attachment === null) return location.map(round);
        const parent = actorByComponent.get(attachment);
        if (!parent || parent.transform.rotation.some(value => Math.abs(value) > 0.001)
            || parent.transform.scale.some(value => Math.abs(value - 1) > 0.001)) return null;
        const resolved = locate(parent, new Set([...ancestors, actor.name]));
        return resolved?.map((value, axis) => round(value + location[axis])) ?? null;
    }
    for (const actor of roots) {
        actor.location = locate(actor);
        actor.perimeter = actor.location ? (inRoom(actor.location) ? 'interior-point' : 'near-or-outside-perimeter') : 'unresolved';
        actor.attachParent = actorByComponent.get(actor.transform?.attachment)?.name ?? null;
    }
    const groups = roots.filter(actor => actor.isLinker).map(linker => {
        const members = roots.filter(actor => actor.attachParent === linker.name);
        const leaves = members.filter(actor => actor.explicitMechanism || gate.test(actor.cls)
            || actor.sequences.length > 0);
        const nestedTriggers = members.filter(actor => /GameSpawnerGroup/i.test(actor.cls))
            .flatMap(parent => roots.filter(actor => actor.attachParent === parent.name && isTrigger(actor)));
        return {linker, members, leaves, nestedTriggers};
    });
    const record = {
        layer: packageLayer, package: asset.path, sha256: asset.sha256,
        mechanismImports: asset.importedPackages.filter(name => mechanism.test(name ?? '')),
        candidates: roots.filter(actor => actor.explicitMechanism || actor.sequences.length
            || /LevelSequenceActor/i.test(actor.cls)),
        groups,
        hiddenMeshImports: asset.importedPackages.filter(name => /Hidden|Secret/i.test(name ?? '')),
        monsters: roots.filter(actor => actor.resource && /_Monster_/i.test(actor.resource)
            && actor.location).map(({name, index, resource, location}) => ({name, index, resource, location})),
    };
    return {record, roots};
}

const records = [];
const nativePairs = [];
const sequenceFallbacks = [];
const receiverModes = new Map([
    ['Event.ObjectLink.Activate', 'forward'],
    ['Event.ObjectLink.Deactivate', 'reverse'],
]);
const approvedSpawner = /^Id_Spawner_New_Props_(FloorLever|WallLever|StatueLever)(_OnlyActivate)?$/;
const isTrigger = ({cls, resource}) => /Lever|Switch|Button|PressurePlate|FloorPlate/i.test(cls + ' ' + resource);
const isGate = ({cls, resource}) => /Door|Gate|Portcullis|LevelSequenceActor|Bookshelf/i.test(cls + ' ' + resource)
    && !/FixedStairs|Down_Infinite/i.test(cls + ' ' + resource);
for (const floor of Object.values(floors)) {
    for (const room of [...floor.normal, ...floor.boss]) {
        const parsedLayers = Object.entries(room.layers).map(([layer, gamePath]) => {
            const filename = assetPath(gamePath) + '.umap';
            const asset = byPath.get(filename);
            assert(asset && !asset.error, 'Missing native layer: ' + filename);
            assert.equal(asset.sha256, room.layerSha256[layer], filename);
            return inventory(asset, layer);
        });
        const layers = parsedLayers.map(({record}) => record);
        const item = {id: room.id, label: room.label, floor: room.floor, layers};
        for (const layer of layers) for (const actor of layer.candidates) {
            for (const sequence of actor.sequences) {
                sequence.localBindings = sequence.bindings.map(({world, name, guid}) => {
                    const matches = parsedLayers.flatMap(({record, roots}) => (
                        world === null || record.package === assetPath(world) + '.umap'
                    ) ? roots.filter(candidate => candidate.name === name)
                        .map(candidate => ({...ownerIdentity(candidate), layer: record.layer,
                            location: candidate.location, perimeter: candidate.perimeter})) : []);
                    const referencedLayer = layers.find(entry => world && entry.package === assetPath(world) + '.umap')?.layer;
                    const scope = world === null ? 'unresolved' : referencedLayer ? 'same-room' : 'outside-room-set';
                    return {name, world, guid, scope, referencedLayer: referencedLayer ?? null, matches};
                });
            }
        }
        if (floor.normal.includes(room)) for (const layer of layers) for (const group of layer.groups) {
            if ((!group.leaves.some(isTrigger) && !group.nestedTriggers.length) || !group.leaves.some(isGate)) continue;
            for (const child of group.members.filter(child => child.linkComponent !== null)) {
                nativePairs.push({
                    roomId: room.id, roomD: room.layers.D, layer: layer.layer,
                    sourcePackage: gamePath(layer.package), sourceSha256: layer.sha256,
                    childName: child.name, childClass: child.cls, childExport: child.index,
                    childRoot: child.transform.componentName, childRootExport: child.transform.component,
                    linkComponentExport: child.linkComponent,
                    linkerName: group.linker.name, linkerClass: group.linker.cls, linkerExport: group.linker.index,
                    linkerRoot: group.linker.transform.componentName, linkerRootExport: group.linker.transform.component,
                    relativeTransform: {location: child.transform.location,
                        rotation: child.transform.rotation, scale: child.transform.scale},
                    roomLocalLocation: child.location,
                });
            }
            const sources = group.members.filter(isTrigger);
            const targets = group.members.filter(actor => actor.sequences.length && actor.sequenceTrigger);
            const refectoryPair = room.id === 'Id_DungeonModule_Ruins_Refectory'
                && group.linker.name === 'BP_GameObjectLinker_C_3' && sources.length === 2;
            if (group.nestedTriggers.length || targets.length !== 1
                || (sources.length !== 1 && !refectoryPair)) continue;
            if (!sources.every(actor => actor.cls === 'BP_GameSpawner_C' && approvedSpawner.test(actor.resource ?? '')
                && actor.linkComponent !== null)) continue;
            const target = targets[0];
            if (target.sequences.length !== 1 || target.linkComponent === null) continue;
            const sequence = target.sequences[0];
            if (!sequence.localBindings.length || sequence.localBindings.some(binding => binding.matches.length !== 1)) continue;
            const serialized = target.sequenceTrigger;
            const mode = serialized.ordinalSixBool === true ? 'once' : serialized.tags.length === 2 ? 'reversible' : null;
            const events = serialized.tags.map(tag => ({name: tag.name, direction: receiverModes.get(tag.name)}));
            if (!mode || events.some(event => !event.direction)) continue;
            const sequencePackage = gamePath(sequence.package);
            for (const source of sources) {
                const [, leaf, onlyActivate] = source.resource.match(approvedSpawner);
                if (onlyActivate && mode === 'reversible') continue;
                sequenceFallbacks.push({
                    roomId: room.id, roomD: room.layers.D, layer: layer.layer,
                    sourcePackage: gamePath(layer.package), sourceSha256: layer.sha256,
                    linkerName: group.linker.name,
                    sourceActor: source.name, sourceActorClass: source.cls, sourceRoot: source.transform.componentName,
                    spawnerId: source.resource, propsClass: 'BP_' + leaf + '_C',
                    propsId: 'Id_Props_' + leaf + (onlyActivate ?? ''),
                    activateState: 'State.Interactable.Activated',
                    deactivateState: onlyActivate ? null : 'State.Interactable.Deactivated',
                    targetActor: target.name, targetActorClass: target.cls, targetRoot: target.transform.componentName,
                    sequencePackage, sequenceAsset: sequencePackage + '.' + path.basename(sequencePackage),
                    events, mode, bindings: sequence.localBindings,
                });
            }
        }
        records.push(item);
    }
}
assert.equal(records.length, Object.values(floors).reduce((count, floor) => count + floor.normal.length + floor.boss.length, 0));
fs.writeFileSync(path.join(logs, 'report.json'), JSON.stringify(records, null, 2) + '\n');
fs.writeFileSync(path.join(logs, 'native-links.json'), JSON.stringify(nativePairs, null, 2) + '\n');
fs.writeFileSync(path.join(logs, 'fallback-sequence-rules.json'), JSON.stringify(sequenceFallbacks, null, 2) + '\n');
const sequenceEvents = records.flatMap(room => room.layers.flatMap(layer => layer.candidates
    .filter(actor => actor.sequenceTrigger).map(actor => ({
        room: room.id, layer: layer.layer, package: layer.package, actor: actor.name,
        exportIndex: actor.index, sha256: layer.sha256, ...actor.sequenceTrigger,
    }))));
fs.writeFileSync(path.join(logs, 'sequence-events.json'), JSON.stringify(sequenceEvents, null, 2) + '\n');
const table = ['楼层\t区块\t含机制迹象的层\t原生连接组数\t机关候选\t命名隐门资产'];
for (const {floor, label, layers} of records) {
    const notable = layers.filter(layer => layer.groups.length || layer.candidates.length || layer.hiddenMeshImports.length);
    const actors = notable.flatMap(layer => layer.candidates.map(actor =>
        `${layer.layer}:${actor.name}/${actor.resource ?? actor.cls}`));
    const assets = [...new Set(notable.flatMap(layer => layer.hiddenMeshImports))].map(name => name.split('/').at(-1));
    table.push([floor, label, notable.map(layer => layer.layer).join(','),
        notable.reduce((total, layer) => total + layer.groups.length, 0), actors.join('; '), assets.join('; ')].join('\t'));
}
fs.writeFileSync(path.join(logs, 'rooms.tsv'), table.join('\n') + '\n');
const groupTable = ['楼层\t区块\t层\t连接器\t输入候选\t门或序列\t其他成员\t目标中心与边界'];
const render = actor => actor.name + (actor.resource ? '/' + actor.resource : '')
    + (actor.location ? '@' + actor.location.join(',') : '@?');
for (const {floor, label, layers} of records) for (const layer of layers) for (const group of layer.groups) {
    const triggers = [...group.members.filter(isTrigger), ...group.nestedTriggers];
    const targets = group.members.filter(isGate);
    if (triggers.length === 0 && targets.length === 0) continue;
    const other = group.members.filter(actor => !isTrigger(actor) && !isGate(actor));
    const boundary = targets.map(actor => `${actor.name}=${actor.perimeter}`);
    groupTable.push([floor, label, layer.layer, group.linker.name, triggers.map(render).join('; '),
        targets.map(render).join('; '), other.map(render).join('; '), boundary.join('; ')].join('\t'));
}
fs.writeFileSync(path.join(logs, 'chains.tsv'), groupTable.join('\n') + '\n');
console.log(`Validated ${records.length} room definitions and ${records.length * 3} native layer hashes`);

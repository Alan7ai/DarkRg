'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {floors} = require('../../rooms/rooms.json');

const branch = path.resolve(__dirname, '../../..');
const project = path.resolve(branch, '../..');
const ruinsIndex = 'research/evidence/ruins-3x3-20261108/assets/asset-exports.json';
const ruinsSecondIndex = 'research/evidence/ruins-5x5-20261108/performance/3694-2x2';
const cryptIndex = 'qa/portal-points/raw.json';
const infernoIndex = 'framework/layout/inferno-markers.json';
const wolfEvidence = 'qa/ruins-geometry/evidence.json';
const read = (root, file) => fs.readFileSync(path.join(root, file));
const json = (root, file) => JSON.parse(read(root, file).toString('utf8').replace(/^\uFEFF/, ''));
const round = value => Math.round(value * 1000) / 1000 + 0;

const ruinsSource = new Map(json(branch, ruinsIndex).map(row => [row.moduleId, row.layers]));
const ruinsStartIndex = ruinsSecondIndex + '/asset-exports-with-starts.json';
const ruinsStartBytes = read(project, ruinsStartIndex);
const ruinsProof = json(project, ruinsSecondIndex + '/catalog.json');
assert.equal(createHash('sha256').update(ruinsStartBytes).digest('hex'), ruinsProof.sourceSha256);
const ruinsStarts = new Map(JSON.parse(ruinsStartBytes.toString('utf8')).map(row => [row.moduleId, row.layers]));
const cryptSource = json(branch, cryptIndex);
const infernoSource = json(branch, infernoIndex);
const geometry = json(branch, wolfEvidence);

function verifyLayer(source, room, layer) {
    assert.equal(source.packagePath ?? source.path, room.layers[layer]);
    assert.equal(source.sha256, room.layerSha256[layer]);
}

function chooseActor(source, candidate) {
    const actor = (source.interestingActors ?? source.actors).find(entry => entry.index === candidate.exportIndex);
    assert(actor, candidate.objectName);
    assert.equal(actor.baseName ?? actor.name, candidate.actorClass);
    assert.equal(actor.number, candidate.actorNumber);
    const objectName = actor.number ? candidate.actorClass + '_' + (actor.number - 1) : candidate.actorClass;
    assert.equal(objectName, candidate.objectName);
    return actor;
}

function vector(bytes, start) {
    const values = [0, 8, 16].map(offset => bytes.readDoubleLE(start + offset));
    assert(values.every(Number.isFinite));
    return values.map(round);
}

function decodeCapsule(bodyHex) {
    const bytes = Buffer.from(bodyHex, 'hex');
    let offset;
    let layout;
    if (/^7F00030[35]/.test(bodyHex)) {
        offset = 4;
        layout = bytes[3];
    } else if (/^0704790[35]00[0-9A-F]{2}FFFFFF/.test(bodyHex)) {
        offset = 9;
        layout = bytes[3];
    } else {
        throw Error('Unsupported CollisionCapsule transform fragment');
    }
    const location = vector(bytes, offset);
    const rotation = layout === 5 ? vector(bytes, offset + 24) : null;
    assert(rotation === null || rotation.every(axis => Math.abs(axis) <= 360));
    return {location, rotation, rotationSource: rotation ? 'serialized' : 'not-serialized'};
}

function capsuleForRuins(room, candidate) {
    const primary = ruinsSource.get(room.id)[candidate.layer];
    verifyLayer(primary, room, candidate.layer);
    const actor = chooseActor(primary, candidate);
    assert(actor.bodyHex.startsWith('000206062E020B03'));
    const rootIndex = Buffer.from(actor.bodyHex, 'hex').readUInt32LE(12) - 1;
    assert(rootIndex >= 0);
    const secondary = ruinsStarts.get(room.id)?.[candidate.layer];
    if (secondary) {
        verifyLayer(secondary, room, candidate.layer);
        const actorWithRoot = chooseActor(secondary, candidate);
        assert.equal(actorWithRoot.bodyHex, actor.bodyHex);
        const root = actorWithRoot.sceneComponents.find(component => component.index === rootIndex);
        assert(root && root.class === 'CapsuleComponent' && root.name === 'CollisionCapsule');
        assert.equal(root.outerRaw, actor.index);
        const decoded = decodeCapsule(root.bodyHex);
        const normalized = ruinsProof.modules.find(entry => entry.moduleId === room.id).nativePlayerStarts[0];
        assert.equal(normalized.rootExportIndex, rootIndex);
        assert.deepEqual(normalized.location, decoded.location);
        return {source: ruinsStartIndex, sourceRoot: 'project', rootIndex, ...decoded};
    }
    if (room.id.endsWith('_WollfColony')) {
        const {owner, capsule, world, rotation} = geometry.start;
        const origin = geometry.rooms.WollfColony.world;
        assert.equal(owner, actor.index);
        assert.equal(capsule, rootIndex);
        assert.equal(origin.yaw, 0);
        return {source: wolfEvidence, sourceRoot: 'branch', rootIndex,
            location: world.map((axis, i) => round(axis - origin.location[i])),
            rotation, rotationSource: 'archived-export-replay'};
    }
    return {source: ruinsIndex, sourceRoot: 'branch', rootIndex, location: null, rotation: null,
        rotationSource: 'root-export-body-missing'};
}

function capsuleFromMarker(room, candidate, captures, indexFile) {
    const capture = captures[room.id][candidate.layer];
    verifyLayer(capture, room, candidate.layer);
    const actor = chooseActor(capture, candidate);
    const roots = actor.components.filter(component => component.name === 'CollisionCapsule');
    assert.equal(roots.length, 1);
    const root = roots[0];
    const sphere = actor.components.find(component => component.name === 'HostileOverlapSphere');
    assert(sphere?.body.startsWith('6A04110301000000'));
    const sphereData = Buffer.from(sphere.body, 'hex');
    assert.equal(sphereData.readUInt32LE(8) - 1, actor.index);
    assert.equal(sphereData.readUInt32LE(24) - 1, actor.index);
    const rootIndex = sphereData.readUInt32LE(36) - 1;
    assert(rootIndex >= 0 && rootIndex !== actor.index);
    if (root.index !== undefined) assert.equal(root.index, rootIndex);
    return {source: indexFile, sourceRoot: 'branch', rootIndex, ...decodeCapsule(root.body)};
}

function review(room, candidate) {
    if (candidate.kind === 'observedFloor') {
        return {room: room.id, floor: room.floor, kind: candidate.kind, location: candidate.location,
            rotation: null, source: candidate.source, catalogLocation: 'already-present'};
    }
    assert.equal(candidate.kind, 'playerStart');
    let result;
    if (room.floor === 'ruins') result = capsuleForRuins(room, candidate);
    if (room.floor === 'crypt') result = capsuleFromMarker(room, candidate, cryptSource, cryptIndex);
    if (room.floor === 'inferno') result = capsuleFromMarker(room, candidate, infernoSource, infernoIndex);
    if (candidate.location) assert.deepEqual(result.location, candidate.location.map(round));
    return {room: room.id, floor: room.floor, kind: candidate.kind, layer: candidate.layer,
        package: room.layers[candidate.layer], sha256: room.layerSha256[candidate.layer],
        objectName: candidate.objectName, actorNumber: candidate.actorNumber, exportIndex: candidate.exportIndex,
        catalogLocation: candidate.location ? 'already-present' : 'missing',
        withinLandingXY: result.location ? result.location.slice(0, 2).every(axis => Math.abs(axis) < 1500) : null,
        ...result};
}

const rooms = Object.values(floors).flatMap(({normal, boss}) => [...normal, ...boss]);
const rows = rooms.flatMap(room => room.spawnCandidates.map(candidate => review(room, candidate)));
const missing = rows.filter(row => row.catalogLocation === 'missing');
const floorCounts = Object.fromEntries(['ruins', 'crypt', 'inferno'].map(floor => {
    const native = rows.filter(row => row.floor === floor && row.kind === 'playerStart');
    const oldMissing = native.filter(row => row.catalogLocation === 'missing');
    return [floor, {native: native.length, catalogMissing: oldMissing.length,
        newlyConfirmed: oldMissing.filter(row => row.location).length,
        newlyConfirmedRotation: oldMissing.filter(row => row.rotation).length,
        rotationNotSerialized: native.filter(row => row.rotationSource === 'not-serialized').length,
        nativeLocationStillMissing: native.filter(row => !row.location).length}];
}));
assert.equal(rooms.length, 40);
assert.equal(rows.length, 42);
assert.equal(rows.filter(row => row.kind === 'playerStart').length, 40);
assert.equal(missing.length, 25);
assert.equal(missing.filter(row => row.location).length, 16);
assert.equal(missing.filter(row => row.rotation).length, 13);
assert(rows.every(row => row.withinLandingXY !== false));
const result = JSON.stringify({rooms: rooms.length, coordinateOrder: ['x', 'y', 'z'],
    rotationOrder: ['pitch', 'yaw', 'roll'], floorCounts, rows}, null, 2) + '\n';

const written = path.join(__dirname, 'evidence.json');
const nativeFile = path.resolve(__dirname, '../../rooms/native-starts.json');
const nativePoints = rows.filter(row => row.kind === 'playerStart' && row.location)
    .map(({room, layer, objectName, sha256, exportIndex, location, rotation}) =>
        ({room, layer, objectName, sha256, exportIndex, location, rotation}));
if (process.argv.includes('--verify')) {
    assert.deepEqual(JSON.parse(fs.readFileSync(nativeFile, 'utf8')), nativePoints);
}
if (process.argv.includes('--write')) fs.writeFileSync(written, result);
else if (process.argv.includes('--verify')) assert.equal(fs.readFileSync(written, 'utf8').replace(/\r\n/g, '\n'), result);
else process.stdout.write(result);

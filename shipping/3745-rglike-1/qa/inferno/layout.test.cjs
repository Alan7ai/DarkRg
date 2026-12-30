'use strict';

const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname,'../..');
const layout = require('../../framework/layout/index.cjs');
const {getCatalog} = require('../../framework/layout/catalog.cjs');
const {compileCampaign,standard} = require('../../framework/layout/campaign.cjs');
const definition = require('../../framework/layout/campaign-three.json');

function evidence(relative) {
    return JSON.parse(fs.readFileSync(path.join(root,relative),'utf8').replace(/^\uFEFF/,''));
}

const catalog = getCatalog('inferno');
const byId = new Map(catalog.modules.map(room => [room.moduleId,room]));
const markers = evidence('framework/layout/inferno-markers.json');

test('Inferno catalog contains original type-6 room packages and owned markers', () => {
    const entries = evidence('research/evidence/map-generation-audit-20261107/Module-assets.json');
    const modules = entries.map(row => row.data).filter(row => row?.Properties?.['ModuleType[1]'] === 6);
    assert.deepEqual([...byId.keys()].sort(), modules.map(row => row.Name).sort());
    assert.equal(byId.size,25);
    assert.equal(catalog.excluded.length,2);
    const boss = catalog.modules.filter(room => room.boss);
    assert.deepEqual(boss.map(room => room.moduleId),['Id_DungeonModule_DemonOverseersDominion']);
    assert.ok(markers[boss[0].moduleId].D.actors.some(actor => actor.kind === 'Id_Spawner_Monster_DemonOverseer'));
    assert.ok(markers[boss[0].moduleId].D.actors.some(actor => actor.name === 'BP_EndlessPortalEscape_C'));
    assert.equal(boss[0].connectors.length,7);
    assert.equal(catalog.modules.filter(room => room.nativeFlags.includes('bHasKey')).length,1);
    assert.equal(catalog.modules.filter(room => room.nativeFlags.includes('bHasAltar')).length,11);
    assert.ok(markers[boss[0].moduleId].A.actors.some(a =>
        a.index === 65 && a.kind === 'Id_Spawner_New_Props_InfernoModuleConnector'));
    let count = 0, portals = 0, spawns = 0;
    for (const room of catalog.modules) {
        const raw = markers[room.moduleId];
        for (const layer of ['A','D','S']) {
            assert.equal(room.layers[layer],raw[layer].path);
            assert.match(room.layers[layer],/^\/Game\/DungeonCrawler\/Maps\/Dungeon\/Modules\/Inferno\//);
            assert.equal(room.layerSha256[layer],raw[layer].sha256);
        }
        for (const marker of [...room.connectors,...room.portalPoints,...room.spawnPoints]) {
            const actor = raw[marker.layer].actors.find(item => item.index === marker.exportIndex);
            assert.ok(actor);
            assert.equal(actor.number,marker.actorNumber);
            assert.equal(actor.name,marker.actorClass);
            assert.ok(marker.location.every(Number.isFinite));
            assert.ok(actor.components.some(component => Number.isSafeInteger(component.index) && component.index !== actor.index));
        }
        for (const connector of room.connectors) {
            assert.equal(connector.kind,'Id_Spawner_New_Props_InfernoModuleConnector');
            assert.equal(connector.location[2],0);
            assert.deepEqual(connector.location.slice(0,2).map(Math.abs).sort((a,b) => a-b),[800,1600]);
            assert.deepEqual(connector.facing,connector.location.slice(0,2).map(axis => Math.abs(axis) === 1600 ? Math.sign(axis) : 0));
        }
        for (const portal of room.portalPoints) {
            assert.ok(portal.actorClass === 'BP_FloorPortal_C' || portal.kind === 'Id_Spawner_New_Props_FloorPortal');
            assert.ok(portal.location.slice(0,2).every(axis => Math.abs(axis) < 1600));
        }
        for (const spawn of room.spawnPoints) {
            assert.equal(spawn.actorClass,'DCPlayerStart');
            assert.ok(spawn.location.slice(0,2).every(axis => Math.abs(axis) < 1600));
        }
        assert.deepEqual(room.exits,[]);
        count += room.connectors.length;
        portals += room.portalPoints.length;
        spawns += room.spawnPoints.length;
    }
    assert.deepEqual([count,portals,spawns],[195,399,29]);
});

test('three-layer campaign explicitly enables a blue-only terminal Inferno', () => {
    assert.deepEqual(standard.order,['ruins','crypt']);
    assert.equal(standard.floors.crypt.route.targetFloor,null);
    assert.throws(() => layout.generate('inferno','default-disabled'),RangeError);
    const campaign = compileCampaign(definition);
    assert.deepEqual(campaign.order,['ruins','crypt','inferno']);
    assert.equal(campaign.floors.crypt.route.targetFloor,'inferno');
    assert.deepEqual(campaign.floors.inferno.route,{escape:'lobby',down:null,transitPackage:null,targetFloor:null});
    assert.equal(campaign.floors.inferno.level,3023);
});

test('all Inferno map images and navigation package identities come from the original mirror', () => {
    const inventory = evidence('qa/inferno/asset-inventory.json');
    assert.equal(Object.keys(inventory.textures).length,25);
    for (const room of catalog.modules) {
        const texture = inventory.textures[room.moduleId];
        assert.equal(texture.path,room.mapImage);
        assert.equal(texture.objectName,room.mapImage.split('/').at(-1));
        assert.equal(texture.objectClass,'Texture2D');
        assert.match(texture.sha256,/^[A-F0-9]{64}$/);
        for (const layer of ['A','D','S']) {
            const nav = inventory.rooms[room.moduleId][layer];
            assert.equal(nav.path,room.layers[layer]);
            assert.equal(nav.sha256,room.layerSha256[layer]);
            assert.ok(nav.navExports.includes('NavigationSystemModuleConfig'));
        }
    }
    for (const host of inventory.hosts.filter(row => row.path.includes('/Layouts/'))) {
        for (const name of ['FlyingNavigationData-fly','NavMeshBoundsVolume','RecastNavMesh-Default']) {
            assert.ok(host.navExports.includes(name));
        }
    }
});

test('64 deterministic Inferno plans fill all cells with real rooms, reachable seams and native escape markers', () => {
    const campaign = compileCampaign(definition);
    const prepare = layout.prepare('inferno',{campaign});
    const sequences = new Set();
    const rotations = new Set();
    const spawnNames = new Set();
    const selectedPortalClasses = new Set();
    for (let i = 0; i < 64; i++) {
        const seed = 'inferno-offline-' + i;
        const plan = prepare(seed);
        assert.deepEqual(plan,prepare(seed));
        assert.deepEqual(plan.grid,[5,5]);
        assert.equal(plan.cellPitch,3200);
        assert.equal(plan.modules.length,25);
        assert.equal(new Set(plan.modules.flatMap(room => room.cells.map(cell => cell.join(',')))).size,25);
        assert.equal(new Set(plan.modules.map(room => room.moduleId)).size,25);
        assert.equal(plan.modules.filter(room => room.boss).length,1);
        assert.deepEqual(plan.diagnostics.generalPortalCounts,{red:0,blue:24,roomsWithoutPortal:1});
        assert.deepEqual(plan.exits,[]);
        assert.equal(plan.seams.length,40);
        const links = new Map(plan.modules.map(room => [room.instanceId,new Set()]));
        const modules = new Map(plan.modules.map(room => [room.instanceId,room]));
        for (const seam of plan.seams) {
            for (const point of seam.points) {
                assert.deepEqual(point.a,point.b);
                assert.ok(point.markers.a.facing.every((axis,index) => axis === -point.markers.b.facing[index]));
                assert.ok(modules.get(seam.a).connectors.some(marker => marker.exportIndex === point.markers.a.exportIndex));
                assert.ok(modules.get(seam.b).connectors.some(marker => marker.exportIndex === point.markers.b.exportIndex));
            }
            if (seam.points.length) {
                links.get(seam.a).add(seam.b);
                links.get(seam.b).add(seam.a);
            }
        }
        const spawnRoom = modules.get(plan.spawn.instanceId);
        assert.ok(!spawnRoom.boss);
        assert.ok(spawnRoom.spawnPoints.some(point => point.actorName === plan.spawn.actorName));
        spawnNames.add(plan.spawn.sourcePackage + ':' + plan.spawn.actorName);
        const visited = new Set([spawnRoom.instanceId]);
        for (const id of visited) {
            for (const next of links.get(id)) visited.add(next);
        }
        assert.equal(visited.size,25);
        for (const room of plan.modules) {
            rotations.add(room.rotation);
            const [x,y] = room.anchor;
            assert.deepEqual(room.world.location,[(x-2)*3200,(y-2)*3200,0]);
            const angle = room.world.yaw*Math.PI/180;
            const transform = ([lx,ly,lz]) => [
                Math.round((Math.cos(angle)*lx-Math.sin(angle)*ly+room.world.location[0])*1000)/1000,
                Math.round((Math.sin(angle)*lx+Math.cos(angle)*ly+room.world.location[1])*1000)/1000,
                lz
            ];
            for (const spawn of room.spawnPoints) {
                const source = byId.get(room.moduleId).spawnPoints.find(point =>
                    point.layer === spawn.layer && point.exportIndex === spawn.exportIndex);
                assert.ok(spawn.location.every((axis,index) => Math.abs(axis-transform(source.location)[index]) < .000001));
            }
            if (room.portal) {
                assert.equal(room.portal.color,'blue');
                assert.equal(room.portal.route,'lobby');
                assert.equal(room.portal.sourcePackage,room.layers[room.portal.layer]);
                const source = byId.get(room.moduleId).portalPoints.find(p =>
                    p.layer === room.portal.layer && p.exportIndex === room.portal.exportIndex);
                assert.deepEqual(room.portal.localLocation,source.location);
                assert.ok(room.portal.location.every((axis,index) => Math.abs(axis-transform(source.location)[index]) < .000001));
                selectedPortalClasses.add(room.portal.actorClass);
                assert.ok(visited.has(room.instanceId));
            }
        }
        sequences.add(plan.modules.map(room => room.moduleId).join(','));
    }
    assert.equal(sequences.size,64);
    assert.equal(rotations.size,4);
    assert.ok(spawnNames.size > 1);
    assert.deepEqual([...selectedPortalClasses].sort(),['BP_FloorPortal_C','BP_GameSpawner_C']);
});

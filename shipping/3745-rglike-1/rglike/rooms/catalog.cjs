'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const baseline = '../../../3745';
const {getCatalog: getNativeCatalog} = require(baseline + '/framework/layout/catalog.cjs');
const {placements, resources} = require(baseline + '/framework/generation/spawner-grades.json');
const {rooms: bossPlacements} = require(baseline + '/qa/boss/original-placements.json');
const {rooms: ruinsGeometry, start: ruinsStart} = require(baseline + '/qa/ruins-geometry/evidence.json');

const prefix = 'Id_DungeonModule_';
const specifications = {
    ruins: {
        label: '废墟', grade: 2021,
        normal: {
            Ruins_Armory: '军械库',
            Ruins_BanditCamp: '强盗营地',
            Ruins_Bath: '浴场',
            Ruins_Cemetery_01: '墓园',
            Ruins_Chapel: '礼拜堂',
            Ruins_Forest_01: '林间空地',
            Ruins_Forest_02: '古树密林',
            Ruins_GreatHall_02_Destroyed: '残破大厅',
            Ruins_Refectory: '修道院餐厅',
            Ruins_Square_01: '石砖广场',
            Ruins_Stables_02: '旧马厩',
            Ruins_WollfColony: '狼群领地'
        },
        boss: {
            Ruins_Barbican_01: '幽灵骑士・瓮城',
            Ruins_GreatHall_01_Destroyed: '女妖・大殿废墟'
        }
    },
    crypt: {
        label: '地穴', grade: 2022,
        normal: {
            AdmirerRoom: '礼拜室',
            Armory: '地下军械库',
            Barracks: '地下兵营',
            Catacomb: '墓窟',
            Cemetery_01: '石棺墓室',
            Cemetery_02: '拱廊墓室',
            ComplexHall: '迂回大厅',
            Crypt_Atrium: '地穴中庭',
            Crypt_Chapel: '地下礼拜堂',
            Crypt_FourRooms: '四室墓廊',
            GuardPost: '守卫哨站',
            Storeroom: '地下储藏间'
        },
        boss: {Crypt_DarkRitualRoom_01: '黑暗仪式厅'}
    },
    inferno: {
        label: '炼狱', grade: 2023,
        normal: {
            Batroost: '蝙蝠洞',
            Bloodyfalls: '血瀑',
            DemonDen: '恶魔巢穴',
            Doomcage: '末日囚笼',
            Drain: '炼狱暗渠',
            InfernoCastleConner: '炼狱城角',
            InfernoColumns: '炼狱石柱厅',
            InfernoGate: '炼狱大门',
            InfernoRooms: '炼狱内室',
            Obelisk: '方尖碑',
            Skull: '骸骨殿',
            ThroneRoom_02: '炼狱王座室'
        },
        boss: {DemonOverseersDominion: '恶魔督军・领地'}
    }
};

const bossFallbacks = {
    Crypt_DarkRitualRoom_01: [{
        kind: 'observedFloor',
        location: [-679.388, 868.272, 10],
        source: '20261219-163111083: spawn-replay trace 1467 and 1473'
    }],
    DemonOverseersDominion: [{
        kind: 'observedFloor',
        location: [549.831, -520.219, 250],
        source: '20261219-193306227: transit ground projection 2311'
    }]
};

const bossNames = {
    Id_Spawner_New_Monster_SpectralKnight: '幽灵骑士',
    Id_Spawner_New_Monster_Banshee: '女妖',
    Id_Spawner_New_Monster_GhostKing: '鬼王',
    Id_Spawner_New_Monster_SkeletonWarlord: '骷髅军阀',
    Id_Spawner_New_Monster_Lich: '巫妖',
    Id_Spawner_Monster_DemonOverseer: '恶魔督军'
};

const inRoom = location => location.length === 3 && location.every(Number.isFinite) &&
    location.slice(0, 2).every(axis => Math.abs(axis) < 1500);

function spawnCandidates(room, name) {
    const candidates = room.spawnPoints.map(marker => {
        const {layer, actorClass, actorNumber, exportIndex} = marker;
        assert.equal(actorClass, 'DCPlayerStart');
        assert(Number.isInteger(actorNumber) && actorNumber >= 0 && Number.isInteger(exportIndex));
        const objectName = actorNumber === 0 ? actorClass : actorClass + '_' + (actorNumber - 1);
        let location = marker.location;
        if (name === 'Ruins_WollfColony' && ruinsStart.owner === exportIndex && ruinsGeometry.WollfColony.world.yaw === 0) {
            location = ruinsStart.world.map((axis, i) => axis - ruinsGeometry.WollfColony.world.location[i]);
        }
        return {kind: 'playerStart', layer, objectName, actorClass, actorNumber, exportIndex, location};
    }).filter(marker => marker.location === null || inRoom(marker.location));
    return candidates.length ? candidates : structuredClone(bossFallbacks[name] ?? []);
}

function encounters(floor, room, grade) {
    const placement = placements[floor][room.moduleId];
    assert(placement && room.boss === placement.boss, 'Missing placement evidence for ' + room.moduleId);
    const monsterSpawners = [...new Set(Object.values(placement.layers).flat())].sort().filter(id =>
        resources[id]?.rows.some(row => row.grades.includes(grade) && row.resources.MonsterId)
    );
    assert(monsterSpawners.length > 0, 'Missing monster placements for ' + room.moduleId);
    if (!room.boss) return {kind: 'normal', monsterSpawners};

    const placed = bossPlacements.find(record => record.floor === floor && record.module === room.moduleId);
    assert(placed && placed.sha256 === room.layerSha256.D && room.layers.D.endsWith('/' + placed.package));
    const bosses = placed.bosses.map(actor => {
        assert(bossNames[actor.spawner] && monsterSpawners.includes(actor.spawner));
        return {label: bossNames[actor.spawner], layer: 'D', spawner: actor.spawner,
            exportIndex: actor.actor, sceneComponentExportIndex: actor.scene};
    });
    return {
        kind: 'boss', monsterSpawners, bosses, expectedBosses: 1,
        nativeGroup: placed.bossGroup ? {
            layer: 'D', exportIndex: placed.bossGroup.actor, rootExportIndex: placed.bossGroup.root
        } : null
    };
}

function buildCatalog() {
    const floors = {};
    for (const [floor, specification] of Object.entries(specifications)) {
        const {label, grade} = specification;
        const native = new Map(getNativeCatalog(floor).modules.map(room => [room.moduleId, room]));
        floors[floor] = {label, grade, normal: [], boss: []};
        for (const kind of ['normal', 'boss']) {
            for (const [name, roomLabel] of Object.entries(specification[kind])) {
                const id = prefix + name;
                const room = native.get(id);
                assert(room && room.size.join(',') === '1,1' && room.boss === (kind === 'boss'), 'Unexpected room ' + id);
                const candidates = spawnCandidates(room, name);
                assert(candidates.length && candidates.every(marker => marker.location === null || inRoom(marker.location)),
                    'Missing room spawn candidates for ' + id);
                floors[floor][kind].push({
                    id, label: roomLabel, floor, grade, size: [1, 1], footprint: [[0, 0]],
                    layers: room.layers, layerSha256: room.layerSha256, mapImage: room.mapImage,
                    spawnCandidates: candidates,
                    encounter: encounters(floor, room, grade)
                });
            }
        }
    }
    return {version: 1, pitch: 3200, floors};
}

if (require.main === module) {
    const json = JSON.stringify(buildCatalog(), null, 2) + '\n';
    if (process.argv[2] === '--write') {
        fs.writeFileSync(path.join(__dirname, 'rooms.json'), json);
    } else {
        process.stdout.write(json);
    }
}

module.exports = {buildCatalog};

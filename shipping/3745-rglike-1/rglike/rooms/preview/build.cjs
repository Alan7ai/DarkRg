'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {floors} = require('../rooms.json');
const grades = require('../../../../3745/framework/generation/spawner-grades.json');
const textureRows = require('./texture-evidence.json');

// This is editorial copy, keyed to one concrete source species per ordinary room.
// The grade rows below validate the species and exclude NPC-only entries.
const cues = {
    Ruins_Armory: ['LivingArmor', '活铠甲'],
    Ruins_BanditCamp: ['SkeletonArcher', '骷髅弓手'],
    Ruins_Bath: ['LivingStatue', '活石像'],
    Ruins_Cemetery_01: ['DeathSkull', '飞行骷髅头'],
    Ruins_Chapel: ['Harpy', '鹰身女妖'],
    Ruins_Forest_01: ['GiantDragonfly', '巨型蜻蜓'],
    Ruins_Forest_02: ['DireWolf', '恐狼'],
    Ruins_GreatHall_02_Destroyed: ['SkeletonSwordman', '骷髅剑士'],
    Ruins_Refectory: ['GiantDragonfly', '巨型蜻蜓'],
    Ruins_Square_01: ['RuinsGolem', '废墟魔像'],
    Ruins_Stables_02: ['Cockatrice', '鸡蛇'],
    Ruins_WollfColony: ['DireWolf', '恐狼'],
    AdmirerRoom: ['GiantDragonfly', '巨型蜻蜓'],
    Armory: ['DeathSkull', '飞行骷髅头'],
    Barracks: ['SkeletonChampion', '骷髅勇士'],
    Catacomb: ['Zombie', '僵尸'],
    Cemetery_01: ['SkeletonAxeman', '骷髅斧手'],
    Cemetery_02: ['SkeletonSpearman', '骷髅长矛兵'],
    ComplexHall: ['Mummy', '木乃伊'],
    Crypt_Atrium: ['SkeletonArcher', '骷髅弓手'],
    Crypt_Chapel: ['SkeletonMage', '骷髅法师'],
    Crypt_FourRooms: ['Mummy', '木乃伊'],
    GuardPost: ['Wraith', '怨灵'],
    Storeroom: ['SkeletonMage', '骷髅法师'],
    Batroost: ['DemonBat', '恶魔蝙蝠'],
    Bloodyfalls: ['HellMaggot', '地狱蛆虫'],
    DemonDen: ['CentaurDemon', '半人马恶魔'],
    Doomcage: ['Cerberus', '地狱三头犬'],
    Drain: ['DemonFly', '恶魔苍蝇'],
    InfernoCastleConner: ['HellHunter', '地狱猎手'],
    InfernoColumns: ['CentaurDemon', '半人马恶魔'],
    InfernoGate: ['SkeletonArcher', '骷髅弓手'],
    InfernoRooms: ['DemonExecutioner', '恶魔行刑者'],
    Obelisk: ['DemonDog', '恶魔犬'],
    Skull: ['Ghoul', '食尸鬼'],
    ThroneRoom_02: ['Cerberus', '地狱三头犬']
};

const textures = new Map(textureRows.map(row => [row.id, row]));
assert.equal(textures.size, textureRows.length, 'Duplicate texture evidence');

function monsterIds(spawner, grade) {
    const rows = grades.resources[spawner]?.rows ?? [];
    return [...new Set(rows.filter(row => row.grades.includes(grade))
        .map(row => row.resources.MonsterId).filter(id => id?.startsWith('Id_Monster_')))];
}

function ordinaryHint(room) {
    const cue = cues[room.id.slice('Id_DungeonModule_'.length)];
    if (!cue) return {hint: null, hintEvidence: null};
    const [species, label] = cue;
    const native = grades.placements[room.floor][room.id];
    const spawners = room.encounter.monsterSpawners.filter(id =>
        id === `Id_Spawner_New_Monster_${species}` || id === `Id_Spawner_Monster_${species}`);
    const candidates = spawners.flatMap(spawner => {
        const prefix = `Id_Monster_${species}`;
        const ids = monsterIds(spawner, room.grade).filter(id => id === prefix || id.startsWith(`${prefix}_`));
        return Object.entries(native.layers).filter(([, placed]) => placed.includes(spawner) && ids.length)
            .map(([layer]) => ({layer, packagePath: room.layers[layer], spawner, monsterIds: ids}));
    });
    if (!candidates.length) return {hint: null, hintEvidence: null};
    return {hint: `可能遇到${label}`, hintEvidence: {kind: 'monster_candidate', candidates}};
}

function bossHint(room) {
    const {bosses, nativeGroup} = room.encounter;
    assert(bosses.length, `Missing boss evidence for ${room.id}`);
    const label = bosses.map(boss => boss.label).join('／');
    assert(bosses.length === 1 || nativeGroup, `Multiple bosses without native group in ${room.id}`);
    const hint = bosses.length === 1 ? `首领${label}` : `${label}之一`;
    const candidates = bosses.map(({layer, spawner, exportIndex}) => ({
        layer, packagePath: room.layers[layer], spawner, exportIndex, monsterIds: monsterIds(spawner, room.grade)
    }));
    assert(candidates.every(candidate => candidate.monsterIds.length), `Missing boss grade evidence for ${room.id}`);
    return {hint, hintEvidence: {kind: nativeGroup ? 'native_boss_group' : 'native_boss', candidates, nativeGroup}};
}

function thumbnail(id, packagePath, rotationDegrees) {
    const row = textures.get(id);
    assert(row && row.packagePath === packagePath, `Missing or stale texture evidence for ${id}`);
    return {
        packagePath, objectPath: row.objectPath, class: row.class, evidence: row.evidence,
        rotationDegrees: row.objectPath ? rotationDegrees : null
    };
}

const rooms = {};
for (const floor of Object.values(floors)) {
    for (const room of [...floor.normal, ...floor.boss]) {
        const kind = room.encounter.kind;
        const {hint, hintEvidence} = kind === 'boss' ? bossHint(room) : ordinaryHint(room);
        assert(hint === null || [...hint].length <= 12, `Hint exceeds 12 characters for ${room.id}`);
        rooms[room.id] = {
            floor: room.floor, kind, label: room.label, grade: room.grade, hint, hintEvidence,
            thumbnail: thumbnail(room.id, room.mapImage, 0)
        };
    }
}

const extraBoss = 'Id_DungeonModule_DarkRitualRoom_04';
const unregisteredBosses = {
    [extraBoss]: {
        floor: 'inferno', hint: null, availability: 'unregistered',
        thumbnail: thumbnail(extraBoss, textures.get(extraBoss)?.packagePath, null)
    }
};
assert.equal(textures.size, Object.keys(rooms).length + Object.keys(unregisteredBosses).length, 'Unused texture evidence');

const output = JSON.stringify({version: 1, rooms, unregisteredBosses}, null, 2) + '\n';
const destination = path.join(__dirname, 'room-previews.json');
if (process.argv[2] === '--write') {
    fs.writeFileSync(destination, output);
} else if (process.argv[2] === '--check') {
    assert.equal(fs.readFileSync(destination, 'utf8'), output, 'Room previews are out of date');
    console.log(`Checked ${Object.keys(rooms).length} room previews`);
} else {
    process.stdout.write(output);
}

'use strict';
// Read-only. Report the planned draw, actual marker filter and observed actors
// separately. A missing observation is never used as proof of an empty room.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {decodeSlot} = require('../../framework/layout/slot.cjs');
const {rooms, sources} = require('../boss/original-placements.json');
const room = rooms.find(r => r.floor === 'crypt');
const prefix = sources.moduleRoot + room.package;
const names = room.bosses.map(b => b.spawner.split('_Monster_')[1]);
assert.deepEqual(names, ['GhostKing', 'SkeletonWarlord', 'Lich']);
const root = path.resolve(__dirname, '../../runtime/runs');

function parse(line) {
    const out = Object.create(null);
    for (const item of line.split(' | ')) {
        const i = item.indexOf('=');
        if (i > 0) out[item.slice(0, i)] = item.slice(i + 1);
    }
    return out;
}

function review(session) {
    assert(/^InventoryRoundtrip-\d{8}-\d{9}$/.test(session));
    function load(file) {
        const p = path.join(root, session, file);
        assert.equal(fs.realpathSync.native(p).toLowerCase(), p.toLowerCase());
        const stat = fs.lstatSync(p);
        assert(stat.isFile() && stat.size > 0 && stat.size <= 16*1024*1024);
        return decodeSlot(fs.readFileSync(p));
    }
    const plan = load('DNDRoundPlan3744.sav');
    const [version, match, generation, digest] = plan;
    assert(version === 'DND3744.3' && /^[0-9a-f]{32}$/.test(match));
    assert(/^\d+$/.test(generation) && /^[0-9a-f]{64}$/.test(digest));
    const cells = plan.slice(29,54).map(s=>s.split('|')).filter(c=>c[12]==='1');
    assert.equal(cells.length,1);
    const [cell] = cells;
    assert.equal(cell[2],prefix);
    const slot = Number(cell[17]), center = cell.slice(4,7).map(Number);
    const draw = [...digest.slice(0,6)].reduce((n,c)=>n+c.charCodeAt(0),0)%3;
    const group = [], actors = new Map();
    function sample(row) {
        const key = row.actor || row.CryptMonsterAppearance;
        if (!key?.startsWith(prefix+'_LevelInstance_')) return;
        const match = /_LevelInstance_(\d+)\.\w+:PersistentLevel\.BP_(GhostKing|SkeletonWarlord|Lich)_(Common|Elite)_C(_\d+)?$/.exec(key);
        if (!match) return;
        if (!actors.has(key)) actors.set(key,{instance:+match[1],name:match[2],grade:match[3],heights:[]});
        const z = / Z=(-?[\d.]+)$/.exec(row.location || '');
        if (z && Number.isFinite(+z[1])) actors.get(key).heights.push(+z[1]-center[2]);
    }
    for (const line of load('actor-identity-'+generation+'-'+match+'.sav')) {
        const row = parse(line);
        assert.equal(row.match,match);
        assert.equal(row.generation,generation);
        if (row.phase!=='6') continue;
        if (line.startsWith('CryptBossGroup3745 | ')) {
            assert.equal(Number(row.slot),slot);
            assert(row.instance.startsWith(prefix+'_LevelInstance_'));
            const instance = /_LevelInstance_(\d+)\.\w+:PersistentLevel$/.exec(row.instance);
            assert(instance);
            group.push({instance:+instance[1],choice:Number(row.choice),result:row.result,
                terrain:row.terrain,ground:row.ground,expectedSelection:+row.choice===draw && row.result==='selected-'+names[draw]});
        }
        if (/^(ActorEquipment3744|BossReward3745) \| /.test(line)) sample(row);
    }
    for (const line of load('crypt-transit-3744.sav')) {
        if (line.startsWith('CryptMonsterAppearance=')) sample(parse(line));
    }
    const observed = Array.from(actors.values(), ({instance,name,grade,heights})=>({
        instance,name,grade,lowestRelativeZ:heights.length?Math.min(...heights):null,
        belowSlab:heights.length?Math.min(...heights)<-62.4:null
    }));
    return {session,match:match.slice(0,8),slot,center,expected:group.length?names[draw]:null,group,observed,
        multipleInInstance:new Set(observed.map(a=>a.instance)).size<observed.length,
        singleMatchesFilter:group.length===1 && group[0].expectedSelection && observed.length===1 &&
            observed[0].name===names[draw] && observed[0].instance===group[0].instance};
}
if (require.main===module) console.log(JSON.stringify(review(process.argv[2]),null,2));
module.exports = {review};

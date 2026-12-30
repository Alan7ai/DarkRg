'use strict';
const assert = require('node:assert/strict');
const {resolveGrades,SOURCE_NAMES} = require('../generation/grades.cjs');
const sources = require('./sources.json');
const active = require('../generation/active-grades.json');
const compiled = new WeakSet();

function freeze(value) {
    if (value && typeof value === 'object' && !Object.isFrozen(value)) {
        for (const part of Object.values(value)) freeze(part);
        Object.freeze(value);
    }
    return value;
}
function keys(object, allowed, label) {
    assert(object && Object.getPrototypeOf(object) === Object.prototype, 'Invalid ' + label);
    for (const key of Object.keys(object)) assert(allowed.includes(key), 'Unknown ' + label + ' property ' + key);
}
function identifier(value) {
    assert(typeof value === 'string' && /^[a-z][a-zA-Z0-9_]{0,47}$/.test(value) &&
        !Object.hasOwn(Object.prototype, value) && value !== 'lobby', 'Invalid scene identifier');
}
function packagePath(asset) {
    return typeof asset === 'string' && /^\/Game(?:\/[A-Za-z0-9_]+)+$/.test(asset);
}
function validateSource(id, source) {
    assert(Number.isSafeInteger(source.pitch) && source.pitch > 0 && source.pitch % 2 === 0, 'Invalid pitch ' + id);
    assert([0,90,180,270].includes(source.gridYaw) && source.yaw.length === 4 && source.yaw[0] === 0 &&
        [0,90,180,270].every(yaw => source.yaw.includes(yaw)), 'Invalid rotations ' + id);
    assert(Number.isFinite(source.tolerance) && source.tolerance >= 0 &&
        source.tolerance < source.pitch/4, 'Invalid door tolerance ' + id);
    assert(source.grades.length && source.grades.every((g,i,a) =>
        Number.isSafeInteger(g) && g > (a[i-1] ?? 0)), 'Invalid grade sequence ' + id);
    const seen = new Set();
    for (const link of source.navigation) {
        assert(typeof link.aLayerSuffix === 'string' && /^\/[A-Za-z0-9_]+$/.test(link.aLayerSuffix) &&
            !seen.has(link.aLayerSuffix) && packagePath(link.level) && typeof link.twoWay === 'boolean' &&
            link.endpoints.length === 2 && link.endpoints.every(p => p.length === 3 && p.every(Number.isFinite)),
            'Invalid navigation supplement ' + id);
        seen.add(link.aLayerSuffix);
    }
}
for (const [id, source] of Object.entries(sources)) validateSource(id, source);
freeze(sources);

// A route is linear for now. Resolve by target, never by JSON enumeration order.
// A null target means seal and remain in the transit room.
function compileCampaign(document) {
    const data = structuredClone(document);
    keys(data,['entry','version','defaults','floors'],'campaign');
    assert.equal(data.version,1,'Unsupported campaign version');
    identifier(data.entry);
    const options = ['grid','stairSeconds','transitSeconds'];
    keys(data.defaults, options, 'defaults');
    assert(Array.isArray(data.floors) && data.floors.length, 'No floors');
    const ids = new Set(), transitAssets = new Set(), floors = Object.create(null);
    for (const row of data.floors) {
        keys(row, ['id','source','transit','grades','roomTypes',...options], 'floor');
        const {id,source,transit} = row;
        if (transit !== null) keys(transit, ['id','asset','target'], 'transit');
        for (const name of transit === null ? [id] : [id,transit.id]) {
            identifier(name);
            assert(!ids.has(name),'Duplicate scene ' + name);
            ids.add(name);
        }
        if (transit !== null) {
            if (transit.target !== null) identifier(transit.target);
            assert(packagePath(transit.asset) && !transitAssets.has(transit.asset.toLowerCase()),'Invalid or shared transit package');
            transitAssets.add(transit.asset.toLowerCase());
        }
        assert(typeof source === 'string' && Object.hasOwn(sources,source), 'Unregistered catalog ' + source);
        const {grid,stairSeconds,transitSeconds} = {...data.defaults,...row};
        assert(Array.isArray(grid) && grid.length===2 && grid.every(n=>Number.isSafeInteger(n) && n>=1 && n<=16) &&
            grid[0]*grid[1]>=2,'Invalid floor grid');
        assert(Number.isFinite(stairSeconds) && stairSeconds>=0 && Number.isFinite(transitSeconds) &&
            transitSeconds>0, 'Invalid stair or transit deadline');
        if (row.roomTypes !== undefined) {
            assert(Array.isArray(row.roomTypes) && row.roomTypes.length &&
                row.roomTypes.every(name=>typeof name==='string' && name.length) &&
                new Set(row.roomTypes).size===row.roomTypes.length, 'Invalid or repeated room filter');
        }
        if (row.grades !== undefined) keys(row.grades,['loot',...SOURCE_NAMES],'grades');
        const requests = {...active[source], ...row.grades};
        const grades = resolveGrades(source,requests);
        for (const [key, entry] of Object.entries(grades.sources)) {
            assert(entry.status !== 'unsupported','Unsupported grade ' + id + '/' + key);
        }
        floors[id] = {id,source,grid,stairSeconds,transitSeconds,requests,roomTypes:row.roomTypes,
            ...sources[source],level:sources[source].grades.at(-1),
            route:{escape:'lobby',down:transit?.id ?? null,transitPackage:transit?.asset ?? null,targetFloor:transit?.target ?? null}};
    }
    const order = [];
    for (let id=data.entry; id!==null; id=floors[id].route.targetFloor) {
        assert(Object.hasOwn(floors,id), 'Unknown floor target ' + id);
        assert(!order.includes(id), 'Cycle in floor route at ' + id);
        order.push(id);
    }
    assert.equal(order.length, data.floors.length,'Unreachable floor');
    const campaign = freeze({entry:data.entry,order,floors});
    compiled.add(campaign);
    return campaign;
}
const standard = compileCampaign(require('./campaign.json'));
const three = compileCampaign(require('./campaign-three.json'));
function floorSpec(floor, campaign = standard) {
    assert(compiled.has(campaign),'Use compileCampaign before planning');
    if (!Object.hasOwn(campaign.floors,floor)) throw new RangeError('Unknown campaign floor ' + floor);
    return campaign.floors[floor];
}
function axes(floor) {
    if (floor.geometry) return floor.geometry;
    const {gridYaw,navigation} = floorSpec(floor.floor);
    return {gridYaw,navigation};
}
function turn([x,y], yaw) {
    switch (yaw) {
        case 0: return [x,y];
        case 90: return [0-y,x];
        case 180: return [0-x,0-y];
        case 270: return [y,0-x];
        default: throw new RangeError('Invalid right-angle rotation');
    }
}
function center([x,y],[w,h],pitch,gridYaw) {
    return [...turn([pitch*(x-(w-1)/2), pitch*(y-(h-1)/2)],gridYaw),0];
}
module.exports = {compileCampaign, standard, three, floorSpec, axes, turn, center};

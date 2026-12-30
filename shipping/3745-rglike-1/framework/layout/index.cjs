'use strict';

const {createHash, randomBytes} = require('node:crypto');
const {getCatalog} = require('./catalog.cjs');
const {standard, floorSpec, turn:rotate, center} = require('./campaign.cjs');

const VERSION = 1;
const OFFSET = [[1, 0], [-1, 0], [0, 1], [0, -1]];

class LayoutError extends Error {
    constructor(code, message, diagnostics) {
        super(message);
        this.code = code;
        this.diagnostics = diagnostics;
    }
}

function worldPoint(local, world) {
    if (!local) return null;
    const [rx, ry] = rotate(local, world.yaw);
    return [world.location[0] + rx, world.location[1] + ry, world.location[2] + local[2]];
}

function seededRandom(floor, seed, attempt) {
    const mask = (1n << 64n) - 1n;
    let state = createHash('sha256').update(JSON.stringify([VERSION, floor, seed, attempt])).digest().readBigUInt64LE();
    return limit => {
        // SplitMix64, as used by the historical Ruins planner.
        state = (state + 0x9e3779b97f4a7c15n) & mask;
        let bits = ((state ^ (state >> 30n)) * 0xbf58476d1ce4e5b9n) & mask;
        bits = ((bits ^ (bits >> 27n)) * 0x94d049bb133111ebn) & mask;
        return Number((bits ^ (bits >> 31n)) % BigInt(limit));
    };
}

function shuffle(values, random) {
    for (let index = values.length - 1; index > 0; index--) {
        const other = random(index + 1);
        [values[index], values[other]] = [values[other], values[index]];
    }
    return values;
}

function topology(config) {
    const [width,height] = config.grid;
    const count = width * height;
    const cells = Array.from({length:count}, (_,i) => [i%width, Math.floor(i/width)]);
    const indexOf = ([x,y]) => y*width+x;
    const isInside = ([x,y]) => x>=0 && x<width && y>=0 && y<height;
    const edgeKey = (from,to) => from*count+to;
    const neighbors = cells.map(([x,y]) => OFFSET.map(([dx,dy]) => [x+dx,y+dy])
        .filter(isInside).map(indexOf));
    return {config,cells,indexOf,isInside,edgeKey,neighbors};
}

function boundarySlots(points, from, to, {pitch,tolerance}) {
    const axis = from[0] === to[0] ? 1 : 0;
    const parallel = 1 - axis;
    const edge = (from[axis] + to[axis]) / 2;
    const facing = Math.sign(to[axis] - from[axis]);
    return points.filter(point => Math.abs(point.location[axis] - edge) <= tolerance &&
        Math.abs(point.location[parallel] - from[parallel]) < pitch / 2 - tolerance &&
        (!point.facing || point.facing[axis] === facing));
}

function canMatch(a, b, tolerance) {
    if (a.builtIn && b.builtIn) return false;
    const p = a.location, q = b.location;
    return (p[0]-q[0]) ** 2 + (p[1]-q[1]) ** 2 + (p[2]-q[2]) ** 2 <= tolerance ** 2;
}

function atAllowedPosition(module, [x, y], [width,height]) {
    const borderAxes = Number(x === 0 || x === width - 1) + Number(y === 0 || y === height - 1);
    return borderAxes >= (module.cornerOnly ? 2 : Number(module.edgeOnly));
}

// Ruins exterior geometry is authored on local +X. Corner rooms also use
// local -Y. These sides can extend well beyond a grid cell (the Bandit Camp
// drawbridge reaches 47.7 m), so checking only the anchor is insufficient.
function facesOutside(module, x, y, yaw, gridYaw, isInside) {
    if (!module.edgeOnly && !module.cornerOnly) return true;
    const localToGrid = (yaw - gridYaw + 360) % 360;
    const [dx, dy] = rotate([1, 0], localToGrid);
    if (isInside([x + dx, y + dy])) return false;
    return !module.cornerOnly || !isInside([x + dy, y - dx]);
}

function enumerate({config,cells,indexOf,isInside,neighbors,edgeKey}, modules, archivedRuins) {
    const centers = cells.map(cell => center(cell,config.grid,config.pitch,config.gridYaw));
    const options = cells.map(() => []);
    for (const [x, y] of cells) {
        for (const module of modules) {
            for (const rotation of module.rotations) {
                const yaw = config.yaw[rotation];
                if (config.source === 'ruins' && !archivedRuins &&
                    !facesOutside(module, x, y, yaw, config.gridYaw, isInside)) continue;
                const occupied = module.footprint.map(offset => {
                    const [dx, dy] = rotate(offset, yaw);
                    return [x + dx, y + dy];
                });
                if (!occupied.every(cell => isInside(cell) && atAllowedPosition(module, cell,config.grid))) continue;
                const indexes = occupied.map(indexOf);
                const world = {location: centers[indexOf([x,y])], yaw};
                const points = module.connectors.map(point => ({
                    ...point, localLocation: point.location, location: worldPoint(point.location, world),
                    facing: point.facing ? rotate(point.facing, yaw) : null
                }));
                const edges = new Map();
                for (const cell of indexes) {
                    for (const neighbor of neighbors[cell]) {
                        if (indexes.includes(neighbor)) continue;
                        edges.set(edgeKey(cell, neighbor), {
                            cell, neighbor, slots: boundarySlots(points, centers[cell], centers[neighbor], config)
                        });
                    }
                }
                if (![...edges.values()].some(edge => edge.slots.length)) continue;
                const placement = {module, anchor: [x, y], rotation, occupied, world, indexes, edges};
                for (const cell of indexes) options[cell].push(placement);
            }
        }
    }
    return options;
}

function matchSlots(aSlots, bSlots, tolerance) {
    const matches = [];
    const used = new Set();
    for (const a of aSlots) {
        const peers = bSlots.filter(b => canMatch(a, b, tolerance));
        if (peers.length > 1 || peers.some(b => used.has(b))) return null;
        if (!peers.length) continue;
        const [b] = peers;
        matches.push({a, b});
        used.add(b);
    }
    return matches;
}

function getBoardSeams(board, {neighbors,edgeKey,cells,config:{tolerance}}) {
    const seams = [];
    const links = new Map([...new Set(board)].map(placement => [placement, new Set()]));
    for (const [cell, adjacent] of neighbors.entries()) {
        const a = board[cell];
        for (const peer of adjacent) {
            const b = board[peer];
            if (peer <= cell || a === b) continue;
            const aSlots = a.edges.get(edgeKey(cell, peer)).slots;
            const bSlots = b.edges.get(edgeKey(peer, cell)).slots;
            const pairs = matchSlots(aSlots, bSlots, tolerance);
            if (!pairs) return null;
            if (pairs.length) {
                links.get(a).add(b);
                links.get(b).add(a);
            }
            seams.push({a, b, aSlots, bSlots, cells: [cells[cell], cells[peer]], pairs});
        }
    }
    const reached = new Set([board[0]]);
    for (const room of reached) {
        for (const connected of links.get(room)) reached.add(connected);
    }
    return reached.size === links.size ? seams : null;
}

function requirements(module, config) {
    if (config.route.down === null) {
        return [module.boss, module.portalPoints.length > 0, !module.boss && module.spawnPoints.length > 0];
    }
    return [
        module.boss,
        module.exits.some(exit => exit.kind === 'escape'),
        module.exits.some(exit => exit.kind === 'down'),
        !module.boss && module.spawnPoints.length > 0
    ];
}

function requiredLabels(config) {
    return config.route.down === null ? ['Boss room','native escape portal','native spawn point'] :
        ['Boss room', 'fixed escape stair', 'fixed down stair', 'native spawn point'];
}

// Maintain the partial connection graph on the recursion stack. Each new
// placement consumes the other side's open edge, even when this side is a wall.
// Store one change per edge (a large neighbor can share more than one).
function frontier(graph,board) {
    const {edgeKey,config:{tolerance}} = graph;
    const nodes = board.map(()=>({links:[],closed:[],open:0,seen:0}));
    const at = Array(board.length);
    const queue = Array(board.length);
    let stamp = 0;
    function place(room,depth) {
        const here = nodes[depth];
        here.open=0;
        for(const cell of room.indexes) at[cell]=here;
        for(const edge of room.edges.values()) {
            const peer = board[edge.neighbor];
            if(!peer) {
                if(edge.slots.length) here.open++;
                continue;
            }
            const other = peer.edges.get(edgeKey(edge.neighbor,edge.cell));
            if(!other.slots.length) continue;
            const node = at[edge.neighbor];
            node.open--;
            here.closed.push(node);
            if(edge.slots.some(p=>other.slots.some(q=>canMatch(p,q,tolerance)))) {
                here.links.push(node);
                node.links.push(here);
            }
        }
    }
    function remove(depth) {
        const here = nodes[depth];
        for(const other of here.closed) other.open++;
        for(const other of here.links) other.links.pop();
        here.closed.length=here.links.length=0;
    }
    // Only new rooms or rooms that just lost their final free edge can be
    // in a newly sealed component. Fail if that component cannot expand.
    function canGrow(first) {
        if(first.open>0) return true;
        first.seen=++stamp;
        queue[0]=first;
        let end=1;
        for(let i=0;i<end;i++) {
            for(const other of queue[i].links) {
                if(other.open>0) return true;
                if(other.seen===stamp) continue;
                other.seen=stamp;
                queue[end++]=other;
            }
        }
        return false;
    }
    function connectedToSpace(depth) {
        const here=nodes[depth];
        if(!canGrow(here)) return false;
        for(const other of here.closed) if(!canGrow(other)) return false;
        return true;
    }
    return {place,remove,connectedToSpace};
}

function solve(options, modules, graph, random, maxSearchNodes) {
    const {edgeKey,config:{tolerance}} = graph;
    const board = Array(options.length).fill(null);
    const rooms = [];
    const partial = frontier(graph,board);
    const used = new Set();
    const needed = new Map(modules.map(module => [module, requirements(module,graph.config)]));
    const counts = requiredLabels(graph.config).map(() => 0);
    const candidates = options.map(items => shuffle([...items], random));
    let searchNodes = 0;
    let seams;

    function matches(neighbor, edge) {
        const peer = neighbor.edges.get(edgeKey(edge.neighbor, edge.cell)).slots;
        return edge.slots.some(a => peer.some(b => canMatch(a, b, tolerance)));
    }

    function search(remaining) {
        if (++searchNodes > maxSearchNodes) throw new LayoutError('SEARCH_BUDGET', 'Layout search exhausted its node budget', {searchNodes});
        if (!remaining) {
            if (counts.includes(0)) return false;
            seams = getBoardSeams(board, graph);
            return seams !== null;
        }
        const available = modules.filter(module => !used.has(module) && !(counts[0] && module.boss));
        if (available.reduce((sum, module) => sum + module.footprint.length, 0) < remaining ||
            counts.some((count, index) => count === 0 && !available.some(module => needed.get(module)[index]))) {
            return false;
        }
        let choices;
        for (let cell = 0; cell < board.length; cell++) {
            if (board[cell]) continue;
            const eligible = candidates[cell].filter(placement => !used.has(placement.module) &&
                !(counts[0] && placement.module.boss) && placement.indexes.every(index => !board[index]));
            if (!eligible.length) return false;
            if (!choices || eligible.length < choices.length) choices = eligible;
        }
        const scored = choices.map(placement => ({
            placement,
            score: [...placement.edges.values()].reduce((score, edge) => {
                const peer = board[edge.neighbor];
                return score + Number(Boolean(peer && matches(peer, edge)));
            }, 0) + Number(needed.get(placement.module).some((flag, index) => flag && counts[index] === 0))
        }));
        scored.sort((a, b) => b.score - a.score);
        for (const {placement} of scored) {
            const {module, indexes} = placement;
            const depth=rooms.length;
            partial.place(placement,depth);
            rooms.push(placement);
            used.add(module);
            needed.get(module).forEach((flag, index) => { if (flag) counts[index]++; });
            for (const index of indexes) board[index] = placement;
            const left = remaining - indexes.length;
            if ((!left || partial.connectedToSpace(depth)) && search(left)) return true;
            partial.remove(depth);
            for (const index of indexes) board[index] = null;
            needed.get(module).forEach((flag, index) => { if (flag) counts[index]--; });
            used.delete(module);
            rooms.pop();
        }
        return false;
    }

    if (!search(board.length)) throw new LayoutError('NO_LAYOUT', 'No connected layout satisfies the floor requirements', {searchNodes});
    return {rooms, seams, searchNodes};
}

function freeze(value) {
    if (value && typeof value === 'object' && !Object.isFrozen(value)) {
        for (const child of Object.values(value)) freeze(child);
        Object.freeze(value);
    }
    return value;
}

function nameForMarker(point) {
    if (point.actorNumber === null) return null;
    return point.actorNumber > 0 ? point.actorClass + '_' + (point.actorNumber - 1) : point.actorClass;
}

function markerAt(point, module) {
    return {
        ...point, instanceId: module.instanceId, sourcePackage: module.layers[point.layer],
        actorName: nameForMarker(point), localLocation: point.location, location: worldPoint(point.location, module.world)
    };
}

function assemble({config,indexOf}, seed, attempt, solution, catalog, failedAttempts, random) {
    const floor = config.id;
    const {rooms, seams, searchNodes} = solution;
    const ordered = [...rooms].sort((a, b) => indexOf(a.anchor) - indexOf(b.anchor));
    const ids = new Map(ordered.map(room => [room, [floor, ...room.anchor, room.module.moduleId].join(':')]));
    const portalCount = rooms.filter(room => room.module.portalPoints.length).length;
    const red = config.route.down === null ? 0 : Math.floor(portalCount / 2) + (portalCount % 2 ? random(2) : 0);
    const colors = shuffle([...Array(red).fill('red'), ...Array(portalCount - red).fill('blue')], random);
    const modules = ordered.map(room => {
        const {module, anchor, occupied, rotation, world} = room;
        const {moduleId, size, layers, layerSha256, mapImage, boss, nativeFlags} = module;
        const instanceId = ids.get(room);
        const plan = {
            instanceId, moduleId, size, anchor, cells: occupied, rotation, world,
            layers, layerSha256, mapImage, boss, nativeFlags
        };
        const points = module.portalPoints;
        plan.portal = null;
        if (points.length) {
            const color = colors.pop();
            plan.portal = {
                ...markerAt(points[random(points.length)], plan),
                id: instanceId + ':portal', color, route: config.route[color === 'red' ? 'down' : 'escape']
            };
        }
        plan.spawnPoints = module.spawnPoints.map(point => markerAt(point, plan));
        plan.exits = module.exits.filter(point => point.kind !== 'down' || config.route.down !== null).map((point, index) => ({
            ...markerAt(point, plan), kind: point.kind, id: instanceId + ':exit:' + index,
            opensAfterSeconds: config.stairSeconds, route: config.route[point.kind]
        }));
        plan.connectors = module.connectors.map(point => ({
            ...point, localLocation: point.location, location: worldPoint(point.location, plan.world),
            facing: point.facing ? rotate(point.facing, plan.world.yaw) : null
        }));
        return plan;
    });
    const spawnPoints = modules.filter(module => !module.boss).flatMap(module => module.spawnPoints);
    const spawn = spawnPoints[random(spawnPoints.length)];
    return freeze(structuredClone({
        version: VERSION, floor, seed, attempt, grid: config.grid, cellPitch: config.pitch, modules,
        ...(standard.floors[floor]===config ? {} : {geometry:{
            gridYaw:config.gridYaw, navigation:config.navigation, source:config.source}}),
        seams: seams.map(({a, b, cells, aSlots, bSlots, pairs}) => ({
            a: ids.get(a), b: ids.get(b), cells,
            points: pairs.map(pair => ({a: pair.a.location, b: pair.b.location, markers: pair})),
            slots: {a: aSlots, b: bSlots},
            playerPassable: null, groundMonsterPassable: null
        })),
        spawn, exits: modules.flatMap(module => module.exits), route: config.route,
        levels: {nativeDungeonGrade: config.level, monsters: {requested: 'highest', effective: null},
            loot: {requested: 'highest', effective: null}},
        diagnostics: {
            catalogSources: catalog.sources, excludedModules: catalog.excluded,
            searchNodes, failedAttempts, connectedByPairedDoorSlots: true,
            generalPortalCounts: {red, blue: portalCount - red, roomsWithoutPortal: rooms.length - portalCount},
            playerPassability: 'unknown', groundMonsterPassability: 'unknown'
        }
    }));
}

// Only immutable, catalog-dependent geometry is shared across rounds. Each
// search still owns its permutations, random state, counters and room list.
const cached = new WeakMap();
function prepare(floor, {campaign=standard, catalog:supplied, archivedRuins=false} = {}) {
    const config = floorSpec(floor,campaign);
    const cacheable = supplied===undefined && !archivedRuins;
    if (cacheable && cached.has(config)) return cached.get(config);
    const graph = topology(config);
    const catalog = supplied===undefined ? getCatalog(config.source) : structuredClone(supplied);
    if (config.roomTypes) {
        const include = new Set(config.roomTypes);
        catalog.modules = catalog.modules.filter(m=>include.has(m.moduleId));
        const missing = config.roomTypes.filter(id=>!catalog.modules.some(m=>m.moduleId===id));
        if (missing.length) throw new LayoutError('UNKNOWN_ROOM_TYPE','Unknown filtered room',{floor,missing});
    }
    const {modules} = catalog;
    if (new Set(modules.map(m => m.moduleId)).size !== modules.length) {
        throw new LayoutError('DUPLICATE_MODULE', 'Catalog room types must be unique', {floor});
    }
    for (const m of modules) {
        if (!m.footprint.some(([x,y])=>x===0 && y===0) ||
            new Set(m.footprint.map(c=>c.join(','))).size!==m.footprint.length ||
            !m.footprint.every(c=>c.length===2 && c.every(Number.isSafeInteger)) ||
            !m.rotations.length || new Set(m.rotations).size!==m.rotations.length ||
            !m.rotations.every(n=>Number.isInteger(n) && n>=0 && n<4)) {
            throw new LayoutError('INVALID_GEOMETRY','Invalid room footprint or rotation',{floor,room:m.moduleId});
        }
    }
    const missing = requiredLabels(config).filter((label, index) => !modules.some(module => requirements(module,config)[index]));
    if (missing.length) throw new LayoutError('MISSING_CATALOG_REQUIREMENTS',
        'Missing catalog requirements: ' + missing.join(', '), {floor, missing, excludedModules: catalog.excluded});
    const options = enumerate(graph, modules, archivedRuins);
    const run = (seed, budgets) => search(graph,catalog,options,seed,budgets);
    if (cacheable) cached.set(config,run);
    return run;
}
function search(graph, catalog, options, seed, policy = {}) {
    const {maxAttempts=4,maxSearchNodes=10000}=policy;
    const allowReserve=policy.maxAttempts===undefined && policy.maxSearchNodes===undefined;
    const floor = graph.config.id;
    if (typeof seed !== 'string' || !seed.length) throw new TypeError('Seed must be a nonempty string');
    if (!Number.isSafeInteger(maxAttempts) || maxAttempts < 1 ||
        !Number.isSafeInteger(maxSearchNodes) || maxSearchNodes < 1) throw new RangeError('Invalid search budgets');
    const failedAttempts = [];
    // Keep the original four searches bit-for-bit. Only exhausted default
    // searches may spend the reserve. Never broaden a caller's explicit limits.
    const limit=maxAttempts+(allowReserve?4:0);
    for (let attempt = 1; attempt <= limit; attempt++) {
        if(attempt>maxAttempts && failedAttempts.some(e=>e.code!=='SEARCH_BUDGET'))break;
        const random = seededRandom(floor, seed, attempt);
        try {
            const solution = solve(options, catalog.modules, graph, random, maxSearchNodes);
            return assemble(graph, seed, attempt, solution, catalog, failedAttempts, random);
        } catch (error) {
            if (!(error instanceof LayoutError)) throw error;
            failedAttempts.push({attempt, code: error.code, message: error.message, ...error.diagnostics});
        }
    }
    throw new LayoutError('LAYOUT_UNAVAILABLE', 'Could not generate a connected floor plan', {floor, seed, failedAttempts});
}

function generate(floor,seed,options) {
    return prepare(floor,options)(seed,options);
}

function createSeed() {
    return randomBytes(16).toString('hex');
}

module.exports = {generate, prepare, createSeed, LayoutError};

if (require.main === module) {
    const [floor, seed = createSeed()] = process.argv.slice(2);
    try {
        process.stdout.write(JSON.stringify(generate(floor, seed)) + '\n');
    } catch (error) {
        process.stderr.write(JSON.stringify({code: error.code, message: error.message, diagnostics: error.diagnostics}) + '\n');
        process.exitCode = 1;
    }
}

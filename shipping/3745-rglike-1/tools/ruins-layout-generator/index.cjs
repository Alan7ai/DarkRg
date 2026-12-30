'use strict';

const PITCH = 3200;
const MAX_GAP = 100;
const SEED_MAX = (1n << 64n) - 1n;
const MODULE_PATTERN = /^Id_DungeonModule_Ruins_[A-Za-z0-9_]+$/;
const PACKAGE_PATTERN = /^\/Game\/DungeonCrawler\/Maps\/Dungeon\/Modules\/Ruins\/[A-Za-z0-9_/]+$/;
const LAYERS = ['A', 'D', 'S'];
const NEIGHBOR_OFFSETS = [[1, 0], [-1, 0], [0, 1], [0, -1]];

function integerPair(value) {
    return Array.isArray(value) && value.length === 2 && value.every(Number.isSafeInteger);
}

function rotate([x, y], rotation) {
    switch (rotation) {
        case 0: return [x, y];
        case 1: return [y, -x];
        case 2: return [-x, -y];
        case 3: return [-y, x];
        default: throw new RangeError('Native rotation must be an enum value from 0 to 3');
    }
}

function anchorWorld([x, y], [width, height]) {
    // Static prediction for the 3686 native LayoutSlots consumer, RVA 0x668C780.
    return [-PITCH * (y - (height - 1) / 2), PITCH * (x - (width - 1) / 2)];
}

function seedRandom(value) {
    if (typeof value !== 'bigint' &&
        !(typeof value === 'number' && Number.isSafeInteger(value)) &&
        !(typeof value === 'string' && /^\d{1,20}$/.test(value))) {
        throw new TypeError('Seed must be an unsigned 64-bit decimal value');
    }
    const seed = BigInt(value);
    if (seed < 0n || seed > SEED_MAX) throw new RangeError('Seed must be an unsigned 64-bit value');
    let state = seed;
    return {
        seed: seed.toString(),
        nextInt(limit) {
            // SplitMix64 gives repeatable choices across processes and platforms.
            state = (state + 0x9e3779b97f4a7c15n) & SEED_MAX;
            let value = ((state ^ (state >> 30n)) * 0xbf58476d1ce4e5b9n) & SEED_MAX;
            value = ((value ^ (value >> 27n)) * 0x94d049bb133111ebn) & SEED_MAX;
            return Number((value ^ (value >> 31n)) % BigInt(limit));
        }
    };
}

function shuffle(values, random) {
    for (let i = values.length - 1; i > 0; i--) {
        const other = random.nextInt(i + 1);
        [values[i], values[other]] = [values[other], values[i]];
    }
}

function point3(value) {
    return Array.isArray(value) && value.length === 3 && value.every(Number.isFinite);
}

function validateModule(module) {
    const {moduleId, size, footprint, layers, edgeOnly, cornerOnly, connectors, portalPoints, nativePlayerStarts} = module;
    const fail = field => { throw new TypeError(`Invalid ${field} for ${moduleId}`); };
    if (typeof moduleId !== 'string' || !MODULE_PATTERN.test(moduleId)) fail('module ID');
    if (!integerPair(size) || size.some(side => side < 1 || side > 16)) fail('module size');
    if (!Array.isArray(footprint) || footprint.length !== size[0] * size[1] ||
        !footprint.every(cell => integerPair(cell) && cell.every(axis => Math.abs(axis) < 16)) ||
        !footprint.some(([x, y]) => x === 0 && y === 0) ||
        new Set(footprint.map(cell => cell.join(','))).size !== footprint.length ||
        size.some((side, axis) => {
            const coordinates = footprint.map(cell => cell[axis]);
            return Math.max(...coordinates) - Math.min(...coordinates) + 1 !== side;
        })) fail('authored rectangular footprint');
    if (!layers || Object.keys(layers).length !== LAYERS.length ||
        !LAYERS.every(layer => typeof layers[layer] === 'string' && PACKAGE_PATTERN.test(layers[layer])) ||
        new Set(LAYERS.map(layer => layers[layer])).size !== LAYERS.length) fail('A/D/S layers');
    if (typeof edgeOnly !== 'boolean' || typeof cornerOnly !== 'boolean') fail('placement flags');
    if (!Array.isArray(connectors) || !connectors.length || !connectors.every(point3)) fail('connector locations');
    if (!Array.isArray(portalPoints) || !portalPoints.length || portalPoints.some(point =>
        !point || !['A', 'D'].includes(point.layer) || !Number.isInteger(point.actorNumber) ||
        point.actorNumber < 1 || point.actorNumber > 0xffffffff || !point3(point.location)
    )) fail('native FloorPortal points');
    if (!Array.isArray(nativePlayerStarts) || !nativePlayerStarts.length || nativePlayerStarts.some(start =>
        !start || !LAYERS.includes(start.layer) || !Number.isInteger(start.actorNumber) ||
        start.actorNumber < 0 || start.actorNumber > 0xffffffff
    )) fail('native player starts');
}

function idSet(values, name, ids) {
    if (!Array.isArray(values) || values.some(id => !ids.has(id))) throw new TypeError(`Invalid ${name}`);
    return new Set(values);
}

function edgePorts(points, from, to) {
    const axis = from[0] === to[0] ? 1 : 0;
    const side = 1 - axis;
    const boundary = (from[axis] + to[axis]) / 2;
    return points.filter(point =>
        Math.abs(point[axis] - boundary) <= MAX_GAP &&
        Math.abs(point[side] - from[side]) < PITCH / 2 - MAX_GAP
    );
}

function squaredGap(from, to) {
    return from.reduce((sum, axis, i) => sum + (axis - to[i]) ** 2, 0);
}

function canPair(from, to) {
    return from.some(point => to.some(other => squaredGap(point, other) <= MAX_GAP ** 2));
}

function enumeratePlacements(modules, grid, cells, neighbors, random) {
    const [width, height] = grid;
    const inside = ([x, y]) => x >= 0 && x < width && y >= 0 && y < height;
    const cellIndex = ([x, y]) => y * width + x;
    const world = cells.map(cell => anchorWorld(cell, grid));
    const options = cells.map(() => []);
    for (const [id, anchor] of cells.entries()) {
        for (const module of modules) {
            for (let rotation = 0; rotation < 4; rotation++) {
                const occupied = module.footprint.map(offset => {
                    const [dx, dy] = rotate(offset, rotation);
                    return [anchor[0] + dx, anchor[1] + dy];
                });
                if (!occupied.every(inside)) continue;
                if ((module.edgeOnly || module.cornerOnly) && occupied.some(([x, y]) => {
                    const borderAxes = Number(x === 0 || x === width - 1) + Number(y === 0 || y === height - 1);
                    return borderAxes < (module.cornerOnly ? 2 : 1);
                })) continue;
                const indexes = occupied.map(cellIndex);
                const footprint = new Set(indexes);
                const [originX, originY] = world[id];
                const points = module.connectors.map(([x, y, z]) => {
                    const [rx, ry] = rotate([x, y], rotation);
                    return [rx + originX, ry + originY, z];
                });
                const edges = new Map();
                for (const cell of indexes) {
                    for (const neighbor of neighbors[cell]) {
                        if (footprint.has(neighbor)) continue;
                        edges.set(cell * cells.length + neighbor, {
                            cell, neighbor, ports: edgePorts(points, world[cell], world[neighbor])
                        });
                    }
                }
                const placement = {module, anchor, occupied, indexes, rotation, points, edges};
                for (const cell of indexes) options[cell].push(placement);
            }
        }
    }
    for (const candidates of options) shuffle(candidates, random);
    return options;
}

function finalConnections(placements, board, cells, neighbors, requireAllAdjacentConnections) {
    const points = placements.flatMap(placement => placement.points);
    const matched = new Map();
    for (const [index, from] of points.entries()) {
        for (let j = index + 1; j < points.length; j++) {
            const to = points[j];
            if (squaredGap(from, to) > MAX_GAP ** 2) continue;
            // Native pairing consumes each connector at most once. Refuse
            // order-dependent choices because the actor order is runtime data.
            if (matched.has(from) || matched.has(to)) return null;
            matched.set(from, to);
            matched.set(to, from);
        }
    }
    const placementIndexes = new Map(placements.map((placement, index) => [placement, index]));
    const links = placements.map(() => []);
    const seams = [];
    const connections = [];
    let seamPairs = 0;
    for (const [cell, adjacent] of neighbors.entries()) {
        for (const neighbor of adjacent) {
            const from = board[cell];
            const to = board[neighbor];
            if (neighbor <= cell || from === to) continue;
            const ports = from.edges.get(cell * cells.length + neighbor).ports;
            const otherPorts = to.edges.get(neighbor * cells.length + cell).ports;
            const pairs = [];
            for (const point of ports) {
                const opposite = matched.get(point);
                if (otherPorts.includes(opposite)) {
                    pairs.push({from: point, to: opposite, distance: Math.sqrt(squaredGap(point, opposite))});
                }
            }
            const a = placementIndexes.get(from);
            const b = placementIndexes.get(to);
            const seam = {cells: [cells[cell], cells[neighbor]], blocks: [a, b], matchedPairs: pairs.length};
            seams.push(seam);
            if (!pairs.length) {
                if (requireAllAdjacentConnections) return null;
                continue;
            }
            seamPairs += pairs.length;
            connections.push({...seam, pairs});
            links[a].push(b);
            links[b].push(a);
        }
    }
    if (seamPairs * 2 !== matched.size) return null;
    const reached = new Set([0]);
    for (const index of reached) {
        for (const other of links[index]) reached.add(other);
    }
    return reached.size === placements.length ? {seams, connections} : null;
}

function generateLayout({grid, seed, catalog, constraints = {}}) {
    if (!integerPair(grid) || grid.some(side => side < 1 || side > 16) || grid[0] * grid[1] > 64) {
        throw new RangeError('Grid must be positive, at most 16 cells per side and 64 cells total');
    }
    if (!catalog || catalog.schemaVersion !== 1 || !Array.isArray(catalog.modules) || !catalog.modules.length) {
        throw new TypeError('A nonempty schemaVersion 1 module catalog is required');
    }
    const random = seedRandom(seed);
    const ids = new Set();
    const packages = new Set();
    for (const module of catalog.modules) {
        validateModule(module);
        if (ids.has(module.moduleId)) throw new TypeError(`Duplicate catalog module ${module.moduleId}`);
        ids.add(module.moduleId);
        for (const path of Object.values(module.layers)) {
            if (packages.has(path)) throw new TypeError(`Duplicate catalog package ${path}`);
            packages.add(path);
        }
    }
    const {
        requiredModuleIds = [], excludedModuleIds = [], maxSearchNodes = 100000,
        requireAllAdjacentConnections = false
    } = constraints;
    if (Object.keys(constraints).some(key => !['requiredModuleIds', 'excludedModuleIds',
        'maxSearchNodes', 'requireAllAdjacentConnections'].includes(key))) {
        throw new TypeError('Unknown layout constraint');
    }
    if (!Number.isSafeInteger(maxSearchNodes) || maxSearchNodes < 1 ||
        typeof requireAllAdjacentConnections !== 'boolean') throw new TypeError('Invalid search constraints');
    const required = idSet(requiredModuleIds, 'required module IDs', ids);
    const excluded = idSet(excludedModuleIds, 'excluded module IDs', ids);
    if ([...required].some(id => excluded.has(id))) throw new TypeError('A required module is excluded');
    const modules = catalog.modules.filter(module => !excluded.has(module.moduleId)).sort((a, b) =>
        a.moduleId < b.moduleId ? -1 : Number(a.moduleId !== b.moduleId)
    );
    const [width, height] = grid;
    const cellCount = width * height;
    if (modules.reduce((sum, module) => sum + module.footprint.length, 0) < cellCount) {
        throw new RangeError('Distinct available modules cannot cover the requested grid');
    }
    const cells = Array.from({length: cellCount}, (_, i) => [i % width, Math.floor(i / width)]);
    const neighbors = cells.map(([x, y]) => NEIGHBOR_OFFSETS
        .map(([dx, dy]) => [x + dx, y + dy])
        .filter(([nx, ny]) => nx >= 0 && nx < width && ny >= 0 && ny < height)
        .map(([nx, ny]) => ny * width + nx));
    const options = enumeratePlacements(modules, grid, cells, neighbors, random);
    const board = Array(cellCount).fill(null);
    const placements = [];
    const usedIds = new Set();
    let searchNodes = 0;
    let resolved;

    function matches(edge) {
        const other = board[edge.neighbor];
        return other && canPair(edge.ports, other.edges.get(edge.neighbor * cellCount + edge.cell).ports);
    }

    function rank(placement) {
        let score = 0;
        for (const edge of placement.edges.values()) {
            if (!board[edge.neighbor]) continue;
            if (matches(edge)) score++;
            else if (requireAllAdjacentConnections) return -1;
        }
        return score;
    }

    function componentsHaveFrontier() {
        const unseen = new Set(placements);
        while (unseen.size) {
            const first = unseen.values().next().value;
            const queue = [first];
            unseen.delete(first);
            let open = false;
            for (const placement of queue) {
                for (const edge of placement.edges.values()) {
                    if (!edge.ports.length) continue;
                    const other = board[edge.neighbor];
                    if (!other) open = true;
                    else if (unseen.has(other) && matches(edge)) {
                        unseen.delete(other);
                        queue.push(other);
                    }
                }
            }
            if (!open) return false;
        }
        return true;
    }

    function solve(remaining) {
        if (++searchNodes > maxSearchNodes) throw new RangeError('Layout search node budget exhausted');
        if (!remaining) {
            if (![...required].every(id => usedIds.has(id))) return false;
            resolved = finalConnections(placements, board, cells, neighbors, requireAllAdjacentConnections);
            return resolved !== null;
        }
        const available = modules.filter(module => !usedIds.has(module.moduleId));
        if (available.reduce((sum, module) => sum + module.footprint.length, 0) < remaining ||
            available.reduce((sum, module) => sum + (required.has(module.moduleId) ? module.footprint.length : 0), 0) > remaining) {
            return false;
        }
        let choices;
        for (let cell = 0; cell < cellCount; cell++) {
            if (board[cell]) continue;
            const candidates = [];
            for (const placement of options[cell]) {
                if (usedIds.has(placement.module.moduleId) || placement.indexes.some(index => board[index])) continue;
                const score = rank(placement);
                if (score >= 0) candidates.push({placement, score});
            }
            if (!candidates.length) return false;
            if (!choices || candidates.length < choices.length) choices = candidates;
        }
        choices.sort((a, b) => b.score - a.score);
        for (const {placement} of choices) {
            const id = placement.module.moduleId;
            placements.push(placement);
            usedIds.add(id);
            for (const cell of placement.indexes) board[cell] = placement;
            const left = remaining - placement.indexes.length;
            if ((!left || componentsHaveFrontier()) && solve(left)) return true;
            for (const cell of placement.indexes) board[cell] = null;
            usedIds.delete(id);
            placements.pop();
        }
        return false;
    }

    if (!solve(cellCount)) throw new RangeError('No connected layout meets the requested constraints');

    const blocks = placements.map(({module, anchor, occupied, rotation}) => {
        const aPortals = module.portalPoints.filter(point => point.layer === 'A');
        const candidates = aPortals.length ? aPortals : module.portalPoints;
        const portalPoint = candidates[random.nextInt(candidates.length)];
        return {
            moduleId: module.moduleId, size: module.size, layers: module.layers, anchor, rotation, occupied,
            portalLayer: portalPoint.layer, portalActorNumber: portalPoint.actorNumber, portalPoint,
            nativePlayerStarts: module.nativePlayerStarts, nativeFlags: module.nativeFlags || []
        };
    });
    return {
        schemaVersion: 1, selection: 'seeded_local_selection_from_native_assets', seed: random.seed,
        grid, generation: 1, blocks, ...resolved, searchNodes,
        nativeLayoutConsumerRva: '0x668c780', rotationRva: '0x652df10'
    };
}

module.exports = {generateLayout};

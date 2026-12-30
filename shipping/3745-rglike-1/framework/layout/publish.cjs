'use strict';

const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {generate, prepare, LayoutError} = require('./index.cjs');
const {getCatalog} = require('./catalog.cjs');
const nativeCatalog = require('../../research/evidence/ruins-5x5-20261108/generator/catalog.json');

const NATIVE_MAGIC = 0x31303533444e444cn;
const NATIVE_LENGTH = 64 + 608 + 0x9000;
const LEGACY_FORMAT = 'DLAYOUT1';
const NATIVE_LAYOUT_3744 = Object.freeze({mode: 'legacy', nativeFormat: 'DLAYOUT2'});
const NATIVE_LAYOUT_3745 = Object.freeze({...NATIVE_LAYOUT_3744, inferno:true});
const {normalBands:floorBands} = require('../generation/grades.cjs');
const PORTAL_COLOR_3744 = {blue: 1, red: 2};
const HEADER_SIZE = 56;
const ROW_SIZE = 8;
const ROW_LIMIT = 25;
const LAYOUT_LENGTH = HEADER_SIZE + ROW_SIZE * ROW_LIMIT;
const UINT64_MAX = 0xffffffffffffffffn;
const RUNS_ROOT = path.resolve(__dirname, '../../runtime/runs');
const nativeModules = new Map(nativeCatalog.modules.map((asset, index) => [asset.moduleId, {asset, index}]));

function layoutError(code, message, diagnostics) {
    return new LayoutError(code, message, diagnostics);
}

function sourceIdentity(input) {
    assert(Buffer.isBuffer(input) && input.length === NATIVE_LENGTH, 'Invalid native source length');
    assert.equal(input.readBigUInt64LE(0), NATIVE_MAGIC, 'Invalid native source magic');
    assert.equal(input.readUInt32LE(16), input.length, 'Invalid native source size');
    assert.equal(input.readUInt32LE(20), 3053, 'Invalid native source version');
    const nonce = input.readBigUInt64LE(8);
    const generation = input.readBigUInt64LE(24);
    const match = input.subarray(48, 64);
    assert(nonce > 0n && generation > 0n && generation <= 0x7fffffffn && match.some(byte => byte),
        'Invalid native round identity');
    return {nonce, generation, match};
}

function layoutSeed(nativeInput, match, replay) {
    if (replay === undefined) {
        // A new match has a new key. Character and equipment revisions preserve both floor plans.
        return crypto.createHash('sha256').update('DND Common Floor Plan v1')
            .update(nativeInput.subarray(8, 16)).update(match).digest().readBigUInt64LE(0).toString();
    }
    assert(replay && typeof replay.seed === 'string' && /^(0|[1-9][0-9]{0,19})$/.test(replay.seed) &&
        typeof replay.shapeSha256 === 'string' && /^[a-f0-9]{64}$/.test(replay.shapeSha256),
    'Layout replay requires a decimal seed and SHA256');
    assert(BigInt(replay.seed) <= UINT64_MAX, 'Layout replay seed exceeds uint64');
    return replay.seed;
}

function validPortal(asset, portal) {
    return Boolean(portal && ['A', 'D'].includes(portal.layer) && Number.isInteger(portal.actorNumber) &&
        portal.actorNumber > 0 && portal.actorNumber <= 65535 &&
        asset.portalActorNumbersByLayer[portal.layer]?.includes(portal.actorNumber));
}

function nativeModuleReasons(module) {
    const native = nativeModules.get(module.moduleId);
    if (!native) return ['MODULE_OUTSIDE_NATIVE_CATALOG'];
    if (['A', 'D', 'S'].some(layer => native.asset.layers[layer] !== module.layers[layer])) {
        return ['MODULE_LAYER_PATH_DIFFERS'];
    }
    return [];
}

function compatibleCatalog() {
    const full = getCatalog('ruins');
    const modules = [];
    const excluded = [];
    for (const module of full.modules) {
        const reasons = nativeModuleReasons(module);
        const native = nativeModules.get(module.moduleId);
        const portalPoints = native ? module.portalPoints.filter(point => validPortal(native.asset, point)) : [];
        if (!module.portalPoints.length) reasons.push('NO_AUTHORED_PORTAL');
        else if (native && !portalPoints.length) reasons.push('NO_NATIVE_REPRESENTABLE_PORTAL');
        if (reasons.length) excluded.push({moduleId: module.moduleId, reasons});
        else modules.push({...module, portalPoints});
    }
    return {modules, sources: full.sources, excluded: [...full.excluded, ...excluded]};
}

function nativeRows(ruins) {
    const rows = [];
    const unsupportedRows = [];
    for (const module of ruins.modules) {
        const reasons = nativeModuleReasons(module);
        const native = nativeModules.get(module.moduleId);
        if (!module.portal) reasons.push('NO_AUTHORED_PORTAL');
        else if (native && !validPortal(native.asset, module.portal)) reasons.push('PORTAL_OUTSIDE_NATIVE_ALLOWLIST');
        if (reasons.length) {
            unsupportedRows.push({instanceId: module.instanceId, moduleId: module.moduleId, reasons});
            continue;
        }
        const [x, y] = module.anchor;
        const {rotation} = module;
        assert(native.index < 32 && [x, y, rotation].every(Number.isInteger) &&
            x >= 0 && x < 5 && y >= 0 && y < 5 && rotation >= 0 && rotation < 4,
        'Ruins placement cannot be encoded');
        rows.push({index: native.index, x, y, rotation, layer: ['A', 'D'].indexOf(module.portal.layer),
            actorNumber: module.portal.actorNumber, color: module.portal.color});
    }
    if (unsupportedRows.length) return {rows: null, unsupportedRows};
    assert([24, 25].includes(rows.length), 'Native Ruins layout requires 24 or 25 rooms');
    return {rows, unsupportedRows};
}

function encode(identity, seed, rows, format, dungeonDifficulty) {
    const out = Buffer.alloc(LAYOUT_LENGTH);
    out.write(format, 0, 8, 'ascii');
    out.writeBigUInt64LE(identity.nonce, 8);
    out.writeBigUInt64LE(identity.generation, 16);
    identity.match.copy(out, 24);
    out.writeBigUInt64LE(BigInt(seed), 40);
    out.writeUInt32LE(rows.length, 48);
    // The previous full-floor format left this header word zero. Keep all
    // archived HR bytes intact. A normal layout carries its entrance band.
    if (dungeonDifficulty === 'normal') out.writeUInt32LE(floorBands.ruins, 52);
    const colored = format === NATIVE_LAYOUT_3744.nativeFormat;
    if (colored) {
        assert(rows.every(row => row.color === 'blue' || row.color === 'red'), 'Invalid Ruins portal color');
        const blue = rows.filter(row => row.color === 'blue').length;
        assert(Math.abs(2 * blue - rows.length) <= 1, 'Ruins portal colors are not balanced');
    }
    rows.forEach(({index, x, y, rotation, layer, actorNumber, color}, row) => {
        const at = HEADER_SIZE + row * ROW_SIZE;
        out[at] = index;
        out[at + 1] = x;
        out[at + 2] = y;
        out[at + 3] = rotation;
        out[at + 4] = layer;
        if (colored) out[at + 5] = PORTAL_COLOR_3744[color];
        out.writeUInt16LE(actorNumber, at + 6);
    });
    return out;
}

function hashShape(out) {
    return crypto.createHash('sha256').update(out.subarray(40)).digest('hex');
}

function freeze(value) {
    if (value && typeof value === 'object' && !Object.isFrozen(value)) {
        Object.values(value).forEach(freeze);
        Object.freeze(value);
    }
    return value;
}

let nativePool, nativeSearch;
function buildLayout(nativeInput, replay, {mode = 'full', nativeFormat = LEGACY_FORMAT, inferno=false, dungeonDifficulty} = {}) {
    assert(typeof inferno==='boolean' && (!inferno || nativeFormat==='DLAYOUT2' && mode==='legacy'));
    assert(dungeonDifficulty === undefined || (inferno && dungeonDifficulty === 'normal'),
        'Normal difficulty requires the three-floor Ruins layout');
    if (!['full', 'legacy'].includes(mode)) throw new RangeError('Layout publication mode must be full or legacy');
    assert([LEGACY_FORMAT, NATIVE_LAYOUT_3744.nativeFormat].includes(nativeFormat), 'Unsupported native layout format');
    const identity = sourceIdentity(nativeInput);
    const seed = layoutSeed(nativeInput, identity.match, replay);
    const catalog = mode === 'legacy' ? (nativePool ??= compatibleCatalog()) : undefined;
    let ruins;
    try {
        ruins = catalog ? (nativeSearch ??= prepare('ruins',{catalog}))(seed) : generate('ruins',seed);
    } catch (error) {
        if (!(error instanceof LayoutError) || mode !== 'legacy') throw error;
        throw layoutError('NATIVE_COMPATIBILITY_NO_LAYOUT',
            'The native-compatible catalog cannot produce a valid Ruins floor for this seed',
            {seed, cause: error.code, ...error.diagnostics, excludedModules: catalog.excluded});
    }

    let {rows, unsupportedRows} = nativeRows(ruins);
    if (mode === 'legacy' && !rows) {
        throw layoutError('NATIVE_COMPATIBILITY_UNSUPPORTED_ROWS',
            'The native-compatible floor contains rows ' + nativeFormat + ' cannot encode', {seed, unsupportedRows});
    }
    let out = rows ? encode(identity, seed, rows, nativeFormat, dungeonDifficulty) : null;
    let shapeSha256 = out ? hashShape(out) : null;
    if (replay !== undefined && shapeSha256 !== replay.shapeSha256) {
        // A saved round from before exterior-facing enforcement retains its
        // exact native rows. Never use the historical search for a fresh round.
        try {
            const prior = prepare('ruins', {catalog, archivedRuins: true})(seed);
            const archived = nativeRows(prior);
            const bytes = archived.rows && encode(identity, seed, archived.rows, nativeFormat, dungeonDifficulty);
            if (bytes && hashShape(bytes) === replay.shapeSha256) {
                ruins = prior;
                unsupportedRows = archived.unsupportedRows;
                out = bytes;
                shapeSha256 = replay.shapeSha256;
            }
        } catch (error) {
            if (!(error instanceof LayoutError) || error.code !== 'LAYOUT_UNAVAILABLE') throw error;
        }
    }
    if (replay !== undefined && shapeSha256 !== replay.shapeSha256) {
        throw layoutError(out ? 'LAYOUT_REPLAY_MISMATCH' : 'LAYOUT_REPLAY_UNAVAILABLE',
            'Layout replay differs from recorded native shape', {
                seed, expected: replay.shapeSha256, actual: shapeSha256, unsupportedRows
            });
    }

    const campaign=inferno?require('./campaign.cjs').three:undefined;
    const crypt = generate('crypt', seed,{campaign});
    const third = inferno ? generate('inferno',seed,{campaign}) : null;
    const unsupported = [];
    if (nativeFormat === LEGACY_FORMAT) {
        unsupported.push({code: 'NATIVE_PORTAL_COLOR', floor: 'ruins', detail: 'DLAYOUT1 spawns an escape portal at each selected marker'});
    }
    unsupported.push({code: 'NATIVE_CRYPT_LAYOUT', floor: 'crypt', detail: nativeFormat + ' carries a Ruins layout only'});
    if (unsupportedRows.length) unsupported.push({code: 'NATIVE_LAYOUT_ROWS', floor: 'ruins', rows: unsupportedRows});
    // Geometry stays independent of the per-match difficulty. Only replace
    // the legacy grade hint, never mutate a cached layout or its placements.
    function withBand(level) {
        if (!dungeonDifficulty) return level;
        const band = floorBands[level.floor];
        return {...level, levels:{nativeDungeonGrade:band, monsters:{requested:band, effective:null},
            loot:{requested:band, effective:null}}};
    }
    const plan = freeze({
        version: inferno?2:1, generation: Number(identity.generation), nonce: identity.nonce.toString(),
        matchKey: identity.match.toString('hex'), seed, ruins:withBand(ruins), crypt:withBand(crypt),
        ...(third?{inferno:withBand(third)}:{}),
        ...(dungeonDifficulty ? {dungeonDifficulty} : {}),
        compatibility: {
            mode, nativeFormat, nativeLayoutAvailable: Boolean(out), nativeShapeSha256: shapeSha256,
            poolExcluded: catalog?.excluded ?? [], unsupported
        }
    });
    return {out, plan, generation: identity.generation, shapeSha256};
}

function pathsEqual(first, second) {
    return process.platform === 'win32' ? first.toLowerCase() === second.toLowerCase() : first === second;
}

function assertBoundDirectory(directory, runsRoot) {
    const current = path.resolve(directory);
    assert(pathsEqual(path.dirname(current), runsRoot), 'Layout publication must be a bound run directory');
    assert(pathsEqual(fs.realpathSync.native(current), current), 'Layout publication through a reparse path is refused');
    assert(fs.lstatSync(current).isDirectory(), 'Layout publication requires an existing run directory');
    return current;
}

function readEntry(file) {
    try {
        return fs.lstatSync(file);
    } catch (error) {
        if (error.code === 'ENOENT') return null;
        throw error;
    }
}

function assertExistingContent(file, bytes) {
    const entry = readEntry(file);
    if (!entry) return false;
    assert(entry.isFile() && !entry.isSymbolicLink() && pathsEqual(fs.realpathSync.native(file), file),
        'Layout output must be a regular bound run file');
    if (!fs.readFileSync(file).equals(bytes)) {
        throw layoutError('LAYOUT_PUBLICATION_CONFLICT', 'An immutable layout output already exists with different bytes',
            {file: path.basename(file)});
    }
    return true;
}

function writeImmutable(file, bytes) {
    const temporary = path.join(path.dirname(file), '.layout-' + crypto.randomUUID() + '.tmp');
    const descriptor = fs.openSync(temporary, 'wx');
    try {
        try {
            fs.writeFileSync(descriptor, bytes);
        } finally {
            fs.closeSync(descriptor);
        }
        try {
            fs.linkSync(temporary, file);
        } catch (error) {
            if (error.code !== 'EEXIST' || !assertExistingContent(file, bytes)) throw error;
        }
    } finally {
        fs.unlinkSync(temporary);
    }
}

function verifiedNativeBytes({out, plan, generation, shapeSha256}) {
    assert(plan.version===2 ? plan.inferno?.floor==='inferno' && plan.inferno.seed===plan.seed &&
        plan.crypt.route.targetFloor==='inferno' && plan.inferno.route.down===null :
        plan.version===1&&!plan.inferno&&plan.crypt.route.targetFloor===null,'Invalid descent route');
    assert(plan.ruins.floor === 'ruins' && plan.crypt.floor === 'crypt' &&
        plan.ruins.seed === plan.seed && plan.crypt.seed === plan.seed, 'The two floor plans must share the round seed');
    assert.equal(BigInt(plan.generation), generation, 'Plan generation differs from the native source');
    assert.equal(Boolean(out), plan.compatibility.nativeLayoutAvailable, 'Plan binary availability differs from publication');
    assert.equal(plan.compatibility.nativeShapeSha256, shapeSha256, 'Plan shape differs from publication');
    const {nativeFormat} = plan.compatibility;
    assert([LEGACY_FORMAT, NATIVE_LAYOUT_3744.nativeFormat].includes(nativeFormat), 'Unsupported native layout format');
    if (plan.dungeonDifficulty !== undefined) {
        assert(plan.dungeonDifficulty === 'normal' && plan.version === 2 && nativeFormat === 'DLAYOUT2' &&
            plan.compatibility.mode === 'legacy', 'Invalid normal dungeon plan');
        for (const [floor, band] of Object.entries(floorBands)) {
            const {nativeDungeonGrade, monsters, loot} = plan[floor].levels;
            assert(nativeDungeonGrade === band && monsters.requested === band && loot.requested === band,
                'Normal dungeon grade drift on ' + floor);
        }
    }
    if (!out) return null;
    const bytes = Buffer.from(out);
    assert(bytes.length === LAYOUT_LENGTH && bytes.subarray(0, 8).toString('ascii') === nativeFormat &&
        bytes.readBigUInt64LE(8).toString() === plan.nonce && bytes.readBigUInt64LE(16) === generation &&
        bytes.subarray(24, 40).toString('hex') === plan.matchKey && bytes.readBigUInt64LE(40).toString() === plan.seed &&
        hashShape(bytes) === shapeSha256, 'Layout binary header or shape differs from the frozen round plan');
    const {rows} = nativeRows(plan.ruins);
    const match = Buffer.from(plan.matchKey, 'hex');
    assert(rows && bytes.equals(encode({nonce: BigInt(plan.nonce), generation, match}, plan.seed, rows, nativeFormat, plan.dungeonDifficulty)),
        'Layout binary rows differ from the frozen Ruins plan');
    return bytes;
}

function readPublishedLayout3744(directory, nativeInput, prepared) {
    const {generation, nonce, match} = sourceIdentity(nativeInput);
    const read = name => {
        const file = path.join(directory, name);
        assert(fs.lstatSync(file).isFile() && pathsEqual(fs.realpathSync.native(file), path.resolve(file)),
            '3744 layout publication must be an ordinary run file');
        return fs.readFileSync(file);
    };
    const plan = JSON.parse(read(`dungeon-plan-${generation}.json`));
    if (prepared) assert.equal(plan.dungeonDifficulty, prepared.dungeonDifficulty,
        'Published dungeon difficulty differs from the selected match');
    assert(plan.nonce === nonce.toString() && plan.matchKey === match.toString('hex') &&
        plan.compatibility.mode === NATIVE_LAYOUT_3744.mode &&
        plan.compatibility.nativeFormat === NATIVE_LAYOUT_3744.nativeFormat,
        'Published DLAYOUT2 does not match the active native source');
    const out = read(`layout-source-${generation}.bin`);
    return verifiedNativeBytes({out, plan, generation, shapeSha256: plan.compatibility.nativeShapeSha256});
}

function createPublisher(boundRunsRoot) {
    const runsRoot = path.resolve(boundRunsRoot);

    function publishBuiltLayout(directory, built, prepared, roguelikeInput) {
        const current = assertBoundDirectory(directory, runsRoot);
        const {plan, generation} = built;
        const normalBytes = verifiedNativeBytes(built);
        const bytes = prepared?.roundMode === 'rglike'
            ? require('../../rglike/ruins/layout.cjs').encodeRglLayout(roguelikeInput, {...plan, roundMode:'rglike'})
            : normalBytes;
        if (prepared) assert(prepared.dungeonDifficulty === plan.dungeonDifficulty &&
            !(prepared.roundMode === 'rglike' && plan.dungeonDifficulty !== undefined),
            'Prepared difficulty differs from the frozen round plan');
        const planPath = path.join(current, `dungeon-plan-${generation}.json`);
        const layoutPath = path.join(current, `layout-source-${generation}.bin`);
        const planBytes = Buffer.from(JSON.stringify(plan) + '\n', 'utf8');
        let preparedFile;
        if (prepared !== undefined) {
            assert(prepared.sourceGeneration === Number(generation) &&
                crypto.createHash('sha256').update(prepared.matchId).digest('hex').slice(0, 32) === plan.matchKey,
            'Prepared round metadata differs from the frozen round plan');
            preparedFile = {
                path: path.join(current, `prepared-source-${generation}.json`),
                bytes: Buffer.from(JSON.stringify(prepared), 'utf8')
            };
        }
        // Validate existing immutable files before exposing either publication.
        const hasPlan = assertExistingContent(planPath, planBytes);
        const hasLayout = bytes && assertExistingContent(layoutPath, bytes);
        const hasPrepared = preparedFile && assertExistingContent(preparedFile.path, preparedFile.bytes);
        if (!bytes && readEntry(layoutPath)) {
            throw layoutError('LAYOUT_PUBLICATION_CONFLICT', 'An existing native layout has no matching round plan',
                {file: path.basename(layoutPath)});
        }
        if (!hasPlan) writeImmutable(planPath, planBytes);
        if (bytes && !hasLayout) writeImmutable(layoutPath, bytes);
        if (preparedFile && !hasPrepared) writeImmutable(preparedFile.path, preparedFile.bytes);
        return {generation, planPath, layoutPath: bytes ? layoutPath : null};
    }

    function publishLayout(directory, nativeInput, replay, options) {
        // Reject an unbound path before planning and recheck it immediately before publication.
        assertBoundDirectory(directory, runsRoot);
        const built = buildLayout(nativeInput, replay, options);
        return {...built, ...publishBuiltLayout(directory, built)};
    }

    return {publishLayout, publishBuiltLayout};
}

module.exports = {buildLayout, createPublisher, readPublishedLayout3744, NATIVE_LAYOUT_3744, NATIVE_LAYOUT_3745, ...createPublisher(RUNS_ROOT)};

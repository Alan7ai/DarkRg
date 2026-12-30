'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {buildLayout, createPublisher, publishLayout, readPublishedLayout3744, NATIVE_LAYOUT_3744} = require('./publish.cjs');
const {getCatalog} = require('./catalog.cjs');
const nativeCatalog = require('../../research/evidence/ruins-5x5-20261108/generator/catalog.json');

const LEGACY = {mode: 'legacy'};

function source(match = 'layout-publication-test', generation = 1) {
    const bytes = Buffer.alloc(64 + 608 + 0x9000);
    bytes.writeBigUInt64LE(0x31303533444e444cn, 0);
    bytes.writeBigUInt64LE(123n, 8);
    bytes.writeUInt32LE(bytes.length, 16);
    bytes.writeUInt32LE(3053, 20);
    bytes.writeBigUInt64LE(BigInt(generation), 24);
    crypto.createHash('sha256').update(match).digest().copy(bytes, 48, 0, 16);
    return bytes;
}

function verifyLayoutRows(built, input, format = 'DLAYOUT1') {
    const {out, plan} = built;
    assert.equal(out.length, 256);
    assert.equal(out.subarray(0, 8).toString('ascii'), format);
    assert.equal(out.readBigUInt64LE(8), input.readBigUInt64LE(8));
    assert.equal(out.readBigUInt64LE(16), input.readBigUInt64LE(24));
    assert.deepEqual(out.subarray(24, 40), input.subarray(48, 64));
    assert.equal(out.readBigUInt64LE(40).toString(), plan.seed);
    assert.equal(out.readUInt32LE(48), plan.ruins.modules.length);
    assert.equal(out.readUInt32LE(52), 0);
    const occupied = new Set();
    const moduleIds = new Set();
    const quarterTurns = [[1, 0], [0, -1], [-1, 0], [0, 1]];
    const catalog = new Map(getCatalog('ruins').modules.map(module => [module.moduleId, module]));
    let bosses = 0;
    const colors = {blue: 0, red: 0};
    plan.ruins.modules.forEach((module, index) => {
        const offset = 56 + index * 8;
        const row = out.subarray(offset, offset + 8);
        const asset = nativeCatalog.modules[row[0]];
        const layer = ['A', 'D'][row[4]];
        const actorNumber = row.readUInt16LE(6);
        assert.equal(asset.moduleId, module.moduleId);
        assert.deepEqual(module.anchor, [row[1], row[2]]);
        assert.equal(module.rotation, row[3]);
        assert.equal(module.portal.layer, layer);
        const color = module.portal.color;
        if (format === 'DLAYOUT2') {
            assert.ok(color === 'red' || color === 'blue');
            assert.equal(row[5], color === 'red' ? 2 : 1);
            colors[color]++;
        } else {
            assert.equal(row[5], 0);
        }
        assert.equal(module.portal.actorNumber, actorNumber);
        assert.ok(actorNumber > 0 && asset.portalActorNumbersByLayer[layer].includes(actorNumber));
        assert.ok(!moduleIds.has(module.moduleId));
        moduleIds.add(module.moduleId);
        const template = catalog.get(asset.moduleId);
        bosses += Number(template.boss);
        const [cos, sin] = quarterTurns[row[3]];
        const cells = asset.footprint.map(([x, y]) => [row[1] + cos * x - sin * y, row[2] + sin * x + cos * y]);
        assert.deepEqual(module.cells, cells);
        for (const cell of cells) {
            assert.ok(cell.every(axis => axis >= 0 && axis < 5));
            assert.ok(!occupied.has(cell.join(',')));
            occupied.add(cell.join(','));
            if (template.edgeOnly) assert.ok(cell.some(axis => axis === 0 || axis === 4));
            if (template.cornerOnly) assert.ok(cell.every(axis => axis === 0 || axis === 4));
        }
    });
    assert.equal(occupied.size, 25);
    assert.equal(bosses, 1);
    if (format === 'DLAYOUT2') assert.ok(Math.abs(colors.blue - colors.red) <= 1);
    assert.ok(out.subarray(56 + plan.ruins.modules.length * 8).every(value => value === 0));
}

test('full plans preserve unsupported rooms and report unrepresentable native rows', () => {
    const {out, plan, shapeSha256} = buildLayout(source());
    assert.equal(out, null);
    assert.equal(shapeSha256, null);
    assert.deepEqual(plan.compatibility.poolExcluded, []);
    const unsupported = plan.compatibility.unsupported.find(item => item.code === 'NATIVE_LAYOUT_ROWS');
    assert.ok(unsupported.rows.some(row => row.reasons.includes('NO_AUTHORED_PORTAL')));
    assert.ok(unsupported.rows.every(row => plan.ruins.modules.some(module => module.instanceId === row.instanceId)));
    assert.equal(plan.ruins.seed, plan.seed);
    assert.equal(plan.crypt.seed, plan.seed);
    assert.ok(Object.isFrozen(plan.compatibility.unsupported));
});

test('3744 colors Ruins rows without changing their size or legacy placement', () => {
    for (let index = 0; index < 8; index++) {
        const input = source('3744-color-round-' + index);
        const built = buildLayout(input, undefined, NATIVE_LAYOUT_3744);
        verifyLayoutRows(built, input, 'DLAYOUT2');
        assert.equal(built.plan.compatibility.nativeFormat, 'DLAYOUT2');
        assert.ok(!built.plan.compatibility.unsupported.some(item => item.code === 'NATIVE_PORTAL_COLOR'));

        const original = buildLayout(input, undefined, LEGACY);
        const uncolored = Buffer.from(built.out);
        uncolored.write('DLAYOUT1', 0, 'ascii');
        for (let offset = 61; offset < uncolored.length; offset += 8) uncolored[offset] = 0;
        assert.deepEqual(uncolored, original.out);
        assert.notEqual(built.shapeSha256, original.shapeSha256);
    }
});

test('d58fa2cc exterior drawbridges face outwards except on exact archived replay', () => {
    const input = source();
    input.writeBigUInt64LE(4327165617536679045n, 8);
    Buffer.from('d58fa2cc9d59c300dddacef5f2c22054', 'hex').copy(input, 48);
    const replay = {
        seed: '5313072247516367479',
        shapeSha256: 'ea27413fcce3728748023934708a1ca7d0fb39cde0293f35c4cf631f545d660d',
    };
    const old = buildLayout(input, replay, NATIVE_LAYOUT_3744);
    const camp = old.plan.ruins.modules.find(m => m.moduleId.endsWith('_BanditCamp'));
    assert.deepEqual(camp.world, {location: [6400, 0, 0], yaw: 90});
    assert.equal(old.shapeSha256, replay.shapeSha256);
    const fresh = buildLayout(input, undefined, NATIVE_LAYOUT_3744);
    assert.equal(fresh.plan.seed, replay.seed);
    assert.notEqual(fresh.shapeSha256, replay.shapeSha256);
    verifyLayoutRows(fresh, input, 'DLAYOUT2');
    const bridges = fresh.plan.ruins.modules.filter(m => /_(BanditCamp|Grave)$/.test(m.moduleId));
    assert.ok(bridges.length);
    for (const room of bridges) {
        const [x, y] = room.world.location;
        const [dx, dy] = [[1,0],[0,-1],[-1,0],[0,1]][room.rotation];
        assert.ok(Math.max(Math.abs(x + 2585 * dx), Math.abs(y + 2585 * dy)) > 8000);
    }
    assert.deepEqual(buildLayout(input, {seed: replay.seed, shapeSha256: fresh.shapeSha256},
        NATIVE_LAYOUT_3744).out, fresh.out);
});

test('3744 consumption rejects older format, foreign rounds, invalid colors and nonzero padding', t => {
    const root = fs.realpathSync.native(fs.mkdtempSync(path.join(os.tmpdir(), 'dnd-3744-layout-')));
    t.after(() => fs.rmSync(root, {recursive: true}));
    const directory = path.join(root, 'run');
    fs.mkdirSync(directory);
    const {publishLayout: publish} = createPublisher(root);
    const legacyInput = source('legacy', 1);
    publish(directory, legacyInput, undefined, LEGACY);
    assert.throws(() => readPublishedLayout3744(directory, legacyInput), /does not match/);

    const input = source('colored', 2);
    const publication = publish(directory, input, undefined, NATIVE_LAYOUT_3744);
    assert.deepEqual(readPublishedLayout3744(directory, input), publication.out);
    assert.throws(() => readPublishedLayout3744(directory, source('foreign', 2)), /does not match/);
    const plan = structuredClone(publication.plan);
    const revised = Buffer.from(publication.out);
    const reject = (offset, value) => {
        const current = Buffer.from(revised);
        current[offset] = value;
        plan.compatibility.nativeShapeSha256 = crypto.createHash('sha256').update(current.subarray(40)).digest('hex');
        fs.writeFileSync(publication.layoutPath, current);
        fs.writeFileSync(publication.planPath, JSON.stringify(plan));
        assert.throws(() => readPublishedLayout3744(directory, input), /rows differ/);
    };
    reject(61, 0);
    reject(61, revised[61] === 1 ? 2 : 1);
    assert.equal(publication.plan.ruins.modules.length, 24);
    reject(253, 1);
});

test('legacy catalog is explicitly selected and every emitted row matches the frozen Ruins plan', () => {
    for (let index = 0; index < 32; index++) {
        const input = source('native-round-' + index);
        const built = buildLayout(input, undefined, LEGACY);
        verifyLayoutRows(built, input);
        assert.equal(built.plan.compatibility.poolExcluded.length, 5);
        assert.ok(built.plan.compatibility.unsupported.some(item => item.code === 'NATIVE_PORTAL_COLOR'));
    }
});

test('native catalog rows and portal whitelist match the generated C++ reader', () => {
    const {historicalFile} = require('../../qa/historical-fixtures.cjs');
    const catalogPath = historicalFile('runtime/map-ui-3701-repeat-r2/round-catalog.generated.inc');
    const content = fs.readFileSync(catalogPath, 'utf8');
    const emittedIds = [...content.matchAll(/\{u"(Id_DungeonModule_Ruins_[^"]+)"/g)].map(match => match[1]);
    assert.deepEqual(emittedIds, nativeCatalog.modules.map(module => module.moduleId));
    const cases = [...content.matchAll(/case (\d+): return (.+);/g)];
    assert.equal(cases.length, nativeCatalog.modules.length);
    for (const [, index, expression] of cases) {
        const expected = nativeCatalog.modules[Number(index)].portalActorNumbersByLayer;
        const actual = {A: [], D: []};
        for (const [, layer, numbers] of expression.matchAll(/layer == (\d) && \(([^)]*)\)/g)) {
            actual[['A', 'D'][Number(layer)]] = [...numbers.matchAll(/number == (\d+)/g)].map(match => Number(match[1]));
        }
        for (const layer of ['A', 'D']) {
            assert.deepEqual(actual[layer].sort((a, b) => a - b), [...expected[layer]].sort((a, b) => a - b));
        }
    }
});

test('same match retains both plans across revisions and replay verifies the native shape', () => {
    const began = buildLayout(source('same-round', 2), undefined, LEGACY);
    const replay = {seed: began.plan.seed, shapeSha256: began.shapeSha256};
    const revised = buildLayout(source('same-round', 3), undefined, LEGACY);
    assert.equal(revised.shapeSha256, began.shapeSha256);
    assert.deepEqual(revised.plan.ruins, began.plan.ruins);
    assert.deepEqual(revised.plan.crypt, began.plan.crypt);
    assert.deepEqual(buildLayout(source('same-round', 3), replay, LEGACY), revised);
    assert.throws(() => buildLayout(source('same-round', 3), {...replay, shapeSha256: 'a'.repeat(64)}, LEGACY),
        {code: 'LAYOUT_REPLAY_MISMATCH'});
    assert.notEqual(buildLayout(source('another-round', 4), undefined, LEGACY).plan.seed, replay.seed);
    const bad = source();
    bad.writeUInt32LE(3, 20);
    assert.throws(() => buildLayout(bad), /Invalid native source version/);
});

test('publication is immutable, retryable and restricted to ordinary bound run directories', t => {
    const root = fs.realpathSync.native(fs.mkdtempSync(path.join(os.tmpdir(), 'dnd-layout-test-')));
    t.after(() => fs.rmSync(root, {recursive: true}));
    const current = path.join(root, 'run');
    fs.mkdirSync(current);
    const {publishBuiltLayout, publishLayout: isolated} = createPublisher(root);
    const input = source();
    assert.throws(() => publishLayout(current, input, undefined, LEGACY), /bound run directory/);
    const built = isolated(current, input, undefined, LEGACY);
    assert.equal(path.basename(built.layoutPath), 'layout-source-1.bin');
    assert.equal(path.basename(built.planPath), 'dungeon-plan-1.json');
    assert.deepEqual(fs.readFileSync(built.layoutPath), built.out);
    assert.deepEqual(JSON.parse(fs.readFileSync(built.planPath, 'utf8')), built.plan);
    assert.deepEqual(publishBuiltLayout(current, structuredClone(built)), {
        generation: 1n, planPath: built.planPath, layoutPath: built.layoutPath
    });

    const alias = path.join(root, 'reparse');
    fs.symlinkSync(current, alias, 'junction');
    assert.throws(() => publishBuiltLayout(alias, built), /reparse path/);
    assert.throws(() => publishBuiltLayout(root, built), /bound run directory/);
    const conflicting = buildLayout(source('conflict'), undefined, LEGACY);
    assert.throws(() => publishBuiltLayout(current, conflicting), {code: 'LAYOUT_PUBLICATION_CONFLICT'});
    const newRound = isolated(current, source('layout-publication-test', 2));
    assert.equal(newRound.layoutPath, null);
    assert.ok(fs.existsSync(newRound.planPath));
    assert.ok(!fs.existsSync(path.join(current, 'layout-source-2.bin')));
    assert.deepEqual(fs.readdirSync(current).sort(), [
        'dungeon-plan-1.json', 'dungeon-plan-2.json', 'layout-source-1.bin'
    ]);
});

'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const {spawnSync} = require('node:child_process');
const crypto = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {applyToBackend} = require('./install-backend.cjs');

const root = path.resolve(__dirname, '../..');
const baseline = 'runtime/lower-floor-3743/backend';
const candidate = 'runtime/lower-floor-3744/backend';
const filename = 'src/app/tutorial-live-input.cjs';
const nativeNonce = '123456789';
const accountId = 'fixture-account';
const characterId = 'fixture-character';
const equips = Array.from({length: 6}, (_, index) => ({index: index + 1, type: index < 4 ? 1 : 2}));

function fixture(t) {
    const temporaryRoot = fs.realpathSync.native(os.tmpdir());
    const sandbox = fs.mkdtempSync(path.join(temporaryRoot, 'dnd-3744-layout-'));
    t.after(() => {
        assert.equal(path.dirname(fs.realpathSync.native(sandbox)), temporaryRoot);
        fs.rmSync(sandbox, {recursive: true});
    });
    function copy(from, to = from) {
        const destination = path.join(sandbox, to);
        fs.mkdirSync(path.dirname(destination), {recursive: true});
        fs.cpSync(path.join(root, from), destination, {recursive: true});
    }
    const files = [
        'framework/layout','framework/core','framework/generation',
        'framework/launch/Read-TutorialBackendPublication3744.cjs', 'tools/Read-TutorialBackendPublication3743.cjs',
        'tools/LocalFloorProfile3743.cjs',
        'backend/src/app/tutorial-live-input.cjs',
        'research/evidence/ruins-5x5-20261108/generator/catalog.json',
        'research/evidence/ruins-3x3-20261108/assets/asset-exports.json',
        'research/evidence/lower-floors-3722/stair-placed-ruins.json',
        'research/evidence/map-generation-audit-20261107/Module-assets.json',
        baseline + '/' + filename
    ];
    files.forEach(file => copy(file));
    fs.mkdirSync(path.join(sandbox,'runtime/lower-floor-3744/client-profile/Saved/SaveGames'),{recursive:true});
    for (const tree of ['src', 'config']) copy(baseline + '/' + tree, candidate + '/' + tree);
    const install = require(path.join(sandbox, 'framework/layout/install-backend.cjs')).applyToBackend;
    const installed = install(path.join(sandbox, candidate));
    assert.equal(installed, path.join(sandbox, candidate, filename));
    assert.equal(install(path.join(sandbox, candidate)), installed);
    assert.throws(() => install(path.join(sandbox, baseline)), /3744 backend/);
    assert.deepEqual(fs.readFileSync(path.join(sandbox, baseline, filename)), fs.readFileSync(path.join(root, baseline, filename)));
    const live = require(installed);
    const {TutorialInventoryControl} = require(path.join(sandbox, candidate, 'src/app/tutorial-inventory-control.cjs'));
    const {buildLayout} = require(path.join(sandbox, 'framework/layout/publish.cjs'));
    const reader = path.join(sandbox, 'framework/launch/Read-TutorialBackendPublication3744.cjs');
    return {live, TutorialInventoryControl, buildLayout, bindingFor, reader};
    function bindingFor(runId) {
        const directory = path.join(sandbox, 'runtime/runs', runId);
        fs.mkdirSync(directory, {recursive: true});
        const binding = {version: 1, runId, clientPid: 123, clientStartUtc: '2026-12-12T00:00:00.000Z', nonce: 'b'.repeat(32)};
        return {directory, binding, nativeNonce, layoutInputEnabled: true};
    }
}

function prepared(matchId) {
    return {
        matchId, accountId, characterId, nickname: 'Fixture', classId: 'Id_PlayerCharacter_Fighter',
        gender: 1, level: 1, characterRevision: 1, equipmentRevision: 1, items: [], equips, wire44Hex: '01'
    };
}

function readPublished(directory) {
    const current = fs.readFileSync(path.join(directory, 'native-current-input.bin'));
    return readPublication(directory, current);
}

function readPublication(directory, current) {
    const generation = current.readBigUInt64LE(24);
    const layout = fs.readFileSync(path.join(directory, `layout-source-${generation}.bin`));
    const plan = JSON.parse(fs.readFileSync(path.join(directory, `dungeon-plan-${generation}.json`), 'utf8'));
    const value = JSON.parse(fs.readFileSync(path.join(directory, `prepared-source-${generation}.json`), 'utf8'));
    const match = current.subarray(48, 64);
    const active = require('./slot.cjs').decodeSlot(fs.readFileSync(path.resolve(directory,
        '../../lower-floor-3744/client-profile/Saved/SaveGames/DNDRoundPlan3744.sav')));
    const compiled = JSON.parse(fs.readFileSync(path.join(directory, `scene-plan-${generation}.json`),'utf8'));
    assert.deepEqual(active.slice(0,4),['DND3744.3',match.toString('hex'),String(generation),compiled.sha256]);
    const doors=compiled.floors.crypt.seams.flatMap(s=>s.points);
    assert.equal(active.length,55+doors.length);
    assert.equal(Number(active[54]),doors.length);
    for(const [i,d] of doors.entries()){
        const [first,second,m,n,...loc]=active[55+i].split('|');
        const [a,b]=d.markers.a.builtIn?[d.markers.b,d.markers.a]:[d.markers.a,d.markers.b];
        assert.notEqual(first,second);
        assert.equal(m,a.actorClass+(a.actorNumber===0?'':'_'+(a.actorNumber-1)));
        assert.equal(n,b.builtIn?'-':b.actorClass+(b.actorNumber===0?'':'_'+(b.actorNumber-1)));
        assert.deepEqual(loc.map(Number),a.location);
    }
    assert.equal(layout.length, 256);
    assert.equal(layout.subarray(0, 8).toString('ascii'), 'DLAYOUT2');
    assert.equal(layout.readBigUInt64LE(16), generation);
    assert.deepEqual(layout.subarray(24, 40), match);
    assert.equal(plan.matchKey, match.toString('hex'));
    assert.equal(plan.seed, layout.readBigUInt64LE(40).toString());
    assert.equal(plan.seed, plan.ruins.seed);
    assert.equal(plan.seed, plan.crypt.seed);
    assert.equal(plan.compatibility.mode, 'legacy');
    assert.equal(plan.compatibility.nativeFormat, 'DLAYOUT2');
    assert.equal(plan.ruins.modules.length, layout.readUInt32LE(48));
    assert.deepEqual(plan.ruins.modules.map((_, index) => layout[56 + 8 * index + 5]),
        plan.ruins.modules.map(room => room.portal.color === 'blue' ? 1 : 2));
    assert.equal(plan.ruins.modules.filter(room => room.boss).length, 1);
    assert.equal(plan.crypt.modules.filter(room => room.boss).length, 1);
    assert.equal(plan.generation, Number(generation));
    assert.equal(value.sourceGeneration, Number(generation));
    assert.equal(crypto.createHash('sha256').update(value.matchId).digest('hex').slice(0, 32), plan.matchKey);
    return {plan, value, layout};
}

function mockApplication(binding) {
    let revision = 1;
    let serial = 0;
    const matches = new Map();
    const active = () => [...matches.values()].find(match => match.state === 'prepared');
    const app = {
        generic: {SUCCESS: 1},
        codec: {encode: () => Buffer.from([1])},
        contexts: new Map([['active-channel', {state: 'authenticated', accountId, selectedCharacter: characterId, token: 'fixture-session'}]]),
        store: {
            session: token => token === 'fixture-session' ? accountId : null,
            accountName: () => 'Fixture Account',
            characterLoadout: () => ({
                status: 'ready',
                state: {level: 1, equips},
                character: {items: [], nickname: 'Fixture', class_id: 'Id_PlayerCharacter_Fighter',
                    gender: 1, revision},
                equipmentRevision: revision
            }),
            refreshPreparedMatch: () => active(),
            prepareMatch: () => {
                const id = `fixture-match-${++serial}`;
                const match = {id, state: 'prepared', snapshot: JSON.stringify({inventoryCaptureBinding: binding})};
                matches.set(id, match);
                return match;
            },
            db: {
                prepare(sql) {
                    if (sql.startsWith('SELECT state,snapshot FROM matches WHERE id=')) return {get: id => matches.get(id)};
                    if (sql.startsWith('SELECT * FROM matches WHERE character_id=')) return {get: active};
                    throw new Error('Unexpected fixture query ' + sql);
                }
            }
        }
    };
    return {app, revise: () => revision++, markExtracted: matchId => { matches.get(matchId).state = 'extracted'; }};
}

test('installed 3744 controller publishes first launch, revisions, and real next-round worker output', async t => {
    const {TutorialInventoryControl, bindingFor, reader} = fixture(t);
    const options = bindingFor('controller-rounds');
    const controller = new TutorialInventoryControl({
        ...options, sourceDirectory: options.directory, enabled: true, token: 'f'.repeat(64),
        liveInputEnabled: true, repeatRounds: true, accountId, characterId
    });
    const {app, revise, markExtracted} = mockApplication(controller.binding);
    const owner = {accountId, characterId};
    const currentPath = path.join(options.directory, 'native-current-input.bin');
    const originalRename = fs.renameSync;
    const visibleGenerations = [];
    t.mock.method(fs, 'renameSync', (from, to) => {
        if (to === currentPath) {
            const incoming = fs.readFileSync(from);
            const {plan} = readPublication(options.directory, incoming);
            visibleGenerations.push(plan.generation);
        }
        return originalRename(from, to);
    });

    const first = controller.handle('prepare', owner, app);
    assert.equal(first.sourceGeneration, 1);
    const opened = readPublished(options.directory);
    assert.deepEqual(controller.handle('prepare', owner, app), first);
    revise();
    const secondRevision = controller.handle('prepare', owner, app);
    assert.equal(secondRevision.matchId, first.matchId);
    assert.equal(secondRevision.sourceGeneration, 2);
    assert.equal(readPublished(options.directory).plan.seed, opened.plan.seed);
    assert.deepEqual(readPublished(options.directory).plan.ruins, opened.plan.ruins);
    assert.deepEqual(readPublished(options.directory).plan.crypt, opened.plan.crypt);
    fs.writeFileSync(path.join(options.directory, 'controller-configuration.json'), JSON.stringify({
        layoutInputEnabled: true, binding: controller.binding, nativeNonce
    }));
    const validate = generation => spawnSync(process.execPath, [reader, options.directory, String(generation)], {encoding: 'utf8'});
    const consumed = validate(1);
    assert.equal(consumed.status, 0, consumed.stderr);
    assert.equal(consumed.stdout, '1');
    assert.equal(validate(0).status, 1);

    markExtracted(first.matchId);
    const consumedFile = path.join(options.directory, 'source-consumed.json');
    fs.writeFileSync(consumedFile, JSON.stringify({SourceGeneration: secondRevision.sourceGeneration}), {flag: 'wx'});
    const next = controller.handle('next-round', {...owner, matchId: first.matchId}, app);
    assert.ok(next instanceof Promise);
    assert.equal(controller.handle('next-round', {...owner, matchId: first.matchId}, app), next);
    assert.ok(fs.existsSync(consumedFile));
    const renewed = await next;
    const result = readPublished(options.directory);
    assert.equal(renewed.sourceGeneration, 3);
    assert.notEqual(renewed.matchId, first.matchId);
    assert.notEqual(result.plan.seed, opened.plan.seed);
    assert.ok(!fs.existsSync(consumedFile));
    assert.ok(fs.existsSync(path.join(options.directory, `source-consumed-${first.matchId}.json`)));
    assert.deepEqual(visibleGenerations, [1, 2, 3]);
});

test('wrong worker identity is rejected and a failed native pointer update can retry the same round', async t => {
    const {live, bindingFor} = fixture(t);
    const options = bindingFor('recover');
    const input = new live.TutorialLiveInput(options);
    const mismatched = await input.buildNextRoundLayout(prepared('other-match'));
    assert.throws(() => input.publish(prepared('target-match'), mismatched), /does not match/);
    assert.deepEqual(fs.readdirSync(options.directory), []);
    const pointer = path.join(options.directory, 'native-current-input.bin');
    const originalRename = fs.renameSync;
    let failed = false;
    t.mock.method(fs, 'renameSync', (from, to) => {
        if (to === pointer && !failed) {
            failed = true;
            throw new Error('simulated source pointer write failure');
        }
        return originalRename(from, to);
    });
    const selected = prepared('target-match');
    assert.throws(() => input.publish(selected), /simulated source pointer write failure/);
    assert.equal(input.generation, 0);
    assert.ok(!fs.existsSync(pointer));
    assert.deepEqual(fs.readdirSync(options.directory).sort(), [
        'dungeon-plan-1.json', 'layout-source-1.bin', 'plan-check-1.json', 'prepared-source-1.json', 'scene-plan-1.json'
    ]);
    assert(!fs.existsSync(path.resolve(options.directory,
        '../../lower-floor-3744/client-profile/Saved/SaveGames/DNDRoundPlan3744.sav')));
    assert.equal(input.publish(selected).sourceGeneration, 1);
    assert.equal(readPublished(options.directory).value.matchId, selected.matchId);
});

test('the first round uses a matching replay and disabled layouts preserve the shared entry', t => {
    const {live, buildLayout, bindingFor} = fixture(t);
    const options = bindingFor('replay');
    const value = prepared('replay-match');
    const built = buildLayout(live.record(value, nativeNonce, 1), undefined, {mode: 'legacy', nativeFormat: 'DLAYOUT2'});
    const input = new live.TutorialLiveInput({...options, layoutReplay: {seed: built.plan.seed, shapeSha256: built.shapeSha256}});
    input.publish(value);
    assert.deepEqual(readPublished(options.directory).layout, built.out);
    const plain = bindingFor('without-layout');
    const disabled = new live.TutorialLiveInput({...plain, layoutInputEnabled: false});
    assert.equal(disabled.publish(value).sourceGeneration, 1);
    assert.deepEqual(fs.readdirSync(plain.directory).sort(), ['native-current-input.bin', 'prepared-source-1.json']);
});

test('the installer refuses the wrong destination before touching the checked-out workspace', () => {
    assert.throws(() => applyToBackend(path.join(root, baseline)), /3744 backend/);
});

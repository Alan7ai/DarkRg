'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const test = require('node:test');
const {select} = require('../../framework/server/Archive-Round3745.cjs');
const {encodeSlot} = require('../../framework/layout/slot.cjs');
const {buildDeck, deckEvents, format} = require('../core/plan.cjs');

const gate = 'DNDRoundPlan3744.sav';
const deckFile = format.name + '.sav';
const fault = 'DNDRglHostFault3745.sav';
const digest = 'a'.repeat(64);
const matchId = '66c2a281-953a-42da-9493-d19ecd776a40';
const key = createHash('sha256').update(matchId).digest('hex').slice(0, 32);
const generation = 7;
const identity = {matchKey: key, generation, planDigest: digest};
const skillFile = `DNDFirstFloorSkill3745_${key}.sav`;
const history = `DNDRglHistory3745_${key}.sav`;
const result = `DNDRglResult3745_${key}.sav`;
const deck = buildDeck({seed: 'Roguelike archive fixture', identity});
const deckIdentity = {deckMagic: deck.magic, deckDigest: deck.deckDigest};
const context = {key, generation, digest, start: 100, entered: 500, end: 1200, roundMode: 'rglike', ...deckIdentity};
const room = deck.stages[0].rooms[0].id;
const nonce = deck.stages[0].nonce;
const boot = `1|1|boot||0/0|${nonce}|0`;
const landed = `1|4|landed|${room}|1/10|${nonce}|24`;
const clear = `1|5|earned|${room}|7/10|${nonce}|79`;

const gateRows = (tag = format.mode) => [tag, key, String(generation), digest];
const resultRows = (stage = 1) => ['DND3745.RglResult.1', key, String(generation), digest,
    String(stage), deck.stages[stage - 1].nonce, stage === 15 ? 'cleared' : 'withdrawn', stage % 5 ? 'kills' : 'boss'];

function fixture() {
    const records = new Map();
    const requests = [];
    const warnings = [];
    const put = (name, rows, mtime = 900) => records.set(name, {bytes: encodeSlot(rows), mtime});
    put(gate, gateRows(), 150);
    put(deckFile, deckEvents(deck), 150);
    const collect = (selectedContext = context) => select(selectedContext, name => {
        requests.push(name);
        return records.get(name);
    }, warning => warnings.push(warning)).map(([name]) => name);
    return {records, requests, warnings, put, collect};
}

test('in-progress and death or abandonment rounds preserve history without requiring a success marker', () => {
    const {put, collect, requests, warnings} = fixture();
    put(history, [boot, landed]);
    put('DNDDeath3744.sav', ['Existing native death flow']);
    put('DNDAbandon3745.sav', ['Existing native lobby return flow']);
    assert.deepEqual(collect(), [gate, deckFile, history]);
    assert.deepEqual(requests, [gate, skillFile, deckFile, 'DNDRglGear3745.sav', history, result, fault]);
    assert.deepEqual(warnings, []);
});

test('skill diagnostics are optional, bounded and attached only to the matching round', () => {
    const {put, collect, warnings} = fixture();
    const head = gateRows('DNDSKILL3745.1');
    const body = 'Protection3745=prepared=37';
    put(history, [boot, landed]);
    for (const size of [1, 512]) {
        put(skillFile, [...head, ...Array(size).fill(body)]);
        assert.deepEqual(collect(), [gate, 'skill-trace-3745.sav', deckFile, history]);
    }
    for (const stale of [head, head.with(0, 'wrong'), head.with(1, 'b'.repeat(32)),
            head.with(2, String(generation + 1)), head.with(3, 'b'.repeat(64)), [...head, ...Array(513).fill(body)]]) {
        put(skillFile, stale.length > 4 || stale === head ? stale : [...stale, body]);
        assert.deepEqual(collect(), [gate, deckFile, history]);
    }
    put(skillFile, [...head, body], context.start - 1);
    assert.deepEqual(collect(), [gate, deckFile, history]);
    assert.deepEqual(warnings, []);
});

test('a native gear reservation is archived only with the exact published deck', () => {
    const {put, collect, warnings} = fixture();
    const {Codec} = require('../../runtime/lower-floor-3744/backend/src/protocol/codec.cjs');
    const {loadSchema} = require('../../runtime/lower-floor-3744/backend/src/protocol/schema.cjs');
    const codec = new Codec(loadSchema(path.resolve(__dirname, '../../research/evidence/descriptors')));
    let uid = 9007199254741000n;
    const items = require('../ue_gear/prepare.cjs').prepareGear(deck, codec, () => String(++uid));
    const rows = require('../core/plan.cjs').gearEvents(deck, {...identity,version: format.version,deckDigest:deck.deckDigest,items});
    const file = 'DNDRglGear3745.sav';
    put(file, rows, 151);
    assert.deepEqual(collect(), [gate, deckFile, file]);
    for (const stale of [rows.with(1, 'b'.repeat(32)),rows.with(4,'b'.repeat(64)),rows.slice(0,-1)]) {
        put(file, stale, 151);
        assert.deepEqual(collect(), [gate, deckFile]);
    }
    assert.deepEqual(warnings, []);
});

test('real equipment identifiers and boss loot signals survive archiving only in their assigned rooms', () => {
    const {put, collect, warnings} = fixture();
    const item = deck.stages[0].rewards.find(r => r.kind === 'gear').id;
    assert(item.startsWith('DesignDataItem:Id_Item_'));
    const claim = ['gear', 'in-bag'].map(event => ['1', '6', event + ':' + item, room, '7/10', nonce, 84].join('|'));
    put(history, [boot, landed, clear, ...claim]);
    assert.deepEqual(collect(), [gate, deckFile, history]);
    const boss = deck.stages[4];
    const card = boss.rooms[2];
    const row = (step, phase = 4) => [5, phase, step, card.id, '1/2', boss.nonce, 141].join('|');
    put(history, [row('map-trait:' + card.boon, 2), row('room-request', 3), row('boss-loot:door-condition-restored')]);
    assert.deepEqual(collect(), [gate, deckFile, history]);
    assert.deepEqual(warnings, []);
    for (const bad of [claim[0].replace(item, item + '_unknown'), row('boss-loot:unrecognized'),
            claim[0].replace('gear:' + item, 'boss-loot:hoard-off')]) {
        put(history, [bad]);
        assert.deepEqual(collect(), [gate, deckFile]);
    }
    assert.equal(warnings.length, 3);
});

test('Boss rooms use the fixed assignment and preserve only valid director diagnostics', () => {
    const {put, collect, warnings} = fixture();
    const row = (stage, phase, step) => {
        const plan = deck.stages[stage - 1];
        return [stage, phase, step, plan.rooms[0].id, '0/0', plan.nonce, 141].join('|');
    };
    for (const [stage, band] of [[15, 2023]]) {
        const valid = [
            row(stage - 1, 7, 'retire'),
            row(stage, 2, 'boss-room'), row(stage, 3, 'room-request'), row(stage, 3, 'band:' + band),
            row(stage, 4, 'landed'), row(stage, 4, 'binding-lost'), row(stage, 4, 'binding-restored'),
            row(stage, 9, 'fault:combat:boss-identity-lost'),
        ];
        put(history, valid);
        assert.deepEqual(collect(), [gate, deckFile, history]);
        put(history, valid.with(3, row(stage, 3, 'band:unconfirmed')));
        assert.deepEqual(collect(), [gate, deckFile, history]);
    }
    put(history, [row(5, 5, 'gear-unverified'), row(5, 5, 'continued-with-bag')]);
    assert.deepEqual(collect(), [gate, deckFile, history]);
    assert.deepEqual(warnings, []);
    const bad = [row(1, 2, 'boss-room'), row(5, 3, 'boss-room'), row(15, 2, 'select'), row(5, 2, 'boon:unknown'),
        row(5, 4, 'band:2021'), row(10, 3, 'band:2021'), row(15, 5, 'continued-with-bag'),
        row(5, 3, 'binding-restored'), row(5, 4, 'fault:combat:boss-identity-lost')];
    const fakeRoom = row(5, 2, 'boss-room').split('|').with(3, 'unplanned').join('|');
    for (const invalid of [...bad, fakeRoom]) {
        put(history, [invalid]);
        assert.deepEqual(collect(), [gate, deckFile]);
    }
    for (const invalid of [
        [row(14, 4, 'landed'), row(15, 2, 'boss-room')],
        [row(14, 7, 'retire'), row(15, 3, 'room-request')],
        [row(15, 2, 'boss-room'), row(15, 2, 'boss-room')],
    ]) {
        put(history, invalid);
        assert.deepEqual(collect(), [gate, deckFile]);
        assert.match(warnings.at(-1), /history-boss-entry-order/);
    }
    assert.equal(warnings.length, bad.length + 4);
});

test('archives room traits bound to their tile and equipment claimed from its refreshed slot', () => {
    const {put, collect, warnings} = fixture();
    const stage = deck.stages[0];
    const [picked, failed] = stage.rooms;
    const row = (phase, step, chosen = picked.id, stagePlan = stage) =>
        [stagePlan.index, phase, step, chosen, '7/10', stagePlan.nonce, 84].join('|');
    const failedTrait = row(2, 'map-trait-failed:' + failed.boon, failed.id);
    const mapTrait = row(2, 'map-trait:' + picked.boon);
    const roomFlow = [boot, failedTrait, mapTrait, row(3, 'room-request'),
        row(4, 'landed'), row(5, 'earned')];
    const rerolls = [1, 2, 3].map(ordinal => row(5, 'reroll:' + ordinal));
    const replacement = stage.rerolls[0];
    const ordinal = stage.rerolls.indexOf(replacement);
    const requested = row(6, 'gear:' + replacement.id);
    const confirmed = row(6, 'in-bag:' + replacement.id);
    put(history, [...roomFlow, ...rerolls, requested, confirmed]);
    assert.deepEqual(collect(), [gate, deckFile, history]);
    put(history, [requested, confirmed]);
    assert.deepEqual(collect(), [gate, deckFile, history]);
    assert.deepEqual(warnings, []);

    const boss = deck.stages[4];
    for (const invalid of [
        [row(2, 'map-trait:' + failed.boon)],
        [row(3, 'map-trait:' + picked.boon)],
        [row(2, 'map-trait:unrecognized', boss.rooms[0].id, boss)],
        [row(3, 'room-request'), mapTrait],
        [mapTrait, failedTrait],
        [mapTrait, row(3, 'room-request', failed.id)],
        [...roomFlow.slice(0, -1), rerolls[0]],
        [...roomFlow, ...rerolls, rerolls[0]],
        [...roomFlow, row(5, 'reroll:4')],
        [...roomFlow, requested],
        [...roomFlow, ...rerolls, row(6, 'gear:' + stage.rewards[ordinal].id)],
        [...roomFlow, ...rerolls, confirmed],
        [...roomFlow, ...rerolls, requested, row(5, 'gear-unverified'), requested],
    ]) {
        put(history, invalid);
        assert.deepEqual(collect(), [gate, deckFile]);
    }
});

test('withdrawal and final clear archive only a result with matching encounter history', () => {
    const {put, collect, warnings, records} = fixture();
    put(history, [boot, landed, clear, `1|8|withdrawn|${room}|7/10|${nonce}|82`]);
    put(result, resultRows());
    assert.deepEqual(collect(), [gate, deckFile, history, result]);
    records.delete(history);
    put(result, resultRows(15));
    assert.deepEqual(collect(), [gate, deckFile]);
    assert.match(warnings.at(-1), /Missing published deck or terminal history/);
    const final = deck.stages[14];
    const row = (phase, step) => [15, phase, step, final.rooms[0].id, '1/1', final.nonce, '100'].join('|');
    const battle = [row(4, 'landed'), row(4, 'boss-loot:hoard-off'), row(11, 'victory-loot')];
    const cleared = row(8, 'cleared');
    const scene = row(11, 'boss-loot:final-scene-playing');
    put(history, [...battle, scene, row(11, 'boss-loot:hoard-activated'), cleared]);
    assert.deepEqual(collect(), [gate, deckFile, history, result]);
    for (const invalid of [[...battle, row(4, 'boss-loot:final-scene-playing'), cleared],
                           [...battle, cleared, scene]]) {
        put(history, invalid);
        assert.deepEqual(collect(), [gate, deckFile]);
    }
    put(history, [row(4, 'landed'), row(8, 'cleared')]);
    assert.deepEqual(collect(), [gate, deckFile]);
});

test('optional boss withdrawals bind the planned room and its completion, and earn two extra refreshes', () => {
    for (const stage of [5, 10]) {
        for (const option of [0, 2]) {
            const {put, collect, warnings} = fixture();
            const planned = deck.stages[stage - 1];
            const card = planned.rooms[option];
            const completion = option === 2 ? 'boss' : 'kills';
            const row = (phase, step, counts = option === 2 ? '10/10' : '7/10') =>
                [stage, phase, step, card.id, counts, planned.nonce, '100'].join('|');
            const ready = [row(2, 'map-trait-failed:' + card.boon), row(4, 'landed', '0/10'), row(5, 'earned')];
            const pick = (round) => [row(6, 'gear:' + planned.rerolls[3 * (round - 1)].id),
                row(6, 'in-bag:' + planned.rerolls[3 * (round - 1)].id)];
            const max = 1 + (stage === 10 ? 2 : 0) + (option === 2 ? 2 : 0);
            const rerolls = Array(max).fill(row(5, 'reroll:1'));
            put(history, [...ready, ...rerolls, ...pick(max), row(8, 'withdrawn')]);
            put(result, resultRows(stage).with(7, completion));
            assert.deepEqual(collect(), [gate, deckFile, history, result]);
            assert.deepEqual(warnings, []);
            put(result, resultRows(stage).with(7, completion === 'boss' ? 'kills' : 'boss'));
            assert.deepEqual(collect(), [gate, deckFile, history]);
            assert.match(warnings.at(-1), /selected encounter/);
            put(history, [...ready, ...rerolls, row(5, 'reroll:1'), ...pick(max), row(8, 'withdrawn')]);
            assert.deepEqual(collect(), [gate, deckFile]);
            assert.match(warnings.at(-2), /reroll-duplicate/);
        }
    }
});

test('a merchant visit requires retire, rest and rest-finished before the new stage', () => {
    const {put, collect, warnings} = fixture();
    const row = (stage, phase, step) => {
        const planned = deck.stages[stage - 1];
        return [stage, phase, step, planned.rooms[0].id, '7/10', planned.nonce, '100'].join('|');
    };
    const sequence = [row(3, 7, 'retire'), row(3, 10, 'rest'), row(3, 10, 'rest-finished'), row(4, 2, 'select')];
    put(history, sequence);
    assert.deepEqual(collect(), [gate, deckFile, history]);
    for (const invalid of [sequence.toSpliced(2, 1), sequence.toSpliced(1, 1), sequence.with(1, row(3, 5, 'rest'))]) {
        put(history, invalid);
        assert.deepEqual(collect(), [gate, deckFile]);
    }
    assert.equal(warnings.length, 3);
});

test('rest observations are optional and must match the station, item, nonce, plan and live round', () => {
    const {put, collect, warnings} = fixture();
    const stage = deck.stages[2];
    const row = (phase, name) => ['3',phase,name,stage.rooms[0].id,'7/10',stage.nonce,'100'].join('|');
    put(history, [row(7, 'retire'), row(10, 'rest'), row(10, 'rest-finished')]);
    const visit = 'DNDRglVisit3745_' + key + '_3.sav';
    const stock = 'DNDRglShop3745_' + key + '.sav';
    const request = ['3',stage.nonce,'1',stage.rewards[0].id,'7'];
    const stockRows = [...gateRows('DND3745.RglShop.Stock.1'), ...request, 'ready', 'Id_Item_HeavyBoots_2001'];
    const scan = [...gateRows('DND3745.RglVisit.1'), ...request,
        'fAttempts=1;cursorSeen=1;shelfBound=1;offers=5;merchantReady=1;merchantValid=1;panelSeen=1;panelClosed=0;panelCandidates=1;itemCandidates=5;peakItems=5;',
        'cursor=1','panelOpen=1','panels=1','items=5','scans=2'];
    const core = [gate, deckFile, history];
    assert.deepEqual(collect(), core);
    put(visit, scan);
    put(stock, stockRows);
    assert.deepEqual(collect(), [...core,visit,stock]);
    const receipt = 'DNDRglBoothAck3745_' + key + '.sav';
    const ack = [...gateRows('DND3745.RglBooth.Receipt.1'), '3',stage.nonce,'open',
        '/Game/A.A:PersistentLevel.BP_GoblinSmuggler_C_7','1','bound'];
    put(receipt, ack);
    assert.deepEqual(collect(), [...core,visit,receipt,stock]);
    const picked = '18446744073709551431|Id_Item_HeavyBoots_2001';
    for (const [command, result, ok] of [
        ['pick|v2_WB_BagItem_C_17','item|'+picked,true],
        ['pick|v2_WB_BagItem_C_2147337333','pick-bag',true],
        ['pick|v2_WB_BagItem_C_2147341297','pick-miss',true],
        ['pick|v2_WB_BagItem_C_17','pick-unknown',false],
        ['quote|'+picked,'pick-player',false],
        ['quote|'+picked,'quote|1|12|374500005',true],
        ['deal|'+picked+'|1|12|374500005','sold',true],
        ['deal|'+picked+'|1|12|374500005','unknown',true],
        ['deal|'+picked+'|1|12|374500005','sold|extra',false],
        ['quote|1|Id_Item_../unsafe','missing',false],
    ]) {
        put(receipt,ack.with(6,command).with(9,result));
        assert.deepEqual(collect(),ok?[...core,visit,receipt,stock]:[...core,visit,stock]);
    }
    put(receipt,ack);
    const full = scan.with(9,scan[9].replace('offers=5;', 'offers=165;') +
        'interactTargetSeen=1;playerMerchantSeen=1;npcInteractTagSeen=0;npcCollisionSeen=1;' +
        'playerPrimary=1;merchantPrimary=0;npcEvent=1;merchantTarget=0;merchantHit=1;' +
        'confirmedNpc=1;pageFound=1;boothSent=1;boothBound=1;');
    put(visit,full);
    assert.deepEqual(collect(), [...core,visit,receipt,stock]);
    put(visit,full.with(9,full[9].replace('pageFound=1;', 'pageFound=2;')));
    assert.deepEqual(collect(), [...core,receipt,stock]);
    put(visit,scan);
    put(receipt, ack.with(5, '1'.repeat(32)));
    assert.deepEqual(collect(), [...core,visit,stock]);
    for (const [index,value] of [[1, 'b'.repeat(32)], [2,'9'], [3,'b'.repeat(64)], [4,'6'], [5,'stale'],
        [6,'0'],[7,stage.rewards[1].id],[8,'-1']]) {
        put(visit, scan.with(index,value));
        put(stock, stockRows.with(index,value));
        assert.deepEqual(collect(), core);
    }
    put(visit, scan.with(14,'scans=25'));
    put(stock, [...stockRows,'Id_Item_../bad']);
    assert.deepEqual(collect(), core);
    put(visit, scan, context.entered - 1);
    put(stock, stockRows, context.entered - 1);
    assert.deepEqual(collect(), core);
    assert.deepEqual(warnings, []);
});

test('a pre-admission startup fault archives the gate and any useful boot evidence', () => {
    const {put, collect, requests, records} = fixture();
    put(fault, gateRows(), 175);
    put(history, [boot], 185);
    put(result, resultRows());
    assert.deepEqual(collect({...context, entered: null}), [gate, deckFile, history, fault]);
    assert(!requests.includes(result));
    records.delete(deckFile);
    assert.deepEqual(collect({...context, entered: null}), [gate, fault]);
    put(history, ['0|9|fault:round-or-deck-unbound||0/0||0'], 185);
    assert.deepEqual(collect({...context, entered: null}), [gate, history, fault]);
    put(history, ['0|9|fault:round-or-deck-unbound||0/0||0'], 147);
    assert.deepEqual(collect({...context, entered: null}), [gate, fault]);
});

test('a room-loading fault preserves the native room reason and the preceding planned stages', () => {
    const {put, collect, warnings} = fixture();
    put(history, [boot, landed, `1|9|fault:room:stream-A-request-failed;|${room}|1/10|${nonce}|25`]);
    assert.deepEqual(collect(), [gate, deckFile, history]);
    assert.deepEqual(warnings, []);
});

test('stale and inconsistent evidence cannot cross the round, stage or mode boundary', () => {
    const {put, collect, warnings, requests} = fixture();
    put(history, [boot, landed.replace(nonce, 'b'.repeat(32))]);
    put(result, resultRows(), 499);
    put(fault, gateRows().with(2, '6'));
    assert.deepEqual(collect(), [gate, deckFile]);
    assert.match(warnings[0], /History belongs to another stage/);
    put(history, [boot, landed.replace(room, 'unrelated-room')]);
    put(result, resultRows().with(5, 'b'.repeat(32)));
    assert.deepEqual(collect(), [gate, deckFile]);
    assert.match(warnings[1], /history-room/);
    assert.match(warnings[2], /Result belongs to another stage/);
    put(gate, gateRows('DND3744.3'));
    assert.deepEqual(collect(), []);
    requests.length = 0;
    assert.deepEqual(collect({...context, roundMode: undefined}), [gate]);
    assert(!requests.includes(deckFile) && !requests.includes(history) && !requests.includes(result));
});

test('a damaged published deck does not suppress the independent host fault or allow a terminal result', () => {
    const {put, collect, warnings} = fixture();
    put(deckFile, deckEvents(deck).with(4, 'b'.repeat(64)));
    put(result, resultRows());
    put(fault, gateRows());
    assert.deepEqual(collect(), [gate, fault]);
    assert.match(warnings[0], /Corrupt or incomplete offer list/);
});

test('the real CLI exports only bound diagnostics from a synthetic profile and preserves its first copies', t => {
    const temporary = fs.mkdtempSync(path.join(__dirname, '.archive-fixture-'));
    t.after(() => {
        assert.equal(path.dirname(fs.realpathSync.native(temporary)), fs.realpathSync.native(__dirname));
        fs.rmSync(temporary, {recursive: true, force: true});
    });
    const copy = name => {
        const dest = path.join(temporary, name);
        fs.mkdirSync(path.dirname(dest), {recursive: true});
        fs.copyFileSync(path.resolve(__dirname, '../..', name), dest, fs.constants.COPYFILE_EXCL);
    };
    for (const name of ['framework/server/Archive-Round3745.cjs', 'framework/layout/slot.cjs',
        'rglike/controller/archive-evidence.cjs', 'rglike/core/plan.cjs', 'rglike/core/format.json',
        'rglike/gear_pool/offers.cjs', 'rglike/gear_pool/catalog.cjs', 'rglike/gear_pool/catalog.json',
        'rglike/gear_pool/plan.cjs', 'rglike/gear_pool/consumables.cjs',
        'rglike/gear_pool/rolled_card.cjs', 'rglike/gear_pool/affix_text.cjs',
        'rglike/gear_pool/rolls/index.cjs', 'rglike/gear_pool/rolls/native-rolls.json',
        'rglike/traits/catalog.cjs', 'rglike/traits/barbarian.json', 'rglike/rooms/rooms.json',
        'rglike/ue_exit/read-result.cjs']) copy(name);

    const runId = 'InventoryRoundtrip-20261226-120000000';
    const binding = {runId, clientStartUtc: new Date(Date.now() - 60000).toISOString()};
    const role = {accountId: 'fixture-account', characterId: 'fixture-character', matchId};
    const session = path.join(temporary, 'runtime/runs', runId);
    const round = path.join(session, 'round-' + matchId);
    const profile = path.join(temporary, 'runtime/lower-floor-3744/client-profile/Saved/SaveGames');
    fs.mkdirSync(round, {recursive: true});
    fs.mkdirSync(profile, {recursive: true});
    const json = (dir, name, value) => fs.writeFileSync(path.join(dir, name), JSON.stringify(value));
    const slot = (name, rows) => fs.writeFileSync(path.join(profile, name), encodeSlot(rows));
    json(session, 'prepared-source-7.json', {...role, binding, sourceGeneration: 7, roundMode: 'rglike',
        rglikePlan: {...identity, ...deckIdentity}});
    json(session, 'plan-check-7.json', {matchKey: key, planHash: digest});
    json(round, 'entry-resume-request.json', {...role, capture: {...role, binding, phase: 'entry',
        capturedAt: new Date(Date.now() - 30000).toISOString()}});
    slot(gate, gateRows());
    slot(deckFile, deckEvents(deck));
    const withdrawal = `1|8|withdrawn|${room}|7/10|${nonce}|82`;
    slot(history, [boot, landed, clear, withdrawal]);
    slot(result, resultRows());
    // Even eligible-looking unrelated diagnostic or role data is outside the allowlist.
    slot('DNDCourierSeal3744Visit1.sav', gateRows('DNDSEAL3744.1'));
    fs.writeFileSync(path.join(profile, 'local.sqlite'), 'fixture only');
    const run = () => spawnSync(process.execPath, [path.join(temporary, 'framework/server/Archive-Round3745.cjs'),
        round, '7'], {encoding: 'utf8'});
    const first = run();
    assert.equal(first.status, 0, first.stderr);
    for (const file of [gate, deckFile, history, result]) {
        assert.deepEqual(fs.readFileSync(path.join(round, file)), fs.readFileSync(path.join(profile, file)));
    }
    assert(!fs.existsSync(path.join(round, 'local.sqlite')));
    assert(!fs.existsSync(path.join(round, 'DNDCourierSeal3744Visit1.sav')));
    slot(history, [boot]);
    const second = run();
    assert.equal(second.status, 1, second.stderr);
    assert.match(second.stderr, /terminal history/i);
    assert.deepEqual(fs.readFileSync(path.join(round, history)), encodeSlot([boot, landed, clear, withdrawal]));
});

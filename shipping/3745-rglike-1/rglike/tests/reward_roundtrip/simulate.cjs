'use strict';

const assert = require('node:assert/strict');
const {execFile, spawn} = require('node:child_process');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {promisify} = require('node:util');
const {encodeSlot, decodeSlot} = require('../../../framework/layout/slot.cjs');
const {Codec} = require('../../../runtime/lower-floor-3744/backend/src/protocol/codec.cjs');
const {loadSchema} = require('../../../runtime/lower-floor-3744/backend/src/protocol/schema.cjs');
const {buildDeck, deckEvents, gearEvents, maxRewardWireBytes, readDeck, format} = require('../../core/plan.cjs');
const {templates: consumables} = require('../../gear_pool/consumables.cjs');
const {prepareGear, gearVersion, rewardedStages, cardsPerStage, rewardLootFields} = require('../../ue_gear/prepare.cjs');

const project = path.resolve(__dirname, '../../../../..');
const candidate = path.resolve(__dirname, '../../..');
const gearHeaders = path.resolve(__dirname, '../../ue_gear');
const requestMagic = 'DND3745.RglGear.Request.1';
const receiptMagic = 'DND3745.RglGear.Receipt.1';
const gearMagic = 'DND3745.RglGear.Plan.3';
const stageWidth = format.stage.length + format.slots * format.room.length + cardsPerStage * format.reward.length;
const gearHeaderWidth = 6;
const gearRowWidth = 6;
const wireType = 'DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES';
const outcomes = {insert: 0, full: 1, partial: 2, merge: 3, mergeReject: 4, badMerge: 5, noBeforeFrame: 6, noAfterFrame: 7};
const stackFamilies = ['Bandage', 'HealingPotion', 'ProtectionPotion', 'MagicProtectionPotion'];
let codec;

function itemCodec() {
    return codec ??= new Codec(loadSchema(path.join(candidate, 'research/evidence/descriptors')));
}

function bridgeBody(source) {
    function between(first, last) {
        const start = source.indexOf(first);
        const end = source.indexOf(last, start + first.length);
        assert(start >= 0 && end > start && start === source.lastIndexOf(first),
            `Update fixture source boundaries for ${first}`);
        return source.slice(start, end);
    }

    // Keep the binding, journal, reconciliation and wire format in lockstep
    // with the production bridge. Client-specific adapters never compile here.
    return [
        between('constexpr unsigned StageWidth', 'struct PlatformSlots {'),
        between('struct StageWorkspace {', 'static bool activeSource('),
        between('static inline __attribute__((always_inline)) bool bindDeck(', '} // namespace dnd::rglike::save_bridge3745'),
    ].join('\n');
}

async function compile(directory, {timeout = 0} = {}) {
    const bridge = fs.readFileSync(path.join(gearHeaders, 'LocalSaveBridge3745.hpp'), 'utf8');
    fs.writeFileSync(path.join(directory, 'bridge_body.inc'), bridgeBody(bridge));
    const executable = path.join(directory, 'reward-roundtrip.exe');
    const zig = path.join(project, 'tools/portable/zig-x86_64-windows-0.14.1/zig.exe');
    const env = {...process.env, ZIG_GLOBAL_CACHE_DIR: path.join(directory, 'zig-global'),
        ZIG_LOCAL_CACHE_DIR: path.join(directory, 'zig-local')};
    await promisify(execFile)(zig, ['c++', '-std=c++17', '-Wall', '-Wextra', '-Werror', '-Wno-unused-function',
        '-I', directory, '-I', gearHeaders, '-I', path.join(project, 'runtime'),
        path.join(__dirname, 'fixture.cpp'), '-o', executable], {env, windowsHide: true, timeout});
    return executable;
}

async function runProgram(executable, input) {
    return new Promise((resolve, reject) => {
        const child = spawn(executable, [], {windowsHide: true});
        const output = [];
        const errors = [];
        child.stdout.on('data', chunk => output.push(chunk));
        child.stderr.on('data', chunk => errors.push(chunk));
        child.on('error', reject);
        child.stdin.on('error', error => {
            if (error.code !== 'EPIPE') reject(error);
        });
        child.on('close', code => {
            if (code === 0) resolve(Buffer.concat(output).toString('ascii').trimEnd().split('\n'));
            else reject(new Error(`Reward fixture exited with code ${code}\n${Buffer.concat(errors)}`));
        });
        child.stdin.end(input);
    });
}

function wireRows(gearBuffer) {
    const rows = decodeSlot(gearBuffer);
    const decoded = new Map();
    for (let at = gearHeaderWidth + 5; at < rows.length; at += gearRowWidth) {
        const wire = rows[at];
        if (decoded.has(wire) || wire.length > maxRewardWireBytes * 2 || !/^(?:[0-9a-f]{2})+$/.test(wire)) continue;
        const bytes = Buffer.from(wire, 'hex');
        let message;
        try {
            message = itemCodec().decode(wireType, bytes);
        } catch {
            continue;
        }
        const items = message.characterDataBase?.CharacterItemList;
        if (message.result !== 1 || items?.length !== 1) continue;
        const {itemUniqueId, itemId, inventoryId, itemCount, lootState = 0, tradable = 0, originType = 0} = items[0];
        if (typeof itemUniqueId !== 'bigint' || !/^DesignDataItem:Id_Item_[A-Za-z0-9_]+$/.test(itemId) ||
            !Number.isInteger(inventoryId) || !Number.isInteger(itemCount)) continue;
        decoded.set(wire, [wire, itemUniqueId, itemId, inventoryId, itemCount, lootState, tradable, originType].join(' '));
    }
    return decoded.values();
}

function hex(buffer) {
    return buffer.toString('hex') || '-';
}

function expectedReceipt(request, status) {
    return [receiptMagic, ...decodeSlot(request).slice(1), status];
}

class Scenario {
    commands = [];
    expectations = [];

    start({deckBuffer, gearBuffer, identity}, {clear = true, pawn = 1} = {}) {
        this.layout = [0, 0, 0, 0];
        if (clear) this.commands.push('clear');
        this.commands.push(`run ${identity.matchKey} ${identity.generation} ${pawn} ${hex(deckBuffer)} ${hex(gearBuffer)}`);
        for (const row of wireRows(gearBuffer)) this.commands.push(`wire ${row}`);
    }

    restart() {
        this.layout = [0, 0, 0, 0];
        this.commands.push('restart');
    }

    slot(match, stage, contents) {
        this.commands.push(`slot ${match} ${stage} ${hex(contents)}`);
    }

    equip(uid) {
        this.commands.push(`equip ${uid}`);
    }

    stock(uid, itemId, count) {
        this.commands.push(`stock ${uid} ${itemId} ${count}`);
    }

    save(request, {match, label, result, uid = '0', attempts = 0, outcome = 'insert', sameAs} = {}) {
        const slotMatch = match ?? decodeSlot(request)[1];
        this.commands.push(`save ${slotMatch} ${outcomes[outcome]} ${hex(request)}`);
        const step = {};
        this.expectations.push(line => {
            const [command, ackHex, writes, adds, firedUid] = line.trim().split(' ');
            assert.deepEqual([command, writes, adds, firedUid], ['save', result ? '1' : '0', String(attempts), uid], label);
            if (!result) {
                assert.equal(ackHex, '-', label);
                return;
            }
            step.receipt = Buffer.from(ackHex, 'hex');
            assert.deepEqual(decodeSlot(step.receipt), expectedReceipt(request, result), label);
            if (sameAs) assert(step.receipt.equals(sameAs.receipt), label);
        });
        return step;
    }

    floor(request, {label, match, bound = true, accepted = false, sameAs} = {}) {
        const rows = decodeSlot(request);
        this.commands.push(`floor ${match ?? rows[1]} ${Number(bound)} ${hex(request)}`);
        const stage = Number(rows[4]);
        if (accepted) this.layout = [stage, Number(rows[6]), Number(stage > 5), Number(stage > 10)];
        const expected = this.layout;
        const step = {};
        this.expectations.push(line => {
            const [command, ackHex, writes, ...flags] = line.trim().split(' ');
            assert.deepEqual([command, writes, ...flags.map(Number)],
                ['floor', accepted ? '1' : '0', ...expected], label);
            if (!accepted) {
                assert.equal(ackHex, '-', label);
                return;
            }
            step.receipt = Buffer.from(ackHex, 'hex');
            assert.deepEqual(decodeSlot(step.receipt),
                ['DND3745.RglFloor.Receipt.1', ...rows.slice(1), String(2021 + Math.floor((stage - 1) / 5))], label);
            if (sameAs) assert(step.receipt.equals(sameAs.receipt), label);
        });
        return step;
    }

    dump(expected) {
        this.counts(new Map([...expected].map(([uid, inventory]) => [uid, [Number(inventory), 1]])));
    }

    counts(expected) {
        this.commands.push('dump');
        this.expectations.push(line => {
            const [command, count, ...rows] = line.trim().split(' ');
            assert.equal(command, 'dump');
            assert.equal(Number(count), expected.size, 'Inventory quantity');
            assert.deepEqual(new Map(rows.map(row => {
                const [uid, inventory, itemCount] = row.split(':');
                return [uid, [Number(inventory), Number(itemCount)]];
            })), expected, 'Exact inventory identities, placement and counts');
        });
    }

    async run(executable) {
        const results = await runProgram(executable, this.commands.join('\n') + '\n');
        assert.equal(results.length, this.expectations.length, 'Fixture did not finish every observation');
        for (const [index, verify] of this.expectations.entries()) verify(results[index]);
    }
}

function gearRowOffset(stage, card) {
    return gearHeaderWidth + ((stage - 1) * cardsPerStage + card - 1) * gearRowWidth;
}

function gearUid(gearRows, stage, card) {
    return gearRows[gearRowOffset(stage, card) + 3];
}

function requestWith(buffer, index, value) {
    const rows = decodeSlot(buffer);
    rows[index] = value;
    return encodeSlot(rows);
}

function chooseCard(buffer, gearRows, stage, card, requestId) {
    const fields = decodeSlot(buffer);
    const row = gearRowOffset(stage, card);
    fields[6] = String(card);
    fields[7] = gearRows[row + 4];
    fields[8] = String(requestId);
    return encodeSlot(fields);
}

function boundaryCases(script, run, requests, gearRows) {
    const first = requests[0];
    const {stage, card, uid} = first;
    const fresh = requestWith(first.buffer, 8, '41');
    const newer = requestWith(first.buffer, 8, '42');
    const otherCard = card <= 3 ? card + 3 : card - 3;
    const sameNumberOtherCard = chooseCard(fresh, gearRows, stage, otherCard, 41);
    const changed = chooseCard(fresh, gearRows, stage, otherCard, 42);
    const changedUid = gearUid(gearRows, stage, otherCard);
    const {matchKey, generation, planDigest} = run.identity;

    script.start(run);
    const wrongMatch = `${matchKey[0] === '1' ? '2' : '1'}${matchKey.slice(1)}`;
    const nextGeneration = generation === Number.MAX_SAFE_INTEGER ? generation - 1 : generation + 1;
    const wrongDigest = differentDigest(planDigest);
    const fields = decodeSlot(fresh);
    const otherStage = stage === 1 ? 2 : 1;
    const currentRow = gearRowOffset(stage, card);
    const otherRow = gearRowOffset(otherStage, cardsPerStage);
    const rejects = [
        ['foreign request slot', fresh, wrongMatch],
        ['foreign request match', requestWith(fresh, 1, wrongMatch), matchKey],
        ['truncated request', fresh.subarray(0, -1), matchKey],
        ['wrong magic', requestWith(fresh, 0, receiptMagic)],
        ['wrong generation', requestWith(fresh, 2, String(nextGeneration))],
        ['wrong plan digest', requestWith(fresh, 3, wrongDigest)],
        ['terminal stage', requestWith(fresh, 4, '15')],
        ['wrong nonce', requestWith(fresh, 5, gearRows[otherRow + 1])],
        ['wrong card for item', requestWith(fresh, 6, String(otherCard))],
        ['card zero', requestWith(fresh, 6, '0')],
        ['card above maximum', requestWith(fresh, 6, String(cardsPerStage + 1))],
        ['wrong resource', requestWith(fresh, 7, 'DesignDataItem:Id_Item_TestWrongResource')],
        ['invalid request number', requestWith(fresh, 8, '0')],
    ];
    for (const [label, buffer, match] of rejects) script.save(buffer, {label, match});
    script.dump(new Map());

    const wireItem = itemCodec().decode(wireType, Buffer.from(gearRows[currentRow + 5], 'hex'));
    for (const [label, mutate] of [
        ['obsolete gear header version', rows => { rows[0] = 'DND3745.RglGear.Plan.2'; }],
        ['wrong gear header count', rows => { rows[5] = String(rewardedStages * cardsPerStage - 1); }],
        ['wrong gear header deck digest', rows => { rows[4] = differentDigest(rows[4]); }],
        ['wrong gear generation', rows => { rows[2] = String(nextGeneration); }],
        ['wrong stage nonce elsewhere in publication', rows => { rows[otherRow + 1] = fields[5]; }],
        ['wrong reward ID elsewhere in publication', rows => { rows[otherRow + 4] = 'DesignDataItem:Id_Item_TestWrongResource'; }],
        ['duplicate reservation elsewhere in publication', rows => { rows[otherRow + 3] = uid; }],
        ['wire decodes to a different reserved UID', rows => { rows[currentRow + 5] = rows[otherRow + 5]; }],
        ['wire decodes to a different reserved resource', rows => {
            const wrong = structuredClone(wireItem);
            wrong.characterDataBase.CharacterItemList[0].itemId = 'DesignDataItem:Id_Item_TestWrongResource';
            rows[currentRow + 5] = itemCodec().encode(wireType, wrong).toString('hex');
        }],
        ['wire item quantity differs from one', rows => {
            const wrong = structuredClone(wireItem);
            wrong.characterDataBase.CharacterItemList[0].itemCount = 2;
            rows[currentRow + 5] = itemCodec().encode(wireType, wrong).toString('hex');
        }],
    ]) {
        const rows = [...gearRows];
        mutate(rows);
        script.start({...run, gearBuffer: encodeSlot(rows)});
        script.save(fresh, {label});
        script.dump(new Map());
    }

    script.start(run);
    const retry = script.save(fresh, {label: 'full backpack', outcome: 'full', attempts: 1, result: 'retry'});
    script.dump(new Map());
    script.save(fresh, {label: 'same request remains retry', result: 'retry', sameAs: retry});
    script.save(sameNumberOtherCard, {label: 'same request number cannot change card after retry'});
    const grant = script.save(changed, {label: 'new request can change card after retry', attempts: 1,
        uid: changedUid, result: 'granted'});
    script.save(changed, {label: 'granted replacement replays exact receipt', result: 'granted', sameAs: grant});
    script.save(fresh, {label: 'old retry ignored after completed newer request'});
    script.save(requestWith(fresh, 8, '43'), {label: 'another card cannot grant after success', result: 'blocked'});
    script.dump(new Map([[changedUid, '2']]));

    script.start(run);
    script.save(fresh, {label: 'same-card retry starts from full backpack', outcome: 'full', attempts: 1, result: 'retry'});
    script.save(newer, {label: 'new request may retry the same card', attempts: 1, uid, result: 'granted'});
    script.dump(new Map([[uid, '2']]));

    script.start(run);
    script.save(fresh, {label: 'uncertain native result with item already equipped', outcome: 'partial', attempts: 1,
        uid, result: 'blocked'});
    script.slot(matchKey, 0, encodeSlot(expectedReceipt(fresh, 'retry')));
    script.save(changed, {label: 'blocked native result cannot change card', result: 'blocked'});
    script.save(fresh, {label: 'replay with item already equipped', result: 'granted'});
    script.dump(new Map([[uid, '3']]));

    script.start(run);
    script.slot(matchKey, stage, encodeSlot(expectedReceipt(fresh, 'pending')));
    script.save(changed, {label: 'pending journal cannot change card', result: 'blocked'});
    script.save(fresh, {label: 'pending original cannot insert again when item is absent', result: 'blocked'});
    script.dump(new Map());

    script.start(run);
    script.slot(matchKey, stage, encodeSlot(expectedReceipt(fresh, 'pending')));
    script.slot(matchKey, 0, encodeSlot(expectedReceipt(sameNumberOtherCard, 'retry')));
    script.save(changed, {label: 'retry ACK for a different card cannot bypass pending', result: 'blocked'});
    script.slot(matchKey, 0, encodeSlot(expectedReceipt(fresh, 'retry')));
    script.save(changed, {label: 'pending journal with a matching definite retry allows another card', attempts: 1,
        uid: changedUid, result: 'granted'});
    script.dump(new Map([[changedUid, '2']]));

    if (requests.length > 1) {
        const second = requestWith(requests[1].buffer, 8, '41');
        script.start(run);
        script.save(fresh, {label: 'prior stage granted', attempts: 1, uid, result: 'granted'});
        script.slot(matchKey, requests[1].stage, encodeSlot(expectedReceipt(second, 'pending')));
        script.save(second, {label: 'prior stage ACK cannot resolve pending journal with same request number', result: 'blocked'});
        script.dump(new Map([[uid, '2']]));
    }

    script.start(run);
    script.save(fresh, {label: 'old round granted', attempts: 1, uid, result: 'granted'});
    const identity = {matchKey: wrongMatch, generation: nextGeneration, planDigest: wrongDigest};
    const next = buildDeck({seed: '3745-reward-roundtrip-next', identity});
    const used = new Set();
    for (let at = gearHeaderWidth + 3; at < gearRows.length; at += gearRowWidth) used.add(gearRows[at]);
    let reserved = 9190000000000000000n;
    const items = prepareGear(next, itemCodec(), () => {
        do { reserved++; } while (used.has(String(reserved)));
        return String(reserved);
    });
    const nextGear = gearEvents(next, {...identity, version: gearVersion, deckDigest: next.deckDigest, items});
    script.start({identity, deckBuffer: encodeSlot(deckEvents(next)), gearBuffer: encodeSlot(nextGear)}, {clear: false, pawn: 2});
    const {stageNonce, card: newCard, itemId, uid: newUid} = items[0];
    const nextRequest = encodeSlot([requestMagic, wrongMatch, String(nextGeneration), wrongDigest, '1', stageNonce,
        String(newCard), itemId, '41']);
    script.save(fresh, {label: 'old request after switching match and generation'});
    script.save(requestWith(nextRequest, 2, String(generation)), {label: 'correct new match with stale generation'});
    script.save(nextRequest, {label: 'new round can grant independently', attempts: 1, uid: newUid, result: 'granted'});
    script.dump(new Map([[newUid, '2']]));
}

function differentDigest(value) {
    return `${value[0] === '1' ? '2' : '1'}${value.slice(1)}`;
}

function exerciseFloors(script, run, floors) {
    if (!floors.length) return [];
    const {matchKey, generation, planDigest, deckDigest, stages} = run.identity;
    const first = floors[0];
    const foreign = differentDigest(matchKey);
    for (const [label, field, value] of [
        ['foreign save type', 0, requestMagic], ['foreign match', 1, foreign],
        ['different generation', 2, String(generation + 1)], ['wrong plan', 3, differentDigest(planDigest)],
        ['zero stage', 4, '0'], ['stage 16', 4, '16'], ['other stage', 5, stages[1].nonce],
        ['option zero', 6, '0'], ['room not offered', 7, 'foreign'], ['different deck', 8, differentDigest(deckDigest)],
    ]) script.floor(requestWith(first, field, value), {label});
    script.floor(first, {label:'wrong floor slot', match:foreign});
    script.floor(first, {label:'ordinary route', bound:false});
    const replies = floors.map((request, index) => {
        const n = index + 1;
        const row = decodeSlot(request);
        const stage = stages[index];
        const option = Number(row[6]);
        assert.deepEqual(row, ['DND3745.RglFloor.Request.1', matchKey, String(generation), planDigest,
            String(n), stage.nonce, String(option), stage.rooms[option-1].id, deckDigest]);
        const other = option === 1 ? 2 : 1;
        script.floor(requestWith(request, 6, String(other)), {label:`stage ${n} inconsistent room`});
        const original = script.floor(request, {label:`stage ${n} first admission`, accepted:true});
        script.floor(request, {label:`stage ${n} replay`, accepted:true, sameAs:original});
        if (index) script.floor(floors[index-1], {label:`stage ${n} rejects late callback`});
        if (stage.rooms.length > 1) {
            const swapped = requestWith(requestWith(request, 6, String(other)), 7, stage.rooms[other-1].id);
            script.floor(swapped, {label:`stage ${n} already committed`});
        }
        return original;
    });
    if (floors.length === format.stages) {
        const finalStage = format.header.length + (format.stages - 1) * stageWidth;
        const secondRoom = finalStage + format.stage.length + format.room.length;
        const malformed = requestWith(run.deckBuffer, secondRoom, 'unexpected-second-final-room');
        script.start({...run, deckBuffer: malformed});
        script.floor(floors.at(-1), {label:'terminal boss must have exactly one room'});
    }
    const previousDeck = requestWith(run.deckBuffer, 0, 'DNDRGL3745.2');
    script.start({...run, deckBuffer: previousDeck});
    script.floor(first, {label: 'obsolete floor deck header'});
    script.start(run);
    script.floor(first, {label:'new layout can start on group one', accepted:true});
    return replies;
}

async function simulate({deckBuffer, gearBuffer, requests, equippedStages = [], floorRequests = []}) {
    assert(Buffer.isBuffer(deckBuffer) && Buffer.isBuffer(gearBuffer), 'Expected deck and gear GVAS Buffers');
    assert(Array.isArray(requests) && requests.length >= 1 && requests.length <= 14 && requests.every(Buffer.isBuffer),
        'Expected 1–14 stage-ordered reward request GVAS Buffers');
    assert(Array.isArray(equippedStages), 'Expected a list of stages to equip');
    assert(Array.isArray(floorRequests) && floorRequests.length <= 15 && floorRequests.every(Buffer.isBuffer));
    const deckRows = decodeSlot(deckBuffer);
    assert.equal(deckRows.length, format.header.length + format.stages * stageWidth, 'Expected 15 serialized stages');
    const identity = readDeck(deckRows);
    const gearRows = decodeSlot(gearBuffer);
    assert.equal(gearRows[0], gearMagic, 'Expected a v3 reward reservation');
    assert.equal(gearRows.length, gearHeaderWidth + rewardedStages * cardsPerStage * gearRowWidth,
        'Expected 252 serialized reward offers');
    const run = {deckBuffer, gearBuffer, identity};
    let previousStage = 0;
    const inputs = requests.map(buffer => {
        const fields = decodeSlot(buffer);
        const stage = Number(fields[4]);
        const card = Number(fields[6]);
        assert.equal(fields.length, 9);
        assert.equal(fields[0], requestMagic);
        assert(Number.isInteger(stage) && stage > previousStage && stage <= rewardedStages,
            'Expected strictly increasing request stages');
        assert(Number.isInteger(card) && card >= 1 && card <= cardsPerStage, 'Expected a reward option from 1 to 18');
        previousStage = stage;
        return {buffer, stage, card, requestId: Number(fields[8]), uid: gearUid(gearRows, stage, card)};
    });
    const equipped = new Set(equippedStages);
    assert([...equipped].every(stage => inputs.some(input => input.stage === stage)), 'Equipped stages must have a request');

    const script = new Scenario();
    const inventory = new Map();
    script.start(run);
    const originals = [];
    for (const {buffer, stage, requestId, uid} of inputs) {
        const original = script.save(buffer, {label: `Stage ${stage} first insert`, result: 'granted', attempts: 1, uid});
        originals.push(original);
        if (equipped.has(stage)) script.equip(uid);
        inventory.set(uid, equipped.has(stage) ? '3' : '2');
        script.save(buffer, {label: `Stage ${stage} duplicate`, result: 'granted', sameAs: original});
        if (requestId < 0x7fffffff) {
            const reissue = requestWith(buffer, 8, String(requestId + 1));
            script.save(reissue, {label: `Stage ${stage} reissued with a new request number`, result: 'granted'});
        }
    }
    script.dump(inventory);
    const floorSteps = exerciseFloors(script, run, floorRequests);
    boundaryCases(script, run, inputs, gearRows);

    await runScenario(script);
    const uids = inputs.map(input => input.uid);
    return {receipts: originals.map(step => step.receipt), uids, inventoryIds: uids.map(uid => Number(inventory.get(uid))),
        ...(floorSteps.length ? {floorReceipts:floorSteps.map(step=>step.receipt)} : {})};
}

async function runScenario(script) {
    const temp = fs.mkdtempDisposableSync(path.join(os.tmpdir(), 'rgl-reward-roundtrip-'));
    try {
        await script.run(await compile(temp.path));
    } finally {
        temp.remove();
    }
}

function stackPublication(deckBuffer, gearBuffer, identity, itemId) {
    const deckRows = decodeSlot(deckBuffer);
    const gearRows = decodeSlot(gearBuffer);
    const stage = 1;
    const card = 1;
    const row = gearRowOffset(stage, card);
    const uid = gearRows[row + 3];
    // Inject a legacy consumable into a synthetic native packet to exercise
    // the retained stacking safeguards below the current equipment-only planner.
    const legacy = readDeck(deckRows);
    const template = consumables.find(({card: templateCard}) => templateCard.id === itemId);
    const replacement = consumables.find(({family, tier}) => family !== template.family && tier === template.tier);
    legacy.stages[stage - 1].rewards[0] = template.card;
    legacy.stages[stage - 1].rerolls[0] = replacement.card;
    gearRows[4] = deckRows[4] = createHash('sha256').update(JSON.stringify(legacy.stages)).digest('hex');
    for (const [option, offer] of [[card, template.card], [card + format.slots, replacement.card]]) {
        const firstReward = format.header.length + (stage - 1) * stageWidth + format.stage.length +
            format.slots * format.room.length;
        const offsetInDeck = firstReward + (option - 1) * format.reward.length;
        deckRows.splice(offsetInDeck, format.reward.length, ...format.reward.map(field => offer[field]));
        const offset = gearRowOffset(stage, option);
        gearRows[offset + 4] = offer.id;
        gearRows[offset + 5] = itemCodec().encode(wireType, {result: 1, characterDataBase: {CharacterItemList: [
            {itemUniqueId: gearRows[offset + 3], itemId: offer.id, inventoryId: 2, itemCount: 1, slotId: 0,
                ...rewardLootFields},
        ]}}).toString('hex');
    }
    const request = encodeSlot([requestMagic, identity.matchKey, String(identity.generation), identity.planDigest,
        String(stage), gearRows[row + 1], String(card), itemId, '41']);
    const alternative = 2;
    return {run: {deckBuffer: encodeSlot(deckRows), gearBuffer: encodeSlot(gearRows), identity},
        request, otherCard: chooseCard(request, gearRows, stage, alternative, 42),
        otherUid: gearUid(gearRows, stage, alternative), uid};
}

async function verifyStacking({deckBuffer, gearBuffer}) {
    const identity = readDeck(decodeSlot(deckBuffer));
    const script = new Scenario();
    const sameTemplateUid = '9000000000000000001';
    const otherTemplateUid = '9000000000000000002';
    for (const family of stackFamilies) {
        for (const tier of [2, 3, 4, 5, 6]) {
            const itemId = `DesignDataItem:Id_Item_${family}_${tier}001`;
            const otherItemId = `DesignDataItem:Id_Item_${family}_${tier === 6 ? 2 : tier + 1}001`;
            const {run, request, otherCard, uid} = stackPublication(deckBuffer, gearBuffer, identity, itemId);
            const label = `${family} tier ${tier}`;

            script.start(run);
            script.stock(otherTemplateUid, otherItemId, 2);
            const single = script.save(request, {label: `${label} new backpack slot`, attempts: 1, uid, result: 'granted'});
            script.save(request, {label: `${label} insertion replay`, result: 'granted', sameAs: single});
            script.counts(new Map([[otherTemplateUid, [2, 2]], [uid, [2, 1]]]));

            script.start(run);
            script.stock(sameTemplateUid, itemId, 2);
            script.stock(otherTemplateUid, otherItemId, 2);
            const merged = script.save(request, {label: `${label} merges exactly one`, outcome: 'merge', attempts: 1,
                uid: sameTemplateUid, result: 'granted'});
            script.slot(identity.matchKey, 0, Buffer.alloc(0));
            script.save(request, {label: `${label} merge replay`, result: 'granted', sameAs: merged});
            script.save(otherCard, {label: `${label} another option after merge`, result: 'blocked'});
            script.counts(new Map([[sameTemplateUid, [2, 3]], [otherTemplateUid, [2, 2]]]));
        }
    }

    const itemId = 'DesignDataItem:Id_Item_Bandage_2001';
    const {run, request, otherCard, otherUid, uid} = stackPublication(deckBuffer, gearBuffer, identity, itemId);
    script.start(run);
    script.stock(sameTemplateUid, itemId, 3);
    script.save(request, {label: 'full stack and no available slot is a definite retry', outcome: 'merge', attempts: 1,
        result: 'retry'});
    script.counts(new Map([[sameTemplateUid, [2, 3]]]));
    script.save(otherCard, {label: 'definite stack retry can change to a different choice', attempts: 1,
        uid: otherUid, result: 'granted'});
    script.counts(new Map([[sameTemplateUid, [2, 3]], [otherUid, [2, 1]]]));

    script.start(run);
    script.stock(uid, itemId, 1);
    script.save(request, {label: 'reserved UID already present is not evidence of insertion'});
    script.counts(new Map([[uid, [2, 1]]]));

    for (const [label, outcome, expectedInventory, attempts, firedUid, first, replay] of [
        ['false result despite a one-item merge', 'mergeReject', [[sameTemplateUid, [2, 2]]], 1, sameTemplateUid,
            'granted', 'granted'],
        ['success with an oversized merge', 'badMerge', [[sameTemplateUid, [2, 3]]], 1, sameTemplateUid,
            'blocked', 'blocked'],
        ['missing before snapshot', 'noBeforeFrame', [[sameTemplateUid, [2, 1]]], 0, '0', 'blocked', 'blocked'],
        ['missing after snapshot', 'noAfterFrame', [[sameTemplateUid, [2, 1]], [uid, [2, 1]]], 1, uid,
            'blocked', 'granted'],
    ]) {
        script.start(run);
        script.stock(sameTemplateUid, itemId, 1);
        script.save(request, {label, outcome, attempts, uid: firedUid, result: first});
        script.save(otherCard, {label: `${label} cannot change choice`, result: 'blocked'});
        script.save(request, {label: `${label} replay requires an exact receipt or reserved UID`, result: replay});
        script.counts(new Map(expectedInventory));
    }
    await runScenario(script);
}

module.exports = {simulate, verifyStacking, Scenario, runScenario, itemCodec, compileScenario: compile};

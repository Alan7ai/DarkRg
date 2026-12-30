'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {isDeepStrictEqual} = require('node:util');
const {decodeSlot} = require('../../../framework/layout/slot.cjs');
const {format, gearEvents, readDeck} = require('../../core/plan.cjs');
const {directorStepError} = require('../../controller/archive-evidence.cjs');
const {readRolledCard} = require('../../gear_pool/rolled_card.cjs');
const {Codec} = require('../../../runtime/lower-floor-3744/backend/src/protocol/codec.cjs');
const {loadSchema} = require('../../../runtime/lower-floor-3744/backend/src/protocol/schema.cjs');

const wireType = 'DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES';
const propertyFields = ['primaryPropertyArray', 'secondaryPropertyArray'];
const statuses = ['verified', 'mismatch', 'missing', 'ambiguous', 'unverified', 'legacy'];
const maxFileSize = 8 * 1024 * 1024;
const uint64Max = (1n << 64n) - 1n;
const itemId = /^(?:DesignDataItem|ItemData):Id_Item_[\w.-]{1,120}$/;
const canonical = id => id.replace(/^ItemData:/, 'DesignDataItem:');
let protocol;

function readEvidence(directory, filename) {
    const file = path.join(directory, filename);
    const stat = fs.lstatSync(file, {throwIfNoEntry: false});
    if (!stat) return null;
    assert(stat.isFile() && stat.size > 0 && stat.size <= maxFileSize, 'Invalid evidence file size or type');
    const bytes = fs.readFileSync(file);
    const after = fs.lstatSync(file);
    assert(after.isFile() && stat.size === bytes.length && stat.size === after.size &&
        stat.ino === after.ino && stat.dev === after.dev && stat.mtimeMs === after.mtimeMs,
    'Evidence file changed during reading');
    return bytes;
}

function historyClaims(rows, deck) {
    assert(rows.length > 0 && rows.length <= 507, 'Invalid history length');
    const byStage = new Map();
    let previousTime = 0;
    for (const [index, text] of rows.entries()) {
        const [stage, phase, event, room, combat, nonce, time, ...extra] = text.split('|');
        assert(!extra.length && /^(?:[1-9]|1[0-5])$/.test(stage) && /^(?:[1-9]|10|11)$/.test(phase) &&
            /^\d{1,10}\/\d{1,10}$/.test(combat) && /^\d{1,10}$/.test(time) && Number(time) >= previousTime,
        'Malformed transition at history row ' + (index + 1));
        const encounter = deck.stages[Number(stage) - 1];
        assert.equal(nonce, encounter.nonce, 'History does not belong to the selected plan');
        previousTime = Number(time);
        if (event !== 'in-bag' && !event.startsWith('in-bag:')) continue;
        assert(!directorStepError(event, Number(phase), room, encounter, deck.magic !== format.magic),
            'Invalid in-bag transition at history row ' + (index + 1));
        const reward = {stage: Number(stage), itemId: event.slice('in-bag:'.length), historyRow: index + 1};
        const claims = byStage.get(reward.stage) ?? [];
        claims.push(reward);
        byStage.set(reward.stage, claims);
    }
    return byStage;
}

function reservationRows(rows, deck) {
    const [magic, matchKey, generation, planDigest, deckDigest, count] = rows;
    assert.equal(magic, 'DND3745.RglGear.Plan.' + format.version, 'Unknown gear reservation version');
    assert.equal(rows.length, 6 + (format.stages - 1) * format.slots * format.rewardBanks * 6,
        'Incomplete gear reservation');
    const items = [];
    for (let i = 6; i < rows.length; i += 6) {
        const [stage, stageNonce, card, uid, itemId, wire44Hex] = rows.slice(i, i + 6);
        items.push({stage: Number(stage), stageNonce, card: Number(card), uid, itemId, wire44Hex});
    }
    const reconstructed = gearEvents(deck, {version: format.version, matchKey, generation: Number(generation),
        planDigest, deckDigest, items});
    assert(isDeepStrictEqual(rows, reconstructed) && Number(count) === items.length,
        'Gear reservation differs from the selected plan');
    protocol ??= new Codec(loadSchema(path.resolve(__dirname, '../../../research/evidence/descriptors')));
    return new Map(items.map(row => {
        const message = protocol.decode(wireType, Buffer.from(row.wire44Hex, 'hex'));
        const wire = message.characterDataBase?.CharacterItemList;
        assert(message.result === 1 && wire?.length === 1 && String(wire[0].itemUniqueId) === row.uid &&
            wire[0].itemId === row.itemId && wire[0].inventoryId === 2 && wire[0].itemCount === 1,
        'Reserved native item differs from its stage, option or UID');
        return [row.stage + ':' + row.card, {...row, wire: wire[0]}];
    }));
}

function nativeInventory(snapshot, identity) {
    assert(snapshot?.phase === 'final' && snapshot.complete === true && snapshot.nativeStatus === 100 &&
        snapshot.nativeSequence === 2 && snapshot.status === 'complete_owned_native_snapshot' &&
        Array.isArray(snapshot.items) && snapshot.items.length <= 73, 'Complete native terminal snapshot required');
    for (const [key, value] of Object.entries(identity)) {
        if (Object.hasOwn(snapshot, key)) assert.equal(snapshot[key], value, 'Terminal snapshot belongs to another plan');
    }
    assert(!Object.hasOwn(snapshot, 'sourceGeneration') || snapshot.sourceGeneration === identity.generation,
        'Terminal snapshot belongs to another plan generation');
    let bag = 0;
    const ids = new Map(), templates = new Map(), slots = new Set();
    for (const {id, slot, payload} of snapshot.items) {
        assert(typeof id === 'string' && /^[1-9]\d{0,19}$/.test(id) && BigInt(id) <= uint64Max &&
            id === payload?.itemUniqueId && itemId.test(payload.itemId) && Number.isInteger(payload.itemCount) &&
            payload.itemCount > 0, 'Invalid terminal inventory identity');
        const {inventoryId, slotId} = payload;
        assert(Number.isInteger(slotId) && (inventoryId === 2 ? slotId >= 0 && slotId < 50 && slot === -1 - slotId :
            inventoryId === 3 && slotId >= 1 && slotId <= 23 && slot === slotId) && !slots.has(slot),
        'Invalid or duplicate terminal inventory slot');
        slots.add(slot);
        if (inventoryId === 2) ++bag;
        const template = canonical(payload.itemId);
        const copies = ids.get(id) ?? [];
        copies.push(payload);
        ids.set(id, copies);
        const named = templates.get(template) ?? [];
        named.push(id);
        templates.set(template, named);
    }
    assert(bag === snapshot.bagCount && snapshot.items.length - bag === snapshot.equipCount,
        'Incomplete native terminal inventory coverage');
    return {ids, templates};
}

function properties(item, {wire = false} = {}) {
    return Object.fromEntries(propertyFields.map(field => {
        const rows = wire ? item[field] ?? [] : item[field];
        assert(Array.isArray(rows) && rows.length <= 128, 'Missing or invalid ' + field);
        const observations = rows.map(row => {
            assert(typeof row?.propertyTypeId === 'string' && row.propertyTypeId.length > 0 &&
                Number.isSafeInteger(row.propertyValue), 'Invalid stat readback in ' + field);
            return {propertyTypeId: row.propertyTypeId, propertyValue: row.propertyValue};
        });
        observations.sort((a, b) => a.propertyTypeId.localeCompare(b.propertyTypeId) || a.propertyValue - b.propertyValue);
        return [field, observations];
    }));
}

function auditClaim(claim, claims, deck, inventory, reservations, sources) {
    const result = (status, reason, extra) => ({...claim, status, reason, ...extra});
    if (claims.length !== 1) return result('ambiguous', 'multiple-in-bag-markers-for-stage');
    const stage = deck.stages[claim.stage - 1];
    const matches = [...stage.rewards, ...stage.rerolls].map((card, index) => ({card, option: index + 1}))
        .filter(({card}) => card.id === claim.itemId);
    if (matches.length > 1) return result('ambiguous', 'multiple-cards-for-template');
    if (matches.length === 0) return result('unverified', 'no-card-for-in-bag-marker');
    const [{card, option}] = matches;
    const reserved = reservations?.get(claim.stage + ':' + option);
    const evidence = {option, ...(reserved && {uid: reserved.uid})};
    if (!card.build.startsWith('R1:')) return result('legacy', 'card-has-no-recorded-r1-stats', evidence);
    let expected;
    try {
        expected = properties(readRolledCard(card));
        if (reserved) assert.deepEqual(properties(reserved.wire, {wire: true}), expected);
    } catch {
        return result('unverified', 'invalid-card-stats-or-conflicting-reserved-wire', evidence);
    }
    if (!inventory) return result('unverified', 'terminal-inventory-unavailable', evidence);
    if (sources.gear === 'invalid') return result('unverified', 'gear-reservation-invalid', evidence);
    if (!reserved) {
        const candidates = inventory.templates.get(claim.itemId) ?? [];
        if (candidates.length > 1) return result('ambiguous', 'multiple-terminal-template-candidates', {...evidence, candidates});
        if (candidates.length === 0) return result('missing', 'template-not-in-terminal-inventory', evidence);
        return result('unverified', 'reserved-uid-unavailable', {...evidence, candidates});
    }
    const items = inventory.ids.get(reserved.uid) ?? [];
    if (items.length > 1) return result('ambiguous', 'duplicate-reserved-uid-in-terminal-inventory', evidence);
    if (items.length === 0) return result('missing', 'reserved-uid-not-in-terminal-inventory', evidence);
    const [item] = items;
    if (canonical(item.itemId) !== card.id || item.itemCount !== 1) {
        return result('mismatch', 'reserved-uid-template-or-count-differs', {
            ...evidence, observedItemId: item.itemId, observedItemCount: item.itemCount,
        });
    }
    let observed;
    try {
        observed = properties(item);
    } catch {
        return result('unverified', 'terminal-item-stats-incomplete', evidence);
    }
    const differences = propertyFields.filter(field => !isDeepStrictEqual(observed[field], expected[field]));
    return differences.length ? result('mismatch', 'r1-stats-differ', {...evidence, differences, expected, observed}) :
        result('verified', 'reserved-uid-and-r1-stats-match', {...evidence, observed});
}

function auditArchive(input) {
    const directory = path.resolve(input);
    assert(fs.statSync(directory).isDirectory(), 'Expected an archive directory');
    const sources = {deck: 'unverified', history: 'unverified', final: 'unverified', gear: 'unverified'};
    const report = {version: 1, identity: null, sources, issues: [], rewards: [],
        totals: Object.fromEntries(statuses.map(status => [status, 0]))};
    const audit = (source, file, parse) => {
        try {
            const bytes = readEvidence(directory, file);
            if (bytes === null) {
                sources[source] = 'missing';
                return null;
            }
            const value = parse(bytes);
            sources[source] = 'verified';
            return value;
        } catch (error) {
            sources[source] = 'invalid';
            report.issues.push({source, reason: error.message});
            return null;
        }
    };
    const deck = audit('deck', format.name + '.sav', bytes => readDeck(decodeSlot(bytes)));
    if (!deck) return report;
    const {matchKey, generation, planDigest, deckDigest} = deck;
    report.identity = {matchKey, generation, planDigest, deckDigest};
    const claims = audit('history', 'DNDRglHistory3745_' + matchKey + '.sav',
        bytes => historyClaims(decodeSlot(bytes), deck));
    const inventory = audit('final', 'final-native.json',
        bytes => nativeInventory(JSON.parse(bytes.toString('utf8').replace(/^\uFEFF/, '')), report.identity));
    const reservations = audit('gear', 'DNDRglGear3745.sav', bytes => reservationRows(decodeSlot(bytes), deck));
    for (const stageClaims of claims?.values() ?? []) {
        for (const claim of stageClaims) {
            const reward = auditClaim(claim, stageClaims, deck, inventory, reservations, sources);
            report.rewards.push(reward);
            ++report.totals[reward.status];
        }
    }
    return report;
}

if (require.main === module) {
    try {
        assert.equal(process.argv.length, 3, 'Usage: node audit.cjs <one Roguelike archive directory>');
        const report = auditArchive(process.argv[2]);
        process.stdout.write(JSON.stringify(report, null, 2) + '\n');
        if (report.issues.length || report.totals.mismatch || report.sources.deck !== 'verified' ||
            report.sources.history !== 'verified' || report.sources.final !== 'verified') process.exitCode = 1;
    } catch (error) {
        console.error(error.message);
        process.exitCode = 1;
    }
}

module.exports = {auditArchive};

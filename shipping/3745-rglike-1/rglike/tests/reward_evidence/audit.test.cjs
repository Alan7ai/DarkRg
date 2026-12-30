'use strict';

const assert = require('node:assert/strict');
const {spawnSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {test} = require('node:test');
const {encodeSlot} = require('../../../framework/layout/slot.cjs');
const {Codec} = require('../../../runtime/lower-floor-3744/backend/src/protocol/codec.cjs');
const {loadSchema} = require('../../../runtime/lower-floor-3744/backend/src/protocol/schema.cjs');
const {buildDeck, deckEvents, format, gearEvents} = require('../../core/plan.cjs');
const {readRolledCard} = require('../../gear_pool/rolled_card.cjs');
const {prepareGear} = require('../../ue_gear/prepare.cjs');
const {auditArchive} = require('./audit.cjs');

const match = {matchKey: '1'.repeat(32), generation: 4, planDigest: '2'.repeat(64)};
const deck = buildDeck({seed: 'terminal reward evidence', identity: match});
const [stage] = deck.stages;
const card = stage.rerolls[3];
const option = format.slots + 4;
const properties = readRolledCard(card);
const codec = new Codec(loadSchema(path.resolve(__dirname, '../../../research/evidence/descriptors')));
let uidCounter = 9007199254741000n;
const items = prepareGear(deck, codec, () => String(++uidCounter));
const gear = gearEvents(deck, {version: format.version, ...match, deckDigest: deck.deckDigest, items});
const uid = items[option - 1].uid;
const otherUid = '30010001';
const deckName = format.name + '.sav';
const gearName = 'DNDRglGear3745.sav';
const finalName = 'final-native.json';
const historyName = 'DNDRglHistory3745_' + match.matchKey + '.sav';
const history = [`1|6|in-bag:${card.id}|${stage.rooms[0].id}|7/10|${stage.nonce}|30`];

function terminalItem(id, slotId = 8, inventoryId = 2) {
    return {id, slot: inventoryId === 2 ? -1 - slotId : slotId,
        payload: {itemId: card.id.replace('DesignDataItem:', 'ItemData:'), inventoryId, slotId,
            itemCount: 1, itemUniqueId: id, ...structuredClone(properties)}};
}

function fixture(t, {withGear = true} = {}) {
    const root = fs.realpathSync.native(__dirname);
    const directory = fs.mkdtempSync(path.join(root, '.reward-evidence-'));
    t.after(() => {
        const resolved = fs.realpathSync.native(directory);
        assert.equal(path.dirname(resolved), root);
        assert(path.basename(resolved).startsWith('.reward-evidence-'));
        fs.rmSync(resolved, {recursive: true});
    });
    const write = (name, contents) => fs.writeFileSync(path.join(directory, name), contents);
    const put = (name, rows) => write(name, encodeSlot(rows));
    const capture = (items, extra = {}) => {
        const bagCount = items.filter(item => item.payload.inventoryId === 2).length;
        write(finalName, JSON.stringify({phase: 'final', status: 'complete_owned_native_snapshot', complete: true,
            nativeStatus: 100, nativeSequence: 2, bagCount, equipCount: items.length - bagCount, items, ...extra}));
    };
    put(deckName, deckEvents(deck));
    put(historyName, history);
    if (withGear) put(gearName, gear);
    return {capture, put, report: () => auditArchive(directory), directory};
}

test('binds the exact rerolled card and its reserved UID even when a same-template item is in the bag', t => {
    const archive = fixture(t);
    const equipped = terminalItem(uid, 10, 3);
    equipped.payload.primaryPropertyArray.reverse();
    const other = terminalItem(otherUid);
    other.payload.primaryPropertyArray[0].propertyValue += 1;
    archive.capture([other, equipped]);
    const report = archive.report();
    assert.deepEqual(Object.values(report.sources), ['verified', 'verified', 'verified', 'verified']);
    const [reward] = report.rewards;
    assert.equal(reward.uid, uid);
    assert.equal(reward.option, option);
    assert.equal(reward.historyRow, 1);
    assert.equal(reward.status, 'verified');
    const cli = spawnSync(process.execPath, [path.join(__dirname, 'audit.cjs'), archive.directory], {encoding: 'utf8'});
    assert.equal(cli.status, 0, cli.stderr);
    assert.deepEqual(JSON.parse(cli.stdout), report);
});

test('reports true UID absence without using an identical-looking item as a replacement', t => {
    const archive = fixture(t);
    archive.capture([terminalItem(otherUid)]);
    const [reward] = archive.report().rewards;
    assert.equal(reward.uid, uid);
    assert.equal(reward.status, 'missing');
    assert.equal(reward.reason, 'reserved-uid-not-in-terminal-inventory');
});

test('reports differing numbers and incomplete native arrays separately', t => {
    const archive = fixture(t);
    const item = terminalItem(uid);
    ++item.payload.primaryPropertyArray[0].propertyValue;
    item.payload.secondaryPropertyArray.push({propertyTypeId: 'DesignDataItemPropertyType:Id_ItemPropertyType_Effect_Luck',
        propertyValue: 15});
    archive.capture([item]);
    const [mismatch] = archive.report().rewards;
    assert.equal(mismatch.status, 'mismatch');
    assert.deepEqual(mismatch.differences, ['primaryPropertyArray', 'secondaryPropertyArray']);
    delete item.payload.secondaryPropertyArray;
    archive.capture([item]);
    assert.equal(archive.report().rewards[0].status, 'unverified');
});

test('without reservations a unique template is unverified, multiple candidates are ambiguous, and zero are missing', t => {
    const archive = fixture(t, {withGear: false});
    archive.capture([terminalItem(otherUid)]);
    assert.deepEqual(archive.report().rewards[0].candidates, [otherUid]);
    assert.equal(archive.report().rewards[0].status, 'unverified');
    archive.capture([terminalItem(uid), terminalItem(otherUid, 18)]);
    assert.equal(archive.report().rewards[0].status, 'ambiguous');
    archive.capture([]);
    const [missing] = archive.report().rewards;
    assert.equal(missing.status, 'missing');
    assert.equal(missing.reason, 'template-not-in-terminal-inventory');
});

test('rejects foreign reservations, forged UID-to-wire mappings, and wrong-round history', t => {
    const archive = fixture(t);
    archive.capture([terminalItem(uid)]);
    const foreign = [...gear];
    foreign[2] = '5';
    archive.put(gearName, foreign);
    assert.equal(archive.report().sources.gear, 'invalid');
    assert.equal(archive.report().rewards[0].status, 'unverified');
    const forged = [...gear];
    forged[6 + (option - 1) * 6 + 3] = '9007199254741888';
    archive.put(gearName, forged);
    assert.equal(archive.report().sources.gear, 'invalid');
    archive.put(historyName, [history[0].replace(stage.nonce, 'f'.repeat(32))]);
    assert.equal(archive.report().sources.history, 'invalid');
    assert.deepEqual(archive.report().rewards, []);
});

test('marks repeated in-bag claims or repeated native UIDs ambiguous', t => {
    const archive = fixture(t);
    archive.capture([terminalItem(uid)]);
    archive.put(historyName, [...history, ...history]);
    assert.deepEqual(archive.report().rewards.map(row => row.status), ['ambiguous', 'ambiguous']);
    archive.put(historyName, history);
    archive.capture([terminalItem(uid), terminalItem(uid, 18)]);
    assert.equal(archive.report().rewards[0].reason, 'duplicate-reserved-uid-in-terminal-inventory');
});

test('keeps legacy cards and incomplete or foreign snapshots distinct', t => {
    const archive = fixture(t);
    archive.capture([terminalItem(uid)], {complete: false});
    assert.equal(archive.report().sources.final, 'invalid');
    assert.equal(archive.report().rewards[0].status, 'unverified');
    archive.capture([terminalItem(uid)], {matchKey: 'e'.repeat(32)});
    assert.equal(archive.report().sources.final, 'invalid');
    const oldDeck = structuredClone(deck);
    oldDeck.stages[0].rerolls[3].build = 'legacy-build-hint';
    oldDeck.deckDigest = createHash('sha256').update(JSON.stringify(oldDeck.stages)).digest('hex');
    archive.put(deckName, deckEvents(oldDeck));
    assert.equal(archive.report().rewards[0].status, 'legacy');
});

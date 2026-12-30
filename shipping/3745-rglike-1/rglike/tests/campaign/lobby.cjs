'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {fixture, fundCourier} = require('../journey/lobby.cjs');
const {starterIds} = require('../journey/starter.cjs');
const watcher = require('../role_cycle/terminal-body.cjs');
const {summarizeArchive} = require('../history/summarize.cjs');
const {format} = require('../../core/plan.cjs');
const {decodeSlot} = require('../../../framework/layout/slot.cjs');
const {select} = require('../../../framework/server/Archive-Round3745.cjs');
const {fromSlot: readDeath} = require('../../../framework/server/Read-Death3744.cjs');
const {readSettlement} = require('../../controller/Read-RglikeSettlement3745.cjs');
const {readLiveTerminalHistory} = require('../../controller/archive-evidence.cjs');
const {readRglResult, resultSlotName} = require('../../ue_exit/read-result.cjs');

const mainSlot = 'DNDRoundPlan3744.sav';
const deckSlot = `${format.name}.sav`;
const gearSlot = 'DNDRglGear3745.sav';
const deathSlot = 'DNDDeath3744.sav';
const campaign = [
    {outcome: 'withdrawn', stage: 5, rewards: 4},
    {outcome: 'death', stage: 2, rewards: 2},
    {outcome: 'cleared', stage: 15, rewards: 14},
];
const canonical = itemId => itemId?.replace(/^ItemData:/, 'DesignDataItem:');
const itemAmount = item => item.payload.itemCount;
const withoutDisplaySlot = parcel => ({...parcel, itemInfo: {...parcel.itemInfo, slotId: null}});
const writeOnce = (directory, name, value) => fs.writeFileSync(path.join(directory, name), value, {flag: 'wx'});
const writeJson = (directory, name, value) => writeOnce(directory, name, JSON.stringify(value));

function relocate(item, inventoryId, slotId, rules) {
    return {...item, slot: rules.storageKey(inventoryId, slotId), payload: {...item.payload, inventoryId, slotId}};
}

function heldInventory(f, round, inventory, expected) {
    const rules = f.fromBackend('store/inventory-rules.cjs');
    const reservations = new Map(round.gear.map(row => [row.uid, row]));
    const supplies = new Map(round.prepared.items.map(row => [row.id, row]));
    const observed = new Map();
    const stages = new Set();
    for (const {uid, itemId, count, inventoryId, slotId} of inventory) {
        assert(typeof uid === 'string' && /^[1-9]\d{0,19}$/.test(uid) && !observed.has(uid), 'Invalid or duplicate inventory UID');
        assert(Number.isSafeInteger(count) && count > 0 && [2, 3].includes(inventoryId) &&
            Number.isSafeInteger(slotId) && slotId >= 0, 'Invalid C++ inventory observation');
        observed.set(uid, null);
        const supply = supplies.get(uid);
        if (supply) {
            assert.equal(canonical(itemId), supply.payload.itemId, 'Starter template changed');
            assert(count <= itemAmount(supply), 'Starter count exceeds the reserved quantity');
            continue;
        }
        const reserved = reservations.get(uid);
        assert(reserved && reserved.stage <= expected.stage, `Unknown reward reservation ${uid}`);
        assert.equal(canonical(itemId), reserved.itemId, `Reward template differs for ${uid}`);
        assert(!stages.has(reserved.stage), `Stage ${reserved.stage} granted multiple choices`);
        stages.add(reserved.stage);
        const message = f.app.codec.decode('DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES', Buffer.from(reserved.wire44Hex, 'hex'));
        const [payload] = message.characterDataBase.CharacterItemList;
        assert.equal(String(payload.itemUniqueId), uid);
        assert.equal(payload.itemId, reserved.itemId);
        const shape = rules.shape(payload.itemId);
        assert(count <= shape.maxCount, 'Observed reward count exceeds its native limit');
        observed.set(uid, {id: uid, payload: {...payload, itemUniqueId: uid, itemCount: count}, shape, mockEquipped: inventoryId === 3,
            rewardStage: reserved.stage});
    }
    const rewards = [...observed.values()].filter(Boolean).sort((a, b) => a.rewardStage - b.rewardStage);
    assert.equal(rewards.length, expected.rewards, 'Unexpected number of granted reward identities');
    assert.deepEqual(rewards.map(item => item.rewardStage), Array.from({length: expected.rewards}, (_, i) => i + 1));

    // Place one of the largest rewards on the floor before a successful exit.
    // The C++ fixture's slots only establish item presence, so choose legal
    // actual equipment and backpack positions for the remaining rewards.
    const area = item => item.shape.width * item.shape.height;
    const candidates = [...rewards].sort((a, b) => area(b) - area(a) || b.shape.height - a.shape.height);
    const discarded = expected.outcome === 'death' ? [] : [candidates.shift().id];
    const held = [...round.prepared.items];
    const deferred = [];
    const overflow = [];
    const role = f.current();
    const place = (item, inventoryId, slots) => {
        const {id, payload} = item;
        for (const slotId of slots) {
            const candidate = relocate({id, payload}, inventoryId, slotId, rules);
            try { rules.observedArenaLocation({...role, items: held}, candidate, inventoryId, slotId); }
            catch (error) {
                if (error.code !== 'INVENTORY_MOVE_REJECTED') throw error;
                continue;
            }
            held.push(candidate);
            return true;
        }
        return false;
    };
    const equip = Array.from({length: 23}, (_, i) => i + 1);
    // Prefer the C++ equipped items before using a free slot for other gear.
    candidates.sort((a, b) => Number(b.mockEquipped) - Number(a.mockEquipped));
    for (const item of candidates) {
        if (itemAmount(item) !== 1 || !place(item, 3, equip)) deferred.push(item);
    }
    const backpack = Array.from({length: rules.BAG_WIDTH * rules.BAG_HEIGHT}, (_, i) => i);
    for (const item of deferred.sort((a, b) => area(b) - area(a))) {
        if (!place(item, 2, backpack)) overflow.push(item.id);
    }
    assert(held.length > supplies.size, 'Campaign should hold a reward at the terminal');
    return {held, rewards: rewards.length, discarded, overflow};
}

function archiveRound(f, round, historyName, resultName, hasDeath) {
    const context = {key: round.identity.matchKey, generation: round.identity.generation, digest: round.identity.planDigest,
        roundMode: 'rglike', start: 0, entered: Date.parse(round.entry.capture.capturedAt), end: Date.now()};
    const chosen = select(context, name => {
        const file = path.join(f.saveDirectory, name);
        const stats = fs.statSync(file, {throwIfNoEntry: false});
        return stats ? {bytes: fs.readFileSync(file), mtime: stats.mtimeMs} : null;
    }, message => assert.fail(message));
    const names = [mainSlot, deckSlot, 'DNDRglGear3745.sav', historyName];
    if (resultName) {
        names.push(resultName,'DNDRglExitAck3745.sav');
        const result = decodeSlot(fs.readFileSync(path.join(f.saveDirectory,resultName)));
        const ack = decodeSlot(fs.readFileSync(path.join(f.saveDirectory,'DNDRglExitAck3745.sav')));
        assert.deepEqual(ack,['DND3745.RglExit.Accept.1',...result.slice(1)]);
    }
    assert.deepEqual(chosen.map(([name]) => name), names);
    for (const [name, item] of chosen) {
        assert.deepEqual(fs.readFileSync(path.join(round.directory, name)), item.bytes,
            'Controller archive must contain the original UE bytes for '+name);
    }
    if (hasDeath) {
        const death = JSON.parse(fs.readFileSync(path.join(round.directory, 'death-native.json'), 'utf8'));
        assert.deepEqual(Buffer.from(death.content, 'base64'), fs.readFileSync(path.join(f.saveDirectory, deathSlot)));
        names.push('death-native.json');
    }
    const report = summarizeArchive(round.directory);
    assert.deepEqual(report.anomalies.filter(item => item.severity === 'error'), []);
    assert.equal(report.reachedStage, round.expected.stage);
    assert.equal(report.slots.history, 'verified');
    assert.equal(report.exit.intent, hasDeath ? 'unknown' : round.expected.outcome);
    return {names, reachedStage: report.reachedStage, exit: report.exit, lastWaiting: report.lastWaiting,
        coverage: report.coverage, anomalies: report.anomalies};
}

async function openLobby(t) {
    const f = await fixture(t, 'Barbarian', {source: 'staged', archivable:true});
    const walletId = fundCourier(f);
    watcher.prepare(f.folder);
    writeJson(f.directory, 'controller-configuration.json', {
        version:3032, binding:f.binding, followSelection:true, repeatRounds:true,
    });
    const {accountId, characterId} = f.owner;
    const matches = () => f.store.db.prepare('SELECT * FROM matches WHERE character_id=?').all(characterId);
    const returnedItems = () => [...f.current().items, ...f.store.storageItems(accountId, characterId)];
    const manifest = () => f.store.expressList(accountId, characterId);
    const itemMap = matchId => f.store.db.prepare(`SELECT native_item_id AS oldId, persistent_item_id AS lobbyId
        FROM match_item_identities WHERE match_id=? ORDER BY native_item_id`).all(matchId);
    const startingCharacter = f.current();
    const loadout = () => f.store.characterLoadout(accountId, characterId);
    const startingLoadout = loadout();
    const startingItems = returnedItems();
    const startingPackages = manifest();
    const rounds = [];
    const delivered = new Map();
    const starters = new Set();
    const reservedIds = new Set();
    let active = null;
    let finalReport;

    async function begin() {
        assert(!active && !finalReport && rounds.length < campaign.length, 'No new campaign round is expected');
        assert.equal(f.selectArena().result, f.app.generic.SUCCESS);
        const generation = await f.click();
        assert.equal(generation, rounds.length + 1, f.trace());
        const prepared = f.read(`prepared-source-${generation}.json`);
        const plan = f.read(`dungeon-plan-${generation}.json`);
        const planCheck = f.read(`plan-check-${generation}.json`);
        const {matchId} = prepared;
        const deck = f.readDeck();
        const identity = {matchKey: deck.matchKey, generation, planDigest: deck.planDigest,
            deckMagic: deck.magic, deckDigest: deck.deckDigest};
        assert.equal(prepared.roundMode, 'rglike');
        assert.deepEqual(prepared.rglikePlan, identity);
        assert.equal(deck.generation, generation);
        const initialIds = starterIds(prepared);
        for (const id of initialIds) {
            assert(!starters.has(id) && !reservedIds.has(id));
            starters.add(id);
        }
        const {gear} = JSON.parse(matches().find(row => row.id === matchId).snapshot).rglike;
        for (const {uid} of gear.items) {
            assert(!reservedIds.has(uid) && !starters.has(uid), 'A prior round item identity was reused');
            reservedIds.add(uid);
        }
        const [mainBuffer, deckBuffer, gearBuffer] = [mainSlot, deckSlot, gearSlot]
            .map(name => fs.readFileSync(path.join(f.saveDirectory, name)));
        assert.deepEqual(decodeSlot(mainBuffer).slice(0, 4), [format.mode, identity.matchKey, String(generation), identity.planDigest]);
        const consumption = {Binding: f.binding, SourceGeneration: generation,
            Source: {generation, status: 100, characterRevision: prepared.characterRevision,
                equipmentRevision: prepared.equipmentRevision}, Fixture: 'synthetic-native-consumption'};
        writeJson(f.directory, 'source-consumed.json', consumption);
        const entry = {...f.owner, matchId, capture: f.capture(matchId, prepared.items)};
        const receipt = f.handle('entry', matchId, entry);
        assert.equal(receipt.state, 'entered');
        const directory = path.join(f.directory, `round-${matchId}`);
        fs.mkdirSync(directory);
        writeJson(directory, 'entry-request.json', entry);
        writeJson(directory, 'entry-receipt.json', receipt);
        active = {expected: campaign[rounds.length], prepared, plan, planCheck, entry, initialIds, gear: gear.items,
            identity, matchId, directory, consumption, packages: manifest()};
        assert.deepEqual(f.current(), startingCharacter);
        assert.deepEqual(loadout(), startingLoadout);
        assert.deepEqual(returnedItems(), startingItems);
        return {deck, identity, mainBuffer, deckBuffer, gearBuffer};
    }

    async function settle({outcome, stage, historyBuffer, resultBuffer, deathBuffer, inventory, acceptPortal}) {
        const round = active;
        assert(round, 'Campaign round is not open');
        const {expected, identity, matchId, directory, initialIds, packages} = round;
        assert.deepEqual({outcome, stage}, {outcome: expected.outcome, stage: expected.stage});
        if (acceptPortal) assert(typeof acceptPortal === 'function' && outcome!=='death');
        assert(Buffer.isBuffer(historyBuffer));
        assert(Array.isArray(inventory));
        const died = outcome === 'death';
        assert(died ? Buffer.isBuffer(deathBuffer) && resultBuffer == null : Buffer.isBuffer(resultBuffer) && deathBuffer == null);
        const packed = heldInventory(f, round, inventory, expected);
        const historyName = `DNDRglHistory3745_${identity.matchKey}.sav`;
        const resultName = died ? null : resultSlotName(identity.matchKey);
        writeOnce(f.saveDirectory, historyName, historyBuffer);
        let expectedRequest, operation;
        let snapshot = {status:'not_captured', complete:false, nativeSequence:0, nativeStatus:0,
            escapeObservation:{status:'edge_not_observed'}};
        if (died) {
            writeOnce(f.saveDirectory, deathSlot, deathBuffer);
            const request = readDeath(deathBuffer, round.prepared, round.plan, round.planCheck);
            assert(request, 'Death evidence does not match the active campaign round');
            expectedRequest = request;
            operation = 'death';
        } else {
            writeOnce(f.saveDirectory, resultName, resultBuffer);
            const capture = f.capture(matchId, packed.held, outcome === 'cleared' ? 'rglike-cleared' : 'final', 2);
            const edge = {phase: 'final', complete: true, nativeStatus: 100, nativeSequence: 2,
                capturedAt: capture.capturedAt, pawn: 'fixture-synthetic-native-pawn', fixture: 'synthetic-native-acceptance',
                escapeObservation: {status: 'native_edge_returned', accepted: 1, completed: 1, calls: 1,
                    finalStatus: 100, accountMatches: 1, pawn: 'fixture-synthetic-native-pawn'}};
            const read = expectedResult => readRglResult(f.saveDirectory, expectedResult, decodeSlot);
            assert.throws(() => readSettlement(round.prepared, round.entry, {...edge, complete: false}, read), /inventory required/);
            const final = readSettlement(round.prepared, round.entry, edge, read,
                (expected, terminal) => readLiveTerminalHistory(f.saveDirectory, expected, terminal, decodeSlot));
            assert(final, 'Missing native result evidence');
            assert.deepEqual([final.terminal.outcome, final.terminal.stage], [outcome, stage]);
            operation = final.operation;
            expectedRequest = {...f.owner,matchId,capture,rglikeTerminal:final.terminal};
            const bagCount = packed.held.filter(x=>x.payload.inventoryId===2).length;
            snapshot = {...edge, sequence:capture.sequence, playerKey:capture.playerKey, worldKey:capture.worldKey,
                items:packed.held, bagCount, equipCount:packed.held.length-bagCount};
        }

        // Only the staged controller may turn the terminal into a receipt and
        // authorize the next round. This test owns only the transport endpoints.
        const requests = [];
        const observed = await watcher.drive({
            project:f.folder, session:f.directory, round:directory, saveDirectory:f.saveDirectory,
            preparedPath:path.join(f.directory, 'prepared-source-'+identity.generation+'.json'),
            nativeNonce:f.control.liveInput.nonce, snapshot,
            async beforePost(op) {
                if (op!==operation || !acceptPortal) return;
                // The actual controller has already verified the simulated
                // native acceptance and published the acknowledgement. Relay
                // those exact bytes and collect the editor's final history.
                const ack = fs.readFileSync(path.join(f.saveDirectory,'DNDRglExitAck3745.sav'));
                const updated = await acceptPortal(ack);
                assert(Buffer.isBuffer(updated));
                const prior = decodeSlot(historyBuffer);
                assert.deepEqual(decodeSlot(updated).slice(0,prior.length),prior);
                fs.writeFileSync(path.join(f.saveDirectory,historyName),updated);
            },
            async handle(op,body) {
                const result = await f.control.handle(op,body,f.app,()=>true);
                if (op===operation) {
                    // Repeat an identical delivery at the transport edge while
                    // this generation is still current. The next-round action
                    // deliberately closes its authority to submit a result.
                    const duplicate = await f.control.handle(op,body,f.app,()=>true);
                    assert.deepEqual(duplicate,died?{...result,applied:false}:result);
                }
                requests.push({op,body,result});
                return result;
            },
        });
        assert.equal(observed.failure,null);
        assert.deepEqual(observed.ops,[operation,'next-round']);
        assert.deepEqual(requests.map(row=>row.op),observed.ops);
        const archiveFile = name=>JSON.parse(fs.readFileSync(path.join(directory,name),'utf8'));
        const prefix = died ? 'death' : 'final';
        const receipt = archiveFile(prefix+'-receipt.json');
        const submitted = archiveFile(prefix+'-request.json');
        assert.deepEqual(receipt,requests[0].result);
        assert.deepEqual(submitted,requests[0].body);
        assert.deepEqual(submitted,expectedRequest);
        assert(!fs.existsSync(path.join(directory,(died?'final':'death')+'-receipt.json')));
        if (died) {
            assert.equal(receipt.applied, true);
            assert.equal(f.store.db.prepare('SELECT 1 FROM settlements WHERE match_id=?').get(matchId), undefined);
        } else {
            assert.deepEqual(archiveFile('rglike-terminal.json'),submitted.rglikeTerminal);
            assert.deepEqual(archiveFile('final-native.json').items,packed.held);
        }
        if (!died) {
            assert.throws(()=>f.handle(operation,matchId,submitted),/current published run/);
        }
        const kept = died ? [] : packed.held.filter(item => !initialIds.includes(item.id));
        if (!died) assert.equal(receipt.itemCount, kept.length);
        assert.equal(matches().find(row => row.id === matchId).state, died ? 'aborted' : 'extracted');
        assert.deepEqual(f.current(), startingCharacter);
        assert.deepEqual(loadout(), startingLoadout);
        assert.deepEqual(returnedItems(), startingItems);
        const mapped = itemMap(matchId);
        assert.deepEqual(mapped.map(row => row.oldId).sort(), kept.map(row => row.id).sort());
        const present = manifest();
        const previousTickets = new Set(packages.map(row => row.expressUniqueId));
        const previous = present.filter(row => previousTickets.has(row.expressUniqueId));
        if (died) assert.deepEqual(previous, packages);
        else assert.deepEqual(previous.map(withoutDisplaySlot), packages.map(withoutDisplaySlot));
        const fresh = present.filter(row => !previousTickets.has(row.expressUniqueId));
        assert.equal(fresh.length, kept.length);
        const stored = f.store.db.prepare('SELECT ticket, native_id, payload FROM express_items WHERE match_id=?').all(matchId);
        for (const {oldId, lobbyId} of mapped) {
            assert(!reservedIds.has(lobbyId) && !starters.has(lobbyId) && !delivered.has(lobbyId));
            const source = kept.find(item => item.id === oldId);
            const parcel = stored.find(item => item.native_id === lobbyId);
            assert(parcel, 'Missing parcel for persistent ID');
            const listed = fresh.find(item => String(item.expressUniqueId) === parcel.ticket);
            assert(listed?.salePriceList.length && listed.salePriceList.every(row => row.amount > 0),
                'Roguelike parcel must be available at the normal courier fee');
            assert.deepEqual(JSON.parse(parcel.payload), {...source.payload, itemUniqueId: lobbyId});
            delivered.set(lobbyId, {ticket: listed.expressUniqueId, payload: source.payload});
        }
        const archive = archiveRound(f, round, historyName, resultName, died);
        const release = requests[1].result;
        assert.deepEqual(release, {releasedMatchId: matchId, sourceGeneration: identity.generation});
        assert.deepEqual(await f.handle('next-round', matchId), release);
        assert.deepEqual(f.read(`source-consumed-${matchId}.json`), round.consumption);
        assert(!fs.existsSync(path.join(f.directory, 'source-consumed.json')));
        assert(!fs.existsSync(path.join(f.directory, 'native-current-input.bin')));
        active = null;
        const report = {outcome, stage, ...identity, rewardCount: packed.rewards, heldRewards: packed.held.length - initialIds.length,
            droppedRewards: packed.discarded.length, backpackOverflow: packed.overflow.length,
            deliveredRewards: kept.length, parcelsBefore: packages.length, parcelsAfter: present.length,
            settlementReplay: 'verified', releaseReplay: 'verified', archive, controller: observed,
            nativeObservations: 'synthetic entry, source adoption, final inventory placement and escape acceptance'};
        rounds.push(report);
        return report;
    }

    async function finish() {
        if (finalReport) return finalReport;
        assert(!active && rounds.length === campaign.length, 'Campaign has uncompleted rounds');
        assert.deepEqual(matches().map(row => row.state).sort(), ['aborted', 'extracted', 'extracted']);
        assert.equal(delivered.size, rounds.reduce((count, round) => count + round.deliveredRewards, 0));
        const tickets = [...delivered.values()].map(row => row.ticket);
        const ticketSet = new Set(tickets);
        const fee = manifest().filter(row => ticketSet.has(row.expressUniqueId))
            .reduce((total, row) => total + row.salePriceList[0].amount, 0);
        f.store.claimExpress(accountId, characterId, {expressUniqueIds: tickets,
            dealItemList: [{itemUniqueId: walletId, itemContentsCount: fee}]});
        assert.deepEqual(manifest(), startingPackages);
        const after = returnedItems();
        const byId = new Map(after.map(item => [item.id, item]));
        assert.equal(after.length, startingItems.length + delivered.size);
        for (const old of startingItems) {
            const expected = old.id === walletId ? {...old, payload: {...old.payload,
                itemContentsCount: old.payload.itemContentsCount - fee}} : old;
            assert.deepEqual(byId.get(old.id), expected);
        }
        for (const [lobbyId, {payload}] of delivered) {
            const item = byId.get(lobbyId);
            assert(item, 'Claimed parcel was not found in the lobby inventory');
            const expected = {...payload, itemUniqueId: lobbyId, inventoryId: item.payload.inventoryId, slotId: item.payload.slotId};
            assert.deepEqual(item.payload, expected);
        }
        assert.deepEqual(loadout().state.equips, startingLoadout.state.equips);
        f.store.claimExpress(accountId, characterId, {expressUniqueIds: tickets});
        assert.deepEqual(returnedItems(), after);
        assert.deepEqual(manifest(), startingPackages);
        finalReport = {rounds, claimedRewards: tickets.length, startingInventoryPreserved: true,
            claimReplay: 'verified', parcelCount: startingPackages.length};
        return finalReport;
    }

    return {begin, settle, finish};
}

module.exports = {openLobby};

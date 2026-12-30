'use strict';

// An IPC-only backend child. It owns no game process and loads byte copies of
// the candidate modules with a freshly created database inside the test tree.
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const net = require('node:net');
const path = require('node:path');

assert(process.send, 'Start this fixture with restart.test.cjs');
const [, , root, runId, existingRun] = process.argv;
assert.equal(path.dirname(fs.realpathSync.native(root)), fs.realpathSync.native(__dirname));
assert.match(path.basename(root), /^\.restart-scope-/);
assert.match(runId, /^run-[1-9]\d*$/);
assert(!existingRun || existingRun === 'resume-original');

const instance = path.join(root, 'runtime/lower-floor-3744');
const fromBackend = relative => require(path.join(instance, 'backend/src', relative));
const fromRoot = relative => require(path.join(root, relative));
const {Store} = fromBackend('store/store.cjs');
const {Application} = fromBackend('app/application.cjs');
const {initializationPlan} = fromBackend('app/character-defaults.cjs');
const {loadSchema} = fromBackend('protocol/schema.cjs');
const {TutorialInventoryControl} = fromBackend('app/tutorial-inventory-control.cjs');
const {storageKey} = fromBackend('store/inventory-rules.cjs');
const {envelope, abortBoundMatch} = fromRoot('tools/Build-TutorialInventoryEnvelope3744.cjs');
const {encodeSlot, decodeSlot} = fromRoot('framework/layout/slot.cjs');
const {read: readDeath} = fromRoot('framework/server/Read-Death3744.cjs');
const {readSettlement} = fromRoot('rglike/controller/Read-RglikeSettlement3745.cjs');
const {readLiveTerminalHistory} = fromRoot('rglike/controller/archive-evidence.cjs');
const {format, readDeck, stageNonce} = fromRoot('rglike/core/plan.cjs');
const {readRglResult, resultSlotName} = fromRoot('rglike/ue_exit/read-result.cjs');

const schema = loadSchema(path.join(root, 'research/evidence/descriptors'));
const store = new Store(path.join(instance, 'backend/data/local.sqlite'));
const application = new Application(schema, store, {merchantAssets: ['Id_Merchant_Expressman']});
const channel = application.open();
const accountId = application.localAccount;
const directory = path.join(root, 'runtime/runs', runId);
const saveDirectory = path.join(instance, 'client-profile/Saved/SaveGames');
const configFile = 'controller-configuration.json';

function read(name, base = directory) {
    return JSON.parse(fs.readFileSync(path.join(base, name), 'utf8'));
}

function write(name, value) {
    fs.writeFileSync(path.join(directory, name), JSON.stringify(value), {flag: 'wx'});
}

fs.mkdirSync(directory, {recursive: true});
fs.mkdirSync(saveDirectory, {recursive: true});
if (!existingRun) {
    const nonce = crypto.randomBytes(32).toString('hex');
    const firewallRun = path.join(root, 'runtime/runs', 'FirewallStartup-20261226-' + runId.slice(4));
    fs.mkdirSync(firewallRun);
    const clientStartUtc = new Date().toISOString().replace('Z', '1234+00:00');
    fs.writeFileSync(path.join(firewallRun, 'owned-client-process.json'), JSON.stringify({
        ProcessId: process.pid, StartUtc: clientStartUtc.replace('+00:00', 'Z'), SHA256: 'A'.repeat(64),
    }), {flag: 'wx'});
    write(configFile, {
        version: 3032,
        enabled: true,
        token: crypto.randomBytes(32).toString('hex'),
        binding: {version: 1, runId, clientPid: process.pid, clientStartUtc, nonce},
        firewallRun,
        nativeNonce: BigInt('0x' + nonce.slice(0, 16)).toString(),
        liveInputEnabled: true, layoutInputEnabled: true, repeatRounds: true, followSelection: true, startOnClick: true,
    });
}
const config = read(configFile);
const controller = new TutorialInventoryControl({...config, sourceDirectory: directory});

function dispatch(name, payload = {}) {
    const body = application.codec.encode('DC.Packet.S' + name, payload);
    const result = application.dispatch(channel, application.commands[name], body);
    return application.codec.decode(result.message, result.body);
}

function select(characterId) {
    assert.equal(dispatch('C2S_LOBBY_ENTER_REQ', {characterId}).result, application.generic.SUCCESS);
    return {accountId, characterId};
}

function item(id, asset, inventoryId, slotId) {
    return {id, slot: storageKey(inventoryId, slotId), payload: {
        itemId: `DesignDataItem:Id_Item_${asset}`, inventoryId, slotId, itemCount: 1, itemUniqueId: id,
    }};
}

const roles = {};
const courierWallet = '9007200510800104';
dispatch('C2S_ACCOUNT_LOGIN_REQ');
for (const [key, className, stashId] of [
    ['barbarian', 'Barbarian', '9007200510800101'],
    ['fighter', 'Fighter', '9007200510800102'],
]) {
    const name = `Restart${className}`;
    let role = store.listCharacters(accountId).find(row => row.nickname === name);
    if (!role) {
        role = store.createInitializedCharacter(accountId, {nickname: name}, initializationPlan(`Id_PlayerCharacter_${className}`));
        const stash = item(stashId, 'GoldCoins', 4, 0);
        store.db.prepare('INSERT INTO items VALUES(?,?,?,?)').run(stash.id, role.id, stash.slot, JSON.stringify(stash.payload));
        if (key === 'barbarian') {
            const wallet = item(courierWallet, 'GoldCoinChest', 4, 100);
            wallet.payload.itemContentsCount = 1000;
            store.db.prepare('INSERT INTO items VALUES(?,?,?,?)').run(wallet.id, role.id, wallet.slot, JSON.stringify(wallet.payload));
        }
    }
    roles[key] = role.id;
}

const owner = select(roles.barbarian);
awaitRoute().catch(error => {
    console.error(error);
    process.exitCode = 1;
    process.disconnect();
});

async function awaitRoute() {
    await controller.arm(owner, application);
    controller.confirmRoute({...owner, runId, clientPid: config.binding.clientPid, roleRecordSHA256: 'a'.repeat(64)}, application);
    process.on('message', async ({action, args}) => {
        try {
            process.send({ok: true, value: await actions[action](...args)});
        } catch (error) {
            process.send({ok: false, error: error.message});
        }
    });
    process.send({ready: true});
}

function click() {
    return new Promise((resolve, reject) => {
        const peer = net.createConnection(controller.lobby.pipe);
        const chunks = [];
        peer.setTimeout(6000, () => peer.destroy(new Error('Timed out waiting for the local start')));
        peer.on('error', reject);
        peer.on('data', bytes => chunks.push(bytes));
        peer.on('end', () => {
            try {
                const reply = Buffer.concat(chunks);
                assert.equal(reply.length, 8);
                resolve(Number(reply.readBigUInt64LE()));
            } catch (error) {
                reject(error);
            }
        });
    });
}

function source(generation) {
    return read(`prepared-source-${generation}.json`);
}

function state() {
    const inventory = Object.fromEntries(Object.entries(roles).map(([role, id]) => [role, {
        carry: store.characterLoadout(accountId, id),
        stash: store.storageItems(accountId, id),
    }]));
    const matches = store.db.prepare('SELECT id,character_id,state,snapshot FROM matches ORDER BY rowid').all()
        .map(({id, character_id, state, snapshot}) => {
            const saved = JSON.parse(snapshot);
            return {id, characterId: character_id, state, roundMode: saved.roundMode,
                binding: saved.inventoryCaptureBinding, death: saved.inventoryDeath};
        });
    const settlements = store.db.prepare('SELECT match_id AS matchId, receipt FROM settlements ORDER BY rowid').all();
    const parcels = store.db.prepare('SELECT match_id AS matchId, ticket, native_id AS itemId, claimed_id AS claimedId FROM express_items ORDER BY rowid').all();
    return {roles, inventory, matches, settlements, parcels};
}

function selectMode(mode) {
    const args = mode === 'rglike'
        ? {gameTypeIndex: 8, dungeonIdTag: 'Id.Arena', gearPoolIndex: 0}
        : {gameTypeIndex: 2, dungeonIdTag: 'Id.Dungeon.Ruins.HighRoller'};
    assert.equal(dispatch('C2S_LOBBY_GAME_TYPE_SELECT_REQ', args).result, application.generic.SUCCESS);
}

function native(phase, items) {
    const pawn = '0x10001';
    return {phase, items, complete: true, status: 'complete_owned_native_snapshot',
        nativeStatus: 100, nativeSequence: 2, sequence: phase === 'entry' ? 1 : 2,
        worldKey: '20001:30001', world: '0x20001', gameMode: '0x30001', accountSession: '0x40001',
        playerKey: `1:2:${pawn.slice(2)}`, pawn, capturedAt: new Date().toISOString(),
        characterBindingVerified: true, controlledPawnVerified: phase === 'final',
        bagCount: items.filter(item => item.payload.inventoryId === 2).length,
        equipCount: items.filter(item => item.payload.inventoryId === 3).length,
        ...(phase === 'final' ? {escapeObservation: {status: 'native_edge_returned', accepted: 1, completed: 1,
            calls: 1, finalStatus: 100, accountMatches: 1, pawn}} : {})};
}

function handle(operation, request) {
    return controller.handle(operation, request, application, () => false);
}

const actions = {
    state,
    decisionInput(matchId) {
        const match = store.db.prepare('SELECT * FROM matches WHERE id=?').get(matchId);
        assert(match);
        return {match, accountId, settlementPresent: Boolean(store.db.prepare(
            'SELECT 1 FROM settlements WHERE match_id=?').get(matchId)),
        runsDirectory: path.dirname(directory), saveDirectory, stoppedBinding: config.binding};
    },
    async start(mode, role = 'barbarian') {
        select(roles[role]);
        selectMode(mode);
        const generation = await click();
        if (generation === 0) {
            const lines = fs.readFileSync(path.join(directory, 'start-events.jsonl'), 'utf8').trimEnd().split('\n');
            return {refusal: JSON.parse(lines.at(-1)).reason};
        }
        const prepared = source(generation);
        return {generation, prepared};
    },
    async parkBeforePublication() {
        selectMode('rglike');
        // Suspend only the layout worker boundary after its caller commits
        // the lease and starter. The parent stops this child at that point.
        await new Promise(resolve => {
            controller.liveInput.buildNextRoundLayout = () => new Promise(() => resolve());
            controller.startSelected(owner, application).catch(error => console.error(error));
        });
        const [match] = state().matches;
        assert.equal(match.state, 'prepared');
        assert.equal(fs.existsSync(path.join(directory, 'prepared-source-1.json')), false);
        return match;
    },
    enter(generation, interruptAtRequest = false) {
        const prepared = source(generation);
        const {characterRevision, equipmentRevision} = prepared;
        write('source-consumed.json', {Binding: config.binding, SourceGeneration: generation,
            Source: {generation, status: 100, characterRevision, equipmentRevision}});
        const capture = native('entry', prepared.items);
        const request = envelope(config, prepared, capture);
        write('entry-native.json', capture);
        write('entry-possession-proof.json', {Mode: 'observe_only', ProcessId: config.binding.clientPid,
            ProcessStartUtc: config.binding.clientStartUtc, ClientSHA256: 'a'.repeat(64), Pawn: capture.pawn});
        write('entry-request.json', request);
        if (interruptAtRequest) return request;
        const receipt = handle('entry', request);
        write('entry-receipt.json', receipt);
        return receipt;
    },
    fail(generation, commit) {
        const plan = read(`dungeon-plan-${generation}.json`);
        const planCheck = read(`plan-check-${generation}.json`);
        const deathPath = path.join(saveDirectory, 'DNDDeath3744.sav');
        fs.writeFileSync(deathPath, encodeSlot(['DND3744.Death.1', plan.matchKey, String(generation), planCheck.planHash, '12', '0']));
        const request = readDeath(deathPath, directory, String(generation));
        if (!commit) return request;
        const receipt = handle('death', request);
        write('death-receipt.json', receipt);
        return receipt;
    },
    confirm(generation, stage = 1) {
        const prepared = source(generation);
        const identity = prepared.rglikePlan;
        const {matchKey, planDigest, deckMagic} = identity;
        const cleared = stage === 15;
        let completion = stage % 5 ? 'kills' : 'boss';
        if (deckMagic === format.magic) {
            const deck = readDeck(decodeSlot(fs.readFileSync(path.join(saveDirectory, format.name + '.sav'))));
            const planned = deck.stages[stage - 1];
            const [room] = planned.rooms;
            const event = (phase, step, combat, time) => `${stage}|${phase}|${step}|${room.id}|${combat}|${planned.nonce}|${time}`;
            const history = [];
            if (planned.kind === 'choice') {
                history.push(event(2, `map-trait:${room.boon}`, '0/0', 80), event(3, 'room-request', '0/0', 90));
            }
            history.push(event(4, 'landed', '0/1', 100));
            history.push(cleared ? event(11, 'victory-loot', '1/1', 120) : event(5, 'earned', '1/1', 120));
            history.push(event(8, cleared ? 'cleared' : 'withdrawn', '1/1', 130));
            fs.writeFileSync(path.join(saveDirectory, `DNDRglHistory3745_${matchKey}.sav`), encodeSlot(history));
            completion = cleared ? 'boss' : 'kills';
        }
        fs.writeFileSync(path.join(saveDirectory, resultSlotName(matchKey)), encodeSlot(
            ['DND3745.RglResult.1', matchKey, String(generation), planDigest, String(stage), stageNonce(identity, stage),
                cleared ? 'cleared' : 'withdrawn', completion]));
        let loot = item('9007200510800103', 'GoldCoins', 2, 49);
        if (cleared && deckMagic === format.magic) {
            const {snapshot} = store.db.prepare('SELECT snapshot FROM matches WHERE id=?').get(prepared.matchId);
            const [reward] = JSON.parse(snapshot).rglike.gear.items;
            const {characterDataBase} = application.codec.decode('DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES',
                Buffer.from(reward.wire44Hex, 'hex'));
            const [payload] = characterDataBase.CharacterItemList;
            loot = {id: reward.uid, slot: storageKey(payload.inventoryId, payload.slotId),
                payload: {...payload, itemUniqueId: reward.uid}};
        }
        const capture = native('final', [...prepared.items, loot]);
        const {terminal} = readSettlement(prepared, read('entry-request.json'), capture,
            expected => readRglResult(saveDirectory, expected, decodeSlot),
            (expected, result) => readLiveTerminalHistory(saveDirectory, expected, result, decodeSlot));
        const {items, ...request} = envelope(config, prepared, capture);
        request.capture.items = items;
        request.rglikeTerminal = terminal;
        if (cleared) request.capture.phase = 'rglike-cleared';
        write('final-native.json', capture);
        write('rglike-terminal.json', terminal);
        write('final-request.json', request);
        return request;
    },
    settle(request, selection = 'barbarian') {
        select(roles[selection]);
        const operation = request.rglikeTerminal.outcome === 'cleared' ? 'rglike-cleared' : 'rglike-extract';
        return handle(operation, request);
    },
    crashBeforeSettlementCommit(request) {
        const original = store.db.exec.bind(store.db);
        store.db.exec = sql => {
            if (sql !== 'COMMIT') return original(sql);
            const staged = state();
            assert.equal(staged.matches[0].state, 'extracted');
            assert.equal(staged.settlements.length, 1);
            assert.equal(staged.parcels.length, 1);
            write('before-sqlite-commit.json', {matchId: request.matchId});
            process.kill(process.pid, 'SIGKILL');
        };
        return actions.settle(request);
    },
    replayFrom(origin, selection = 'barbarian') {
        assert.match(origin, /^run-[1-9]\d*$/);
        const originDirectory = path.join(root, 'runtime/runs', origin);
        return actions.settle(read('final-request.json', originDirectory), selection);
    },
    reassign(request, role) {
        const characterId = roles[role];
        return actions.settle({...request, characterId, capture: {...request.capture, characterId}}, role);
    },
    cleanup(origin) {
        assert.match(origin, /^run-[1-9]\d*$/);
        const original = path.join(root, 'runtime/runs', origin);
        const preparedFiles = fs.readdirSync(original).filter(name => /^prepared-source-\d+\.json$/.test(name));
        return preparedFiles.map(name => abortBoundMatch(store, read(configFile, original), read(name, original)));
    },
    list(role) {
        select(roles[role]);
        return dispatch('C2S_MERCHANT_EXPRESS_LIST_REQ').infos ?? [];
    },
    claim(role, ticket) {
        select(roles[role]);
        const offer = (dispatch('C2S_MERCHANT_EXPRESS_LIST_REQ').infos ?? [])
            .find(row => String(row.expressUniqueId) === String(ticket));
        const dealItemList = offer ? [{itemUniqueId: courierWallet, itemContentsCount: offer.salePriceList[0].amount}] : [];
        const {result} = dispatch('C2S_MERCHANT_EXPRESS_BUY_REQ', {expressUniqueIds: [ticket], dealItemList});
        return {result, success: result === application.generic.SUCCESS};
    },
    moveStashCoin(role) {
        const id = roles[role];
        select(id);
        return store.moveInventoryItem(accountId, id, {srcInfo: {inventoryId: 4, slotId: 0}, dstInventoryId: 4, dstSlotId: 31});
    },
};

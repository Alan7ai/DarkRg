'use strict';

const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const {createInterface} = require('node:readline');
const {decodeSlot} = require('../../../framework/layout/slot.cjs');
const {readDeck} = require('../../core/plan.cjs');
const {cardsPerStage, gearVersion, rewardedStages} = require('../../ue_gear/prepare.cjs');
const {Scenario, compileScenario} = require('../reward_roundtrip/simulate.cjs');

const requestMagic = 'DND3745.RglGear.Request.1';
const floorMagic = 'DND3745.RglFloor.Request.1';
const requestTimeout = 15000;

function transport(executable, directory) {
    const child = spawn(executable, [], {cwd: directory, windowsHide: true, stdio: ['pipe', 'pipe', 'pipe']});
    const lines = createInterface({input: child.stdout, crlfDelay: Infinity});
    let pending;
    let failure;
    let stderr = '';
    let closing = false;
    let exited = false;

    function settle(error, line) {
        if (!pending) return;
        const {resolve, reject, timer} = pending;
        pending = undefined;
        clearTimeout(timer);
        if (error) reject(error);
        else resolve(line);
    }

    function stop(error) {
        failure ??= error;
        settle(failure);
        if (!exited) child.kill();
    }

    child.stderr.setEncoding('utf8');
    child.stderr.on('data', chunk => { stderr = (stderr + chunk).slice(-4096); });
    child.on('error', stop);
    child.stdin.on('error', error => { if (!closing) stop(error); });
    lines.on('error', stop);
    lines.on('line', line => {
        if (pending) settle(null, line);
        else stop(new Error('Campaign C++ bridge returned an unexpected reply'));
    });
    const terminated = new Promise(resolve => {
        child.once('close', (code, signal) => {
            exited = true;
            if (!closing || code !== 0 || pending) {
                stop(new Error(`Campaign C++ bridge exited (${code ?? signal})${stderr ? `\n${stderr}` : ''}`));
            }
            resolve();
        });
    });

    async function exchange(commands) {
        if (failure) throw failure;
        assert(!pending && !closing && !exited, 'Campaign C++ bridge unavailable');
        return new Promise((resolve, reject) => {
            const timer = setTimeout(() => stop(new Error('Campaign C++ bridge response timed out')), requestTimeout);
            pending = {resolve, reject, timer};
            child.stdin.write(commands.join('\n') + '\n', error => { if (error) stop(error); });
        });
    }

    async function close() {
        closing = true;
        if (exited) return;
        child.stdin.end();
        const deadline = setTimeout(() => child.kill(), 5000);
        try {
            await terminated;
        } finally {
            clearTimeout(deadline);
        }
    }

    return {exchange, close};
}

function readEvents(buffer, name) {
    assert(Buffer.isBuffer(buffer) && buffer.length > 0 && buffer.length <= 16384,
        `Expected the original UE ${name} GVAS Buffer within the native size limit`);
    try {
        return decodeSlot(buffer);
    } catch (cause) {
        throw new Error(`Cannot decode UE ${name} (${buffer.length} bytes, header ${buffer.subarray(0, 32).toString('hex')}): ` +
            cause.message, {cause});
    }
}

function readRequest(buffer) {
    const rows = readEvents(buffer, 'GearReq');
    assert(rows.length === 9 && rows[0] === requestMagic && /^[0-9a-f]{32}$/.test(rows[1]),
        'Invalid UE GearReq event identity');
    const [stageText, nonce, optionText, itemId, idText] = rows.slice(4);
    const stage = Number(stageText);
    const option = Number(optionText);
    const requestId = Number(idText);
    assert(String(stage) === stageText && Number.isInteger(stage) && stage >= 1 && stage <= rewardedStages,
        'Invalid UE GearReq stage');
    assert(String(option) === optionText && Number.isInteger(option) && option >= 1 && option <= cardsPerStage,
        'Invalid UE GearReq option');
    assert(String(requestId) === idText && Number.isInteger(requestId) && requestId >= 1 && requestId <= 0x7fffffff,
        'Invalid UE GearReq request number');
    return {identity: rows.slice(1, 4), stage, nonce, option, itemId, requestId};
}

function readInventory(line) {
    const [kind, count, ...entries] = line.split(' ');
    assert.equal(kind, 'inventory');
    assert.equal(Number(count), entries.length);
    const seen = new Set();
    return entries.map(entry => {
        const [uid, itemId, quantity, inventory, slot] = entry.split(',');
        const count = Number(quantity);
        const inventoryId = Number(inventory);
        const slotId = Number(slot);
        assert(/^[1-9]\d*$/.test(uid) && !seen.has(uid) && /^DesignDataItem:Id_Item_\w+$/.test(itemId) &&
            Number.isInteger(count) && count > 0 && [2, 3].includes(inventoryId) &&
            Number.isInteger(slotId) && slotId >= 0, 'Invalid C++ bridge inventory row');
        seen.add(uid);
        return {uid, itemId, count, inventoryId, slotId};
    });
}

async function openBridge(root) {
    const temporary = fs.mkdtempDisposableSync(path.join(path.resolve(root), 'campaign-bridge-'));
    let connection;
    try {
        const executable = await compileScenario(temporary.path, {timeout: 120000});
        connection = transport(executable, temporary.path);
        assert.equal(await connection.exchange(['sync']), 'ready');
    } catch (error) {
        await connection?.close();
        temporary.remove();
        throw error;
    }

    let active;
    let tail = Promise.resolve();
    let shutdown;

    function enqueue(action) {
        if (shutdown) return Promise.reject(new Error('Campaign C++ bridge is closed'));
        const result = tail.then(action);
        tail = result.catch(() => {});
        return result;
    }

    async function verify(scenario, step, label) {
        const line = await connection.exchange(scenario.commands);
        try {
            scenario.expectations[0](line);
        } catch (cause) {
            throw new Error(`${label} was not handled as expected by the C++ bridge (${line.slice(0, 100)})`, {cause});
        }
        return step;
    }

    async function begin({identity, deckBuffer, gearBuffer}) {
        return enqueue(async () => {
            assert(Buffer.isBuffer(deckBuffer) && Buffer.isBuffer(gearBuffer), 'Expected published campaign GVAS slots');
            assert(deckBuffer.length <= 262144 && gearBuffer.length <= 262144, 'Campaign GVAS exceeds native size limit');
            const deck = readDeck(decodeSlot(deckBuffer));
            const scope = [identity.matchKey, String(identity.generation), identity.planDigest];
            assert.deepEqual(scope, [deck.matchKey, String(deck.generation), deck.planDigest], 'Campaign deck belongs to a different run');
            const gear = decodeSlot(gearBuffer);
            assert.deepEqual(gear.slice(0, 6), ['DND3745.RglGear.Plan.' + gearVersion, ...scope, deck.deckDigest,
                String(rewardedStages * cardsPerStage)]);
            assert.equal(gear.length, 6 + rewardedStages * cardsPerStage * 6, 'Incomplete campaign reward reservations');
            const script = new Scenario();
            script.start({identity, deckBuffer, gearBuffer});
            assert.equal(await connection.exchange([...script.commands, 'sync']), 'ready');
            active = {scope, deck, gear, claimed: new Map(), floor: {layout: [0, 0, 0, 0]}};
        });
    }

    async function floor(buffer) {
        return enqueue(async () => {
            assert(active, 'Begin a campaign before requesting a floor');
            const events = readEvents(buffer, 'FloorReq');
            assert(events.length === 9 && events[0] === floorMagic && /^[0-9a-f]{32}$/.test(events[1]),
                'Invalid UE FloorReq event identity');
            const {scope, deck, floor: previous} = active;
            const [stageText, nonce, optionText, roomId, digest] = events.slice(4);
            const stage = Number(stageText);
            const option = Number(optionText);
            const label = `UE FloorReq generation ${events[2]}, stage ${stage}, option ${option}`;
            const scenario = new Scenario();
            scenario.layout = previous.layout;
            if (scope.some((value, index) => value !== events[index + 1]) || digest !== deck.deckDigest) {
                await verify(scenario, scenario.floor(buffer, {label}), label);
                throw new Error(`${label} belongs to a different campaign publication`);
            }
            const stageDeck = deck.stages[stage - 1];
            assert(stageDeck && String(stage) === stageText && String(option) === optionText &&
                Number.isInteger(option) && option >= 1 && stageDeck.rooms[option - 1]?.id === roomId &&
                stageDeck.nonce === nonce, `${label} has an invalid stage, room or nonce`);
            const [lastStage, lastOption] = previous.layout;
            const replay = stage === lastStage && option === lastOption;
            if (stage < lastStage || (stage === lastStage && !replay)) {
                await verify(scenario, scenario.floor(buffer, {label}), label);
                throw new Error(`${label} was refused after its floor was admitted`);
            }
            assert(replay || stage === lastStage + 1, `${label} is not the next floor`);
            const sameAs = replay && buffer.equals(previous.buffer) ? previous.step : undefined;
            const step = await verify(scenario, scenario.floor(buffer, {label, accepted: true, sameAs}), label);
            if (!replay) active.floor = {layout: scenario.layout, buffer: Buffer.from(buffer), step};
            return Buffer.from(step.receipt);
        });
    }

    async function grant(buffer) {
        return enqueue(async () => {
            assert(active, 'Begin a campaign before granting an item');
            const request = readRequest(buffer);
            const {stage, option, requestId} = request;
            const {scope, deck, gear, claimed} = active;
            const scenario = new Scenario();
            const label = `UE GearReq generation ${request.identity[1]}, stage ${stage}, option ${option}, request ${requestId}`;
            const observe = expectation => verify(scenario, scenario.save(buffer, {label, ...expectation}), label);
            if (request.identity.some((value, index) => value !== scope[index])) {
                await observe({});
                throw new Error(`${label} belongs to a different campaign generation or match`);
            }
            const stageDeck = deck.stages[stage - 1];
            const card = [...stageDeck.rewards, ...stageDeck.rerolls][option - 1];
            assert.equal(request.nonce, stageDeck.nonce, `${label} has a different stage nonce`);
            assert.equal(request.itemId, card.id, `${label} has a different item`);
            const previous = claimed.get(stage);
            if (previous && (requestId < previous.requestId || option !== previous.option)) {
                const blocked = requestId > previous.requestId && option !== previous.option;
                await observe({result: blocked ? 'blocked' : undefined});
                throw new Error(`${label} was refused after its stage was granted`);
            }
            assert(previous || stage === claimed.size + 1, `${label} is not the next reward stage`);
            const offset = 6 + ((stage - 1) * cardsPerStage + option - 1) * 6;
            const uid = gear[offset + 3];
            const matchesOriginal = previous && buffer.equals(previous.buffer);
            const step = await observe({result: 'granted', attempts: previous ? 0 : 1, uid: previous ? '0' : uid,
                sameAs: matchesOriginal ? previous.step : undefined});
            if (!previous) claimed.set(stage, {option, requestId, buffer: Buffer.from(buffer), step});
            return Buffer.from(step.receipt);
        });
    }

    async function inventory() {
        return enqueue(async () => {
            assert(active, 'Begin a campaign before reading its inventory');
            return readInventory(await connection.exchange(['inventory']));
        });
    }

    async function close() {
        shutdown ??= tail.then(async () => {
            try {
                await connection.close();
            } finally {
                temporary.remove();
            }
        });
        return shutdown;
    }

    return {begin, floor, grant, inventory, close};
}

module.exports = {openBridge};

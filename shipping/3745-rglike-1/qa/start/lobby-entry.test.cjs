'use strict';
// Real loopback transports, disposable profiles. Only login is supplied by the fixture.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const net = require('node:net');
const {once} = require('node:events');
const {randomBytes} = require('node:crypto');
const {setTimeout: sleep} = require('node:timers/promises');
const runtime = path.resolve(__dirname, '../../runtime');
const backend = path.join(runtime, 'lower-floor-3744/backend/src');
const {createService} = require(path.join(backend, 'server.cjs'));
const {initializationPlan} = require(path.join(backend, 'app/character-defaults.cjs'));
const {FrameDecoder, encodeFrame} = require(path.join(backend, 'protocol/frame.cjs'));
// This branch advertises the permanently available Arena after the dungeon directory.
const entry = [10550, 3032, 44, 10101, 10050, 10670, 22];
const empty = id => encodeFrame(id, Buffer.alloc(0));
const secret = () => randomBytes(32).toString('hex');

function scratch(t, parent) {
    const prefix = path.join(fs.realpathSync.native(parent), 'Test3745Lobby-');
    const dir = fs.mkdtempSync(prefix);
    t.after(() => {
        assert.equal(fs.realpathSync.native(dir), dir);
        assert(dir.startsWith(prefix) && path.dirname(dir) === path.dirname(prefix));
        fs.rmSync(dir, {recursive:true, force:true});
    });
    return dir;
}

async function fixture(t, lobbyReadyTimeoutMs, standalone = false) {
    let service;
    t.after(() => service?.close());
    const journal = scratch(t, path.join(runtime, 'runs'));
    const data = scratch(t, path.join(runtime, 'lower-floor-3744'));
    const binding = {version:1, runId:path.basename(journal), clientPid:123,
        clientStartUtc:new Date().toISOString(), nonce:secret()};
    const token = secret();
    let created = 0;
    service = createService({
        database:path.join(data, 'qa.sqlite'), log:path.join(journal, 'service.jsonl'),
        lobbyReadyTimeoutMs,
        tutorialInventoryControlFactory: standalone ? undefined : () => {
            ++created;
            return {enabled:true, binding, token, sourceDirectory:journal,
                nativeNonce:(randomBytes(8).readBigUInt64LE() || 1n).toString(),
                liveInputEnabled:true, layoutInputEnabled:true, repeatRounds:true,
                followSelection:true, startOnClick:true};
        }
    });
    const {application:app, store} = service;
    const accountId = store.account('isolated', 'password').id;
    const role = nickname => store.createInitializedCharacter(accountId, {nickname},
        initializationPlan('Id_PlayerCharacter_Fighter')).id;
    const owner = {accountId, characterId:role('FirstRole')}, other = role('NextRole');
    const ready = {...owner, runId:binding.runId, clientPid:binding.clientPid, roleRecordSHA256:'a'.repeat(64)};
    const open = app.open.bind(app), dispatch = app.dispatch.bind(app), dispatched = [];
    app.open = () => {
        const channel = open();
        Object.assign(app.contexts.get(channel), {state:'authenticated', accountId,
            token:store.login('isolated', 'password').token});
        return channel;
    };
    app.dispatch = (channel, id, bytes) => {
        dispatched.push(id);
        return dispatch(channel, id, bytes);
    };
    const {port} = await service.start(0);
    async function post(op, body = {}, status = 200, key = token) {
        const response = await fetch('http://127.0.0.1:' + port + '/__local/tutorial-inventory/' + op, {
            method:'POST', headers:{'content-type':'application/json', 'x-dnd-inventory-control':key},
            body:JSON.stringify(body), signal:AbortSignal.timeout(3000)
        });
        const result = await response.json();
        assert.equal(response.status, status, op + ' ' + JSON.stringify(result).slice(0,180));
        return result;
    }
    async function connect() {
        const socket = net.connect(service.lobby.server.address().port, '127.0.0.1');
        const decoder = new FrameDecoder(), frames = [];
        socket.on('data', chunk => frames.push(...decoder.push(chunk)));
        await once(socket, 'connect');
        const send = (...parts) => socket.write(Buffer.concat(parts));
        async function expect(ids) {
            const deadline = Date.now() + 2500;
            while (frames.length < ids.length && !socket.destroyed && Date.now() < deadline) await sleep(5);
            assert.deepEqual(frames.map(f => f.commandId), ids);
            for (const frame of frames) assert.equal(frame.unknown, 0x0100);
            return frames.splice(0);
        }
        async function entered(characterId, tail = []) {
            const replies = await expect([...entry, ...tail]);
            const decode = (id, name) => app.codec.decode('DC.Packet.SS2C_' + name,
                replies[entry.indexOf(id)].body);
            assert.deepEqual(decode(10050, 'SERVICE_POLICY_NOT'), {policyList:[{policyType:59, policyValue:1}]});
            assert.deepEqual(decode(10670, 'ARENA_SCHEDULE_NOT'),
                {schedules:[{gameType:8, beginUnixTime:1n, endUnixTime:253402300799n}]});
            const value = decode(22, 'LOBBY_ENTER_RES');
            assert.equal(value.result, app.generic.SUCCESS);
            assert.equal(value.accountId, accountId);
            for (const frame of replies.filter(f => f.commandId === 44)) {
                const info = app.codec.decode('DC.Packet.SS2C_LOBBY_CHARACTER_INFO_RES', frame.body);
                assert.equal(info.characterDataBase.characterId, characterId);
            }
        }
        return {socket, send, expect, entered};
    }
    const enter = (characterId = owner.characterId) => encodeFrame(21,
        app.codec.encode('DC.Packet.SC2S_LOBBY_ENTER_REQ', {characterId}));
    const idle = () => {
        assert.equal(store.db.prepare('SELECT count(*) AS n FROM matches').get().n, 0);
        assert(!fs.existsSync(path.join(journal, 'native-current-input.bin')));
    };
    return {app, owner, other, ready, connect, enter, post, idle, dispatched, created:() => created};
}

test('First selection waits for the armed route, keeps heartbeats live and resumes business in order', async t => {
    const f = await fixture(t);
    const {owner, other, ready, post} = f;
    const c = await f.connect(), first = f.enter();
    // Wait for a reply between writes so the server really receives a split header.
    c.send(empty(1), first.subarray(0, 5));
    await c.expect([2]);
    c.send(first.subarray(5), empty(43), empty(17), empty(1), empty(6));
    await c.expect([2, 7]);
    assert.equal(f.created(), 0);
    assert.deepEqual(await post('selection'), owner);
    assert.equal(f.created(), 1);
    await post('route-ready', ready, 400);
    assert.equal((await post('arm', owner)).characterId, owner.characterId);
    await post('route-ready', ready, 403, secret());
    for (const bad of [{accountId:'wrong'}, {characterId:other}, {runId:'different-run'},
                       {clientPid:124}, {roleRecordSHA256:'invalid'}]) {
        await post('route-ready', {...ready, ...bad}, 400);
    }
    c.send(empty(1));
    await c.expect([2]);
    assert(!f.dispatched.includes(43) && !f.dispatched.includes(17));
    f.idle();
    assert.equal((await post('route-ready', ready)).ready, true);
    await c.entered(owner.characterId, [44, 25, 18]);
    assert.deepEqual(f.dispatched.filter(id => id === 43 || id === 17), [43, 17]);
    assert.equal((await post('route-ready', ready)).ready, true);
    await post('route-ready', {...ready, roleRecordSHA256:'b'.repeat(64)}, 400);
    c.send(empty(1509), empty(1509), empty(1));
    const [firstList] = await c.expect([1510, 1510, 2]);
    assert.equal(f.app.codec.decode('DC.Packet.SS2C_MERCHANT_BUY_BACK_LIST_RES', firstList.body).result,
        f.app.generic.SUCCESS);
    c.send(f.enter(other));
    await c.entered(other);
    assert.deepEqual(await post('selection'), {...owner, characterId:other});
    assert.equal(f.created(), 1);
    f.idle();
});

test('Standalone lobby enters immediately without a controller', async t => {
    const f = await fixture(t, undefined, true), c = await f.connect();
    c.send(f.enter(), empty(1));
    await c.entered(f.owner.characterId, [2]);
    assert.equal(f.created(), 0);
    f.idle();
});

test('Missing readiness sends only the failed entry reply and permits same-channel retry', async t => {
    const f = await fixture(t, 450), c = await f.connect();
    c.send(f.enter(), empty(43));
    const [failure] = await c.expect([22]);
    assert.equal(f.app.codec.decode('DC.Packet.SS2C_LOBBY_ENTER_RES', failure.body).result,
        f.app.generic.FAIL_GENERAL);
    assert(!f.dispatched.includes(43));
    f.idle();
    c.send(f.enter(), empty(6));
    await c.expect([7]);
    assert.deepEqual(await f.post('selection'), f.owner);
    await f.post('arm', f.owner);
    assert.equal((await f.post('route-ready', f.ready)).ready, true);
    await c.entered(f.owner.characterId);
    f.idle();
});

test('Disconnect cancels the pending entry and queued work before a fresh selection', async t => {
    const f = await fixture(t), c = await f.connect();
    c.send(f.enter(), empty(43), empty(1));
    await c.expect([2]);
    assert.deepEqual(await f.post('selection'), f.owner);
    await f.post('arm', f.owner);
    c.socket.destroy();
    for (let n = 0; n < 200 && f.app.contexts.size; ++n) await sleep(5);
    assert.equal(f.app.contexts.size, 0);
    await f.post('route-ready', f.ready, 400);
    const next = await f.connect(), changed = {...f.owner, characterId:f.other};
    next.send(f.enter(f.other), empty(1));
    await next.expect([2]);
    assert.deepEqual(await f.post('selection'), changed);
    await f.post('arm', changed);
    await f.post('route-ready', f.ready, 400);
    assert.equal((await f.post('route-ready', {...f.ready, ...changed})).ready, true);
    await next.entered(f.other);
    assert(!f.dispatched.includes(43));
    f.idle();
});

if (process.env.DND_QA_SLOW_LOBBY === '1') {
    test('Default deadline tolerates 33 seconds of delayed route publication', async t => {
        const f = await fixture(t), c = await f.connect();
        c.send(f.enter(), empty(1));
        await c.expect([2]);
        assert.deepEqual(await f.post('selection'), f.owner);
        await f.post('arm', f.owner);
        const started = performance.now();
        while (performance.now() - started < 33000) {
            await sleep(Math.min(3000, 33000 - (performance.now() - started)));
            c.send(empty(1), empty(6));
            await c.expect([2, 7]);
        }
        t.diagnostic('Route withheld for ' + Math.round(performance.now() - started) + ' ms');
        f.idle();
        assert.equal((await f.post('route-ready', f.ready)).ready, true);
        await c.entered(f.owner.characterId);
        f.idle();
    });
}

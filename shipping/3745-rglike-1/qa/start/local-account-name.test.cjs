'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const net = require('node:net');
const {once} = require('node:events');
const {createHash} = require('node:crypto');
const instance = path.resolve(__dirname, '../../runtime/lower-floor-3744');
const src = path.join(instance, 'backend/src');
const {createService} = require(path.join(src, 'server.cjs'));
const {Store} = require(path.join(src, 'store/store.cjs'));
const {initializationPlan} = require(path.join(src, 'app/character-defaults.cjs'));
const {FrameDecoder, encodeFrame} = require(path.join(src, 'protocol/frame.cjs'));
const {summarizeLogin} = require('./review-local-name.cjs');
const [terms, revised] = ['fixture-a', 'fixture-b'].map(s => createHash('sha256').update(s).digest('hex'));
const defaultName = 'LocalLearner';

function fixture(t, seed) {
    const dir = fs.mkdtempDisposableSync(path.join(instance, 'Test3745Account-'));
    const options = {database:path.join(dir.path, 'qa.sqlite'), log:path.join(dir.path, 'service.jsonl')};
    let service;
    t.after(async () => {
        try { await service?.close(); } finally { dir.remove(); }
    });
    if (seed) {
        const store = new Store(options.database);
        try { seed(store); } finally { store.close(); }
    }
    const start = () => service = createService(options);
    return {service:start(), async restart() { await service.close(); return start(); }};
}

function session({application:app}, nickname = defaultName) {
    const channel = app.open();
    function send(id, fields = {}, after = [], before = []) {
        const input = app.codec.encode('DC.Packet.S' + app.names.get(id), fields);
        const result = app.dispatch(channel, id, input);
        assert.equal(result.commandId, id + 1);
        const profile = result.notifications.filter(n => [921, 904].includes(n.commandId));
        assert.deepEqual(profile.map(n => n.commandId), before, 'before ' + result.commandId);
        assert.deepEqual(result.postNotifications.map(n => n.commandId), after, 'after ' + result.commandId);
        for (const n of [...profile, ...result.postNotifications]) {
            const value = app.codec.decode('DC.Packet.S' + app.names.get(n.commandId), n.body);
            assert.equal(value.accountNickname, nickname);
            if (n.commandId === 904) assert.equal(value.result, app.generic.SUCCESS);
        }
        return app.codec.decode(result.message, result.body);
    }
    function login(eulaHash = terms, status = 2) {
        const value = send(11, {eulaHash}, [], [921]);
        assert.equal(value.Result, app.loginResults.SUCCESS);
        assert.equal(value.eulaAgreementStatus, status);
        assert.equal(value.accountId, app.localAccount);
    }
    return {send, login, context:app.contexts.get(channel)};
}

test('Fresh service creates one display name, no characters, items or implicit decisions', t => {
    const {service} = fixture(t);
    const {store, application:app} = service;
    const count = table => store.db.prepare('SELECT count(*) AS n FROM ' + table).get().n;
    assert.equal(store.accountName(app.localAccount), defaultName);
    assert.deepEqual(['accounts', 'account_names', 'characters', 'items', 'agreements'].map(count), [1, 1, 0, 0, 0]);
    const {send, login, context} = session(service);
    assert.notEqual(send(11, {buildVersion:'invalid', eulaHash:terms}).Result, app.loginResults.SUCCESS);
    login();
    send(26);
    send(26);
    assert.equal(count('agreements'), 0);
    send(1);
    assert.equal(send(23, {eulaHash:terms, isAgree:1}).result, app.generic.SUCCESS);
    send(26);
    send(23, {eulaHash:terms, isAgree:1});
    assert.equal(send(17).totalCharacterCount ?? 0, 0);
    send(1);
    assert.equal(context.selectedCharacter, null);
    assert.deepEqual(['account_names', 'characters', 'items', 'agreements'].map(count), [1, 0, 0, 1]);
});

test('Agreement before hardware, repeat login, revised terms and explicit refusal remain independent', t => {
    const {service} = fixture(t);
    const {store, application:app} = service;
    const {send, login} = session(service);
    login();
    send(23, {eulaHash:terms, isAgree:1});
    send(1);
    send(26);
    send(1, {}, [904]);
    send(26);
    send(1);
    login(terms, 1);
    send(26);
    send(1, {}, [904]);
    login(revised);
    send(26);
    assert.equal(store.agreement(app.localAccount, revised), null);
    assert.throws(() => send(23, {eulaHash:terms, isAgree:1}), /hash does not match/);
    send(23, {eulaHash:revised, isAgree:0});
    send(26);
    send(1);
    login(revised);
    send(26);
    send(1);
    assert.equal(store.agreement(app.localAccount, revised).is_agreed, 0);
    assert.equal(store.agreement(app.localAccount, terms).is_agreed, 1);
    login('');
    send(26);
    send(1);
});

test('Existing name, character binding and starter items survive login and service restart', async t => {
    const name = 'SavedName';
    let owner, role, items;
    const f = fixture(t, store => {
        owner = store.account('DND-Local-Profile', 'fixture').id;
        store.createAccountName(owner, name);
        store.recordAgreement(owner, terms, true);
        role = store.createInitializedCharacter(owner, {nickname:'ExistingRole'},
            initializationPlan('Id_PlayerCharacter_Fighter'));
        items = store.db.prepare('SELECT * FROM items ORDER BY id').all();
        assert.ok(items.length > 0);
    });
    for (let i = 0; i < 2; i++) {
        const service = i ? await f.restart() : f.service;
        const {store, application:app} = service;
        assert.equal(app.localAccount, owner);
        assert.equal(store.accountName(owner), name);
        const {send, login, context} = session(service, name);
        login(terms, 1);
        send(26);
        const list = send(17).characterList;
        assert.deepEqual(list.map(c => [c.characterId, c.nickName.originalNickName]), [[role.id, 'ExistingRole']]);
        assert.equal(context.selectedCharacter, null);
        send(1);
        assert.equal(send(21, {characterId:role.id}).accountId, owner);
        send(26);
        send(1);
        assert.equal(context.selectedCharacter, role.id);
        assert.deepEqual(store.db.prepare('SELECT * FROM items ORDER BY id').all(), items);
    }
});

test('An unnamed existing local profile receives the default and keeps its role without a creation reply', t => {
    let role;
    const {service} = fixture(t, store => {
        const owner = store.account('DND-Local-Profile', 'fixture').id;
        store.recordAgreement(owner, terms, true);
        role = store.createInitializedCharacter(owner, {nickname:'LegacyRole'},
            initializationPlan('Id_PlayerCharacter_Fighter'));
    });
    const {login, send, context} = session(service);
    login(terms, 1);
    send(26);
    const list = send(17, {pageIndex:1, pageCapacity:6});
    assert.deepEqual(list.characterList.map(c => c.characterId), [role.id]);
    send(1);
    assert.equal(context.selectedCharacter, null);
});

test('Character list or manual nickname flow suppresses automatic completion for that login', t => {
    const {service} = fixture(t);
    const {send, login} = session(service);
    for (const id of [17, 901, 903]) {
        login(terms, id === 17 ? 2 : 1);
        const response = send(id, id === 17 ? {} : {accountNickname:defaultName});
        if (id !== 17) assert.equal(response.result, 1);
        if (id === 903) assert.equal(response.accountNickname, defaultName);
        send(26);
        send(23, {eulaHash:terms, isAgree:1});
        send(26);
        send(1);
    }
    login(terms, 1);
    send(26);
    send(1, {}, [904]);
});

test('A fallback belongs to the consented login only, including two channels and an invalid retry', t => {
    const {service} = fixture(t);
    const first = session(service), second = session(service);
    first.login();
    second.login();
    first.send(26);
    second.send(26);
    first.send(23, {eulaHash:terms, isAgree:1});
    second.send(1);
    first.send(1, {}, [904]);
    second.login(terms, 1);
    second.send(26);
    second.send(11, {buildVersion:'unsupported', eulaHash:terms});
    second.send(1);
    first.login(terms, 1);
    first.send(26);
    second.login(terms, 1);
    second.send(23, {eulaHash:terms, isAgree:0});
    first.send(1);
    second.send(26);
    second.send(1);
    first.send(23, {eulaHash:terms, isAgree:1});
    first.login(terms, 1);
    first.send(26);
    service.store.db.prepare('DELETE FROM sessions').run();
    first.send(1);
});

test('Another account owning the default never receives a profile or changes its nickname', t => {
    let other;
    const {service} = fixture(t, store => {
        other = store.account('unrelated-fixture', 'fixture').id;
        store.createAccountName(other, defaultName);
    });
    const {send} = session(service);
    send(11, {eulaHash:terms});
    send(26);
    send(23, {eulaHash:terms, isAgree:1});
    send(1);
    assert.equal(service.store.accountName(other), defaultName);
    assert.equal(service.store.accountName(service.application.localAccount), null);
});

test('Review distinguishes prior timing, an observed popup, and an unconfirmed clean path', () => {
    const pre = [{request:11}, {commandId:921, response:12, event:'tcp_notification'}, {request:17}];
    const post = [{request:11}, {commandId:921, response:12, event:'tcp_post_response_notification'},
        {commandId:904, response:27}, {request:901}, {request:903}, {request:17}];
    assert.equal(summarizeLogin(post, {}).profileBeforeLoginResponse, false);
    assert.equal(summarizeLogin(post, {}).observation, 'nickname-request-observed');
    assert.equal(summarizeLogin(pre, {}).profileBeforeLoginResponse, true);
    assert.equal(summarizeLogin(pre, {}).observation, 'incomplete');
    assert.equal(summarizeLogin(pre, {popup:'seen', characterSelect:'seen'}).observation, 'nickname-ui-observed');
    assert.equal(summarizeLogin(pre, {characterSelect:'seen'}).observation, 'selection-without-recorded-naming');
});

test('Loopback sends 921 first, with one fallback only when selection has not started', async t => {
    const {service} = fixture(t);
    const {application:app} = service;
    await service.start(0);
    const socket = net.connect(service.lobby.server.address().port, '127.0.0.1');
    try {
        socket.setTimeout(4000, () => socket.destroy(new Error('Local login timed out')));
        await once(socket, 'connect');
        const frame = (id, value = {}) => encodeFrame(id, app.codec.encode('DC.Packet.S' + app.names.get(id), value));
        socket.write(Buffer.concat([frame(11, {eulaHash:terms}), frame(26),
            frame(23, {eulaHash:terms, isAgree:1}), frame(26), frame(17), frame(1),
            frame(11, {eulaHash:terms}), frame(26), frame(1), frame(1), frame(17), frame(6)]));
        const decoder = new FrameDecoder(), replies = [];
        for await (const chunk of socket) {
            replies.push(...decoder.push(chunk));
            if (replies.some(f => f.commandId === 7)) break;
        }
        assert.deepEqual(replies.map(f => f.commandId),
            [921, 12, 27, 24, 27, app.commands.S2C_ACCOUNT_CHARACTER_CLASS_LIST_NOT, 18, 2,
                921, 12, 27, 2, 904, 2, app.commands.S2C_ACCOUNT_CHARACTER_CLASS_LIST_NOT, 18, 7]);
    } finally { socket.destroy(); }
});

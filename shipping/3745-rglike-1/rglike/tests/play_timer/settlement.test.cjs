'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {after, before, test} = require('node:test');
const {copyRuntime, createFixture} = require('../carry_check/fixture.cjs');
const {readSettlement} = require('../../controller/Read-RglikeSettlement3745.cjs');
const {resultSlotName, readRglResult} = require('../../ue_exit/read-result.cjs');
const {decodeSlot} = require('../../../framework/layout/slot.cjs');

const temp = fs.mkdtempDisposableSync(path.join(__dirname, '.timer-'));
before(() => copyRuntime(temp.path));
after(() => temp.remove());

for (const {hours, stage, disconnect} of [
    {hours: 2, stage: 15, disconnect: false},
    {hours: 2, stage: 15, disconnect: true},
    {hours: 25, stage: 14, disconnect: false},
]) {
    const transport = disconnect ? 'a closed lobby channel' : hours > 24 ? 'an expired lobby session' : 'an active lobby session';
    test(`a ${hours}-hour entered run at stage ${stage} can settle after ${transport}`, async t => {
        const f = createFixture(t, temp.path);
        const round = await f.start('rglike');
        const original = f.read();
        const enteredAt = round.capture('entry', round.prepared.items, 1).capturedAt;
        const finishedAt = Date.parse(enteredAt) + hours * 60 * 60 * 1000;
        const entry = {matchId: round.matchId, accountId: f.accountId, characterId: f.characterId,
            capture: round.capture('entry', round.prepared.items, 1)};
        f.store.clock = () => finishedAt;
        const [channel] = f.app.contexts.keys();
        const {token} = f.app.contexts.get(channel);
        if (hours > 24) assert.throws(() => f.store.session(token), /Invalid session/);
        else assert.equal(f.store.session(token), f.accountId);
        if (disconnect) {
            // This is the same application call made on TCP idle disconnect.
            f.app.close(channel);
            assert.equal(f.app.contexts.size, 0);
        }
        assert.equal(round.state(), 'entered');

        const controller = require(path.join(temp.path,
            'runtime/lower-floor-3744/backend/src/app/tutorial-inventory-control.cjs')).TutorialInventoryControl;
        const saveDirectory = path.join(temp.path, 'runtime/lower-floor-3744/client-profile/Saved/SaveGames');
        const slot = path.join(saveDirectory, resultSlotName(round.prepared.rglikePlan.matchKey));
        const runControl = controller.prototype.handle;
        const terminalOperation = stage === 15 ? 'rglike-cleared' : 'rglike-extract';
        let oldGeneration = false;
        t.mock.method(controller.prototype, 'handle', function (operation, body, ...rest) {
            if (operation === terminalOperation) {
                const captureTime = new Date(finishedAt).toISOString();
                const pawn = body.capture.nativeCharacterBinding.pawnKey;
                const snapshot = {phase: 'final', complete: true, nativeStatus: 100, nativeSequence: 2,
                    pawn, capturedAt: captureTime, escapeObservation: {status: 'native_edge_returned',
                        calls: 1, completed: 1, accepted: 1, finalStatus: 100, accountMatches: 1, pawn}};
                fs.utimesSync(slot, finishedAt / 1000, finishedAt / 1000);
                const decision = readSettlement(round.prepared, entry, snapshot,
                    expected => readRglResult(saveDirectory, expected, decodeSlot));
                assert.equal(decision.operation, terminalOperation);
                assert.deepEqual(decision.terminal, body.rglikeTerminal);
                body.capture.capturedAt = captureTime;
                if (oldGeneration) body.rglikeTerminal.sourceGeneration -= 1;
            }
            return runControl.call(this, operation, body, ...rest);
        });

        const items = [...round.prepared.items, f.item(91, 'GoldCoins', 2, 0)];
        if (disconnect || hours > 24) {
            assert.throws(() => round.finish(stage, items), /One authenticated current selection is required|Invalid session/);
            assert.equal(round.state(), 'entered');
            if (!disconnect) f.app.close(channel);

            const reconnected = f.app.open();
            function request(command, body = {}) {
                return f.app.dispatch(reconnected, f.app.commands[command], f.app.codec.encode(`DC.Packet.S${command}`, body));
            }
            request('C2S_ACCOUNT_LOGIN_REQ');
            const wrongRole = f.store.createInitializedCharacter(f.accountId,
                {nickname: 'TimerOther'}, f.initializationPlan(f.BARBARIAN));
            request('C2S_LOBBY_ENTER_REQ', {characterId: wrongRole.id});
            assert.throws(() => round.finish(stage, items), /One authenticated current selection is required/);
            assert.equal(round.state(), 'entered');
            request('C2S_LOBBY_ENTER_REQ', {characterId: f.characterId});
        }
        oldGeneration = true;
        assert.throws(() => round.finish(stage, items), /terminal evidence differs from the active run/);
        assert.equal(round.state(), 'entered');
        oldGeneration = false;
        assert.deepEqual(f.read(), original);
        const receipt = round.finish(stage, items);
        assert.equal(receipt.outcome, stage === 15 ? 'cleared' : 'extracted');
        assert.equal(receipt.capturedAt, new Date(finishedAt).toISOString());
        assert.equal(receipt.itemCount, 1);
        assert.equal(round.state(), 'extracted');
        assert.deepEqual(round.finish(stage, items), receipt);
        assert.deepEqual(f.read(), original);
        round.release();
    });
}

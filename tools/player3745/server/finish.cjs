'use strict';

const fs = require('node:fs');
const path = require('node:path');
const {performance} = require('node:perf_hooks');
const {read: readDeath} = require('../framework/server/Read-Death3744.cjs');
const {decodeSlot, publishSlot} = require('../framework/layout/slot.cjs');
const {readSettlement, nativeAcknowledgement} = require('../rglike/controller/Read-RglikeSettlement3745.cjs');
const {readLiveTerminalHistory, exitAckSlot} = require('../rglike/controller/archive-evidence.cjs');
const {readRglResult} = require('../rglike/ue_exit/read-result.cjs');

function roleUnavailable(error) {
    const message = String(error.message).trim();
    const json = message.indexOf('{');
    const prefix = json < 0 ? message : message.slice(0, json);
    const status = error.statusCode ?? error.status ?? error.response?.status ?? prefix.match(/\b([45]\d\d)\b/)?.[1];
    if (status != null && Number(status) !== 400) return false;
    let reason = message.slice(message.lastIndexOf(':') + 1).trim();
    if (json >= 0) {
        try { reason = JSON.parse(message.slice(json)).error; }
        catch { return false; }
    }
    return reason === 'One authenticated current selection is required' || reason === 'Invalid session';
}

function verifyReceipt(receipt, request) {
    const {capture, rglikeTerminal} = request;
    const outcome = rglikeTerminal.outcome === 'cleared' ? 'cleared' : 'extracted';
    if (receipt?.kind !== 'rglike-return-v1' || receipt.state !== 'extracted' ||
        receipt.outcome !== outcome || receipt.matchId !== request.matchId ||
        receipt.characterId !== request.characterId || receipt.runId !== capture.binding.runId ||
        receipt.captureSequence !== capture.sequence || receipt.capturedAt !== capture.capturedAt ||
        !Number.isSafeInteger(receipt.itemCount) || receipt.itemCount < 0 || receipt.itemCount > capture.items.length) {
        throw new Error('Roguelike settlement receipt does not match the submitted capture');
    }
}

function makeFinish({session, round, saveDir, prepared, post, alive, save, delay}) {
    const generation = prepared.sourceGeneration;
    const rgl = prepared.roundMode === 'rglike';
    const deathPath = path.join(saveDir, 'DNDDeath3744.sav');
    const statDeath = () => fs.statSync(deathPath, {throwIfNoEntry: false, bigint: true});
    const sameRound = request => request.matchId === prepared.matchId &&
        request.accountId === prepared.accountId && request.characterId === prepared.characterId;
    let ignoredStamp;

    function probeDeath(published) {
        const before = statDeath();
        let unreadable = false;
        if (before?.size) {
            const stamp = before.mtimeNs + '/' + before.size;
            if (stamp !== ignoredStamp) {
                let result;
                try { result = readDeath(deathPath, session, String(generation), rgl ? '--with-source' : false); }
                catch { unreadable = true; } // Native save may still be in progress.
                if (result) {
                    const death = rgl ? result : {request: result, source: null};
                    if (!sameRound(death.request) || death.request.generation !== generation) {
                        throw new Error('Player death belongs to another published round');
                    }
                    return {death, pending: false};
                }
                if (!unreadable) ignoredStamp = stamp;
            }
        }
        if (published == null) return {death: null};
        const after = statDeath();
        const recent = before?.mtimeNs >= published || after?.mtimeNs >= published;
        const changed = before?.mtimeNs !== after?.mtimeNs || before?.size !== after?.size;
        return {death: null, pending: recent && (changed || after?.size === 0n || unreadable)};
    }

    async function checkDeath() {
        return probeDeath().death;
    }

    async function waitForRole(error) {
        if (!rgl || !roleUnavailable(error)) throw error;
        while (alive()) {
            await delay(1000);
            if (!alive()) break;
            let owner;
            try { owner = await post('selection', {}); }
            catch (failure) {
                if (!roleUnavailable(failure)) throw failure;
                continue;
            }
            if (owner.accountId === prepared.accountId && owner.characterId === prepared.characterId) return;
        }
        throw new Error('Roguelike terminal evidence preserved after the original client exited');
    }

    async function submit(operation, request) {
        for (;;) {
            try { return await post(operation, request); }
            catch (error) { await waitForRole(error); }
        }
    }

    async function completeDeath({request, source}) {
        if (!sameRound(request) || request.generation !== generation || (rgl && !source)) {
            throw new Error('Missing or mismatched player death evidence');
        }
        if (source) save('death-native.json', source);
        save('death-request.json', request);
        const receipt = await submit('death', request);
        if (receipt?.matchId !== request.matchId || receipt.state !== 'aborted' ||
            receipt.outcome !== 'death' || receipt.characterUnchanged !== true ||
            receipt.planHash !== request.planHash || receipt.generation !== request.generation) {
            throw new Error('Unexpected death acknowledgement');
        }
        save('death-receipt.json', receipt);
        return receipt;
    }

    function readTerminal() {
        const load = name => JSON.parse(fs.readFileSync(path.join(round, name), 'utf8').replace(/^\uFEFF/, ''));
        let entry;
        try { entry = load('entry-request.json'); }
        catch (error) {
            if (error.code !== 'ENOENT') throw error;
            entry = load('entry-resume-request.json');
        }
        const result = readSettlement(prepared, entry, load('final-native.json'),
            expected => readRglResult(saveDir, expected, decodeSlot),
            (expected, terminal) => readLiveTerminalHistory(saveDir, expected, terminal, decodeSlot));
        if (result) {
            try { publishSlot(saveDir, nativeAcknowledgement(result.terminal), exitAckSlot); }
            catch (error) { console.warn('Roguelike portal notification failed:', error.code || error.message); }
        }
        return result;
    }

    async function completeRgl(request) {
        const published = fs.statSync(path.join(session, 'prepared-source-' + generation + '.json'), {bigint: true}).mtimeNs;
        let deadline = performance.now() + 5000;
        let settlement, failure, observeUntil, evidence, archived = false;
        do {
            evidence = probeDeath(published);
            if (evidence.death) return {death: evidence.death, receipt: await completeDeath(evidence.death)};
            if (!evidence.pending) {
                if (!settlement && !failure) {
                    try { settlement = readTerminal(); }
                    catch (error) { failure = error; }
                    if (settlement) {
                        observeUntil = performance.now() + 500;
                        deadline = Math.max(deadline, observeUntil + 125);
                    }
                } else if (settlement && performance.now() >= observeUntil) {
                    if (!archived) {
                        request.rglikeTerminal = settlement.terminal;
                        request.capture.items = request.items;
                        delete request.items;
                        if (settlement.operation === 'rglike-cleared') request.capture.phase = 'rglike-cleared';
                        save('rglike-terminal.json', settlement.terminal);
                        save('final-request.json', request);
                        archived = true;
                        continue; // Recheck death after archiving and before every submission.
                    }
                    let receipt;
                    try { receipt = await post(settlement.operation, request); }
                    catch (error) {
                        await waitForRole(error);
                        deadline = performance.now() + 5000;
                        continue;
                    }
                    verifyReceipt(receipt, request);
                    save('final-receipt.json', receipt);
                    return {receipt, death: null};
                }
            }
            await delay(125);
        } while (performance.now() < deadline);
        if (evidence.pending) throw new Error('Roguelike settlement could not resolve a recent death record');
        throw failure || new Error('Native final inventory was captured, but its Roguelike result did not arrive');
    }

    async function releaseRgl(request) {
        if (!sameRound(request)) throw new Error('Settled release identity mismatch');
        const released = await submit('next-round', request);
        if (released?.releasedMatchId !== prepared.matchId || released.sourceGeneration !== generation) {
            throw new Error('Settled release identity mismatch');
        }
        return released;
    }

    return {checkDeath, completeDeath, completeRgl, releaseRgl};
}

module.exports = {makeFinish};

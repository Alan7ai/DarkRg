'use strict';

const assert = require('node:assert/strict');
const {randomUUID} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {decodeSlot, encodeSlot} = require('../../../framework/layout/slot.cjs');
const {gearEvents, readDeck} = require('../../core/plan.cjs');
const {prepareGear, gearVersion, rewardedStages, cardsPerStage} = require('../../ue_gear/prepare.cjs');
const {Scenario, runScenario, itemCodec} = require('./simulate.cjs');

const directory = path.resolve(__dirname, '../../../research/lower-floor-3744/Saved/Package3744');
const outgoingPath = path.join(directory, 'rgl-gear-outgoing.json');
const incomingPath = path.join(directory, 'rgl-gear-incoming.json');
const requestMagic = 'DND3745.RglGear.Request.1';
const offersPerGeneration = rewardedStages * cardsPerStage;

function decodePacket(text, limit, label) {
    assert(typeof text === 'string' && text.length && text.length <= 4 * Math.ceil(limit / 3),
        `${label} must be a Base64 GVAS payload within the native size limit`);
    const buffer = Buffer.from(text, 'base64');
    assert(buffer.length <= limit && buffer.toString('base64') === text, `${label} contains invalid Base64`);
    try {
        return {buffer, events: decodeSlot(buffer)};
    } catch (cause) {
        throw new Error(`${label} is incompatible with the GVAS reader (${buffer.length} bytes, ` +
            `header ${buffer.subarray(0, 32).toString('hex')}). ${cause.message}`, {cause});
    }
}

function readGeneration(source, index) {
    const label = `Generation ${index + 1}`;
    assert(source && typeof source === 'object', `${label} requires an identity, deck and rows`);
    const {identity, deck, rows} = source;
    const {buffer: deckBuffer, events} = decodePacket(deck, 262144, `${label} deck`);
    const parsed = readDeck(events);
    assert.deepEqual(identity, {
        matchKey: parsed.matchKey, generation: parsed.generation, planDigest: parsed.planDigest,
    }, `${label} envelope must match the deck identity`);
    assert(Array.isArray(rows) && rows.length === offersPerGeneration, `${label} requires ${offersPerGeneration} requests`);

    const items = prepareGear(parsed, itemCodec(), (stage, option) =>
        String(9203000000000000000n + BigInt(index * offersPerGeneration + (stage - 1) * cardsPerStage + option)));
    const gearBuffer = encodeSlot(gearEvents(parsed, {...identity, version: gearVersion, deckDigest: parsed.deckDigest, items}));
    const requests = rows.map(({stage, option, requestId, itemId, packet}, rowIndex) => {
        const item = items[rowIndex];
        const rowLabel = `${label} request ${rowIndex + 1} (${item.stage}/${item.card})`;
        assert.deepEqual([stage, option, requestId, itemId], [item.stage, item.card, rowIndex + 1, item.itemId],
            `${rowLabel} metadata must match its ordered reserved offer`);
        const {buffer, events} = decodePacket(packet, 16384, rowLabel);
        assert.deepEqual(events, [requestMagic, identity.matchKey, String(identity.generation), identity.planDigest,
            String(stage), item.stageNonce, String(option), itemId, String(requestId)],
            `${rowLabel} buffer must match the envelope, stage nonce and reserved offer`);
        return {stage, option, requestId, itemId, buffer, uid: item.uid, rowLabel};
    });
    return {run: {identity, deckBuffer, gearBuffer}, requests};
}

function exerciseGeneration(script, {run, requests}) {
    script.start(run);
    const rows = requests.map(({stage, option, requestId, itemId, buffer, uid, rowLabel}) => {
        script.restart();
        const granted = script.save(buffer, {label: `${rowLabel} first grant`, result: 'granted', attempts: 1, uid});
        script.save(buffer, {label: `${rowLabel} same bytes replay`, result: 'granted', sameAs: granted});
        script.dump(new Map([[uid, '2']]));

        script.restart();
        const retry = script.save(buffer, {label: `${rowLabel} full backpack`, result: 'retry', attempts: 1, outcome: 'full'});
        script.dump(new Map());

        script.restart();
        const stageStart = (stage - 1) * cardsPerStage;
        const earlier = requests[stageStart + (option === 1 ? 1 : 0)];
        let blocked;
        if (requestId === 1) {
            // No positive request number can precede 1. A prior different
            // offer returns no ACK, so use an uncertain native result for
            // this option's real blocked receipt.
            script.save(earlier.buffer, {label: `${rowLabel} prior claim on another card`, result: 'granted',
                attempts: 1, uid: earlier.uid});
            script.save(buffer, {label: `${rowLabel} stale request after different grant`});
            script.dump(new Map([[earlier.uid, '2']]));
            script.restart();
            blocked = script.save(buffer, {label: `${rowLabel} uncertain native result`, result: 'blocked',
                attempts: 1, uid, outcome: 'partial'});
            script.dump(new Map([[uid, '3']]));
        } else {
            // Later stages' first option need an earlier number to set up
            // the claim. Only this setup request is synthetic.
            let setup = earlier.buffer;
            if (option === 1) {
                const fields = decodeSlot(setup);
                fields[8] = '1';
                setup = encodeSlot(fields);
            }
            script.save(setup, {label: `${rowLabel} earlier claim on another card`, result: 'granted',
                attempts: 1, uid: earlier.uid});
            blocked = script.save(buffer, {label: `${rowLabel} other card already claimed`, result: 'blocked'});
            script.dump(new Map([[earlier.uid, '2']]));
        }
        return {stage, option, requestId, itemId, granted, retry, blocked};
    });
    return {identity: run.identity, rows};
}

function prepareExchange(outgoing) {
    assert(outgoing?.version === 1 && Array.isArray(outgoing.generations) && outgoing.generations.length === 2,
        'Expected a v1 editor mailbox with exactly two generations');
    const inputs = outgoing.generations.map(readGeneration);
    assert.notEqual(inputs[0].run.identity.generation, inputs[1].run.identity.generation,
        'Expected distinct generation numbers');
    const script = new Scenario();
    const results = inputs.map(input => exerciseGeneration(script, input));
    return {script, results};
}

function receiptExchange(results) {
    return {version: 1, generations: results.map(({identity, rows}) => ({identity, rows: rows.map(
        ({stage, option, requestId, itemId, granted, retry, blocked}) => ({stage, option, requestId, itemId,
            granted: granted.receipt.toString('base64'), retry: retry.receipt.toString('base64'),
            blocked: blocked.receipt.toString('base64')})),
    }))};
}

async function main() {
    const outgoing = JSON.parse(fs.readFileSync(outgoingPath, 'utf8'));
    const {script, results} = prepareExchange(outgoing);
    await runScenario(script);
    const temporary = path.join(directory, `.rgl-gear-incoming-${randomUUID()}.tmp`);
    try {
        fs.writeFileSync(temporary, JSON.stringify(receiptExchange(results)), {encoding: 'utf8', flag: 'wx'});
        fs.renameSync(temporary, incomingPath);
    } finally {
        fs.rmSync(temporary, {force: true});
    }
    console.log(`Accepted ${results.length * offersPerGeneration} GVAS v3 requests with Unreal 5.8 headers.`);
    console.log(`Wrote ${results.length * offersPerGeneration * 3} C++ GVAS receipts to ${incomingPath}`);
}

if (require.main === module) {
    main().catch(error => {
        console.error(error);
        process.exitCode = 1;
    });
}

module.exports = {prepareExchange};

'use strict';

const fs = require('node:fs');
const path = require('node:path');
const {encodeSlot} = require('../../../framework/layout/slot.cjs');
const {gearEvents} = require('../../core/plan.cjs');
const {prepareGear, gearVersion, rewardedStages, cardsPerStage} = require('../../ue_gear/prepare.cjs');
const {sample} = require('../../ue/fixtures.cjs');
const {Scenario, runScenario, itemCodec} = require('./simulate.cjs');

const output = path.resolve(__dirname,
    '../../../research/rgl-standalone-qa/Saved/Package3744/qa-gear-replies.json');

function addGeneration(script, seed, generation) {
    const {identity, deck, rgl} = sample(seed, generation);
    const items = prepareGear(deck, itemCodec(), (stage, option) =>
        String(9204000000000000000n + BigInt((generation * rewardedStages + stage - 1) * cardsPerStage + option)));
    const gearBuffer = encodeSlot(gearEvents(deck, {...identity, version: gearVersion, deckDigest: deck.deckDigest, items}));
    script.start({identity, deckBuffer: Buffer.from(rgl, 'base64'), gearBuffer});

    const inventory = new Map();
    const rows = deck.stages.slice(0, rewardedStages).map(({index: stage, nonce}) => {
        const mask = (stage - 1) % 8;
        const slot = (stage - 1) % 3 + 1;
        const refreshes = [0, 1, 2].map(i => Number(Boolean(mask & (1 << i))));
        // The first synthetic run takes both boss cards. Use the entire
        // newly earned allowance on its winning hand and on a later hand.
        if (generation === 41 && [5, 9, 10, 14].includes(stage)) refreshes[slot-1] = stage < 10 ? 3 : 5;
        const option = slot + 3 * refreshes[slot-1];
        const requestId = stage;
        const {itemId, uid} = items[(stage - 1) * cardsPerStage + option - 1];
        const events = ['DND3745.RglGear.Request.1', identity.matchKey, String(generation), identity.planDigest,
            String(stage), nonce, String(option), itemId, String(requestId)];
        const grant = script.save(encodeSlot(events), {label: `Generation ${generation}, stage ${stage}, option ${option}`,
            result: 'granted', attempts: 1, uid});
        inventory.set(uid, '2');
        return {stage, mask, refreshes, slot, option, itemId, requestId, events, grant};
    });
    script.dump(inventory);
    return {identity, deckDigest: deck.deckDigest, rows};
}

async function main() {
    const script = new Scenario();
    const generations = [addGeneration(script, '11', 41), addGeneration(script, '29', 42)];
    await runScenario(script);
    const document = {version: 2, generations: generations.map(({identity, deckDigest, rows}) => ({
        identity, deckDigest,
        rows: rows.map(({grant, ...row}) => ({...row, granted: grant.receipt.toString('base64')})),
    }))};
    fs.writeFileSync(output, JSON.stringify(document), 'utf8');
    console.log(`Wrote ${generations.length * rewardedStages} C++ GVAS grant receipts to ${output}`);
}

if (require.main === module) {
    main().catch(error => {
        console.error(error);
        process.exitCode = 1;
    });
}

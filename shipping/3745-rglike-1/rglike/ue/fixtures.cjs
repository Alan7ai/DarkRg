'use strict';
const {createHash}=require('node:crypto');
const {buildDeck,deckEvents,format}=require('../core/plan.cjs');
const {encodeSlot}=require('../../framework/layout/slot.cjs');
const {nativeAcknowledgement}=require('../controller/Read-RglikeSettlement3745.cjs');
const {eventsFor}=require('../../framework/core/bridge.cjs');
const {createPlan}=require('../../framework/core/session.cjs');
const {three}=require('../../framework/layout/campaign.cjs');
const base64=events=>encodeSlot(events).toString('base64');

function sample(seed, generation) {
    const scene=createPlan({seed,campaign:three});
    const matchKey=createHash('sha256').update('rgl-ue-only:'+seed).digest('hex').slice(0,32);
    const identity={matchKey,generation,planDigest:scene.sha256};
    const regular=eventsFor(scene,matchKey,generation);
    const main=[format.mode,...regular.slice(1)];
    const deck=buildDeck({seed,identity});
    const events=deckEvents(deck);
    const exitReceipts=deck.stages.map(stage=>{
        const fields=nativeAcknowledgement({matchKey,sourceGeneration:generation,planDigest:identity.planDigest,
            stage:stage.index,stageNonce:stage.nonce,outcome:stage.index===15?'cleared':'withdrawn',
            completion:stage.kind==='boss'?'boss':'kills'});
        const wrong=fields.map((_,ix)=>fields.map((field,j)=>ix===j?'foreign':field));
        return {valid:base64(fields),invalid:[fields.slice(0,-1),fields.concat('extra'),...wrong].map(base64)};
    });
    return {identity,deck,exitReceipts,ordinary:base64(regular),main:base64(main),rgl:base64(events),
        wrongRound:base64(events.map((value,index)=>index===1?'f'.repeat(32):value)),
        wrongGeneration:base64(events.map((value,index)=>index===2?String(generation+1):value)),
        wrongMap:base64(events.map((value,index)=>index===3?'a'.repeat(64):value)),
        truncated:base64(events.slice(0,-1))};
}
if(require.main===module) process.stdout.write(JSON.stringify([sample('11',41),sample('29',42)]));
module.exports={sample};

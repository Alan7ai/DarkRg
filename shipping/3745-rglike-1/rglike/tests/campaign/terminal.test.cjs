'use strict';
// No client, editor, live watcher or hardware input. A standalone run of the
// same staged lobby and post-entry controller used by the three-round QA lab.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {openLobby} = require('./lobby.cjs');
const {cardsPerStage} = require('../../ue_gear/prepare.cjs');
const {decodeSlot,encodeSlot} = require('../../../framework/layout/slot.cjs');
const python = process.env.DND_UE_PYTHON || 'python';

test('one isolated Barbarian uses the round controller for withdrawal, death and final victory',
    {skip:process.platform !== 'win32',timeout:60000},async t=>{
    const lobby = await openLobby(t);
    let parcels=0;
    for (const [outcome,stage,rewards,route] of [['withdrawn',5,4,1],['death',2,2,2],['cleared',15,14,0]]) {
        const {deck,identity,deckBuffer,gearBuffer} = await lobby.begin();
        const rows=decodeSlot(deckBuffer);
        const gear=decodeSlot(gearBuffer);
        for (const floor of deck.stages) {
            assert.equal(floor.rewards.length,floor.index===15?0:3);
            assert.equal(floor.rerolls.length,floor.index===15?0:15);
            assert([...floor.rewards,...floor.rerolls].every(card=>card.kind==='gear'));
        }
        const reservation=(i,option)=>gear[6+(cardsPerStage*i+option-1)*6+3];
        const ctx={rows,deck,route,outcome,last:stage};
        const log=JSON.parse(execFileSync(python,['-B',path.join(__dirname,'../journey/drive.py')],{
            input:JSON.stringify(ctx),encoding:'utf8',windowsHide:true,timeout:15000}));
        const inventory=log.requests.map((req,i)=>{
            const option=Number(req[6]);
            assert.equal(Number(req[4]),i+1);
            assert(option>=1&&option<=cardsPerStage);
            const {rewards,rerolls}=deck.stages[i];
            assert.equal(req[7],[...rewards,...rerolls][option-1].id);
            return {uid:reservation(i,option),itemId:req[7],count:1,inventoryId:2,slotId:i};
        });
        if(outcome==='death'){
            // The second grant reached inventory just before a lethal hit.
            inventory.push({uid:reservation(1,1),itemId:deck.stages[1].rewards[0].id,
                count:1,inventoryId:2,slotId:1});
        }
        assert.equal(inventory.length,rewards);
        const scope=[identity.matchKey,String(identity.generation),identity.planDigest];
        const death=outcome==='death';
        const terminal=death?null:['DND3745.RglResult.1',...scope,String(stage),deck.stages[stage-1].nonce,outcome,log.terminal.Completion];
        let acknowledgements=0;
        const report=await lobby.settle({outcome,stage,inventory,
            historyBuffer:encodeSlot(log.history),
            acceptPortal:death?null:async bytes=>{
                assert.deepEqual(decodeSlot(bytes),['DND3745.RglExit.Accept.1',...terminal.slice(1)]);
                acknowledgements++;
                return encodeSlot(log.history);
            },
            deathBuffer:death?encodeSlot(['DND3744.Death.1',...scope,'100','-1']):null,
            resultBuffer:death?null:encodeSlot(terminal)});
        assert.equal(acknowledgements,death?0:1);
        assert.equal(report.parcelsBefore,parcels);
        parcels+=report.deliveredRewards;
        assert.equal(report.parcelsAfter,parcels);
        assert.equal(report.rewardCount,rewards);
        assert.equal(report.deliveredRewards,death?0:rewards-report.droppedRewards-report.backpackOverflow);
        assert.deepEqual(report.controller.ops,[death?'death':stage===15?'rglike-cleared':'rglike-extract','next-round']);
    }
    const delivery=await lobby.finish();
    assert.equal(delivery.claimedRewards,parcels);
    assert.equal(delivery.startingInventoryPreserved,true);
    assert.equal(delivery.parcelCount,0);
});

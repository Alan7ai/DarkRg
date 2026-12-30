'use strict';
// Offline session events only. The engine owns the real streaming handles.
const assert = require('node:assert/strict');
const test = require('node:test');
const {DungeonSession, createPlan} = require('../../framework/core/session.cjs');
const {three} = require('../../framework/layout/campaign.cjs');
const plan = createPlan({seed:'3745', campaign:three});
const player = {characterId:'tester', pawn:'p', controller:'c', playerState:'s'};

function land(run, ticket = run.pending) {
    return run.land(ticket, player, {owner:ticket.name, grounded:true, operable:true, streams:['root-' + ticket.visit]});
}

function drain(run) {
    while (run.retiring.length) {
        const {ticket,handle} = run.retiring[0];
        const clear = {registered:false, liveObjects:0};
        assert(!run.confirmUnload(ticket,handle,clear));
        assert(run.confirmUnload(ticket,handle,clear));
    }
}

function secondRoom() {
    const run = new DungeonSession({plan, matchId:'offline-transition', round:1, player});
    let oldScope;
    for (const room of [1,2]) {
        assert(land(run));
        drain(run);
        const floor = run.active;
        const m = floor.floor.modules.find(m => m.portal?.color === 'red');
        oldScope = run.loadModule(floor.ticket,m.instanceId,m.layers);
        assert(run.activate(oldScope,m.portal.id));
        assert(land(run));
        const t = run.active.ticket;
        assert(run.interact(t,{owner:t.name,key:'F',actor:'actor'+room,box:'box'+room,width:6,height:5}));
        run.tick(run.active.deadline);
        const seal = {...run.roomKey(),sealed:true,pendingInventory:false,aborted:false};
        assert(run.sealed(t,seal));
        assert(!run.sealed(t,seal));
        assert(!run.pending);
        if (room === 1) drain(run);
    }
    return {run,oldScope};
}

test('second seal waits for all Crypt releases and stale callbacks cannot land a failed Inferno load', () => {
    const {run,oldScope} = secondRoom();
    const {ticket,handle} = run.retiring[0];
    assert(!run.confirmUnload(ticket,handle,{registered:false,liveObjects:1}));
    assert(!run.pending);
    const expected = run.retiring.map(item => item.handle);
    drain(run);
    assert.deepEqual(run.events.filter(e => e.kind === 'released' && e.ticket.name === 'crypt').map(e=>e.handle), expected);
    assert(!run.current(oldScope));
    const room = run.active;
    for (let attempt = 0; attempt < 3; attempt++) {
        const failed = run.pending;
        assert.equal(failed.name,'inferno');
        assert(run.fail(failed,'stream unavailable'));
        assert(!land(run,failed));
        assert(!run.fail(failed,'late'));
        assert.equal(run.active,room);
    }
    assert.equal(run.pending,null);
    assert.equal(run.events.at(-1).kind,'load-failed');
    assert(room.ended && !room.panel && room.seal.roomVisit === 2);
    assert.equal(run.events.filter(e=>e.kind==='sealed').length,2);
    assert(!run.events.some(e=>['settled','extract'].includes(e.kind)));
});

test('abort during Crypt retirement drains previous handles without starting Inferno or settling', () => {
    const {run} = secondRoom();
    assert(run.retiring.length);
    assert(run.abort('left during unload'));
    drain(run);
    assert.equal(run.committed,'aborted');
    assert.equal(run.pending,null);
    assert(!run.events.some(e => e.kind === 'load' && e.ticket.name === 'inferno'));
    assert(!run.events.some(e=>['settled','extract'].includes(e.kind)));
});

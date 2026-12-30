'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {inspect} = require('./review-hoard.cjs');
const {source} = require('../vault-catalog/metadata.json');

function row(stage, time, on, id = 1) {
    return ['TreasureHoard3745', 'match=m', 'generation=1', 'phase=6', 'worldSeconds='+time,
        'stage='+stage, 'room='+source.root+source.placement, 'origin=X=0 Y=0 Z=0', 'count=1',
        'actor=/Game/Test.Test:PersistentLevel.BP_Hoard01_N_C_'+id, 'on='+on, 'off='+!on, 'collision=true'
    ].join(' | ');
}
const observed = row('observed-off',1,false);
const send = row('activation-requested',15,false);
const activated = row('activated',15,true);
const review = lines => inspect(lines,'m','1',{center:[0,0,0], confirmedDeath:{time:10}});

test('One actor, a recorded death, one activation. Prompt and loot remain unverified', () => {
    const r = review([observed,send,activated]);
    assert.equal(r.requests,1);
    assert.equal(r.observations.length,3);
    assert.equal(r.rejected,0);
    assert.equal(r.prompt,'unverified');
    assert.equal(r.loot,'unverified');
});

test('No inference from a missing actor, another round, replacement or repeated request', () => {
    for (const first of [[], [observed.replace('match=m','match=other')], [row('observed-off',1,false,2)]]) {
        assert.equal(review([...first,send,activated]).rejected,2);
    }
    assert.equal(review([observed,send,send]).rejected,1);
    assert.equal(review([observed,row('activation-requested',4,false)]).rejected,1);
    assert.equal(review([observed,send,activated.replace('phase=6','phase=0')]).rejected,1);
});

test('A stable neutral pile can activate once. Losing a previously observed Off state disarms it', () => {
    const neutral = row('observed-neutral',1,false).replace('off=true','off=false') + ' | hasOn=true | hasOff=false';
    const pending = send.replace('off=true','off=false');
    const result = review([neutral,pending,activated]);
    assert.equal(result.rejected,0);
    assert.equal(result.observations[0].hasOn,true);
    assert.equal(result.observations[0].hasOff,false);
    assert.equal(review([neutral, row('initialized-off',2,false), pending]).rejected,1);
    assert.equal(review([neutral, row('native-on',12,true), send]).rejected,1);
});

test('Crypt and Inferno have independent identities and one-shot requests', () => {
    const {sources, rooms} = require('../boss/original-placements.json');
    const lines = [observed,send,activated];
    const crypt = sources.moduleRoot + rooms.find(r => r.floor === 'crypt').package;
    const both = [...lines.map(s => s.replace(source.root+source.placement,crypt)),...lines];
    for (const floor of ['crypt','inferno']) {
        const result = inspect(both,'m','1',{floor,center:[0,0,0],confirmedDeath:{time:10}});
        assert.equal(result.floor,floor);
        assert.equal(result.requests,1);
        assert.equal(result.rejected,0);
        assert.equal(result.observations.length,3);
    }
});

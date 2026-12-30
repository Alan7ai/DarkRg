'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {decodeCounts, summarizeCounts} = require('./review-counts.cjs');
const {rooms, sources} = require('../boss/original-placements.json');
const planned = rooms.filter(r => r.hoard01_9).map(r => ({...r, center:[3200,0,0]}));

function identity(floor, suffix) {
    return ['TreasureHoard3745', 'match=m', 'generation=2', 'phase=6', 'worldSeconds=3.2',
        'stage=observed-neutral', 'room='+sources.moduleRoot+planned.find(r => r.floor === floor).package,
        'origin=X=3200.000 Y=0 Z=0', 'count=1', 'actor=/Game/A.A:PersistentLevel.BP_Hoard01_N_C_'+suffix,
        'on=false', 'off=false'].join(' | ');
}
function sample(sequence, floor, suffix, value, mask, zeros=0) {
    const b = Buffer.alloc(16);
    b.set([20,2,3,4,5,6,Math.min(sequence,255),zeros]);
    const packed = BigInt(suffix+1) | BigInt(mask)<<32n | BigInt(value)<<42n |
        BigInt(floor)<<50n | BigInt(sequence)<<52n;
    b.writeBigUInt64LE(packed,8);
    return {grades:{matchKey:'m',generation:2,hoard3745:b.toString('base64')}};
}
const crypt = identity('crypt',2147344267);
const inferno = identity('inferno',0);
const first = sample(1,2,2147344267,9,512);
const summarize = (rows,lines=[crypt,inferno]) => summarizeCounts(rows,lines,'m','2',planned);

test('Old, absent, empty or unrelated records cannot establish counts', () => {
    for (const rows of [[], [{grades:{matchKey:'m',generation:2}}],
        [{grades:{...first.grades,matchKey:'other'}}], [{grades:{...first.grades,generation:1}}],
        [{grades:{...first.grades,hoard3745:Buffer.alloc(16).toString('base64')}}]]) {
        const report = summarize(rows);
        assert.equal(report.status,'unverified');
        assert.deepEqual(report.actors,[]);
        assert.equal(report.loot,'unverified');
    }
    const startup = summarize([sample(0,0,-1,0,0)]);
    assert.deepEqual(startup.actors,[]);
    assert.deepEqual(startup.totals,{localRequests:20,initial3:2,initial5:3,initial6:4,
        initial9:5,initialOther:6,remainingReads:0,zeroReads:0});
});

test('Exact little-endian fields, canonical standard Base64, saturation and signed sentinels', () => {
    const last = sample(4095,3,4294967294,255,1023,255);
    const value = last.grades.hoard3745;
    assert.equal(value,'FAIDBAUG/////////////w==');
    for (const invalid of [null, {}, value.replaceAll('/','_'), value.replace('w==','x=='),
        value.slice(0,-1), Buffer.alloc(17).toString('base64')]) assert.equal(decodeCounts(invalid),null);
    const report = summarize([sample(1,3,4294967294,254,0),last]);
    assert.deepEqual(report.saturated,['remainingReads','zeroReads']);
    assert.deepEqual(report.actors[0], {floor:'inferno',suffix:4294967294,role:'other',
        seen:[0,1,2,3,4,5,6,7,8,9],readings:[{sequence:1,remaining:'abnormal'},{sequence:4095,remaining:-1}]});
});

test('Cumulative samples are not added. A repeated snapshot or a gap does not invent reads or loot', () => {
    const end = sample(5,2,2147344267,0,897,1);
    const report = summarize([first,first,sample(2,2,2147344267,9,512),end,end]);
    assert.equal(report.status,'observed');
    assert.equal(report.samples,5);
    assert.equal(report.missed,2);
    assert.equal(report.totals.remainingReads,5);
    assert.equal(report.totals.zeroReads,1);
    assert.equal(report.loot,'unverified');
    assert.deepEqual(report.actors,[{floor:'crypt',suffix:2147344267,role:'boss',seen:[0,7,8,9],
        readings:[{sequence:1,remaining:9},{sequence:2,remaining:9},{sequence:5,remaining:0}]}]);
});

test('A floor and an exact actor suffix are both required for a boss association', () => {
    const rows = [first,sample(2,3,2147344267,8,256),sample(3,3,0,7,128),
        sample(4,2,0,4,16),sample(5,1,0,2,4),sample(6,2,-1,5,32)];
    const report = summarize(rows,[crypt,crypt,inferno]);
    assert.deepEqual(report.actors.map(a => a.role),['boss','other','boss','other','other','unverified']);
    for (const lines of [[], [crypt,identity('crypt',17)], [crypt+' | count=1'],
        ...['match=m','generation=2','phase=6','X=3200','BP_Hoard01_N_C','count=1','room='].map(s => [crypt.replace(s,'wrong')])])
        assert.equal(summarize([first],lines).actors[0].role,'unverified');
});

test('Malformed, contradictory and regressing samples cannot replace accepted observations', () => {
    for (const bad of [sample(0,2,13,0,0), sample(2,2,13,8,1), sample(2,2,13,42,0)]) {
        assert.equal(decodeCounts(bad.grades.hoard3745),null);
    }
    const rows = [first,{grades:{...first.grades,hoard3745:'invalid'}},sample(1,3,0,4,16),
        sample(2,0,0,3,8),sample(2,3,0,0,1,3),sample(3,3,0,0,1,1),first];
    const result = summarize(rows);
    assert.equal(result.status,'partial');
    assert.equal(result.rejected,5);
    assert.equal(result.samples,2);
    assert.equal(result.totals.remainingReads,3);
});

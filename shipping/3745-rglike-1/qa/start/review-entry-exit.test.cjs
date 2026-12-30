'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {readException, correlate} = require('./review-entry-exit.cjs');

test('match a dump by PID and second-resolution lifetime, not the newest filename', () => {
    const data = Buffer.alloc(220);
    data.write('MDMP');
    const put = (offset, ...values) => values.forEach((n, i) => data.writeUInt32LE(n, offset + 4 * i));
    put(8, 3, 32);
    put(20, 10);
    put(32, 15, 12, 72, 6, 40, 84, 24, 16, 124);
    put(72, 12, 1, 101);
    put(84, 201, 0, 0xc0000005);
    put(124, 1, 102, 140, 0);
    put(140, 20);
    data.write('GameThread', 144, 'utf16le');
    const hit = readException(data, 101, 10800, 12000);
    assert.equal(hit.fault, 201);
    assert.equal(hit.main, 102);
    assert.equal(hit.gameThreadFault, false);
    assert.equal(readException(data, 102, 9000, 12000), null);
    assert.equal(readException(data, 101, 11000, 12000), null);
    assert.equal(readException(data, 101, 8000, 9999), null);
    assert.throws(() => readException(data.subarray(0, 95), 101, 9000, 12000));
});

test('lobby timestamps are optional, bound to the run, and distinct from thread attribution', () => {
    const utc = ms => new Date(ms).toISOString();
    const b = {runId: 'A', clientPid: 1, clientStartUtc: utc(1200)};
    const snapshot = {...b, version: 1, sampledUtc: utc(5000), threads: [{id: 2, createdUtc: utc(3000)}]};
    const check = row => correlate(row, b, 2, 2998, 10000);
    assert.equal(check(null).status, 'not-recorded');
    assert.equal(check(snapshot).relativeToWwiseInitMs, 2);
    assert.equal(check({...snapshot, threads: []}).status, 'not-in-sample');
    for (const other of [{clientPid: 9}, {runId: 'B'}, {clientStartUtc: utc(1210)},
        {sampledUtc: utc(11000)}, {threads: [...snapshot.threads, ...snapshot.threads]},
        {threads: [{id: 2, createdUtc: utc(1100)}]}]) {
        assert.throws(() => check({...snapshot, ...other}));
    }
});

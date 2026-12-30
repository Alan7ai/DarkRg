'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const {encodeSlot, decodeSlot} = require('../../../framework/layout/slot.cjs');

test('only stable new station replies for this match and generation survive a close', () => {
    const work = fs.mkdtempDisposableSync(path.join(os.tmpdir(), 'booth-watch-'));
    try {
        const id = 'f005ba11-a000-4a00-a000-000000000001';
        const key = createHash('sha256').update(id).digest('hex').slice(0,32);
        const slot = 'DNDRglBoothAck3745_' + key + '.sav';
        const receipt = ['DND3745.RglBooth.Receipt.1', key, '17', 'c'.repeat(64), '6', 'd'.repeat(32),
            'pick|v2_WB_BagItem_C_2147337333', '/Game/A.A:PersistentLevel.BP_GoblinSmuggler_C_7','9','pick-bag'];
        const raw = encodeSlot(receipt);
        const closed = receipt.with(6,'close').with(8,'10').with(9,'closed');
        for (const [name, data] of Object.entries({
            valid:raw, close:encodeSlot(closed), wrong:encodeSlot(receipt.with(1,'a'.repeat(32))),
            stale:encodeSlot(receipt.with(2,'16')), short:raw.subarray(0,-9), huge:Buffer.alloc(16385)
        })) fs.writeFileSync(path.join(work.path,name),data);
        execFileSync('pwsh', ['-NoProfile','-NonInteractive','-Command',`
            $ErrorActionPreference='Stop'
            . $env:BOOTH_WATCH
            $s=New-CryptMonsterRegistryWatch3744
            $s.Entry=@{MatchId='${id}';CapturedAt=[DateTime]::UtcNow.AddMinutes(-2)}
            $p=@{matchId='${id}';roundMode='normal';sourceGeneration=17}
            $path=Join-Path $pwd.Path '${slot}'
            function Publish-BoothTest([string]$Name,[int]$Second) {
                [IO.File]::Copy((Join-Path $pwd.Path $Name),$path,$true)
                [IO.File]::SetLastWriteTimeUtc($path,$s.Entry.CapturedAt.AddSeconds($Second))
                Save-DndBoothObservation3745 $pwd.Path $pwd.Path $s $p
            }
            Publish-BoothTest 'valid' 1
            $p.roundMode='rglike'
            Publish-BoothTest 'valid' -1
            Publish-BoothTest 'wrong' 2
            Publish-BoothTest 'stale' 3
            Publish-BoothTest 'short' 4
            Publish-BoothTest 'huge' 5
            Publish-BoothTest 'valid' 6
            Save-DndBoothObservation3745 $pwd.Path $pwd.Path $s $p
            Publish-BoothTest 'close' 7
        `], {cwd:work.path, windowsHide:true, env:{...process.env,
            BOOTH_WATCH:path.resolve(__dirname,'../../../runtime/Watch-CryptMonsterRegistry3744.ps1')}});
        const files = fs.readdirSync(work.path).filter(name => name.startsWith('merchant-')).sort();
        assert.equal(files.length,2);
        assert(files.every(name => name.startsWith('merchant-17-' + key + '-')));
        assert.deepEqual(files.map(name => decodeSlot(fs.readFileSync(path.join(work.path,name)))),[receipt,closed]);
        assert.deepEqual(fs.readFileSync(path.join(work.path,slot)),encodeSlot(closed));
    } finally {work.remove();}
});

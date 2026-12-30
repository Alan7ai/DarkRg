'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {fromSlot} = require('./Read-Death3744.cjs');
const {encodeSlot} = require('../layout/slot.cjs');
const prepared = {matchId: 'round2', accountId:'account', characterId:'role', sourceGeneration:2};
const matchKey = crypto.createHash('sha256').update(prepared.matchId).digest('hex').slice(0,32);
const plan = {generation:2,matchKey,seed:'19452'};
const check = {matchKey,planHash:'a'.repeat(64),seed:plan.seed};
const fields = ['DND3744.Death.1',matchKey,'2',check.planHash,'12.5','0.0'];

test('death reader rejects a stale visit, nonlethal change and malformed save',()=>{
    const read = values => fromSlot(encodeSlot(values),prepared,plan,check);
    assert.equal(read(fields).generation,2);
    for (const index of [1,2,3]) assert.equal(read(fields.with(index,'stale')),null);
    for (const [key,value] of [[4,'0'],[4,'NaN'],[5,'0.01'],[5,'']])
        assert.throws(()=>read(fields.with(key,value)));
    assert.throws(()=>fromSlot(Buffer.alloc(16),prepared,plan,check));
});

test('controller passes the selected round GVAS to death and saves the acknowledgement', t=>{
    const temp=fs.mkdtempSync(path.join(os.tmpdir(),'dnd-death-3744-'));
    t.after(()=>fs.rmSync(temp,{recursive:true,force:true}));
    for (const [name,data] of [['prepared-source',prepared],['dungeon-plan',plan],['plan-check',check]])
        fs.writeFileSync(path.join(temp,name+'-2.json'),JSON.stringify(data));
    fs.writeFileSync(path.join(temp,'DNDDeath3744.sav'),encodeSlot(fields));
    const script=[
        'param($Watcher,$NodePath,$Run)',
        "$ErrorActionPreference='Stop'",
        '. $Watcher',
        '$expected=Get-Content -LiteralPath (Join-Path $Run "prepared-source-2.json") -Raw | ConvertFrom-Json',
        'function Save-Once($name,$data){$data|ConvertTo-Json|Out-File -LiteralPath (Join-Path $Run $name) -NoClobber}',
        'function Post($op,$data){',
        ' if($op -cne "death" -or $data.generation -is [string] -or $data.oldHealth -ne 12.5 -or $data.newHealth -ne 0){throw "invalid death"}',
        ' return @{matchId=$data.matchId;outcome="death";state="aborted";characterUnchanged=$true;planHash=$data.planHash;generation=$data.generation}',
        '}',
        '$death=Read-DndPlayerDeath3744 $NodePath $Run $expected $Run',
        'if(-not $death){throw "no event"}',
        '$null=Complete-DndPlayerDeath3744 $death',
    ].join('\n');
    const ps=path.join(temp,'test.ps1');
    fs.writeFileSync(ps,script);
    execFileSync('pwsh',['-NoProfile','-File',ps,path.join(__dirname,'Watch-Death3744.ps1'),process.execPath,temp],
        {windowsHide:true,encoding:'utf8'});
    const load = name => JSON.parse(fs.readFileSync(path.join(temp,name),'utf8'));
    assert.equal(load('death-request.json').reason,'player-health-zero');
    assert.equal(load('death-receipt.json').state,'aborted');
    assert(!fs.existsSync(path.join(temp,'final-receipt.json')));
});

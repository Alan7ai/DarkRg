'use strict';
const fs = require('node:fs'), path = require('node:path'), crypto = require('node:crypto');
const assert = require('node:assert/strict');
const root=path.resolve(__dirname,'../..');
const pin={
    3742:'c6c3cdf837bf7552363cac728cc92c806990d857edc90f1fc38ee69c134e18bf',
    3743:'8542d3f5c4611fd2f3c202316c7c9ee4c58b20de4a5437de0fd1461fcc6858f3'
};
const ref='research/evidence/3742-accepted-crypt-maps-merchants-73426e9d';
const archive='research/evidence/3743-before-framework-6268e1a4';
const run='runtime/runs/InventoryRoundtrip-20261211-154621414';
const repeat='round-ee59c911-7885-4880-a974-791c9c1938b3';
const profile='runtime/lower-floor-3743/client-profile/Saved/SaveGames';
function absolute(p) {
    const file=path.resolve(root,p);
    assert(file.startsWith(root+path.sep));
    return file;
}
function digest(p,expected) {
    const h=crypto.createHash('sha256');
    const fd=fs.openSync(absolute(p),'r'), buf=Buffer.allocUnsafe(1024*1024);
    try {
        let n;
        while((n=fs.readSync(fd,buf,0,buf.length,null))) h.update(buf.subarray(0,n));
    } finally {fs.closeSync(fd);}
    const hash=h.digest('hex');
    if(expected!==undefined)assert.equal(hash,expected.toLowerCase(),p);
    return hash;
}
function json(p){return JSON.parse(fs.readFileSync(absolute(p),'utf8').replace(/^\uFEFF/,''));}
function verify(v,snapshot=false){
    const dir='runtime/lower-floor-'+v;
    const list=(snapshot?ref:dir)+'/launcher-hashes.json';
    digest(list,pin[v]);
    const set=json(list);
    for(const row of set)digest((snapshot?ref+'/files/':'')+row.path,row.sha256);
    const base=snapshot?ref:dir+'/gameplay';
    const packs=json(base+'/checkpoint-hashes.json');
    assert.equal(packs.length,3);
    if(v===3742)assert.deepEqual(packs,json(ref+'/checkpoint-hashes.json'));
    for(const row of packs)digest(base+'/'+row.File,row.Hash);
    return {v,snapshot,dependencies:set.length,packages:packs.length};
}
function freeze(){
    const dir='runtime/lower-floor-3743';
    const records=[dir+'/launcher-hashes.json',dir+'/gameplay/checkpoint-hashes.json',
        ...json(dir+'/launcher-hashes.json').map(x=>x.path),
        ...json(dir+'/gameplay/checkpoint-hashes.json').map(x=>dir+'/gameplay/'+x.File),
        'runtime/Test-Range3721.ps1','runtime/runs/FirewallStartup-20261211-234628/result.json',
        ...['crypt-transit-3743.sav','crypt-monster-registry.jsonl','layout-source-1.bin','layout-source-2.bin','match-cleanup.json','final-receipt.json','escape-call-observation.json','courier-journal-receipt.json',repeat+'/crypt-monster-registry.jsonl'].map(p=>run+'/'+p),
        ...fs.readdirSync(absolute(profile)).filter(x=>x.endsWith('.sav')).map(x=>profile+'/'+x)];
    const saved={};
    for(const file of new Set(records)){
        const dest=archive+'/'+file;
        const out=absolute(dest);
        fs.mkdirSync(path.dirname(out),{recursive:true});
        if(!fs.existsSync(out))fs.copyFileSync(absolute(file),out,fs.constants.COPYFILE_EXCL);
        saved[file]=digest(dest,digest(file));
    }
    fs.writeFileSync(absolute(archive+'/files.json'),JSON.stringify(saved,null,2)+'\n',{flag:'wx'});
}
function check(){
    const results=[verify(3742),verify(3742,true),verify(3743)];
    const {client}=json('runtime/lower-floor-3740/native/manifest.json');
    digest(client.path,'ab79e85695433883e5d65ae4b9cd462cda4ebaea9d918a56bbb4a7585e0dbe98');
    if(process.argv.includes('--freeze')&&!fs.existsSync(absolute(archive+'/files.json')))freeze();
    const hashes=json(archive+'/files.json');
    for(const [file,hash] of Object.entries(hashes))digest(archive+'/'+file,hash);
    return {results,archived:Object.keys(hashes).length};
}
if(require.main===module)console.log(check());
module.exports={root,archive,run,repeat,profile,check,digest};

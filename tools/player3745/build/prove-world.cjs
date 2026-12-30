'use strict';
const path=require('node:path');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const crypto=require('node:crypto');
const vm=require('node:vm');
const {gunzipSync}=require('node:zlib');
const v8=require('node:v8');
const {loader}=require('./packed-runtime.cjs');
const flags=require('./runtime-flags.cjs');
if(!flags.every(arg=>process.execArgv.includes(arg))){
  const result=require('node:child_process').spawnSync(process.execPath,[...flags,__filename,...process.argv.slice(2)],{stdio:'inherit'});
  if(result.error)throw result.error;
  process.exit(result.status??1);
}
const here=path.resolve(__dirname,'../../..');
const scratch=path.join(here,'out/rglike-player');
const game=process.argv[2] || path.join(scratch,'game');
const bytes=fs.readFileSync(path.join(game,'Core/World.bin'));
const decoded=gunzipSync(bytes);
const library=v8.deserialize(decoded);
const root=path.join(scratch,'work/QA');
assert.equal(library.version,v8.cachedDataVersionTag());
assert.equal(library.entry,'player/main.cjs');
const script=loader().slice(loader().indexOf('(function run('),loader().lastIndexOf(')(data.bundle,')+1);
assert(script.includes('load(start, null);'));
const run=vm.compileFunction('return '+script.replace('load(start, null);','return load(start, null);'),['require'])(require);
const trace=[];
for(const [name,payload,code] of library.bundle) {
    if (code) assert(Buffer.isBuffer(payload.cache) && payload.cache.length>0 && typeof payload.length==='number');
    const raw=code?payload.cache:payload;
    for (const needle of ['DEV_MODE','BEGIN PRIVATE KEY', ...[process.env.USERPROFILE,process.cwd()].filter(Boolean)]) {
        for (const encoding of ['utf8','utf16le']) if(raw.includes(Buffer.from(needle,encoding))) trace.push([name,needle,encoding]);
    }
}
assert.deepEqual(trace,[]);
const load=name=>run(library.bundle,name,root,null);
const {drawItemHand}=load('rglike/gear_pool/offers.cjs');
const catalog=load('rglike/gear_pool/catalog.json');
const orig=require(path.join(here,'shipping/3745-rglike-1/rglike/gear_pool/offers.cjs'));
const branch=path.join(here,'candidates/3745-rglike-1');
const saved=path.join(branch,'rglike/logs/rollback-dcf8200a');
const stable=require(path.join(fs.existsSync(path.join(saved,'rollback.json'))?saved:branch,'rglike/gear_pool/offers.cjs'));
const tables={2:'B B B BBPP P P P O O O OOUU U U U',3:'P P P P PPO O O O O OUU U U U U'};
let checks=0;
for(let tier=1;tier<=3;tier++) {
    let distribution={};
    for (let stage=1;stage<=14;stage++) {
        const bands=tables[tier]?.split(' ')[stage-1];
        const counts={};
        for(let seed=0;seed<(tier===1?20:256);seed++){
            const spec={tier,stage,seed};
            const hand=drawItemHand(spec);
            const cards=[...hand.rewards,...hand.rerolls];
            if(seed<5) assert.deepEqual(hand,orig.drawItemHand(spec));
            if(tier===1) assert.deepEqual(hand,stable.drawItemHand(spec));
            assert.equal(cards.length,18);
            for(const [i,c] of cards.entries()){
                const rarity=catalog.items[c.id].rarity;
                counts[rarity]=(counts[rarity]||0)+1;
                if(bands){
                    const n=crypto.createHash('sha256').update(JSON.stringify(['rglike-item-offers-v3',seed,stage,i])).digest().readUInt32BE();
                    assert.equal(rarity,({B:'Rare',P:'Epic',O:'Legend',U:'Unique'})[bands[n%bands.length]]);
                }
                checks++;
            }
        }
        distribution[stage]=counts;
    }
    assert.deepEqual(drawItemHand({tier,stage:15,seed:'pass'}),{rewards:[],rerolls:[]});
    console.log('T'+tier,Object.entries(distribution).filter(([,v])=>Object.keys(v).length>1 && tier!==1));
}
console.log('Verified',checks,'compiled offers, binary library',crypto.createHash('sha256').update(bytes).digest('hex'));

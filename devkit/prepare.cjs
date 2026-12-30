'use strict';
// Local authoring only. The matching, unmodified player supplies the static
// inputs of our own World.bin format. No game client, save or live service.
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const crypto = require('node:crypto');
const vm = require('node:vm');
const v8 = require('node:v8');
const {gunzipSync} = require('node:zlib');
const {loader} = require('../tools/player3745/build/packed-runtime.cjs');
const flags = require('../tools/player3745/build/runtime-flags.cjs');
const base = require('./baseline.json');
const root = path.resolve(__dirname,'..','shipping','3745-rglike-1');
const digest = bytes => crypto.createHash('sha256').update(bytes).digest('hex');

if (!flags.every(arg=>process.execArgv.includes(arg))) {
  const result = require('node:child_process').spawnSync(process.execPath,
    [...flags,__filename,...process.argv.slice(2)],{stdio:'inherit',windowsHide:true});
  if (result.error) throw result.error;
  process.exit(result.status ?? 1);
}
assert.equal(process.versions.node,base.runtime);
const bytes=fs.readFileSync(process.argv[2]);
assert.equal(digest(bytes),base.client.find(e=>e.path==='Core/World.bin').sha256,
  'Use a clean matching Core/World.bin.');
const library = v8.deserialize(gunzipSync(bytes));
assert.equal(library.version,v8.cachedDataVersionTag(),'Node build/flags mismatch');
assert.equal(library.entry,'player/main.cjs');
const byKind = kind => library.bundle.filter(row=>row[2]===kind).map(row=>row[0]).sort();
assert.deepEqual(byKind(false),base.data.slice().sort());
assert.deepEqual(byKind(true),base.modules.slice().sort());
let copied=0;
for(const [key,body,code] of library.bundle){
  if(code) continue;
  assert(/^[\w./-]+$/.test(key) && key.split('/').every(q=>q && q!=='.' && q!=='..'));
  const file=path.resolve(root,key);
  assert(file.startsWith(root+path.sep));
  if(fs.existsSync(file))continue;  // editable project configuration takes precedence
  fs.mkdirSync(path.dirname(file),{recursive:true});
  fs.writeFileSync(file,body,{flag:'wx'});
  copied++;
}
// Use the project reader and the exported, read-only merchant quotes. This
// keeps the stock data local. Both query implementations remain editable.
const text=loader();
const js=text.slice(text.indexOf('(function run('),text.lastIndexOf(')(data.bundle,')+1);
assert(js.includes('load(start, null);'));
const run=vm.compileFunction('return '+js.replace('load(start, null);','return load(start, null);'),['require'])(require);
const folder='runtime/lower-floor-3744/backend/src/store/';
const lookup=name=>run(library.bundle,folder+name+'.cjs',root,null);
const c=lookup('collector-prices'), r=lookup('collector-related-stock');
const catalog=JSON.parse(fs.readFileSync(path.join(root,'research/evidence/3094-native-all-item-catalog.json'),'utf8').replace(/^\uFEFF/,''));
// The player keeps only merchant and class paths in the compact index.
// Shop authoring also uses the item paths stored in the same player's catalog.
const itemPaths=catalog.records.map(row=>{
  assert(/^DungeonCrawler\/Content\/DungeonCrawler\/Data\/Generated\/V2\/Item\/Item\/[\w-]+\.uasset$/.test(row.path));
  return 'local\t../../../'+row.path+'\t0\n';
});
fs.appendFileSync(path.join(root,'research/evidence/asset-index.tsv'),itemPaths.join(''));
const prices=[];
for (const {id} of catalog.records) {
  const trade=c.collectorTradeId(id);
  if(trade) prices.push([id,[trade,c.collectorUnitPrice(id)]]);
}
prices.sort((a,b)=>Number(a[1][0])-Number(b[1][0]));
assert.equal(new Set(prices.map(p=>p[0])).size,636);
assert.equal(prices.filter(v=>v[1][1]>0).length,617);
const stock=[];
for(const merchant of ['Alchemist','Armourer','Leathersmith','Surgeon','Tailor','Weaponsmith','Wood','Woodsman']){
  const id='DesignDataStockSellBack:Id_StockSellBack_'+merchant;
  const group=[];
  for(let k=0;k<=5000;k++) {
    const quote=r.relatedStockQuote(id,String(k));
    if(quote)group.push([String(k),quote]);
  }
  stock.push([id,group]);
}
assert.equal(stock.reduce((s,x)=>s+x[1].length,0),4097);
function fill(module,kind,value) {
  const file=path.join(root,folder,module+'.cjs');
  const input=fs.readFileSync(file,'utf8');
  const token='/* @stock:'+kind+' */ require("./'+kind+'-rows.local.json")';
  assert(input.includes(token),'Missing stock placeholder in '+module);
  fs.writeFileSync(file,input.replace(token,()=>value));
}
fill('collector-prices','collector',JSON.stringify(prices));
fill('collector-related-stock','related',
 '['+stock.map(([key,values])=>'['+JSON.stringify(key)+',new Map('+JSON.stringify(values)+')]').join(',')+']');
console.log('Player inputs checked:',base.modules.length,'modules,',base.data.length,'data records,',copied,'local resources staged. Merchant rows 636 + 4097.');

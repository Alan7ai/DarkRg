'use strict';
// One-time independent snapshot; never copy hot profiles, previous matches, links, or build caches.
const fs=require('node:fs'), path=require('node:path'), crypto=require('node:crypto');
const assert=require('node:assert/strict');
const D=path.resolve(__dirname,'../..');
const C=path.join(path.dirname(D),'3745');
assert.equal(path.basename(D),'3745-rglike-1');
assert.equal(path.basename(path.dirname(D)),'candidates');
const rel='runtime/lower-floor-3744', ue='research/lower-floor-3744', db=rel+'/backend/data/local.sqlite';
const sha=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
const sourceSha=sha(path.join(C,rel,'launcher-hashes.json'));
const base=path.join(D,'rglike','baseline');
assert.equal(process.argv[2],'--create');
if(fs.existsSync(base)||fs.existsSync(path.join(D,'runtime')))throw Error('Already forked');
fs.mkdirSync(base,{recursive:true});
const omit=['runtime/runs',rel+'/backend/data',rel+'/backend/logs',rel+'/role-backup',rel+'/client-profile',
            'qa/.zig-local','qa/.zig-global',...['User','Temp','DerivedDataCache','Intermediate','Saved/Cooked','Saved/UnrealBuildTool','Build'].map(q=>ue+'/'+q)];
const hashDb=()=>Object.fromEntries(['','-wal'].map(s=>[s,fs.existsSync(path.join(C,db+s))?sha(path.join(C,db+s)):null]));
const initial=hashDb();
let bytes=0, files=0;
function copy(sub) {
  if(omit.includes(sub) || /(^|\/)(__pycache__|\.git|\.svn)(\/|$)|(\.log|\.pyc|run-state\.json)$/i.test(sub))return;
  const from=path.join(C,sub), target=path.join(D,sub);
  const st=fs.lstatSync(from);
  if (st.isSymbolicLink())throw Error('No reparse point allowed: '+from);
  if (st.isDirectory()) {
    fs.mkdirSync(target,{recursive:true});
    for(const name of fs.readdirSync(from))copy(sub+'/'+name);
  } else if(st.isFile()) {
    fs.copyFileSync(from,target,fs.constants.COPYFILE_EXCL);bytes+=st.size;files++;
  }
}
for(const bucket of ['framework','runtime','research','backend','qa','tools'])copy(bucket);
for(const sub of ['runtime/runs',rel+'/backend/logs',rel+'/backend/data',rel+'/client-profile/Saved/SaveGames',rel+'/role-backup'])fs.mkdirSync(path.join(D,sub),{recursive:true});
for(const s of ['','-wal']) if(initial[s])fs.copyFileSync(path.join(C,db+s),path.join(base,'local.sqlite'+s),fs.constants.COPYFILE_EXCL);
assert.deepEqual(hashDb(),initial,'Normal database changed during copy');
const {DatabaseSync}=require('node:sqlite');
const snap=new DatabaseSync(path.join(base,'local.sqlite'));
try {
  const isOk=db=>assert.equal(db.prepare('PRAGMA quick_check').get().quick_check,'ok');
  isOk(snap);
  snap.exec("VACUUM INTO '"+path.join(D,db).replaceAll("'","''")+"'");
  const check=new DatabaseSync(path.join(D,db),{readOnly:true});
  try {isOk(check);}finally{check.close();}
} finally{snap.close();}
const ini=path.join(D,ue,'Config/DefaultEngine.ini');
const cfg=fs.readFileSync(ini,'utf8').replaceAll(C.replaceAll('\\','/')+'/research/',D.replaceAll('\\','/')+'/research/');
assert.ok(cfg.includes('candidates/3745-rglike-1/'+ue+'/DerivedDataCache'));
fs.writeFileSync(ini,cfg);
assert.equal(sha(path.join(D,rel,'launcher-hashes.json')),sourceSha);
fs.copyFileSync(path.join(C,rel,'launcher-hashes.json'),path.join(base,'launcher-hashes.json'));
const report={base:'3745',fork:path.basename(D),created:new Date().toISOString(),files,bytes,sourceSha,sourceDb:initial,independentDb:sha(path.join(D,db)),client:sha(path.join(D,rel,'native/DungeonCrawler.exe'))};
fs.writeFileSync(path.join(base,'origin.json'),JSON.stringify(report,null,2)+'\n');
console.log(report);

'use strict';
// Build tool only. Never require the workspace or sibling version in a player process.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'../../..'),targets=['3745','3745-rglike-1'];
const ue='framework/ue/',runtime=ue+'shared_runtime/',store='runtime/lower-floor-3744/backend/src/store/';
const files=new Map();
function put(src,dst){assert(!files.has(dst),dst);files.set(dst,src)}
function add(group,to,names){for(const f of names.split(' '))put(group+'/'+f,to+f)}
add('actives',ue,'whirlwind.py whirlwind_graph.py skill_trace.py');
add('display',ue,'equipment_graph.py guard_spawn_check.py spawn_check.py.inc guard_spawn_queue.py');
add('chests/ue',ue,'treasure_hoard.py');
add('chests/native','framework/native/','HoardStartup3745.cpp HoardTrace3745.hpp');
add('shrines','framework/native/','ShrineGroups3745.hpp');
add('shrines','qa/shrine-groups/','catalog.cjs');
put('runtime.py',runtime+'__init__.py');
for(const group of ['damage','lantern','protection'])add(group,runtime+group+'/','__init__.py');
add('web',runtime+'web/','spider_web.py monster_web.py');
add('monsters',runtime+'monsters/','activity.py');
add('switches',runtime+'switches/','door-rules.json modules.json native-links.json sequence-rules.json ordinary_adapter.py ordinary_graph.py rgl_secret_adapter.py rgl_secret_bindings.py rgl_secret_graph.py rgl_secret_watch.py');
add('supplies',store,'native-item-materialization.cjs native-supplies.cjs');
put('healing/materialization.cjs',store+'healing-materialization.cjs');
add('passives',store+'passives/','index.cjs rules.json');
put('weapons/native-hands.cjs',store+'native-hands.cjs');
put('affixes/index.cjs',store+'native-affixes.cjs');
add('affixes',store,'native-attributes.json');
put('diagnostics/review-whirlwind.cjs','qa/whirlwind/review-whirlwind.cjs');
put('verify.cjs','framework/verify-shared.cjs');
add('actives/catalog','runtime/lower-floor-3744/backend/src/store/','native-skill-catalog.cjs native-class-preparations.cjs');
add('passives/catalog','runtime/lower-floor-3744/backend/src/store/','native-perk-catalog.cjs loadout-rules.cjs');
add('actives/wire','runtime/lower-floor-3744/backend/src/app/','class-preparations.cjs');
add('affixes/production','runtime/lower-floor-3744/backend/src/store/','jeweler-affixes.cjs native-item-identity.cjs');
add('supplies/entry','runtime/lower-floor-3744/backend/src/store/','match-inventory-capture.cjs');
add('actives/ue','framework/ue/','health_listener.py death_graph.py death_view.py');
add('monsters/ue','framework/ue/','range_graph.py inferno_population.py crypt_boss.py crypt_boss_graph.py');
add('display/ue','framework/ue/','actor_observer.py');
add('chests/rewards','framework/ue/','boss_reward.py boss_graph.py inferno_reward_scene.py');
add('shrines/ue','framework/ue/','shrine_author.py');
add('monsters/registration','framework/native/','DenseActors3744.hpp');
add('actives/native','framework/native/','ClassPreparations3745.cpp');
add('monsters/actors','framework/actors/','ActorRegistry.hpp NativeActorAdapter.hpp');
add('integration','framework/ue/','room_adapter.py');
const sha=b=>crypto.createHash('sha256').update(b).digest('hex'),read=p=>fs.readFileSync(p);
const lock='framework/shared-gameplay.json';
const source=[...files].map(([file,from])=>({file,from,sha256:sha(read(path.join(__dirname,from)))}));
const blob=Buffer.from(JSON.stringify({schema:1,source},null,2)+'\n');
const changed=[];
function safe(dir,file) {
  const p=path.resolve(dir,file);
  assert(p.startsWith(dir+path.sep)&&!file.includes('\\')&&!file.includes('..'));
  let ancestor=p;
  while(!fs.existsSync(ancestor))ancestor=path.dirname(ancestor);
  assert.equal(fs.realpathSync.native(ancestor).toLowerCase(),ancestor.toLowerCase(),'Unexpected linked folder '+ancestor);
  if(fs.existsSync(p))assert.equal(fs.statSync(p).nlink,1,'Linked destination '+p);
  return p
}
function replace(p,b) {
  fs.mkdirSync(path.dirname(p),{recursive:true});
  const temp=p+'.'+crypto.randomUUID()+'.tmp';
  fs.writeFileSync(temp,b,{flag:'wx'});
  try{fs.renameSync(temp,p)}finally{if(fs.existsSync(temp))fs.unlinkSync(temp)}
}
function schedule(mode){
  assert(['check','apply'].includes(mode),'Expected check or apply');
  for(const id of targets){
    const dir=path.join(root,'candidates',id),p=safe(dir,lock);
    const prior=fs.existsSync(p)?Object.fromEntries(JSON.parse(read(p)).source.map(x=>[x.file,x.sha256])):require('./pre-shared.json')[id];
    for(const entry of source){
      const f=safe(dir,entry.file),before=fs.existsSync(f)?sha(read(f)):undefined;
      if(before===entry.sha256)continue;
      assert.equal(before,prior[entry.file]??require('./pre-shared.json')[id][entry.file],'Unreviewed branch edit in '+f);
      const body=read(path.join(__dirname,entry.from));assert.equal(sha(body),entry.sha256);
      changed.push([f,body])
    }
    if(!fs.existsSync(p)||!read(p).equals(blob))changed.push([p,blob])
  }
  if(mode==='check'&&changed.length)throw Error('Shared sources out of date: '+changed.map(x=>x[0]).join(', '));
  for(const [p,b] of changed)replace(p,b);
  for(const id of targets){
    const base=path.join(root,'candidates',id);
    assert(read(path.join(base,lock)).equals(blob));
    require(path.join(base,'framework/verify-shared.cjs')).verify(base)
  }
  console.log(JSON.stringify({branches:targets,files:source.length,changed:changed.length,lock:sha(blob)}))
}
if(require.main===module)schedule(process.argv[2]||'check');
module.exports={source,targets,files,store,lock,schedule};

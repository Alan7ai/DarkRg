'use strict';
// Headless checks only. Run after composing both managers. No listener or client.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {spawnSync}=require('node:child_process');
const {parseArgs}=require('node:util');
const {targets,schedule}=require('./sync.cjs');
const {values:flags}=parseArgs({options:{
  history:{type:'boolean'},cooked:{type:'boolean'},assets:{type:'boolean'},
  python:{type:'string',default:'python'}
}});
const root=path.resolve(__dirname,'../../..');
const abs=name=>path.resolve(__dirname,name),qa=(branch,file)=>path.join(root,'candidates',branch,'qa',file);
const env={...process.env,PYTHONIOENCODING:'utf-8',PYTHONDONTWRITEBYTECODE:'1'};
if(flags.history)env.DND_HAND_REPLAY='1';else delete env.DND_HAND_REPLAY;
assert(fs.statSync(flags.python).isFile());
const checks=[];
function check(name,command,args) {
  const started=Date.now();
  const r=spawnSync(command,args,{cwd:root,env,windowsHide:true,encoding:'utf8',maxBuffer:4*1024*1024});
  const transcript=(r.stdout||'')+(r.stderr||'');
  const passed=!r.error&&r.status===0;
  const row={name,passed,ms:Date.now()-started};
  checks.push(row);
  process.stdout.write((passed?'PASS ':'FAIL ')+name+' '+row.ms+' ms\n');
  if(!passed){console.error(r.error||'',transcript.slice(-3500));process.exitCode=1}
  else console.log(transcript.trim().split(/\r?\n/).filter(s=>/^(?:ℹ |# |Ran |3745|[0-9]+ potion |.*: \d+[, ]*$)/.test(s)).slice(-11).join('\n'));
}
const node=(name,...args)=>check(name,process.execPath,args);
const py=(name,...args)=>check(name,flags.python,['-B',...args]);
schedule('check');
const game='3745-rglike-1';
for(const item of ['protection_ue.py','web_ue.py','lantern_ue.py']){
  const other=path.join(root,'candidates',game,'rglike/tests/standalone_world',item);
  assert(fs.readFileSync(abs('qa/'+item)).equals(fs.readFileSync(other)),'Stale neutral UE test '+item);
}
node('primary references',abs('affixes/generate-primary.cjs'));
node('equipment, inventory, action handoffs, diagnostic archives','--test','--test-concurrency=2',
  ...['affixes/test-materialization.cjs','passives/passives.test.cjs','supplies/native-supplies.test.cjs',
      'weapons/native-hands.test.cjs','diagnostics/test-shared.cjs','diagnostics/test-world.cjs'].map(abs));
node('healing items',abs('healing/verify.cjs'),...flags.assets?['--assets']:[]);
node('affix rules',abs('affixes/check.cjs'),...flags.history?targets:[]);
node('chest ledger',abs('chests/check.cjs'));
node('shrine selection',abs('shrines/verify.cjs'));
const nodeRows=['class-entry/record','class-inventory/placement','class-kits/check','class-kits/roundtrip',
  'class-play/character-creation','grade-loot/review-loot','grade-loot-table/audit','treasure-exit/review',
  'treasure-hoard/review-counts','treasure-hoard/review-hoard','whirlwind/skill-trace'];
if(flags.history)nodeRows.push('grade-actors/review');
for(const branch of targets) {
  node(branch+' regression','--test','--test-concurrency=2',...nodeRows.map(name=>qa(branch,name+'.test.cjs')));
  py(branch+' skill lifecycles',abs('actives/check_actives.py'),branch);
  for(const item of ['whirlwind/test_whirlwind','treasure-hoard/test_hoard','crypt-boss/test_group',
    'treasure-exit/treasure_exit_test','shrine-groups/test_selector']) py(branch+' '+item,qa(branch,item+'.py'));
}
for(const f of ['monsters/test_activity','protection/check_protection','lantern/test_lantern','damage/check'])
  py(f,abs(f+'.py'));
for(const folder of ['web','switches']) py(folder,'-m','unittest','discover','-s',abs(folder));
py('native room bindings',path.join(root,'candidates',game,'rglike/ue_secrets/test_native_links.py'));
if(flags.cooked)node('compiled manager symbols and negative checks',abs('verify-cooked.cjs'));
console.log(JSON.stringify({checks:checks.length,passed:checks.filter(c=>c.passed).length,failed:checks.filter(c=>!c.passed).map(c=>c.name),options:flags}));

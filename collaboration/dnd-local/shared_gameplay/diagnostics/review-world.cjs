'use strict';
// Local read-only reviewer. No connection to a client, server or player database.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'../../../../candidates');
const session=/^InventoryRoundtrip-\d{8}-\d{9}$/;
const scopes=/^round-[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}$/i;
function kit(branch){
  assert(['3745','3745-rglike-1'].includes(branch));
  const base=path.join(root,branch);
  return {runs:path.join(base,'runtime/runs'),
    ...require(path.join(base,'qa/whirlwind/review-whirlwind.cjs')),
    ...require(path.join(base,'framework/layout/slot.cjs'))};
}
function read(file){
  const a=fs.lstatSync(file,{throwIfNoEntry:false});
  if(!a)return null;
  assert(a.isFile() && !a.isSymbolicLink() && a.size>0 && a.size<=16*1024**2);
  assert.equal(fs.realpathSync.native(file).toLowerCase(),path.resolve(file).toLowerCase());
  const b=fs.readFileSync(file),after=fs.lstatSync(file);
  assert(a.ino===after.ino && a.mtimeMs===after.mtimeMs && a.size===b.length,'Observation changed during review');
  return b;
}
function inspect(dir,tools) {
  const plan=read(path.join(dir,'DNDRoundPlan3744.sav'));
  if(!plan)return {available:false,reason:'no-plan'};
  const [mode,key,gen,digest]=tools.decodeSlot(plan);
  assert(['DND3744.3','DND3744.RGL1'].includes(mode));
  assert(/^[0-9a-f]{32}$/.test(key)&&/^[1-9]\d{0,9}$/.test(gen)&&/^[0-9a-f]{64}$/.test(digest));
  // readRound validates the trace against all three fields of THIS plan.
  const {firstFloor:trace,transit,transitError}=tools.readRound(dir);
  const ordinary=mode==='DND3744.3';
  const actor=ordinary?read(path.join(dir,'actor-identity-'+gen+'-'+key+'.sav')):null;
  const identity=actor?tools.summarize(tools.decodeSlot(actor)).world||[]:[];
  const observed=identity.filter(({fields})=>fields.match===key&&fields.generation===gen);
  const timeline=[];
  function add(source,rows) {
    for(const {sequence,event,fields} of rows||[]){
      const {match,generation,worldSeconds,time,component,actor,...data}=fields;
      const at=Number(worldSeconds??time);
      if(actor||component)data.object=String(actor||component).split(':').at(-1);
      timeline.push({source,sequence,at:Number.isFinite(at)?at:null,event,...data});
    }
  }
  add('skill',trace?.world);
  add('world',observed);
  for(const [source,damage] of [['skill',trace?.damage],['transit',transit?.damage]]){
    for(const {time,sequence,before,after,devImmune,devFatal} of damage||[])
      timeline.push({source,sequence,at:time,event:'HealthLoss',before,after,devImmune,devFatal});
  }
  timeline.sort((a,b)=>(a.at??-1)-(b.at??-1));
  // No correlation window is a proof of a blocked hit. Keep each measurement
  // separate, even when a full shield absorbed damage and HP never changed.
  const drinks=timeline.filter(r=>r.event==='Protection3745=DrinkSuccess')
    .map(({at,instigatorTags})=>({at,item:instigatorTags||'unknown'}));
  return {available:!!(trace||actor||transit),mode,generation:Number(gen),
    sources:{skill:!!trace,actors:!!actor,transit:!!transit,ignoredMismatchedIdentity:identity.length-observed.length},
    drinks,timeline,...(transitError?{transitError}:{}),clientVisualsVerified:false};
}
function review(branch,name='latest'){
  const tools=kit(branch),runs=tools.runs;
  if(name==='latest')name=fs.readdirSync(runs,{withFileTypes:true}).filter(d=>d.isDirectory()&&session.test(d.name)).map(d=>d.name).sort().at(-1);
  assert(session.test(name),'No matching local session');
  const base=path.join(runs,name);
  assert.equal(fs.realpathSync.native(base).toLowerCase(),base.toLowerCase());
  const dirs=[base,...fs.readdirSync(base,{withFileTypes:true}).filter(d=>d.isDirectory()&&scopes.test(d.name)).map(d=>path.join(base,d.name))];
  return {branch,session:name,rounds:dirs.map(dir=>inspect(dir,tools)).sort((a,b)=>(a.generation||0)-(b.generation||0))};
}
module.exports={kit,inspect,review};
if(require.main===module)console.log(JSON.stringify(review(process.argv[2],process.argv[3]),null,2));

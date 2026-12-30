const fs=require('node:fs'),assert=require('node:assert/strict'),cp=require('node:child_process');
const layers=JSON.parse(cp.execFileSync('pwsh',['-NoProfile','-File',__dirname+'/collect.ps1'],{maxBuffer:64<<20}));
const bytes=x=>Buffer.from(x.body,'hex'), vec=(c,o)=>[0,8,16].map(u=>bytes(c).readDoubleLE(o+u)),ref=(c,o)=>bytes(c).readUInt32LE(o)-1;
const fname=x=>x.name+(x.number?'_'+(x.number-1):''), lab=x=>bytes(x).toString('latin1').match(/[a-z0-9_]{7,}/i)?.[0];
const records=[],rnd=x=>Math.round(x*1000)/1000;
for(const {info:r,imports,actors} of layers){
 const by=Object.fromEntries(actors.map(x=>[x.index,x]));
 for(const name of imports.filter(n=>/chest|mimic|coffin/i.test(n))) assert(actors.some(o=>o.kind===name.split('/').at(-1)),name);
 for(const x of actors) {
   const tag=lab(x),id=tag?.match(/GameSpawner_(Id_Spawner_.*)/)?.[1]??tag?.replace(/^BP_GameSpawner_Restored_/,'Id_Spawner_New_Props_');
   if(/chest|mimic|coffin/i.test(x.kind)||(/chest|mimic|coffin/i.test(id)&&id.includes('Id_Spawner_'))) assert.equal(x.kind,id);
   if(!x.kind&&id?.startsWith('Id_Spawner_'))x.kind=id;
 }
 for(const c of actors.filter(x=>x.name==='SceneComponent')){
  const o=by[c.outer];if(!o?.kind)continue;
  let root, xyz;
  if(/^6802180[357]2B03/.test(c.body))xyz=vec(c,10);
  else if(/^6802180[24]9[34]03012B03/.test(c.body))xyz=vec(c,13);
  else if(c.body.startsWith('680214')){root=by[ref(c,c.body.startsWith('68021403')?10:12)];xyz=/^680214(03|020403)/.test(c.body)?[0,0,0]:vec(c,16);}
  else throw Error(c.body);
  let chain=[];
  while(root){
    const p=by[root.outer];let offset,rot,next;
    if(/^05(029A|0499)04070301/.test(root.body)){offset=7;rot=root.body.startsWith('050499');}
    else if(/^0102030[24]9[A9]04070301/.test(root.body)){offset=13;rot=root.body.startsWith('01020304');next=by[ref(root,9)];}
    else if(/^7F002802030[35]/.test(root.body)){offset=10;rot=root.body.startsWith('7F0028020305');next=by[ref(root,6)];}
    else throw Error(root.body);
    const [ox,oy,oz]=vec(root,offset),[pitch,yaw,roll]=(rot?vec(root,offset+24):[0,0,0]).map(x=>x*Math.PI/180);
    const [x,y,z]=xyz,s=Math.sin,h=Math.cos;
    const dx=x*h(pitch)+y*s(roll)*s(pitch)-z*h(roll)*s(pitch);
    const dy=y*h(roll)+z*s(roll);
    xyz=[ox+dx*h(yaw)-dy*s(yaw),oy+dx*s(yaw)+dy*h(yaw),oz+x*s(pitch)-y*s(roll)*h(pitch)+z*h(roll)*h(pitch)];
    chain.push([p.index,fname(p),lab(p)]);root=next;
  }
  assert(xyz.every(n=>Number.isFinite(n)&&Math.abs(n)<100000));
  records.push({room:r.module.split('Module_Ruins_')[1],layer:r.layer,actor:fname(o),index:o.index,kind:o.kind.replace(/^Id_Spawner_New_(Props_|Monster_)?/,''),xyz:xyz.map(rnd),chain});
 }
 assert.equal(actors.filter(x=>/chest|mimic|coffin/i.test(x.kind)).length,records.filter(x=>x.room===r.module.split('Module_Ruins_')[1]&&x.layer===r.layer&&/chest|mimic|coffin/i.test(x.kind)).length,r.path);
}
const chest=x=>/chest/i.test(x.kind), chests=records.filter(chest), pairs=[];
const group=x=>x.chain.length&&x.layer+'.'+x.chain.at(-1)[0],desc=x=>x.layer+' '+x.actor+' '+x.kind;
for(const a of chests)for(const b of records){
 if(a.room!==b.room||a===b||chest(b)&&desc(b)<=desc(a))continue;
 const cm=rnd(Math.hypot(...a.xyz.map((v,i)=>v-b.xyz[i])));
 pairs.push({room:a.room,a:desc(a),b:desc(b),cm,sameGroup:!!group(a)&&group(a)===group(b),crossLayer:a.layer!==b.layer,chestPair:chest(b),standalone:!group(a)&&!group(b),bothAttached:!!(group(a)&&group(b))});
}
pairs.sort((a,b)=>a.cm-b.cm);
const groups=[];
for(const v of Object.values(Object.groupBy(chests.filter(group),c=>c.room+' '+group(c)))){
 const a=v[0],members=records.filter(b=>a.room===b.room&&group(a)===group(b));groups.push({room:a.room,key:a.chain.at(-1),members:members.map(x=>[desc(x),x.xyz,x.chain.length])});
}
const chestPairs=pairs.filter(x=>x.chestPair);
const detail={
 layers:layers.length,points:records.length,chests:chests.length,
 byLayer:Object.fromEntries(['A','D','S'].map(k=>[k,chests.filter(x=>x.layer===k).length])),
 attached:chests.filter(group).length,
 near:chestPairs.filter(x=>x.cm<=150),
 mixed:pairs.filter(x=>!x.chestPair&&x.cm<55),
 minCrossLayer:chestPairs.find(x=>x.crossLayer),
 minDifferentParent:chestPairs.find(x=>x.bothAttached&&!x.sameGroup),
 minAttachedToStandalone:chestPairs.find(x=>!x.bothAttached&&!x.standalone),
 minSeparate:chestPairs.find(x=>x.standalone),
 minMimic:pairs.find(x=>/mimic/i.test(x.b)),
 minCoffin:pairs.find(x=>/coffin/i.test(x.b)),
};
assert.deepEqual([layers.length,detail.chests,detail.attached,groups.length],[93,467,19,12]);
assert.deepEqual(chestPairs.filter(x=>x.cm<75).map(x=>[x.room,x.cm,x.sameGroup]),[['UndergroundAltar_01',10,true],['Keep',17,true]]);
assert.deepEqual(detail.byLayer,{A:1,D:466,S:0});
assert.equal(detail.minSeparate.cm,75);
assert.equal(detail.minCrossLayer.cm,467.313);
assert.equal(detail.minAttachedToStandalone.cm,197.408);
assert.equal(detail.mixed.filter(x=>x.cm===0).length,2);
const evidence=JSON.stringify({...detail,groups,chestMarkers:chests},null,2)+'\n';
const file=__dirname+'/evidence.json';
if(process.argv.includes('--write'))fs.writeFileSync(file,evidence);
else assert.equal(fs.readFileSync(file,'utf8'),evidence);
const {near,...summary}=detail;
console.log(JSON.stringify(summary));

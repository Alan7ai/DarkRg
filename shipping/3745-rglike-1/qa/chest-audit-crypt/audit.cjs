'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {getCatalog} = require('../../framework/layout/catalog.cjs');
const raw = process.argv.includes('--cache') ? fs.readFileSync(path.join(__dirname,'raw.json')) :
  execFileSync('pwsh',['-NoProfile','-File',path.join(__dirname,'collect.ps1')],{maxBuffer:96*1024*1024});
const rooms = JSON.parse(raw);
const catalog = getCatalog('crypt').modules;
assert.equal(rooms.length,180);
assert.equal(new Set(rooms.map(r=>r.info.path)).size,180);
const bytes=a=>Buffer.from(a.body,'hex');
const label=a=>bytes(a).toString('latin1').match(/GameSpawner_(Id_Spawner_\w+)/)?.[1];
const chest=k=>/Chest|Coffer/.test(k), mimic=k=>/Monster_Mimic/.test(k), include=k=>chest(k)||mimic(k);
const round=v=>Math.round(v*1000)/1000;
const vec=(a,i)=>[0,8,16].map(d=>bytes(a).readDoubleLE(i+d));
const dist=(a,b)=>Math.hypot(...a.xyz.map((v,i)=>v-b.xyz[i]));
const counts=xs=>Object.fromEntries(Object.entries(Object.groupBy(xs,x=>x)).map(([k,v])=>[k,v.length]));
const groups=[], actors=[], pairs=[];
for (const {info,actors:list,imports} of rooms) {
  const m=catalog.find(m=>m.moduleId===info.module);
  assert.equal(m.layers[info.layer],info.path);
  assert.equal(m.layerSha256[info.layer],info.hash);
  for(const a of list) if (include(label(a))||include(a.kind)) assert.equal(a.kind,label(a),info.path+'#'+a.index);
  const targets=list.filter(a=>include(a.kind));
  assert.deepEqual([...new Set(targets.map(a=>a.kind))].sort(),imports.map(p=>p.split('/').at(-1)).filter(k=>/^Id_Spawner_/.test(k)&&include(k)).sort());
  if (!targets.length) continue;
  const by=Object.fromEntries(list.map(a=>[a.index,a]));
  const entries=[];
  for(const c of list.filter(a=>a.name==='SceneComponent')){
    const a=by[c.outer];
    if(!a)continue;
    const attached=c.body.startsWith('680214');
    const root=attached&&by[bytes(c).readUInt32LE(c.body.startsWith('68021403')?10:12)-1];
    const parent=root&&by[root.outer];
    if(!include(a.kind)&&!parent)continue;
    let origin=[0,0,0],theta=0,outer=null;
    if(root){
      if(root.name==='DefaultSceneRoot' && /^05(029A|0499)04070301/.test(root.body)){
        origin=vec(root,7);
        if(root.body.startsWith('050499')){
          const [pitch,yaw,roll]=vec(root,31);
          assert.equal(Math.abs(pitch)+Math.abs(roll),0);
          theta=yaw*Math.PI/180;
        }
      }else if(root.name==='StaticMeshComponent0'&&root.body.startsWith('7F0028020303')){
        const grand=by[bytes(root).readUInt32LE(6)-1];
        if(!grand?.body.startsWith('05029A04070301')){assert.ok(!include(a.kind));continue;}
        outer=+grand.outer;
        origin=vec(root,10).map((x,i)=>x+vec(grand,7)[i]);
      }else{assert.ok(!include(a.kind),info.path);continue;}
    }
    if(include(a.kind))assert.match(c.body,/^6802(180[35]|1903|14020305)2B03FFFF6045/);
    const [x,y,z]=/^6802(1903|1403|14020403)/.test(c.body)?[0,0,0]:vec(c,attached?16:10);
    const xyz=[origin[0]+x*Math.cos(theta)-y*Math.sin(theta),origin[1]+x*Math.sin(theta)+y*Math.cos(theta),origin[2]+z];
    const row={module:info.module.slice(17),layer:info.layer,id:a.index,actor:a.name+(a.number?'_'+(a.number-1):''),kind:a.kind||label(a),parent:parent?parent.index:null,outer,xyz};
    entries.push(row);
    if(include(a.kind))actors.push(row);
  }
  const found=entries.filter(e=>include(e.kind));
  assert.equal(found.length,targets.length);
  for(const id of new Set(found.map(e=>e.parent).filter(n=>n!==null))){
    const children=entries.filter(e=>e.parent===id);
    groups.push({module:found[0].module,id,type:by[id].name,label:bytes(by[id]).toString('latin1').match(/\w{5,}/)?.[0],members:children.map(e=>[e.id,e.kind,e.xyz.map(round)]),distances:children.filter(e=>include(e.kind)).flatMap(e=>children.filter(o=>o!==e&&(!include(o.kind)||o.id>e.id)).map(o=>[e.id,o.id,round(dist(e,o))]))});
  }
}
for(const same of Object.values(Object.groupBy(actors,a=>a.module)))for(const [i,a] of same.entries())for(const b of same.slice(i+1)){
  pairs.push({module:a.module,a:a.id,b:b.id,kind:[a.kind,b.kind].map(k=>k.slice(15)),parent:[a.parent,b.parent],distance:round(dist(a,b)),dz:round(Math.abs(a.xyz[2]-b.xyz[2]))});
}
pairs.sort((a,b)=>a.distance-b.distance);
const boxes=actors.filter(a=>chest(a.kind));
const boxPairs=pairs.filter(p=>p.kind.every(chest));
const summary={layers:counts(rooms.map(r=>r.info.layer)),boxLayers:counts(boxes.map(a=>a.layer)),boxRooms:new Set(boxes.map(a=>a.module)).size,boxes:boxes.length,standalone:boxes.filter(a=>a.parent===null).length,mimics:actors.length-boxes.length,boxTypes:counts(boxes.map(a=>a.kind)),boxPairs:boxPairs.length,closestBoxes:boxPairs.slice(0,12),closestWithMimic:pairs.filter(p=>p.kind.some(k=>k.startsWith('Monster_'))).slice(0,3),closestDifferentParents:boxPairs.filter(p=>!p.parent.includes(null)&&p.parent[0]!==p.parent[1]).slice(0,3),closestWithParent:boxPairs.filter(p=>p.parent.some(n=>n!==null)).slice(0,3)};
const externalClearance=boxes.map(a=>{
  const m=catalog.find(m=>m.moduleId.slice(17)===a.module);
  const xs=m.footprint.map(([x])=>3200*x),ys=m.footprint.map(([,y])=>3200*y);
  assert.equal(m.footprint.length,new Set(xs).size*new Set(ys).size);
  const [x,y]=a.xyz;
  const clearance=1600+Math.min(x-Math.min(...xs),Math.max(...xs)-x,y-Math.min(...ys),Math.max(...ys)-y);
  assert.ok(clearance>0);
  return {module:a.module,id:a.id,clearance:round(clearance)};
}).sort((x,y)=>x.clearance-y.clearance);
summary.closestToExternalBoundary=externalClearance.slice(0,4);
assert.equal(summary.boxPairs,4727);
assert.equal(summary.closestBoxes[0].distance,90);
assert.deepEqual(summary.boxLayers,{D:660});
console.log(JSON.stringify(summary));
console.log(groups.map(g=>[g.module,g.id,g.distances.map(d=>d[2])]));
fs.writeFileSync(path.join(__dirname,'audit.json'),JSON.stringify({summary,groups,actors:actors.map(a=>({...a,xyz:a.xyz.map(round)}))},null,2)+'\n');



'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const assets=JSON.parse(execFileSync('pwsh',['-NoProfile','-File',path.join(__dirname,'mad.ps1')],{maxBuffer:16*1024*1024}));
const asset=n=>assets.find(a=>a.path.endsWith('/'+n+'.uasset'));
const bytes=a=>Buffer.from(a.body,'hex');
const vec=(b,i)=>[0,8,16].map(d=>b.readDoubleLE(i+d));
const round=x=>Math.round(x*1000)/1000;
const room=assets.find(a=>a.path.endsWith('Crypt_MadCorridors_D.umap'));
const marker=id=>room.actors.find(a=>a.id===id);
const get=id=>bytes(marker(id));
const parent=marker(215);
assert.ok(parent.type.endsWith('/BP_GameSpawnerGroup'));
assert.match(parent.body,/^00023C021503/);
assert.equal(get(215).readUInt32LE(6),482);
const origin=vec(get(481),7);
const placements=room.actors.filter(a=>a.n==='SceneComponent'&&bytes(a).readUInt32LE(12)===482).map(a=>{
  const actor=+a.owner;
  assert.ok(marker(actor).type.endsWith('/BP_GameSpawner'));
  const link=room.actors.find(r=>r.n==='DCGameObjectLink'&&+r.owner===actor);
  assert.equal(bytes(link).readUInt32LE(11),actor+1);
  assert.equal(bytes(link).readUInt32LE(27),actor+1);
  return {actor,kind:get(actor).toString('latin1').match(/GameSpawner_(Id_Spawner_\w+)/)[1],component:a.id,
    xyz:vec(bytes(a),16).map((v,i)=>v+origin[i]),yaw:round(bytes(a).readDoubleLE(48)),link:link.id,linkBody:link.body};
});
assert.deepEqual(placements.map(a=>a.actor),[164,202]);
const [chest,hoard]=placements;
const rot=([x,y,z],a)=>[x*Math.cos(a)-y*Math.sin(a),x*Math.sin(a)+y*Math.cos(a),z];
const toChest=p=>rot(rot(p,hoard.yaw*Math.PI/180).map((v,i)=>v+hoard.xyz[i]-chest.xyz[i]),-chest.yaw*Math.PI/180);
for(const name of ['BP_Chest_Base','BP_ChestSpecial_Base']){
  const b=bytes(asset(name).actors.find(a=>a.n==='DCSkeletalMesh_GEN_VARIABLE'));
  assert.deepEqual(vec(b,b.length-33),[0,-90,0]);
}
const bounds=[['SK_ChestOrnate_Large',210],['SK_Chest_Special',550],['SK_Chest_Special_Cursed',618]].map(([name,offset])=>{
  const a=asset(name), b=bytes(a.actors.find(a=>a.n===name));
  const center=vec(b,offset),extent=vec(b,offset+24);
  assert.ok(Math.abs(Math.hypot(...extent)-b.readDoubleLE(offset+48))<0.01);
  return {name,hash:a.hash,offset,center,extent,dimensionsCm:extent.map(v=>round(v*2))};
});
const parts=Array.from({length:5},(_,i)=>{
  const name='SM_MERGED_BP_HoardBase_'+i, a=asset(name);
  assert.ok(asset('BP_HoardBase').imports.some(s=>s.endsWith('/'+name)));
  const body=a.actors.find(a=>a.n==='BodySetup'),b=bytes(body);
  const starts=[...body.body.matchAll(/801130/g)].map(m=>m.index/2);
  assert.equal(starts.length,b.readUInt32LE(starts[0]-4));
  const vertices=starts.flatMap(j=>Array.from({length:b.readUInt32LE(j+3)},(_,k)=>vec(b,j+7+24*k)));
  const xyz=vertices.map(toChest);
  const core=xyz.filter(([x,y,z])=>Math.abs(x)<25&&Math.abs(y)<25&&z>5&&z<65);
  const inside=bounds.map(({center,extent})=>xyz.filter(p=>rot(p,Math.PI/2).every((v,j)=>Math.abs(v-center[j])<extent[j])).length);
  const box=[0,1,2].map(j=>vertices.map(p=>p[j])).map(ns=>[round(Math.min(...ns)),round(Math.max(...ns))]);
  return {name,hash:a.hash,hulls:starts.length,vertices:vertices.length,box,inside,core:core.length,example:core.sort((a,b)=>b[2]-a[2])[0]?.map(round)};
});
const evidence={path:room.path,hash:room.hash,parent,origin,placements,bounds,parts,
  note:'BodySetup convex vertices, compared in chest actor space against the three skeletal mesh bounds including their -90 degree mesh yaw. The core is a central 50 x 50 cm square between heights 5 and 65 cm. This is a placement check, not a runtime collision or selection trace.'};
console.log(parts);
fs.writeFileSync(path.join(__dirname,'mad.json'),JSON.stringify(evidence,null,2)+'\n');

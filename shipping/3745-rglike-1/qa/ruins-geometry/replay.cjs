'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const layers=new Map();
if(require.main===module&&process.argv[2]==='--capture'){
  for(const row of fs.readFileSync(0,'utf8').trim().split(/\r?\n/)){
    const layer=JSON.parse(row);
    assert(!layers.has(layer.key));
    layers.set(layer.key,layer);
  }
  assert.equal(layers.size,39);
}
function source(name){
  const layer=layers.get(name);
  if(!layer)throw Error('Use inspect.ps1 to collect the 39 offline layers');
  return layer;
}
const run='InventoryRoundtrip-20261219-193306227';
const folder=path.resolve(__dirname,'../../runtime/runs',run);
const {ruins, matchKey}=require(path.join(folder,'dungeon-plan-1.json'));
const scan=fs.readFileSync(path.join(folder,'actor-identity-1-'+matchKey+'.sav')).toString().match(/ActorIdentityScan3744 [^\0]*?phase=0 \| worldSeconds=([\d.]+)[^\0]*?playerLocation=X=([\d.-]+) Y=([\d.-]+) Z=([\d.-]+)/);
assert(scan);
const actual=scan.slice(2).map(Number);
const axes=[0,1,2],round=v=>Math.round(v*1000)/1000;
const vector=(b,o)=>axes.map(i=>b.readDoubleLE(o+i*8));
const data=a=>Buffer.from(a.first,'hex');
function transform(t,r,s,p) {
  const [pitch,yaw,roll]=r.map(v=>v*Math.PI/180);
  const [sp,sy,sr]=[pitch,yaw,roll].map(Math.sin),[cp,cy,cr]=[pitch,yaw,roll].map(Math.cos);
  const [x,y,z]=p.map((v,i)=>v*s[i]);
  return [
    t[0]+x*cp*cy+y*(sr*sp*cy-cr*sy)-z*(cr*sp*cy+sr*sy),
    t[1]+x*cp*sy+y*(sr*sp*sy+cr*cy)+z*(sr*cy-cr*sp*sy),
    t[2]+x*sp-y*sr*cp+z*cr*cp];
}
const unit=[1,1,1],zero=[0,0,0];
function readVolume(actors,a,world) {
  const b=actors.find(x=>x.name==='BrushComponent0'&&Number(x.owner)===a.id);
  const body=actors.find(x=>x.name==='BodySetup'&&Number(x.owner)===b.id);
  assert.equal(data(body).readUInt32LE(15),8);
  const o=({47:15,149:93,123:91,147:91,171:91,73:17,95:15,71:15})[b.length];
  assert(o);
  const t=vector(data(b),o);
  const r=[147,171,95,71].includes(b.length)?vector(data(b),o+24):zero;
  const s=[73,95,171,149].includes(b.length)?vector(data(b),b.length-32):unit;
  const pts=Array.from({length:8},(_,i)=>world(transform(t,r,s,vector(data(body),19+i*24))));
  const bounds=axes.map(i=>[Math.min(...pts.map(p=>p[i])),Math.max(...pts.map(p=>p[i]))].map(round));
  return {volume:a.id,brush:b.id,body:body.id,bounds};
}
function readMesh(layer,a,world){
  const b=data(a), props=[];
  let k=0,idx=0;
  do{
    idx+=b[k]&127;
    for(let j=0;j<(b[k+1]>>1);j++)props.push(idx++);
    k+=2;
  }while(!(b[k-1]&1));
  assert.equal(props[0],4);
  const mesh=layer.imports[-b.readInt32LE(k)-1]?.split('/').at(-1);
  let t=zero,r=zero,s=unit;
  for(const p of props) {
    if(p===4||p===32)k+=4;
    else if(p===18||p===62||p===87)k++;
    else if(p===46) k+=4+4*b.readUInt32LE(k);
    else if(p===44){
      const count=b.readUInt32LE(k);k+=4;
      for(let i=0;i<count;i++){
        if(b[k]===0&&b[k+1]===7)k+=14;
        else if(b[k]===128&&b[k+1]===7&&b[k+2]===2)k+=11;
        else throw Error('unsupported texture record');
      }
    }else if(p===171||p===172||p===173){
      const v=vector(b,k); k+=24;
      assert(v.every(z=>Number.isFinite(z)&&Math.abs(z)<1e4&&(z===0||Math.abs(z)>1e-18)));
      if(p===171)t=v;
      if(p===172)r=v;
      if(p===173)s=v;
    }else throw Error('unsupported property '+p);
  }
  return {component:a.id,mesh,center:world(t).map(round),rotation:r.map(round),scale:s.map(round)};
}
const capture=()=>{
let report={run,seconds:Number(scan[1]),actual,rooms:{}};
for(const room of ruins.modules.filter(x=>/WollfColony|Square_01|WaterHole|BanditCamp/.test(x.moduleId))){
  const name=room.moduleId.split('Ruins_')[1];
  const world=p=>transform(room.world.location,[0,room.world.yaw,0],unit,p);
  const state=report.rooms[name]={world:room.world,volumes:[],meshes:[],unknown:[]};
  for(const layerName of 'ADS'){
    const layer=source('Ruins_'+name+'_'+layerName);
    assert.equal(room.layerSha256[layerName],layer.hash);
    const actors=layer.actors;
    for(const a of actors){
      if(a.name==='BlockingVolume')state.volumes.push({layer:layerName,...readVolume(actors,a,world)});
      if(a.name==='CollisionCapsule'&&name==='WollfColony'&&actors.find(x=>x.id===Number(a.owner))?.name==='DCPlayerStart'){
        const b=data(a);
        report.start={owner:Number(a.owner),capsule:a.id,world:world(vector(b,4)).map(round),rotation:vector(b,28).map(round)};
        assert.deepEqual(report.start.world.slice(0,2),actual.slice(0,2));
      }
      if(a.name==='StaticMeshComponent0'){
        try{state.meshes.push(readMesh(layer,a,world));}
        catch(e){state.unknown.push({component:a.id,reason:e.message});}
      }
    }
  }
}

report.edges=[];
const catalog=require('../../framework/layout/catalog.cjs').getCatalog('ruins').modules;
for(const room of catalog){
  const layer=source(room.moduleId.slice('Id_DungeonModule_'.length)+'_A');
  assert.equal(layer.hash,room.layerSha256.A);
  if(!room.edgeOnly&&!room.cornerOnly)continue;
  const all=layer.actors.filter(a=>a.name==='BlockingVolume');
  const volumes=[],unresolved=[];
  for(const a of all) {
    try{volumes.push(readVolume(layer.actors,a,p=>p));}
    catch{unresolved.push(a.id);}
  }
  report.edges.push({name:room.moduleId.split('Ruins_')[1],corner:room.cornerOnly,
    hash:layer.hash,volumes,unresolved});
}
assert.equal(report.edges.length,20);
for(const [name,state] of Object.entries(report.rooms)){
  state.staticComponents={decoded:state.meshes.length,unresolved:state.unknown.length};
  state.meshes=state.meshes.filter(x=>name==='BanditCamp'&&x.center[1]>1600&&/Drawbridge|Cliff|FloorMain|Gate_04/.test(x.mesh)||
    name==='WollfColony'&&/Cliff|FloorMain/.test(x.mesh));
  delete state.unknown;
}
return report;
};

const output=path.join(__dirname,'evidence.json');
const report=layers.size?capture():JSON.parse(fs.readFileSync(output,'utf8'));
assert.equal(report.run,run);
assert.deepEqual(report.actual,actual);
assert.deepEqual(report.start.world.slice(0,2),actual.slice(0,2));
const camp=report.rooms.BanditCamp;
const wolf=report.rooms.WollfColony;
const streamed=fs.readFileSync(path.join(folder,'crypt-transit-3744.sav')).toString();
for(const [name,state] of Object.entries(report.rooms)){
  const room=ruins.modules.find(item=>item.moduleId==='Id_DungeonModule_Ruins_'+name);
  assert.deepEqual(room.world,state.world);
  for(const layer of 'ADS')assert(streamed.includes('DCLayout_1_Ruins_'+[name,layer,...room.anchor,room.rotation].join('_')));
}
const wolfPlan=ruins.modules.find(item=>item.moduleId.endsWith('WollfColony'));
assert.deepEqual(wolfPlan.exits,[]);
assert.deepEqual(wolfPlan.portal.location,[6822,1941,1]);
for(const [name,points] of Object.entries({
  Square_01:[[4800,2400,0],[4800,4000,0]],WaterHole:[[5600,4800,0],[7200,4800,0]],BanditCamp:[]
})){
  const seam=ruins.seams.find(s=>[s.a,s.b].includes(wolfPlan.instanceId)&&[s.a,s.b].some(id=>id.endsWith('_'+name)));
  assert.deepEqual(seam.points.map(p=>p.a).sort(),points);
  for(const p of seam.points)assert.deepEqual(p.a,p.b);
}
const localCamp=report.edges.find(x=>x.name==='BanditCamp');
const localPanel=localCamp.volumes.find(x=>x.volume===20);
assert(localPanel.bounds[0][0]+camp.world.location[0]>8000);
assert.equal(camp.world.yaw,90);
assert.deepEqual(camp.meshes.find(x=>x.component===1008).center,[6400,2560,2]);
assert.deepEqual(camp.meshes.find(x=>x.component===1039).center,[6400,4180,-20]);
assert.deepEqual(wolf.meshes.find(x=>x.component===288).center,[6400,3200,0]);
const barrier=camp.volumes.find(v=>v.volume===20);
assert.deepEqual([barrier.brush,barrier.body],[170,40]);
const [[,x],[y1,y2],[z1,z2]]=barrier.bounds;
const distance=actual[0]-x;
const yaw=report.start.rotation[1]*Math.PI/180;
const forward=distance/-Math.cos(yaw);
const targetY=actual[1]+forward*Math.sin(yaw);
assert(distance>0&&Math.min(actual[1],targetY)>y1&&Math.max(actual[1],targetY)<y2&&actual[2]>z1&&actual[2]<z2);
assert.equal(distance,569);
assert.equal(wolf.volumes.length,2);
assert(wolf.volumes.every(v=>v.bounds[2][0]>400));
const projected={towardSouth:{distance,intersection:[x,actual[1]]},
  alongStartYaw:{distance:round(forward),intersection:[x,round(targetY)]}};
if(layers.size){
  report.projected=projected;
  fs.writeFileSync(output,JSON.stringify(report,null,2)+'\n');
}else assert.deepEqual(report.projected,projected);
if(require.main===module)console.log(JSON.stringify({run,actual,barrier,projected,edgeRooms:report.edges.length},null,2));
module.exports=report;


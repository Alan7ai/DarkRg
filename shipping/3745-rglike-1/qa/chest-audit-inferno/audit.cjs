'use strict'
const layers=require('./layers.json'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const settings=require('../../framework/layout/catalog.cjs').getCatalog('inferno').modules
const bytes=a=>Buffer.from(a.body,'hex')
const vec=(a,at)=>[0,8,16].map(i=>Math.round(bytes(a).readDoubleLE(at+i)*1000)/1000)
const name=a=>a.number?a.name+'_'+(a.number-1):a.name
const isChest=x=>/Chest|Coffer/.test(x.kind)
const by=(xs,key)=>Object.groupBy(xs,x=>x[key])
const dist=(a,b)=>Math.round(Math.hypot(...a.xyz.map((v,i)=>v-b.xyz[i]))*1000)/1000
const points=[],groups=[],pairs=[],other=[]
for(const r of layers){
 const m=settings.find(m=>m.moduleId===r.info.module)
 assert.equal(r.info.hash,m.layerSha256[r.info.layer])
 const map=new Map(r.actors.map(a=>[a.index,a])),chests=r.actors.filter(a=>a.hits.some(isChest))
 assert.deepEqual([...new Set(chests.map(x=>x.hits.find(isChest).kind))].sort(),r.imports.map(x=>x.split('/').at(-1)).sort())
 const all=[]
 for(const a of r.actors){
   const label=bytes(a).toString('latin1').match(/GameSpawner_(Id_Spawner_\w*(?:Chest|Coffer)\w*)/)?.[1]
   assert.equal(label,a.hits.find(isChest)?.kind)
 }
 for(const c of r.actors.filter(a=>a.name==='SceneComponent')){
   const a=map.get(+c.outer),b=bytes(c),at=b.indexOf(Buffer.from('6045','hex'))+2
   assert.ok(at>=10&&at<=14)
   if(!a?.hits?.length)continue
   const kind=a.hits[0].kind.replace(/^Id_Spawner_(New_)?(Props|Monster|NPC|LootDrop)_/,''),attached=c.body.startsWith('680214')
   const root=attached?map.get(b.readUInt32LE(at)-1):null
   const parent=root?map.get(+root.outer):null
   if(attached&&!root?.body.startsWith('05029A04070301')){
     assert.ok(!isChest({kind}))
     continue
   }
   const off=/^6802(1903|1403)/.test(c.body)?[0,0,0]:vec(c,at+(attached?4:0))
   const origin=attached?vec(root,7):[0,0,0]
   const xyz=origin.map((v,i)=>Math.round((v+off[i])*1000)/1000)
   all.push({module:m.moduleId.slice(17),layer:r.info.layer,name:name(a),index:a.index,kind,field:a.hits[0].at,parent:parent?name(parent):null,xyz})
 }
 const found=all.filter(isChest)
 assert.equal(found.length,chests.length)
 points.push(...found)
 for(const [parent,kids] of Object.entries(by(all.filter(x=>x.parent),'parent'))){
   if(!kids.some(isChest))continue
   const separations=kids.flatMap((a,i)=>kids.slice(i+1).map(b=>dist(a,b)))
   groups.push({module:kids[0].module,parent,children:kids.map(x=>x.kind),min:separations.length?Math.min(...separations):null})
 }
 for(const [i,a] of found.entries()){
   for(const b of found.slice(i+1))pairs.push({module:a.module,a:a.name,b:b.name,kindA:a.kind,kindB:b.kind,parentA:a.parent,parentB:b.parent,d:dist(a,b),xyz:a.xyz,xyz2:b.xyz})
   for(const b of all.filter(x=>!isChest(x)&&x.parent&&x.parent===a.parent))other.push({a,b,d:dist(a,b)})
 }
}
pairs.sort((a,b)=>a.d-b.d)
assert.equal(layers.length,75)
assert.equal(points.length,453)
assert.equal(points.filter(x=>x.field===45).length,2)
assert.deepEqual([...new Set(points.map(x=>x.layer))],['D'])
const maxAbsXY=Math.max(...points.flatMap(x=>x.xyz.slice(0,2).map(Math.abs)))
const minGapToAdjacentCenters=3200-2*maxAbsXY
const samePoint=pairs.filter(p=>p.d===0)
const sameXY=pairs.filter(p=>p.xyz[0]===p.xyz2[0]&&p.xyz[1]===p.xyz2[1])
const independent=p=>!p.parentA&&!p.parentB
const sameParent=p=>p.parentA&&p.parentA===p.parentB
const differentParents=p=>p.parentA&&p.parentB&&p.parentA!==p.parentB
const oneIndependent=p=>!!p.parentA!==!!p.parentB
const byType=Object.fromEntries(Object.entries({independent,sameParent,differentParents,oneIndependent}).map(([n,f])=>[n,{count:pairs.filter(f).length,nearest:pairs.find(f)}]))
assert.equal(samePoint.length,0)
assert.equal(pairs[0].d,74.295)
assert.equal(groups.length,14)
assert.equal(minGapToAdjacentCenters,270)
console.log(JSON.stringify({byType,sameXY,minGapToAdjacentCenters}))
const report={maxAbsXY,minGapToAdjacentCenters,samePoint,sameXY,pairCount:pairs.length,byType,layers:layers.length,chestPoints:points.length,independent:points.filter(x=>!x.parent).length,groups,nearest:pairs.slice(0,25),combinations:other.sort((a,b)=>a.d-b.d),points}
fs.writeFileSync(path.join(__dirname,'report.json'),JSON.stringify(report,null,2)+'\n')
console.log(report.layers,report.chestPoints,report.independent,groups.length)
for (const g of groups)console.log(g.module,g.parent,g.children.join(','),g.min)
for(const p of pairs.slice(0,20)) console.log(p.module,p.kindA,p.kindB,p.d,p.xyz,p.xyz2,p.parentA,p.parentB)
console.log('other',other.length,other[0])


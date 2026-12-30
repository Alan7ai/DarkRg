'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {createPlan}=require('./session.cjs');
const {Spatial,transform}=require('./spatial.cjs');
const grid=require('./grid.json');
const {checkAdapter}=require('./protocol3744.cjs');

// OpenCryptDoorway needs the exact two streamed levels, one concrete door
// marker and either a second marker or an existing architectural opening.
function doorName(m){
    if(m.builtIn)return '-';
    assert(m.layer==='A' && m.actorClass==='BP_GameSpawner_C' && Number.isInteger(m.actorNumber) && m.actorNumber>=0);
    // Unreal stores FName.Number one higher than the suffix returned by GetObjectName.
    return m.actorNumber===0?m.actorClass:m.actorClass+'_'+(m.actorNumber-1);
}
function doorEvents(p){
    const owners=new Map(p.modules.map((m,i)=>[m.instanceId,i]));
    return new Spatial(p).connections().flatMap(s=>s.doors.map(d=>{
        const [a,b]=d.actors[0].marker.builtIn?[d.actors[1],d.actors[0]]:d.actors;
        assert(!a.marker.builtIn && a.owner!==b.owner && owners.has(a.owner) && owners.has(b.owner));
        const pos=a.marker.location;
        assert(pos.length===3 && pos.every(Number.isInteger));
        return [owners.get(a.owner),owners.get(b.owner),doorName(a.marker),doorName(b.marker),
            ...pos].join('|');
    }));
}

// UE queries cells in world order (X + 5*Y), independent of catalog axes.
// Values are strings or integer centimetres. Never resolve package paths
// received from the client on the server.
function eventsFor(plan,matchKey,generation,lower='crypt') {
    assert((plan.schema===1 && !plan.entry && lower==='crypt') ||
        (plan.schema===2 && (lower==='crypt'||lower==='inferno')), 'Unsupported adapter window');
    checkAdapter(plan);
    assert(/^[a-f0-9]{32}$/i.test(matchKey) && /^[1-9][0-9]*$/.test(String(generation)));
    const out=[lower==='inferno'?'DND3745.I':'DND3744.3',matchKey,String(generation),plan.sha256];
    for(const floor of ['ruins',lower]){
        const p=plan.floors[floor], view=new Spatial(p);
        assert.deepEqual(p.grid,[grid.width,grid.height]);
        const origin=i=>[grid.origin[0]+(i%grid.width)*grid.cellCm,
            grid.origin[1]+Math.floor(i/grid.width)*grid.cellCm,grid.origin[2]];
        const cells=Array.from({length:25},(_,i)=>view.at(origin(i)));
        for(let i=0;i<25;i++){
            const m=cells[i];
            const marker=m.portal;
            const fields=[m.instanceId,m.layers.A,m.layers.D,m.layers.S,...m.world.location,
                m.world.yaw,m.mapImage,marker?.color??'none',marker?.actorName??'-',marker?.layer??'-',
                m.boss?1:0,p.levels.sources.monster.resolved,p.levels.sources.chest.resolved,
                p.spawn.instanceId===m.instanceId?p.spawn.actorName:'-',p.route.down??'-',
                p.modules.indexOf(m),marker?.actorClass??'-',p.spawn.instanceId===m.instanceId?p.spawn.layer:'-',
                p.links.find(x=>x.owner===m.instanceId)?.level??'-',
                view.nearby(origin(i)).map(n=>{const c=cells.indexOf(n);assert(c>=0);return c+(floor===lower?25:0)}).join(',')];
            assert(fields.length===22 && fields.every(x=>x!==null&&x!==undefined&&String(x).length&&!/[|\n\r\0]/.test(String(x))));
            out.push(fields.join('|'));
        }
    }
    const doors=doorEvents(plan.floors[lower]);
    assert(doors.length>0 && doors.length<=256);
    return out.concat(String(doors.length),doors);
}

// Project only the selected markers, once per module instance. A multi-cell
// room repeats in the streaming table and must not repeat on the map.
function exitMapEvents(plan,matchKey,generation) {
    checkAdapter(plan);
    assert(/^[a-f0-9]{32}$/i.test(matchKey) && /^[1-9][0-9]*$/.test(String(generation)));
    const {resolveStairPoint}=require('../layout/stair-points.cjs');
    const {resolvePortalPoint}=require('../layout/portal-points.cjs');
    const rows=['DNDEXITS3745.1',matchKey,String(generation),plan.sha256];
    for(const [floor,p] of Object.entries(plan.floors)){
        const seen=new Set();
        function add(marker,kind,x,y){
            assert(['blue','red','escape','down'].includes(kind));
            assert(typeof marker.id==='string' && marker.id.length);
            if(seen.has(marker.id))return;
            // An unresolved actor has no map position. Do not use its room
            // origin, change the selected marker or disturb floor streaming.
            if(!Number.isFinite(x)||!Number.isFinite(y))return;
            seen.add(marker.id);
            rows.push([floor,kind,Math.round(x),Math.round(y)].join('|'));
        }
        for(const m of p.modules){
            if(m.portal){
                const point=resolvePortalPoint(m,m.portal);
                if(point)add(m.portal,m.portal.color,point.x,point.y);
            }
            for(const exit of m.exits){
                const point=resolveStairPoint(m,exit);
                if(point)add(exit,exit.kind,point.x,point.y);
            }
            // BP_EndlessPortalEscape is D-layer export 28 in the original
            // vault, independent of random portal selection and activation.
            // Placement evidence: qa/vault-catalog/metadata.json.
            if(floor==='inferno' && m.boss && m.moduleId==='Id_DungeonModule_DemonOverseersDominion' &&
                m.layerSha256.D==='91808C4A37B4ECFF915F876073AE2C95FD144A2191F1A74D97F964B08DC71412'){
                const [x,y]=transform(m,[10,0,-525]);
                add({id:m.instanceId+':D:28'},'blue',x,y);
            }
        }
    }
    return rows;
}

function publishPlan(built,directory,commit,slotDirectory) {
    const plan=createPlan({published:built.plan});
    const events=eventsFor(plan,built.plan.matchKey,built.generation);
    const third=plan.floors.inferno?eventsFor(plan,built.plan.matchKey,built.generation,'inferno'):null;
    const exits=third?exitMapEvents(plan,built.plan.matchKey,built.generation):null;
    const root=path.resolve(__dirname,'../../runtime/lower-floor-3744');
    const target=path.join(directory,'scene-plan-'+built.generation+'.json');
    const bytes=JSON.stringify(plan)+'\n';
    if(fs.existsSync(target)){
        assert(fs.lstatSync(target).isFile()&&fs.readFileSync(target,'utf8')===bytes,'Scene plan conflict');
    }else fs.writeFileSync(target,bytes,{flag:'wx'});
    const report=new (require('./diagnostics.cjs').RoundDiagnostics)(plan,built.plan.matchKey);
    const summary=path.join(directory,'plan-check-'+built.generation+'.json');
    const output=JSON.stringify(report.summary(),null,2)+'\n';
    if(fs.existsSync(summary)){
        assert(fs.lstatSync(summary).isFile()&&fs.readFileSync(summary,'utf8')===output,'Plan check conflict');
    }else fs.writeFileSync(summary,output,{flag:'wx'});
    const dir=slotDirectory??path.join(root,'client-profile/Saved/SaveGames');
    const {stageSlot}=require('../layout/slot.cjs');
    const replaced=[];
    function stage(name,rows){
        replaced.push(stageSlot(dir,rows,name));
    }
    try{
        if(exits)stage('DNDExitMap3745.sav',exits);
        if(third)stage('DNDInfernoPlan3745.sav',third);
        stage('DNDRoundPlan3744.sav',events);
        commit();
    }
    catch(error){
        // Only undo our own publication. Never replace another round's slot.
        for(const rollback of replaced.reverse())rollback();
        throw error;
    }
    return plan;
}

if(require.main===module){
    const fixtures=['0','11'].map((seed,i)=>{
        const plan=createPlan({seed});
        const events=eventsFor(plan,String(i+1).repeat(32),i+1);
        return {events,base64:require('../layout/slot.cjs').encodeSlot(events).toString('base64')};
    });
    const rows=fixtures[0].events.slice();
    const cell=rows[29].split('|');
    cell.splice(1,3,...Array(3).fill('/Game/DNDLocal/LowerFloor/L_CryptHallwayNav3742'));
    cell[20]='-';
    rows[29]=rows[30]=cell.join('|');
    // Walk out of one streamed room, visit an unrelated instance of the
    // same editor level and return. No shipped gameplay content is loaded.
    const far=rows[53].split('|');
    assert.notEqual(far[17],cell[17]);
    far.splice(1,3,...cell.slice(1,4));
    far[20]='-';
    rows[53]=far.join('|');
    const stream=require('../layout/slot.cjs').encodeSlot(rows).toString('base64');
    const seals=fixtures.map(({events})=>[1,2].map(visit=>
        require('../layout/slot.cjs').encodeSlot(['DNDSEAL3744.1',...events.slice(1,4),String(visit)]).toString('base64')));
    const hallwayFixtures=['1','6','9','21'].map((seed,i)=>{
        const plan=createPlan({seed});
        const events=eventsFor(plan,String(i+3).repeat(32),i+3);
        const link=plan.floors.crypt.links[0];
        const [a,b]=link.endpoints;
        return {yaw:link.world.yaw,center:a.map((n,k)=>(n+b[k])/2),
            base64:require('../layout/slot.cjs').encodeSlot(events).toString('base64')};
    });
    const infernoFixtures=['0','11'].map((seed,i)=>{
        const plan=createPlan({seed,campaign:require('../layout/campaign.cjs').three});
        const row=(lower)=>eventsFor(plan,String(i+1).repeat(32),i+1,lower);
        const data=events=>require('../layout/slot.cjs').encodeSlot(events).toString('base64');
        const exitEvents=exitMapEvents(plan,String(i+1).repeat(32),i+1);
        return {events:row('inferno'),base64:data(row('inferno')),crypt:data(row('crypt')),
            exitEvents,exitBase64:data(exitEvents)};
    });
    process.stdout.write(JSON.stringify({fixtures,stream,seals,hallwayFixtures,infernoFixtures}));
}
module.exports={eventsFor,exitMapEvents,publishPlan,doorEvents,doorName};

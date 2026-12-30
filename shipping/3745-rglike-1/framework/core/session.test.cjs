'use strict';
const assert=require('node:assert/strict'),test=require('node:test');
const {Spatial,RangeController,transform}=require('./spatial.cjs');
const {DungeonSession,createPlan}=require('./session.cjs');
const {generate}=require('../layout/index.cjs');
const plan=createPlan({seed:'0'});
test('UE door rows select the actual owning A levels for both normal and architectural openings',()=>{
    const {doorEvents}=require('./bridge.cjs');
    const floor=plan.floors.crypt, rows=doorEvents(floor);
    let index=0, oneSided=0;
    for(const seam of floor.seams)for(const p of seam.points){
        const sides=p.markers.a.builtIn?['b','a']:['a','b'];
        const [a,b,marker,peer,...where]=rows[index++].split('|');
        assert.equal(floor.modules[+a].instanceId,seam[sides[0]]);
        assert.equal(floor.modules[+b].instanceId,seam[sides[1]]);
        assert.deepEqual(where.map(Number),p.markers[sides[0]].location);
        assert.match(marker,/^BP_GameSpawner_C(_\d+)?$/);
        const builtIn=!!p.markers[sides[1]].builtIn;
        assert.equal(peer==='-',builtIn);
        if(builtIn)oneSided++;
    }
    assert.equal(rows.length,index);
    assert.equal(oneSided,0,'all live Crypt connectors have concrete actors');
    // Exercise compatibility with old plans that encoded the FourWay room
    // as an architectural opening, without making a live room depend on it.
    for(const side of ['a','b']){
        const legacy=structuredClone(floor);
        const pair=legacy.seams.find(s=>s.points.length).points[0];
        pair.markers[side].builtIn=true;
        const serialized=doorEvents(legacy);
        assert.equal(serialized[0].split('|')[3],'-');
        assert.equal(serialized[0].split('|')[2],rows[0].split('|')[side==='a'?3:2]);
        assert.deepEqual(serialized.slice(1),rows.slice(1));
    }
    const reverse={...floor,modules:[...floor.modules].reverse()};
    assert.deepEqual(doorEvents(reverse),rows.map(row=>{
        const [a,b,...rest]=row.split('|');
        return [floor.modules.length-1-a,floor.modules.length-1-b,...rest].join('|');
    }));
});
test('diagnostics distinguish missing counters from zero and reject late observations',()=>{
    const {RoundDiagnostics}=require('./diagnostics.cjs');
    const report=new RoundDiagnostics(plan,'run');
    const identity={matchKey:'run',digest:plan.sha256,visit:1,name:'ruins'};
    assert(!report.attach({...identity,digest:'old'}));
    assert(report.attach(identity));
    assert.equal(report.summary().floors.ruins.observed.red,null);
    const row={matchKey:'run',visit:1,kind:'census',values:{red:0}};
    assert(report.record(row));
    assert.equal(report.summary().floors.ruins.observed.red,0);
    assert(!report.record({...row,values:{red:-1}}));
    assert(report.record({...row,kind:'grade',values:{source:'monster',actual:2021}}));
    assert.equal(report.summary().floors.ruins.observed.grades.monster[2021],1);
    assert(report.attach({...identity,visit:2,name:'transit1'}));
    assert(!report.record(row));
    for(const t of [0,9.999,10])assert(report.record({...row,visit:2,kind:'frame',values:{ms:12,sinceLanding:t}}));
    const v=report.summary().visits.at(-1);assert.equal(v.first10s.n,2);assert.equal(v.later.n,1);
});
const player={characterId:'one',pawn:'p',controller:'c',playerState:'s'};
function start(round=1,layout=plan){
    const a=new DungeonSession({plan:layout,round,matchId:'match'+round,player});
    land(a);return a;
}
test('one health transition terminates a round without creating an extraction',()=>{
    const a=start();
    const ticket=a.active.ticket;
    assert(!a.playerHealth(ticket,player,0,0));
    assert(!a.playerHealth(ticket,player,12,0.02));
    assert(!a.playerHealth({...ticket,round:0},player,12,0));
    assert(!a.playerHealth(ticket,{...player,pawn:'monster'},12,0));
    assert(a.playerHealth(ticket,player,12,0));
    assert(!a.playerHealth(ticket,player,12,0));
    assert.equal(a.events.filter(e=>e.kind==='death').length,1);
    assert.equal(a.events.at(-1).destination,'lobby');
    assert(!a.events.some(e=>e.kind==='settled'||e.kind==='extract'));
    assert.equal(a.committed,'aborted');
});
const handles=m=>Object.fromEntries(Object.keys(m.layers).map(k=>[k,m.instanceId+'_'+k]));
function land(a) {
    const target=a.pending;
    const desc={grounded:true,operable:true,owner:target.name,streams:['root'+target.visit]};
    assert(!a.land(target,player,{...desc,grounded:false}));
    assert(!a.land(target,{...player,controller:'other'},desc));
    assert(a.land(target,player,desc));
    assert(!a.land(target,player,desc));
    assert.equal(a.active.visit,target.visit);
}
function populate(a){
    const s=a.active;
    for(const m of s.floor.modules){
        const once=a.loadModule(s.ticket,m.instanceId,handles(m));
        assert(once);
        assert.equal(a.loadModule(s.ticket,m.instanceId,handles(m)),once);
    }
    const count=kind=>a.events.filter(x=>x.kind===kind&&x.visit===s.visit).length;
    assert.equal(count('pedestal'),s.floor.modules.filter(m=>m.portal).length);
    assert.equal(count('pair'),s.floor.seams.reduce((n,s)=>n+s.points.length,0));
    assert.equal(count('stair'),s.floor.exits.length);
}
function drain(a){
    const gone={registered:false,liveObjects:0};
    while(a.retiring.length){
        const {ticket,handle}=a.retiring[0];
        assert(!a.confirmUnload(ticket,'wrong',gone));
        assert(!a.confirmUnload(ticket,handle,{registered:false,liveObjects:1}));
        assert(!a.confirmUnload(ticket,handle,gone));
        assert(a.confirmUnload(ticket,handle,gone));
    }
}
function use(a,route){
    const gate=[...a.active.gates.values()].find(g=>(g.point.color||g.point.kind)===route);
    assert(gate,route);
    return a.activate(gate.scope,gate.point.id);
}
function deliver(a,n){
    const s=a.active,t=s.ticket;assert.equal(s.room.roomVisit,n);
    const opt={key:'F',owner:s.name,box:'box'+n,actor:'courier'+n,width:6,height:5};
    assert(!a.interact(t,{...opt,key:'Tab'}));
    assert(!a.interact(t,{...opt,width:10}));
    if(n>1)assert(!a.interact(t,{...opt,box:'box1'}));
    assert(a.interact(t,opt));assert(a.closePanel(t));
    assert(!a.interact(t,{...opt,box:'other'}));assert(a.interact(t,opt));
    assert.equal(a.remaining(),30);
    a.tick(s.start+29.999);assert.equal(a.remaining(),1);
    a.tick(s.deadline);assert.equal(a.remaining(),0);
    assert(!s.panel&&!a.interact(t,opt));
    a.tick(s.deadline+2);
    assert.equal(a.events.filter(e=>e.kind==='room-expired'&&e.visit===s.visit).length,1);
    assert(!a.sealed(t,{...a.roomKey(),roomVisit:n+1,sealed:true}));
    assert(!a.sealed(t,{...a.roomKey(),aborted:true,sealed:true}));
    assert(a.sealed(t,{...a.roomKey(),sealed:true}));
    assert(!a.sealed(t,{...a.roomKey(),sealed:true}));
    assert(!a.pending);
    drain(a);
}
for(const [index,path] of [['red','blue'],['down','escape'],['red','red'],['down','down']].entries()){
    test('routes '+path.join(' -> '),()=>{
        const a=start(index+1);populate(a);
        const first=a.active,firstScope=[...first.loaded.values()][0];
        if(path[0]==='down'){
            a.tick(59.999);assert(!use(a,'down'));a.tick(60);
        }
        assert(use(a,path[0]));assert(!use(a,path[0]));
        const request=a.pending;
        assert(a.fail(request,'load-error'));
        assert.equal(a.active,first);
        assert(use(a,path[0]));assert(!a.fail(request,'late'));
        land(a);
        assert(!a.current(firstScope));
        deliver(a,1);assert.equal(a.pending.name,'crypt');
        land(a);drain(a);
        assert.equal(a.active.name,'crypt');
        assert(!a.loadModule(first.ticket,firstScope.instanceId,{}));
        a.tick(a.active.start+62);populate(a);
        assert([...a.active.gates.values()].every(x=>x.open));
        assert(use(a,path[1]));assert(!use(a,path[1]));
        if(['red','down'].includes(path[1])){
            land(a);deliver(a,2);a.tick(a.now+200);
            assert(!a.pending&&!a.extraction&&!a.committed);
            assert.equal(a.active.name,'transit2');
            assert.equal(a.events.filter(e=>e.kind==='sealed').length,2);
        }else{
            const result={...a.extraction,accepted:true};
            assert(!a.receipt({...result,matchId:'other'}));
            assert(a.receipt(result));assert(!a.receipt(result));
            assert.equal(a.events.filter(e=>e.kind==='settled').length,1);
        }
    });
}
test('reloading carries a fresh owner serial, ignores stale callbacks and uses same portal',()=>{
    const a=start(),s=a.active,m=s.floor.modules.find(m=>m.portal);
    const current=()=>a.loadModule(s.ticket,m.instanceId,handles(m));
    const v1=current();assert(a.moduleEnded(v1));const v2=current();
    assert(v2.load>v1.load);
    assert(!a.current(v1)&&!a.moduleEnded(v1));
    assert(!a.activate(v1,m.portal.id));assert.equal(s.gates.size,m.exits.length+1);
    assert(!start(2).current(v2));
    assert.throws(()=>start(1,{...plan,seed:'tampered'}),/plan drift/);
});
test('door updates require both current endpoints and survive a module reload',()=>{
    const a=start();populate(a);
    const first=a.events.find(e=>e.kind==='pair');
    assert(a.doorChanged(first.door.id,first.owners,true));
    const scope=first.owners[0],m=a.active.view.owners.get(scope.instanceId);
    assert(a.moduleEnded(scope));
    assert(!a.doorChanged(first.door.id,first.owners,false));
    assert(a.loadModule(a.active.ticket,m.instanceId,handles(m)));
    const updated=a.events.findLast(e=>e.kind==='pair'&&e.door.id===first.door.id);
    assert(updated.opened);
    assert(!a.doorChanged(first.door.id,first.owners,false));
    assert(a.doorChanged(updated.door.id,updated.owners,false));
});
test('repeated load failures are bounded; late receipts never settle aborted runs',()=>{
    const a=start();populate(a);assert(use(a,'blue'));
    const receipt={...a.extraction,accepted:true};
    assert(a.abort('disconnect'));assert(!a.receipt(receipt));
    assert(!a.events.some(e=>e.kind==='settled'));
    const b=start(2);populate(b);assert(use(b,'red'));land(b);deliver(b,1);
    for(let i=0;i<3;i++)assert(b.fail(b.pending,'bad-stream'));
    assert(!b.pending);assert(b.active.ended&&b.active.seal);
    assert.equal(b.events.at(-1).kind,'load-failed');
});
test('map axes, paired slots, Hallways rotation and module containment',()=>{
    const rotations=new Set();
    for(let i=0;i<32;i++){
        for(const floor of ['ruins','crypt']){
            const p=generate(floor,String(i)),s=new Spatial(p),map=s.manifest();
            assert.equal(map.inset,82);
            for(const m of p.modules)for(const c of m.cells){
                const xyz=s.center(c);assert.equal(s.at(xyz),m);
                assert.deepEqual(s.mini(xyz,xyz),[150,150]);
                s.unproject(s.map(xyz)).forEach((v,i)=>assert(Math.abs(v-xyz[i])<1e-6));
            }
            for(const b of s.connections())for(const d of b.doors)assert.equal(d.actors.length,2);
            for(const n of s.navigation()){
                rotations.add(n.world.yaw);
                assert(n.endpoints.every(p=>s.at(p)?.instanceId===n.owner));
                assert.equal(n.endpoints[1][2]-n.endpoints[0][2],400);
            }
        }
    }
    assert(rotations.size>0);
    assert.deepEqual(transform({world:{location:[1,2,3],yaw:90}},[10,20,30]),[-19,12,33]);
});
test('same 2x2 room across cells = 16m, neighbors = 8m, 3D; restore only paused entries',()=>{
    const s=new Spatial(plan.floors.crypt),multi=s.plan.modules.find(m=>m.cells.length===4);
    const line=(a,b)=>{
        const p=s.center(a),q=s.center(b);
        return x=>p.map((v,i)=>v+(q[i]-v)*(0.5+x/3200));
    };
    const a=multi.cells[0],b=multi.cells.find(c=>Math.abs(c[0]-a[0])+Math.abs(c[1]-a[1])===1);
    const same=line(a,b),other=line(...s.plan.seams[0].cells);
    for(const [at,r] of [[same,800],[other,400]]){
        assert(s.active(at(-r),at(r)));assert(!s.active(at(-r),at(r+0.01)));
        const high=at(r);high[2]+=1;assert(!s.active(at(-r),high));
    }
    const paused=[],restored=[],ctrl=new RangeController(s);
    ctrl.register('roaming',{valid:()=>true,position:()=>other(600),components:()=>['movement','sight','alreadyOff'],
        pause:k=>k==='alreadyOff'?null:paused.push(k),restore:(k,receipt)=>restored.push([k,receipt])});
    ctrl.update(0,other(-600));ctrl.update(.99,other(600));assert.equal(restored.length,0);
    ctrl.update(1,other(600));assert.deepEqual(restored,[['movement',1],['sight',2]]);
    ctrl.close();
});

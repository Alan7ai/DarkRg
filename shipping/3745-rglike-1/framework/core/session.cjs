'use strict';
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const {generate,createSeed}=require('../layout/index.cjs');
const {standard,three,floorSpec}=require('../layout/campaign.cjs');
const {Spatial,RangeController}=require('./spatial.cjs');
const {GenerationLedger,resolveGrades}=require('../generation/index.cjs');

const GENERATION_OPERATIONS=new Set(['request','observe','abort','interact','reconcile','completeRestore']);

function immutable(obj) {
    if(obj && typeof obj==='object' && !Object.isFrozen(obj)){
        for(const value of Object.values(obj))immutable(value);
        Object.freeze(obj);
    }
    return obj;
}
function hash(value){return createHash('sha256').update(JSON.stringify(value)).digest('hex');}
function createPlan({seed=createSeed(),grades={},published,campaign=standard}={}){
    if(published){
        if(published.inferno && campaign===standard)campaign=three;
        assert(campaign===(published.inferno?three:standard), 'Published layout and route do not match');
        seed=published.seed;
        if(published.dungeonDifficulty!==undefined){
            assert(published.dungeonDifficulty==='normal' && campaign===three && !Object.keys(grades).length,
                'A published normal run owns its three floor bands');
            grades=require('../generation/grades.cjs').normalRequests;
        }
    }
    floorSpec(campaign.entry,campaign);
    for(const key of Object.keys(grades)) assert(campaign.order.includes(key),'Unknown grade target '+key);
    const floors={},transits={};
    for(const floor of campaign.order){
        const spec=floorSpec(floor,campaign);
        const layout=published?published[floor]:generate(floor,seed,{campaign});
        assert(layout.floor===floor && layout.seed===seed);
        const view=new Spatial(layout);
        const {route}=layout;
        assert.deepEqual(route,spec.route,'Layout and route disagree');
        assert.deepEqual(layout.grid,spec.grid,'Layout and grid disagree');
        assert(layout.cellPitch===spec.pitch,'Layout geometry mismatch');
        if(published && layout.geometry)assert.deepEqual(layout.geometry,
            {gridYaw:spec.gridYaw,navigation:spec.navigation,source:spec.source},'Unrecognized geometry');
        const levels=resolveGrades(spec.source,{...spec.requests,...grades[floor]});
        if(campaign!==standard) for(const [source,rule] of Object.entries(levels.sources))
            assert(rule.status!=='unsupported','Unsupported grade '+floor+'/'+source);
        floors[floor]={...layout,levels,view:view.manifest(),links:view.navigation(),boundaries:view.connections()};
        if(route.down!==null)transits[route.down]={name:route.down,asset:route.transitPackage,duration:spec.transitSeconds,
            roomVisit:Object.keys(transits).length+1,from:floor,target:route.targetFloor,inventory:[6,5]};
    }
    const contents=campaign===standard?{schema:1,seed,floors,transits}:{schema:2,entry:campaign.entry,seed,floors,transits};
    if(published?.dungeonDifficulty)contents.dungeonDifficulty=published.dungeonDifficulty;
    return immutable({...contents,sha256:hash(contents)});
}

function identity(p){
    assert(p && ['characterId','pawn','controller','playerState'].every(k=>p[k]));
    return [p.characterId,p.pawn,p.controller,p.playerState];
}

// Adapters consume effects, then acknowledge a landing, release, seal or
// extraction with the original ticket. No adapter may manufacture success.
class DungeonSession {
    #ledgers=new Map();

    constructor({plan,matchId,round,player,emit=()=>{}}){
        assert(Number.isSafeInteger(round)&&round>0&&matchId);
        const {sha256,...rest}=plan;
        assert.equal(hash(rest),sha256,'plan drift');
        this.plan=immutable(plan);
        this.matchId=matchId;this.round=round;
        this.player=identity(player);
        this.emit=emit;
        this.now=0;
        this.load=0;this.visits=0;
        this.committed=null;
        this.retiring=[];
        this.failures=0;
        this.events=[];
        this.active=null;this.pending=null;
        assert(plan.schema===1||plan.schema===2,'Unknown plan schema');
        this.request(plan.schema===1?standard.entry:plan.entry);
    }
    send(kind,data={}){
        const event=immutable({matchId:this.matchId,round:this.round,time:this.now,
            visit:this.active?.visit??null,kind,...structuredClone(data)});
        this.events.push(event);
        this.emit(event);
        return event;
    }
    request(name){
        assert(!this.pending && !this.committed);
        const ticket={round:this.round,matchId:this.matchId,visit:++this.visits,name};
        const floor=this.plan.floors[name], transit=this.plan.transits[name];
        assert(floor||transit);
        this.pending=immutable(ticket);
        this.send('load',{ticket,asset:transit?.asset,spawn:floor?.spawn,plan:this.plan.sha256});
    }
    same(ticket,expected){
        return !!ticket && !!expected && ticket.round===expected.round && ticket.matchId===expected.matchId &&
            ticket.visit===expected.visit && ticket.name===expected.name;
    }
    fail(ticket,reason){
        if(!this.same(ticket,this.pending))return false;
        this.pending=null;
        this.send('cancel-load',{ticket,reason});
        if(!this.active || this.active.room){
            if(++this.failures<3)this.request(ticket.name);
            else this.send('load-failed',{name:ticket.name,reason});
        }
        return true;
    }
    land(ticket,player,{grounded,owner,operable,streams=[],state=null}={}){
        if(!this.same(ticket,this.pending)||grounded!==true||operable!==true||owner!==ticket.name)return false;
        if(!player||!['characterId','pawn','controller','playerState'].every((k,i)=>player[k]===this.player[i]))return false;
        if(!Array.isArray(streams)||new Set(streams).size!==streams.length||!streams.every(s=>typeof s==='string' && s.length))return false;
        const old=this.active, floor=this.plan.floors[ticket.name], room=this.plan.transits[ticket.name];
        if(streams.some(h=>old?.streams.has(h)||this.retiring.some(r=>r.handle===h)))return false;
        const view=floor && new Spatial(floor);
        if(old){
            if(old.room && !old.seal)return false;
            old.range?.close();
            this.#closeGenerationLoads(old);
            this.retiring.push(...[...old.streams].map(handle=>({ticket:old.ticket,handle,confirmed:0})));
        }
        this.pending=null;this.failures=0;
        const s=this.active={...ticket,ticket,floor,room,start:this.now,view,
            range:view && new RangeController(view),streams:new Set(streams),
            loaded:new Map(),gates:new Map(),doors:new Map(),state:new Map(),
            deadline:room?this.now+room.duration:null,panel:false,ended:false,seal:null,box:null};
        if(floor){
            if(!this.#ledgers.has(s.name))this.#ledgers.set(s.name,new GenerationLedger({plan:floor,grades:floor.levels}));
            s.ledger=this.#ledgers.get(s.name);
        }
        this.send('landed',{ticket,state,deadline:s.deadline,showMaps:!!floor,roomVisit:room?.roomVisit??null});
        if(room)this.send('room-arrive',{...this.roomKey(),deadline:s.deadline});
        this.releaseNext();
        return true;
    }
    releaseNext(){
        const item=this.retiring[0];
        if(item)this.send('unload',{handle:item.handle,ticket:item.ticket});
    }
    confirmUnload(ticket,handle,{registered,liveObjects}={}){
        const head=this.retiring[0];
        if(!head||head.handle!==handle||!this.same(ticket,head.ticket))return false;
        if(registered!==false||liveObjects!==0){head.confirmed=0;return false;}
        if(++head.confirmed<2)return false;
        this.retiring.shift();
        this.send('released',{ticket,handle});
        this.releaseNext();
        this.advance();
        return true;
    }
    loadModule(ticket,instanceId,handles){
        const s=this.active;
        if(!s?.floor || !this.same(ticket,s.ticket)||this.pending||this.committed)return null;
        const m=s.view.owners.get(instanceId);
        if(!m)return null;
        if(!handles||!Object.keys(m.layers).every(k=>
            Object.hasOwn(handles,k)&&typeof handles[k]==='string'&&handles[k].length))return null;
        if(s.loaded.has(instanceId)){
            const scope=s.loaded.get(instanceId);
            return Object.keys(scope.handles).length===Object.keys(handles).length &&
                Object.keys(scope.handles).every(k=>handles[k]===scope.handles[k]) ? scope : null;
        }
        const names=Object.values(handles);
        if(new Set(names).size!==names.length||names.some(name=>typeof name!=='string'||!name||
            s.streams.has(name)||this.retiring.some(r=>r.handle===name)))return null;
        const scope=immutable({...ticket,instanceId,chunk:s.floor.modules.indexOf(m)+1,load:++this.load,handles:{...handles}});
        for(const name of names)s.streams.add(name);
        s.loaded.set(instanceId,scope);
        assert(s.ledger.openLoad(instanceId,scope.load));
        for(const boundary of s.floor.boundaries){
            if(![boundary.a,boundary.b].includes(instanceId)||!s.loaded.has(boundary.a)||!s.loaded.has(boundary.b))continue;
            for(const door of boundary.doors){
                if(s.doors.has(door.id))continue;
                const owners=door.actors.map(a=>s.loaded.get(a.owner));
                s.doors.set(door.id,owners);
                this.send('pair',{door,owners,opened:s.state.get(door.id)===true});
            }
        }
        for(const point of [m.portal,...m.exits].filter(Boolean)){
            const due=s.start+(point.opensAfterSeconds??0);
            const gate={point,due,scope,open:this.now>=due};
            s.gates.set(point.id,gate);
            this.send(point.color?'pedestal':'stair',{point,due,scope,open:gate.open});
        }
        return scope;
    }
    current(scope){
        const s=this.active;
        return !!s && !this.committed && this.same(scope,s.ticket) && !!scope.load &&
            scope.load===s.loaded.get(scope.instanceId)?.load;
    }
    generation(scope,operation,details){
        if(!GENERATION_OPERATIONS.has(operation))throw new RangeError('Unknown generation operation');
        if(!this.current(scope)){
            if(operation==='abort')return false;
            return operation==='request'?{action:'reject',status:'stale-load'}:{status:'stale-load'};
        }
        return this.active.ledger[operation]({...details,instanceId:scope.instanceId,generation:scope.load});
    }
    generationReport(){
        const floors=Object.fromEntries(Object.keys(this.plan.floors)
            .map(name=>[name,this.#ledgers.get(name)?.snapshot()??null]));
        return {matchId:this.matchId,round:this.round,planHash:this.plan.sha256,floors};
    }
    #closeGenerationLoads(scene){
        for(const scope of scene?.loaded.values()??[])scene.ledger.closeLoad(scope.instanceId,scope.load);
    }
    doorChanged(id,owners,opened){
        const linked=this.active?.doors.get(id);
        if(!linked||typeof opened!=='boolean'||owners?.length!==2||
            !owners.every((scope,i)=>this.current(scope)&&scope.load===linked[i].load))return false;
        this.active.state.set(id,opened);
        return true;
    }
    moduleEnded(scope){
        if(!this.current(scope))return false;
        const s=this.active;
        scope=s.loaded.get(scope.instanceId);
        s.ledger.closeLoad(scope.instanceId,scope.load);
        s.loaded.delete(scope.instanceId);
        for(const h of Object.values(scope.handles))s.streams.delete(h);
        for(const [key,gate] of s.gates)if(gate.scope===scope||gate.scope.load===scope.load)s.gates.delete(key);
        for(const b of s.floor.boundaries)if([b.a,b.b].includes(scope.instanceId))for(const d of b.doors)s.doors.delete(d.id);
        return true;
    }
    activate(scope,id){
        if(!this.current(scope)||this.pending||this.extraction||this.retiring.length)return false;
        const s=this.active,gate=s.gates.get(id);
        if(!gate||gate.scope.load!==scope.load||!gate.open)return false;
        if(gate.point.route==='lobby'){
            this.extraction={matchId:this.matchId,characterId:this.player[0],key:this.matchId+'/extract',visit:s.visit};
            this.send('extract',this.extraction);
        }else this.request(gate.point.route);
        return true;
    }
    receipt(message){
        if(!message||!this.extraction)return false;
        const {matchId,characterId,key,accepted,visit}=message;
        if(matchId!==this.matchId||key!==this.extraction.key||characterId!==this.player[0]||
            visit!==this.extraction.visit||typeof accepted!=='boolean')return false;
        if(!accepted){this.extraction=null;return false;}
        this.committed=key;this.extraction=null;
        this.active.range?.close();
        this.#closeGenerationLoads(this.active);
        this.send('settled',{key});
        return true;
    }
    roomKey(){
        return {matchId:this.matchId,characterId:this.player[0],roomVisit:this.active.room.roomVisit};
    }
    interact(ticket,{actor,owner,key,box,width,height}){
        const s=this.active;
        if(this.committed||!s?.room||s.ended||!this.same(ticket,s.ticket)||key!=='F'||!actor||!box||owner!==s.name||
            (s.box && (s.box!==box||s.courier!==actor))||width!==6||height!==5||this.previousBoxes?.has(box))return false;
        s.box=box;s.courier=actor;s.panel=true;
        this.send('room-open',{...this.roomKey(),box,actor,remaining:this.remaining()});
        return true;
    }
    closePanel(ticket){
        if(!this.active?.panel||!this.same(ticket,this.active.ticket))return false;
        this.active.panel=false;
        this.send('room-close',{resetTooltip:true});
        return true;
    }
    abort(reason){
        if(this.committed)return false;
        if(this.active)this.closePanel(this.active.ticket);
        this.active?.range?.close();
        this.#closeGenerationLoads(this.active);
        this.committed='aborted';
        this.pending=null;this.extraction=null;
        this.send('aborted',{reason});
        return true;
    }
    playerHealth(ticket,player,oldHealth,newHealth){
        if(!this.same(ticket,this.active?.ticket)||!player||this.committed||
            !Number.isFinite(oldHealth)||!Number.isFinite(newHealth)||oldHealth<=0||newHealth>0)return false;
        if(!['characterId','pawn','controller','playerState'].every((k,i)=>player[k]===this.player[i]))return false;
        if(!this.abort('player-health-zero'))return false;
        this.send('death',{characterId:this.player[0],oldHealth,newHealth,planHash:this.plan.sha256,
            preserveEntryInventory:true,destination:'lobby'});
        return true;
    }
    remaining(){return this.active?.room?Math.max(0,Math.ceil(this.active.deadline-this.now)):null;}
    advance(){
        const s=this.active;
        if(!this.committed && s?.seal && !this.pending && !this.retiring.length && s.room.target)this.request(s.room.target);
    }
    sealed(ticket,receipt){
        const s=this.active;
        if(this.committed||!this.same(ticket,s?.ticket)||!s?.room||!s.ended||s.seal||receipt?.sealed!==true||
            receipt.aborted||receipt.pendingInventory||
            !Object.entries(this.roomKey()).every(([k,v])=>receipt[k]===v))return false;
        s.seal=immutable({...receipt});
        if(s.box)(this.previousBoxes??=new Set()).add(s.box);
        this.send('sealed',this.roomKey());
        this.advance();return true;
    }
    tick(time,playerPosition){
        assert(Number.isFinite(time)&&time>=this.now,'non-monotonic clock');
        this.now=time;
        const s=this.active;
        if(!s || this.committed)return;
        if(s.room){
            if(!s.ended && time>=s.deadline){
                s.ended=true;
                this.closePanel(s.ticket);
                this.send('room-expired',{...this.roomKey(),deadline:s.deadline,box:s.box});
            }
            return;
        }
        if(playerPosition)s.range.update(time,playerPosition);
        for(const gate of s.gates.values())if(!gate.open && time>=gate.due){
            gate.open=true;this.send('stair-open',{id:gate.point.id,scope:gate.scope});
        }
    }
}
module.exports={DungeonSession,createPlan,immutable,hash};

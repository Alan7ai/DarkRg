'use strict';
const assert = require('node:assert/strict');
const {axes,center,turn}=require('../layout/campaign.cjs');
const XYZ = loc => Array.isArray(loc) && loc.length === 3 && loc.every(Number.isFinite);
const mod = n => (n % 360 + 360) % 360;
function transform({world}, local) {
    assert(XYZ(local));
    const [x,y,z]=local,[a,b,c]=world.location;
    const pair = {0:[x,y],90:[-y,x],180:[-x,-y],270:[y,-x]}[mod(world.yaw)];
    assert(pair,'non-orthogonal module');
    return [a+pair[0],b+pair[1],c+z];
}

// Both HUD surfaces use UE +X north, +Y east. The two asset catalogs
// have different axes for their grid coordinates, but the world does not.
class Spatial {
    constructor(plan) {
        this.plan=plan;
        this.byCell=new Map();
        this.owners=new Map();
        const [w,h]=plan.grid;
        assert(w>0 && h>0 && plan.cellPitch>0);
        this.axes=axes(plan);
        this.size=Math.max(w,h)*plan.cellPitch;
        this.overviewSize=Math.max(w,h)*300;
        this.scale=0.0835;
        this.inset=(this.overviewSize-this.size*this.scale)/2;
        assert(this.inset>=0);
        for(const m of plan.modules){
            assert(!this.owners.has(m.instanceId));
            this.owners.set(m.instanceId,m);
            for(const [x,y] of m.cells){
                assert(Number.isInteger(x)&&Number.isInteger(y)&&x>=0&&x<w&&y>=0&&y<h);
                const key=x+w*y;
                assert(!this.byCell.has(key),'module overlap');
                this.byCell.set(key,m);
            }
        }
        assert.equal(this.byCell.size,w*h);
    }
    center(cell){
        return center(cell,this.plan.grid,this.plan.cellPitch,this.axes.gridYaw);
    }
    cell([x,y]){
        // The UE scan floors world axes before reading the owner. Flooring
        // after a negative rotation assigns an exact seam to the wrong room.
        const {grid:[w,h],cellPitch:p}=this.plan;
        const yaw=this.axes.gridYaw;
        const centered=(v,n)=>Math.floor((v+(n%2)*p/2)/p)+(n%2?0:0.5);
        const offset=turn([centered(x,yaw%180?h:w),centered(y,yaw%180?w:h)],mod(-yaw));
        return [offset[0]+(w-1)/2,offset[1]+(h-1)/2];
    }
    occupant([x,y]){
        if(x<0||y<0||x>=this.plan.grid[0]||y>=this.plan.grid[1])return null;
        return this.byCell.get(x+y*this.plan.grid[0]);
    }
    at(location){
        return XYZ(location)?this.occupant(this.cell(location)):null;
    }
    active(player,actor) {
        if(!XYZ(player)||!XYZ(actor))return true;
        const ac=this.cell(player),bc=this.cell(actor);
        const sameCell=ac[0]===bc[0] && ac[1]===bc[1];
        const room=this.occupant(ac);
        const range=sameCell || (room && room===this.occupant(bc)) ? 1600 : 800;
        return player.reduce((s,v,i)=>s+(v-actor[i])**2,0)<=range**2;
    }
    nearby(player) {
        const m=this.at(player);
        if(!m)return [];
        // Chebyshev radius 1 around every occupied cell. Loaded rooms are
        // deliberately not retired just because the player moves away.
        return this.plan.modules.filter(n=>n.cells.some(([x,y])=>
            m.cells.some(([i,j])=>Math.max(Math.abs(i-x),Math.abs(j-y))<=1)));
    }
    map([x,y],yaw=0) {
        return [this.overviewSize/2+y*this.scale,this.overviewSize/2-x*this.scale,mod(yaw)];
    }
    mini([x,y],[px,py],side=300){
        return [side*(0.5+2*(y-py)/this.size),side*(0.5-2*(x-px)/this.size)];
    }
    unproject([u,v]){
        return [(this.overviewSize/2-v)/this.scale,(u-this.overviewSize/2)/this.scale];
    }
    manifest(){
        const tiles=this.plan.modules.map(m=>{
            const centers=m.cells.map(c=>this.center(c));
            const center=[0,1].map(i=>centers.reduce((a,c)=>a+c[i],0)/centers.length);
            const local=m.size.map(span=>span*this.plan.cellPitch*this.scale);
            return {instanceId:m.instanceId,texture:m.mapImage,center:this.map(center).slice(0,2),
                size: this.axes.gridYaw%180 ? local:local.reverse(),angle:mod(m.world.yaw)};
        });
        const markers=this.plan.modules.flatMap(m=>[m.portal,...m.exits].filter(Boolean))
            .map(x=>({id:x.id,owner:x.instanceId,kind:x.color||x.kind,position:x.location?this.map(x.location).slice(0,2):null}));
        return {width:this.overviewSize,inset:this.inset,scale:this.scale,zoom:2,tiles,markers};
    }
    // Supplements use the owning room's authored coordinate frame.
    navigation(){
        return this.plan.modules.flatMap(m=>this.axes.navigation
            .filter(link=>m.layers.A.endsWith(link.aLayerSuffix))
            .map(link=>({owner:m.instanceId,level:link.level,world:m.world,
                endpoints:link.endpoints.map(p=>transform(m,p)),twoWay:link.twoWay})));
    }
    connections(){
        const key=p=>p.builtIn ? 'opening:'+p.localLocation.join(',') :
            [p.layer,p.actorClass,p.actorNumber,p.exportIndex].join(':');
        const claimed=new Set();
        return this.plan.seams.map(s=>{
            const doors=s.points.map(({markers})=>{
                const actors=['a','b'].map(side=>{
                    const marker=markers[side], owner=s[side], id=owner+'/'+key(marker);
                    assert(!claimed.has(id),'duplicate connector '+id);
                    claimed.add(id);
                    return {id,owner,marker};
                });
                // A paired slot has a single door owner. Both original fillers
                // must be resolved before applying any change to the seam.
                return {id:actors.map(a=>a.id).sort().join('|'),actors,
                    doorOwner:actors.find(a=>!a.marker.builtIn)?.owner??null};
            });
            const walls=['a','b'].flatMap(side=>s.slots[side]
                .filter(m=>!s.points.some(p=>key(p.markers[side])===key(m)))
                .map(marker=>({owner:s[side],marker})));
            return {a:s.a,b:s.b,doors,walls};
        });
    }
}

// The adapter supplies weak identities and compare-and-set functions. Retain
// only changes actually performed here. Foreign changes supersede our token.
class RangeController {
    constructor(spatial){this.spatial=spatial;this.members=new Map();this.next=0;}
    register(id,entry){
        assert(id && !this.members.has(id));
        this.members.set(id,{entry,paused:new Map()});
    }
    end(id){this.members.delete(id);}
    release(id){
        const member=this.members.get(id);
        if(!member)return;
        for(const [name,receipt] of member.paused)member.entry.restore(name,receipt);
        member.paused.clear();
    }
    update(time,player){
        if(time<this.next)return;
        this.next=time+1;
        for(const [id,{entry,paused}] of this.members){
            if(!entry.valid()){this.end(id);continue;}
            if(this.spatial.active(player,entry.position())){this.release(id);continue;}
            for(const name of entry.components()){
                if(paused.has(name))continue;
                const receipt=entry.pause(name);
                if(receipt!==null && receipt!==undefined)paused.set(name,receipt);
            }
        }
    }
    close(){for(const id of this.members.keys())this.release(id);this.members.clear();}
}
module.exports={Spatial,RangeController,transform};

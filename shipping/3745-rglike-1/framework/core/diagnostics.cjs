'use strict';
const assert=require('node:assert/strict');

// Physical observations never share fields with desired values. In particular
// the absence of an observation is not evidence of an empty room.
class RoundDiagnostics {
    #plan;#match;#frames=new Map();#floors=new Map();#visits=new Map();
    constructor(plan,matchKey){
        this.#plan=plan;this.#match=matchKey;
        for(const [floor,p] of Object.entries(plan.floors)){
            this.#floors.set(floor,{
                name:floor,
                planned:{
                    cells:p.grid[0]*p.grid[1],modules:p.modules.length,
                    bosses:p.modules.filter(x=>x.boss).length,
                    ...p.diagnostics.generalPortalCounts,
                    doorPairs:p.boundaries.reduce((sum,b)=>sum+b.doors.length,0),
                    stairs:p.exits.length,grades:Object.fromEntries(Object.entries(p.levels.sources)
                        .map(([name,rule])=>[name,{requested:rule.requested,resolved:rule.resolved}]))
                },
                observed:{red:null,blue:null,doors:null,stairs:null,grades:{},playerReachable:null,
                    groundReachable:null,registryPeak:null,overflow:null,substitutions:null,oldLevelHandles:null}
            });
        }
    }
    attach({matchKey,digest,visit,name}){
        if(matchKey!==this.#match||digest!==this.#plan.sha256||!Number.isSafeInteger(visit)||
           visit<=this.#visits.size||!(this.#floors.has(name)||Object.hasOwn(this.#plan.transits,name)))return false;
        if(this.#visits.size&&visit<=[...this.#visits.keys()].at(-1))return false;
        this.#visits.set(visit,name);
        return true;
    }
    record({matchKey,visit,kind,values}){
        if(matchKey!==this.#match||!this.#visits.size||visit!==[...this.#visits.keys()].at(-1))return false;
        const name=this.#visits.get(visit);
        if(kind==='frame'){
            if(!Number.isFinite(values.ms)||values.ms<=0||!Number.isFinite(values.sinceLanding)||values.sinceLanding<0)return false;
            const key=visit+':'+(values.sinceLanding<10?'first10s':'later');
            if(!this.#frames.has(key))this.#frames.set(key,{n:0,totalMs:0,maxMs:0,over50ms:0});
            const frame=this.#frames.get(key);
            frame.n++;frame.totalMs+=values.ms;
            frame.maxMs=Math.max(frame.maxMs,values.ms);
            if(values.ms>50)frame.over50ms++;
            return true;
        }
        const floor=this.#floors.get(name);
        if(!floor)return false;
        const obs=floor.observed;
        if(kind==='registry'){
            if(!['count','overflow','capacity'].every(k=>Number.isSafeInteger(values[k])&&values[k]>=0)||
                values.count>values.capacity)return false;
            obs.registryPeak=Math.max(obs.registryPeak??0,values.count);
            obs.overflow=Math.max(obs.overflow??0,values.overflow);
        }else if(kind==='grade'){
            if(!Object.hasOwn(floor.planned.grades,values.source)||!Number.isSafeInteger(values.actual)||values.actual<0)return false;
            const grades=obs.grades[values.source]??={};
            grades[values.actual]=(grades[values.actual]??0)+1;
        }else if(kind==='census'){
            const keys=['red','blue','doors','stairs','oldLevelHandles','substitutions'];
            for(const [key,value] of Object.entries(values)){
                if(['playerReachable','groundReachable'].includes(key)){if(typeof value!=='boolean')return false;}
                else if(!keys.includes(key)||!Number.isSafeInteger(value)||value<0)return false;
            }
            Object.assign(obs,values);
        }else return false;
        return true;
    }
    summary(){
        const floors=structuredClone(Object.fromEntries(this.#floors));
        for(const {observed,planned} of Object.values(floors)){
            for(const [key,actual] of Object.entries(observed.grades)){
                assert(Object.hasOwn(planned.grades,key));
                actual.expected=planned.grades[key].resolved;
            }
        }
        return {matchKey:this.#match,planHash:this.#plan.sha256,seed:this.#plan.seed,floors,
            visits:[...this.#visits].map(([id,name])=>({id,name,first10s:structuredClone(this.#frames.get(id+':first10s')??null),
                later:structuredClone(this.#frames.get(id+':later')??null)})),finalReceipt:null};
    }
}
module.exports={RoundDiagnostics};

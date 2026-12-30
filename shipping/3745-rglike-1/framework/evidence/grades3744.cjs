'use strict';
const {createHash}=require('node:crypto');
const {SOURCE_NAMES}=require('../generation/grades.cjs');

// Counts are cumulative per generation. Keep the most recent complete snapshot
// and keep unsampled sources distinct from selectors that actually received 0.
function gradeReport(plan, samples, catalog, detail=false) {
    if(!catalog)return {status:'not-recorded',samples:0,floors:null};
    const digest=createHash('sha256').update(JSON.stringify(catalog.resources??null)).digest('hex');
    if(digest!==catalog.catalogHash)return {status:'invalid-catalog',samples:0,floors:null};
    const matching=samples.map(s=>s.grades).filter(g=>g && g.matchKey===plan.matchKey &&
        g.generation===plan.generation && g.catalog===digest.slice(0,8) && typeof g.observations==='string')
        .map(g=>({base:Buffer.from(g.observations,'base64'),
            inferno:typeof g.infernoObservations==='string'?Buffer.from(g.infernoObservations,'base64'):null}))
        .filter(row=>row.base.length===1552);
    if(!matching.length)return {status:'no-matching-sample',samples:0,floors:null};
    const snapshot=matching.at(-1).base;
    const third=matching.filter(row=>row.inferno?.length===776).at(-1)?.inferno;
    const hasInferno=Object.hasOwn(catalog.resources,'inferno') &&
        (Object.hasOwn(plan.floors??{},'inferno') || plan.order?.includes('inferno') || Boolean(third));
    const floorNames=hasInferno?['ruins','crypt','inferno']:['ruins','crypt'];
    let disputed=false,missing=false;
    const floors={};
    for(const [floorIndex,floor] of floorNames.entries()){
        const observed=(slot)=>{
            const packed=floor==='inferno'?(third?.readUInt32LE(4*slot)??0):
                snapshot.readUInt32LE(4*(194*floorIndex+slot));
            const calls=packed>>>16,value=packed&65535;
            return {calls,actual:calls&&value!==65535?value:null};
        };
        const rules=catalog.resources[floor], policy=catalog.requests?.[floor]??{};
        const sources=Object.fromEntries(SOURCE_NAMES.map(source=>{
            const requested=policy[source]??(!['monster','boss'].includes(source)?policy.loot:undefined)??'highest';
            return [source,{requested,resolved:catalog.settings[floor][source],actual:null,
                selectorCalls:0,fixedCalls:0,mismatches:0}];
        }));
        const details=[];
        for(const [i,rule] of rules.entries()){
            const record=observed(i);
            if(!record.calls)continue;
            const s=sources[rule.source];
            if(!rule.grade)s.fixedCalls+=record.calls;
            else {
                s.selectorCalls+=record.calls;
                if(record.actual!==rule.grade){s.mismatches++;disputed=true;}
                if(record.actual!==null){
                    s.actual??={};
                    s.actual[record.actual]=(s.actual[record.actual]??0)+record.calls;
                }
            }
            if(detail)details.push({...rule,...record});
        }
        const unclassified={actor:observed(192),loot:observed(193)};
        missing ||= !!(unclassified.actor.calls||unclassified.loot.calls) ||
            Object.values(sources).some(s=>!s.selectorCalls);
        floors[floor]={sources,unclassified,...(detail?{resources:details}:{})};
    }
    return {status:disputed?'grade-mismatch':missing?'partial':'observed',samples:matching.length,floors};
}
module.exports={gradeReport};

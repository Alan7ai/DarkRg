'use strict';

// Report only aggregate evidence. Never export character, item or receiver IDs.
function compareVisits(receipts, visits) {
    const a=receipts.get(1), b=receipts.get(2);
    const unknown={status:'not-observed',distinctBoxes:null,separateItems:null};
    if (!a || !b || a.matchId!==b.matchId || visits.length!==2 ||
        visits.some(v=>!v.gridVerified || v.opens<1 || !v.sealed || v.pendingInventory) ||
        [a,b].some(r=>r.aborted || r.grid?.width!==6 || r.grid?.height!==5 ||
            !Array.isArray(r.courier) || !r.courier.length || !Array.isArray(r.carriedIds))) return unknown;
    const keys=['inventoryKey','nativeInventoryKey','receiverKey'];
    if (keys.some(k=>[a,b].some(r=>typeof r[k]!=='string' || !r[k]))) return unknown;
    const distinctBoxes=keys.every(k=>a[k]!==b[k]);
    const first=a.courier.map(row=>row.item?.id), second=b.courier.map(row=>row.item?.id);
    const all=[...first,...second];
    if (all.some(id=>typeof id!=='string' || !id)) return unknown;
    const separateItems=new Set(all).size===all.length &&
        first.every(id=>!a.carriedIds.includes(id)) && all.every(id=>!b.carriedIds.includes(id));
    return {status:distinctBoxes && separateItems?'separate-seals':'conflict',distinctBoxes,separateItems};
}

function downStairContact(rows) {
    const placed=new Set();
    for (const row of rows) {
        if (row.startsWith('CryptDownStairPlaced=')) placed.add(row.slice('CryptDownStairPlaced='.length));
        if (row.startsWith('CryptDownStairTouched=')) {
            const name=row.slice('CryptDownStairTouched='.length);
            if (name.includes(':PersistentLevel.') && placed.has(name)) return true;
        }
    }
    return false;
}

function sceneEvidence(rows) {
    const has=prefix=>rows.some(row=>row.startsWith(prefix));
    const clock=prefix=>Number(rows.find(row=>row.startsWith(prefix+' '))?.split(' ')[1]);
    const elapsed=clock('@room-leave')-clock('@room-arrive');
    const probes=rows.filter(row=>row.startsWith('CryptHallwayProbe='));
    const hallway={samples:probes.length,results:{},pursuitConfirmed:null};
    for (const row of probes) {
        const result=row.match(/\bresult=(missing-brain-or-blackboard|recast-building|missing-foot-projection|agent-no-path|agent-complete-path|agent-invalid-or-partial-path)\b/)?.[1] ??
            (row.includes('monster=no-grounded-pawn-within-1200')?'no-nearby-ground-agent':'unknown');
        hallway.results[result]=(hallway.results[result]??0)+1;
    }
    return {recorded:!!rows.length,cryptArrival:has('@crypt-arrive ')||null,
        firstRoomSeconds:Number.isFinite(elapsed)&&elapsed>=0?Number(elapsed.toFixed(3)):null,
        escapeStairContact:has('CryptStairTouched=')||null,downStairContact:downStairContact(rows)||null,
        redContact:has('CryptRedPortalContact=')||null,secondRoomLanding:has('CryptTransitLanded=')||null,
        secondRoomSeal:has('CryptTransitSealed=')||null,hallway};
}

// UE emits multiple timing slices for one streamed level. Only distinct level
// instances of the exact planned A/D/S asset are evidence of a second load.
function streamEvents(log) {
    const pattern=/^\[(\d{4})\.(\d\d)\.(\d\d)-(\d\d)\.(\d\d)\.(\d\d):(\d{3})\]\[\s*\d+\]LogStreaming: Display: UWorld::AddToWorld: routing Initialize on actors for (\S+)_LevelInstance_(\d+)\s/gm;
    return Array.from(log.matchAll(pattern),([,y,m,d,h,i,s,ms,asset,id])=>({
        time:Date.UTC(+y,m-1,+d,+h,+i,+s,+ms),asset,id}));
}
function layerEvidence(plan,events,start,end) {
    const results={};
    for(const floor of ['ruins','crypt']){
        const layers=new Map();
        for(const m of plan[floor].modules){
            for(const [kind,asset] of Object.entries(m.layers)){
                if(!asset)continue;
                if(layers.has(asset))layers.set(asset,null);
                else layers.set(asset,{owner:m.instanceId,kind,instances:new Set()});
            }
        }
        for(const event of events) if(event.time>=start && event.time<end)
            layers.get(event.asset)?.instances.add(event.id);
        const observed=[...layers.values()].filter(x=>x?.instances.size);
        results[floor]={observedLayers:observed.length,ambiguousAssets:[...layers.values()].filter(x=>!x).length,
            repeatLoads:observed.filter(x=>x.instances.size>1).map(x=>({
                owner:x.owner,layer:x.kind,instances:x.instances.size})),
            interactionStateRestored:null};
    }
    return results;
}

// A verified shipment must be owned by this match and visit, not merely an
// equal number of items somewhere in the account. A claim is distinct from
// the in-game seal, and both are distinct from a committed extraction.
function settlementEvidence(db,matchId) {
    const match=db.prepare('SELECT state FROM matches WHERE id=?').get(matchId);
    if(!match)return {status:'no-matching-round'};
    const settlements=db.prepare('SELECT receipt FROM settlements WHERE match_id=?').all(matchId);
    const tickets=db.prepare('SELECT ticket,native_id,claimed_id FROM express_items WHERE match_id=?').all(matchId);
    const counts={state:match.state,settlements:settlements.length,tickets:tickets.length,
        claimed:tickets.filter(t=>t.claimed_id!=null).length};
    if(match.state!=='extracted')return {...counts,status:settlements.length||tickets.length?'conflict':'no-extraction'};
    if(settlements.length!==1)return {...counts,status:'conflict'};
    const receipt=JSON.parse(settlements[0].receipt);
    if(receipt.matchId!==matchId)return {...counts,status:'conflict'};
    const visits=receipt.courierVisits??[];
    if(!visits.length && !tickets.length)return {...counts,status:'settled-once',visits:[]};
    const rooms=db.prepare('SELECT visit,inventory,sealed_at FROM courier_room_visits WHERE match_id=? ORDER BY visit').all(matchId);
    const relations=db.prepare('SELECT ticket,visit FROM courier_visit_tickets WHERE match_id=?').all(matchId);
    const expected=new Set(), shipped=new Set();
    let valid=visits.length===rooms.length && tickets.length===relations.length;
    const summary=rooms.map(row=>{
        const parcels=JSON.parse(row.inventory).courier;
        const matches=visits.filter(v=>v.roomVisit===row.visit);
        valid &&= row.sealed_at!=null && matches.length===1 && matches[0].sealedAt===row.sealed_at &&
            matches[0].itemCount===parcels.length;
        for(const {item} of parcels){
            const assigned=tickets.filter(t=>t.native_id===item.id &&
                relations.some(rel=>rel.visit===row.visit && rel.ticket===t.ticket));
            valid &&= !!item.id && assigned.length===1 && !expected.has(item.id);
            expected.add(item.id);
            if(assigned.length===1)shipped.add(assigned[0].ticket);
        }
        return {visit:row.visit,sealedSlots:parcels.length};
    });
    valid &&= expected.size===tickets.length && shipped.size===tickets.length;
    return {...counts,status:valid?'settled-once':'conflict',visits:summary};
}
module.exports={compareVisits,downStairContact,sceneEvidence,settlementEvidence,streamEvents,layerEvidence};

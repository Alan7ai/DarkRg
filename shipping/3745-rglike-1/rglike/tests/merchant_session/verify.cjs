'use strict';
// Engine-free test of the station's actual row conversion and handoff code.
// Only local arrays and fake events. No game install, saved account, client or RPC.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {rows} = require('../../shop/offer_rows.cjs');
const {buildDeck,deckEvents} = require('../../core/plan.cjs');
const {encodeSlot} = require('../../../framework/layout/slot.cjs');
const project = path.resolve(__dirname, '../../../../..');
const zig = path.join(project, 'tools/portable/zig-x86_64-windows-0.14.1/zig.exe');
const gear = path.resolve(__dirname, '../../ue_gear');
const src = fs.readFileSync(path.join(gear,'RglShopSession3745.hpp'), 'utf8');
function between(first, last, source=src) {
    const start = source.indexOf(first);
    const end = source.indexOf(last,start + 1);
    assert(start >= 0 && end > start, first);
    return source.slice(start,end);
}
const work = fs.mkdtempDisposableSync(path.join(__dirname,'.verify-'));
try {
    fs.writeFileSync(path.join(work.path,'types.inc'),between('struct SoftPath {','template<class Method>'));
    let body = between('struct Shelf {','} // namespace dnd::rglike::booth');
    // These engine calls have typed substitutes in the fixture. An added
    // native dependency must be reviewed before the isolated test can compile.
    const hooks = ['mockInitItem','mockDestroy','mockDestroy','mockGetOffers','mockPresent','mockRefresh'];
    let n=0;
    body=body.replace(/fn<[^>]+>\(image,0x[0-9a-f]+\)/g,()=>hooks[n++]);
    assert.equal(n,hooks.length);
    assert(!body.includes('fn<'));
    fs.writeFileSync(path.join(work.path,'session.inc'),body);
    const sale=fs.readFileSync(path.join(gear,'MarketSale3745.hpp'),'utf8');
    let engine=between('struct Holding {','// Capture just',sale)
        + '\n#include "market_fixture.hpp"\n'
        + between('template<class Match>', 'struct Holding {',sale)
        + between('static inline __attribute__((always_inline)) Address recipe(', '} // namespace dnd::rglike::booth', sale);
    engine=engine.replace('fn<Address (*)(void*,unsigned char)>(image,0x64b9590)','mockFindInventory');
    for (const name of ['mockRefresh','mockRequest']) engine=engine.replace(/fn<[^>]+>\(image,0x[0-9a-f]+\)/,name);
    assert(!engine.includes('fn<'));
    fs.writeFileSync(path.join(work.path,'trade.inc'),engine);
    const bridge=fs.readFileSync(path.join(gear,'LocalSaveBridge3745.hpp'),'utf8');
    fs.writeFileSync(path.join(work.path,'workspace.inc'),[
        between('struct StageWorkspace {','struct Workspace :',bridge),
        between('template<class State>','template<std::size_t N>',bridge),
        between('static inline __attribute__((always_inline)) void composeSlot(',
                'static inline __attribute__((always_inline)) bool matchesReceipt(',bridge)
    ].join('\n'));
    const start=src.indexOf('namespace dnd::rglike::save_bridge3745 {');
    assert(start>0);
    fs.writeFileSync(path.join(work.path,'dispatch.inc'),src.slice(start));
    // Drive the production request handler from a synthetic deck. The C++
    // fixture compares replies byte for byte with the independent JS codec.
    const identity={matchKey:'1'.repeat(32),generation:2,planDigest:'2'.repeat(64)};
    const plan=buildDeck({seed:'shop-cold-roundtrip',identity});
    fs.writeFileSync(path.join(work.path,'plan.sav'),encodeSlot(deckEvents(plan)));
    const trade=rows().find(r=>r.requiredItemId==='Id_Item_RoundShield_2001');
    assert.equal(trade.requiredAmount,1);
    const wire=[];
    for (const [stage,id,op,result] of [
        [3,9,'open','offer-rows'],[3,10,'close',null],
        [3,11,'open','bound'],[3,12,'close','closed'],[3,13,'open','bound'],[3,14,'close','closed'],
        [6,15,'open','bound'],[6,16,'close','closed'],
        [9,17,'open','bound'],[9,18,'close','closed'],
        [12,19,'open','bound'],[12,20,'close','closed'],
        [12,22,'open','bound'],[12,23,'pick|v2_WB_BagItem_C_17','item|18446744073709551431|Id_Item_RoundShield_2001'],
        [12,24,'quote|18446744073709551431|Id_Item_RoundShield_2001','quote|1|'+trade.itemCount+'|'+trade.uniqueId],
        [12,25,'deal|18446744073709551431|Id_Item_RoundShield_2001|1|'+trade.itemCount+'|'+trade.uniqueId,'sold'],
        [12,26,'deal|18446744073709551431|Id_Item_RoundShield_2001|1|'+trade.itemCount+'|'+trade.uniqueId,'missing'],
        [12,27,'close','closed'],[15,28,'open',null]
    ]) {
        const actor='/Game/Test/TestRoom.TestRoom:PersistentLevel.BP_GoblinSmuggler_C_'+stage;
        const fields=[identity.matchKey,'2',identity.planDigest,String(stage),plan.stages[stage-1].nonce,op,actor,String(id)];
        const request=encodeSlot(['DND3745.RglBooth.Request.1',...fields]);
        const reply=result?encodeSlot(['DND3745.RglBooth.Receipt.1',...fields,result]):Buffer.alloc(0);
        wire.push('{'+[stage,id,request.length,reply.length].join(',')+',{'+request.join(',')+'},{'+reply.join(',')+'}},');
    }
    fs.writeFileSync(path.join(work.path,'wire.inc'),wire.join('\n'));
    const all=rows();
    const buy=all.filter(row=>row.side==='buy'),sell=all.filter(row=>row.side==='sell');
    assert.equal(buy.length,33);
    for (const [i,kind] of ['Divine','Chaos','Exalt','Annul','Fracture'].entries()) {
        const stone=buy.find(row=>row.uniqueId===374510025+i);
        assert(stone);
        assert.deepEqual([stone.itemId,stone.itemCount,stone.requiredItemId,stone.requiredAmount],
            ['Id_Item_Affix'+kind+'Stone',1,'Id_Item_GoldCoins',50]);
    }
    assert.equal(sell.length,2189);
    // Use the actual stage 3 assortment from the failed station visit first.
    // Keep the rest of the catalogue for the exhaustive mixed-shelf sweep.
    const carried=['Id_Item_RoundShield_2001','Id_Item_SleekHidePants_2001','Id_Item_BarbutaHelm_2001'];
    for (const [i, item] of carried.entries()) {
        const p=sell.findIndex(row=>row.requiredItemId===item);
        assert(p>=i, 'Missing or duplicated sale item '+item);
        [sell[i],sell[p]]=[sell[p],sell[i]];
    }
    const gold='Id_Item_GoldCoins';
    const ids=new Map([[gold,1]]);
    function index(key) {
        if (!ids.has(key)) ids.set(key,ids.size + 1);
        return ids.get(key);
    }
    const shapes=require('../../../runtime/lower-floor-3744/backend/config/native-inventory-shapes.v5.json').items;
    const table=[...buy,...sell].map(r=>[r.uniqueId,index(r.itemId),r.itemCount,r.itemRate,r.stock,
        index(r.requiredItemId),r.requiredAmount,shapes['DesignDataItem:'+r.requiredItemId].maxCount]);
    fs.writeFileSync(path.join(work.path,'sell-names.inc'),sell.map(r=>JSON.stringify(r.requiredItemId)+',').join('\n'));
    fs.writeFileSync(path.join(work.path,'catalog.inc'),table.map(row=>'{'+row.join(',')+'},').join('\n'));
    const env={...process.env,ZIG_LOCAL_CACHE_DIR:path.join(work.path,'local'),
        ZIG_GLOBAL_CACHE_DIR:path.join(project,'tools/zig-global-cache')};
    const exe=path.join(work.path,'test.exe');
    execFileSync(zig,['c++','-std=c++17','-Werror','-Wall','-Wextra','-Wno-unused-parameter',
        '-I',work.path,'-I',__dirname,'-I',gear,path.join(__dirname,'test.cpp'),'-o',exe],{env,stdio:'inherit'});
    execFileSync(exe,[],{cwd:work.path,stdio:'inherit'});
} finally {
    const here=path.resolve(work.path);
    assert(path.dirname(here)===path.resolve(__dirname) && path.basename(here).startsWith('.verify-'));
    fs.rmSync(here,{recursive:true,force:true,maxRetries:8,retryDelay:180});
}

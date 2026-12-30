'use strict';
// The rows under test come from the production publisher. Build the expected
// markers separately, using the original instances before binary encoding.
const fs=require('node:fs');
const crypto=require('node:crypto');
const {buildLayout,NATIVE_LAYOUT_3744}=require('../layout/publish.cjs');
const out=['#include "DungeonRuins3744.hpp"','#include <string_view>',
    'static void verifyPublishedPortals(){','using namespace dnd::ruins3744;','unsigned checked=0;'];
for(const i of [1,2]){
    const bytes=Buffer.alloc(64+608+0x9000);
    bytes.writeBigUInt64LE(0x31303533444e444cn);
    bytes.writeBigUInt64LE(3744n,8);
    bytes.writeUInt32LE(bytes.length,16);
    bytes.writeUInt32LE(3053,20);
    bytes.writeBigUInt64LE(BigInt(i),24);
    crypto.createHash('sha256').update('3744-floor-'+i).digest().copy(bytes,48,0,16);
    const {plan,out:layout}=buildLayout(bytes,undefined,NATIVE_LAYOUT_3744);
    if(process.argv[3]){
        const match=bytes.subarray(48,64).toString('hex');
        const colors=plan.ruins.modules.map(r=>r.portal.color==='red'?2:1);
        const seal=require('../layout/slot.cjs').encodeSlot(['DNDSEAL3744.1',match,String(i),'e'.repeat(64),'1']);
        const probe='verifyPlan({'+layout.join(',')+'}, {'+colors.join(',')+'}, u"'+match+'", {'+seal.join(',')+'});\n';
        fs.writeFileSync(process.argv[3],probe,{flag:i===1?'wx':'a'});
    }
    out.push('{','constexpr std::uint8_t payload[]={'+layout.join(',')+'};',
        'RoundKey key={3744,'+i+','+bytes.readBigUInt64LE(48)+'ULL,'+bytes.readBigUInt64LE(56)+'ULL};',
        'Layout layout{};',
        'assert(DndRuins3744ReadLayout(&layout,payload,sizeof(payload),&key));');
    for(const {portal,anchor,rotation} of plan.ruins.modules) {
        const props=portal.color==='red'?'Down':'Escape';
        out.push('{','const PortalSpawner spawner={u'+JSON.stringify(portal.sourcePackage)+',u"BP_GameSpawner_C",',
            'u"/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_FloorPortal",u"Id_Props_FloorPortal",',
            [portal.actorNumber,...anchor,rotation].join(',')+'};',
            'const auto* props=DndRuins3744SelectPortal(&layout,&key,&spawner);',
            'assert(props && std::u16string_view(props->object)==u"Id_Props_PedestalPortalScroll'+props+'");',
            '++checked;}');
    }
    out.push('++key.generation;assert(!DndRuins3744ReadLayout(&layout,payload,sizeof(payload),&key));}');
}
out.push('std::printf("Matched %u published Ruins portal resources\\n",checked);','}');
fs.writeFileSync(process.argv[2],out.join('\n')+'\n',{flag:'wx'});

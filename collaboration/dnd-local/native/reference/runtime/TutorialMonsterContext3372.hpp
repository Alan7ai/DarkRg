#pragma once
#include "TutorialMonsterAll3350.hpp"
//3367-3371: only the DungeonIdTag read in native646A080 needs GameInfo.
// Use the existing same-World typed GS.GameInfo700 when this tutorial World
// has no ServerAccountSubsystem. Keep the original getter for nonnull owners.
// Never construct default data, assign a tag, or alter the rule result.
struct alignas(8) SwordContext3372 {
 RoleU64 calls,status,server,context,world,gameState,gameInfo,dungeonTag,thread,sourceKind,reserved[6];
};
static_assert(sizeof(SwordContext3372)==128,"context receipt ABI");
static_assert(0x1453f000>=TutorialSnapshotsRva3031+sizeof(TutorialSnapshots3031),"inventory disjoint");
static_assert(0x1453f000+sizeof(SwordContext3372)<=SwordTableRva3350,"sword table disjoint");
extern "C" RoleU64 DndSwordGameInfo3372(void* server,void* context,RoleU64 base){
 using Original=RoleU64 (*)(void*);
 if(server)return reinterpret_cast<Original>(base+0x68e3c10)(server);
 // Context RSI is already used by the original caller to resolve its World.
 // If any native scope check fails preserve the original failure, not a fake
 // successful rule result or an invented fallback object.
 if(!SwordThread3350(base))return reinterpret_cast<Original>(base+0x68e3c10)(server);
 auto report=reinterpret_cast<SwordContext3372*>(base+0x1453f000);
 ++report->calls;report->status=1;report->server=reinterpret_cast<RoleU64>(server);
 report->context=reinterpret_cast<RoleU64>(context);
 __asm__ volatile("movq %%gs:0x48, %0":"=r"(report->thread));
 if(!SnapshotLive3031(base,report->context)){report->status=2;return reinterpret_cast<Original>(base+0x68e3c10)(server);}
 RoleU64 world=reinterpret_cast<RoleU64 (*)(void*)>(base+0x63e1d70)(context);report->world=world;
 auto table=SwordTableAt3350(base);
 if(world!=table->world||!SnapshotLive3031(base,world)||!table->count||
    *reinterpret_cast<const RoleU64*>(world+0x1a8)!=table->mode||
    !SwordWeakIdentity3350(base,table->mode,table->modeKey)){report->status=3;return reinterpret_cast<Original>(base+0x68e3c10)(server);}
 RoleU64 gs=*reinterpret_cast<const RoleU64*>(world+0x1b0);report->gameState=gs;
 if(!SnapshotIsA3031(base,gs,0x619e6c0)||reinterpret_cast<RoleU64 (*)(void*)>(base+0x63e1d70)(reinterpret_cast<void*>(gs))!=world){report->status=4;return reinterpret_cast<Original>(base+0x68e3c10)(server);}
 //265 native GS GameInfo offset700;239 native DungeonIdTag offset1C.
 report->gameInfo=gs+0x700;report->dungeonTag=*reinterpret_cast<const RoleU64*>(gs+0x71c);
 report->sourceKind=2;report->status=100;
 return report->gameInfo;
}

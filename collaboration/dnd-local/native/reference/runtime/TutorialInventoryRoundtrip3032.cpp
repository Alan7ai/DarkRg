#include "TutorialInventoryInput2997.cpp"
#include "TutorialInventorySnapshot3031.hpp"

// Same native final Pawn initializer cleanup edge already validated by1837.
// Forward the original cleanup once and snapshot the associated live Pawn.
extern "C" void DndTutorialInventoryPawn3032(void* cleanup,RoleU64 pawn,RoleU64 base){
 using Cleanup=void (*)(void*);reinterpret_cast<Cleanup>(base+0x60b2dc0)(cleanup);
 SnapshotPlayer3031(base,pawn,false);
}
static RoleU64 TutorialCurrentPawn3112(RoleU64,RoleU64);
// This is the actual LocalGameplayMode vtable slot used by native pedestal
// overlap6851D60. The original result and full original handler are preserved.
extern "C" bool DndTutorialInventoryEscape3032(void* localInterface,const RoleString730* account,void* portal,RoleU64 base){
 //3084: distinguish an unhit escape edge from an accepted call whose retained
 // Pawn has already changed lifetime. No notifications or qualification edits.
 struct EscapeTrace {RoleU64 magic,nonce,calls,accepted,interfaceObject,portalObject,accountMatches,pawn,pawnLiveBefore,pawnLiveAfter,componentBefore,componentAfter,finalStatus,completed,candidatePawn,controller,initializationCalls,selectedCurrentPawn;};
 auto state=reinterpret_cast<const TutorialInputState2997*>(base+TutorialInputStateRva2997);
 auto trace=reinterpret_cast<EscapeTrace*>(base+0x1452c800);
 bool observe=state->enable==1&&state->nonce;
 RoleU64 pawn=0;
 if(observe){
  trace->magic=0x3438303358455454ull;trace->nonce=state->nonce;++trace->calls;
  trace->interfaceObject=reinterpret_cast<RoleU64>(localInterface);trace->portalObject=reinterpret_cast<RoleU64>(portal);
  RoleString730 selected{state->selected.values[0],int(state->selected.lengths[0]),65};
  trace->accountMatches=account&&RoleEqual730(*account,selected);
  auto snapshots=reinterpret_cast<const TutorialSnapshots3031*>(base+TutorialSnapshotsRva3031);
  pawn=TutorialCurrentPawn3112(base,reinterpret_cast<RoleU64>(localInterface)-0x678);trace->selectedCurrentPawn=pawn!=0;trace->pawn=pawn;trace->pawnLiveBefore=SnapshotLive3031(base,pawn);
  trace->componentBefore=trace->pawnLiveBefore?*reinterpret_cast<const RoleU64*>(pawn+0xae0):0;
 }
 using Accepted=bool (*)(void*,const RoleString730*,void*);
 bool accepted=reinterpret_cast<Accepted>(base+0x66aa000)(localInterface,account,portal);
 if(observe){trace->accepted=accepted;trace->pawnLiveAfter=SnapshotLive3031(base,pawn);trace->componentAfter=trace->pawnLiveAfter?*reinterpret_cast<const RoleU64*>(pawn+0xae0):0;}
 if(accepted){
  auto state=reinterpret_cast<const TutorialInputState2997*>(base+TutorialInputStateRva2997);
  RoleString730 selected{state->selected.values[0],int(state->selected.lengths[0]),65};
  if(state->enable==1&&account&&RoleEqual730(*account,selected)){
   auto snapshots=reinterpret_cast<const TutorialSnapshots3031*>(base+TutorialSnapshotsRva3031);
   SnapshotPlayer3031(base,pawn,true,reinterpret_cast<RoleU64>(localInterface)-0x678);
  }
 }
 if(observe){auto snapshots=reinterpret_cast<const TutorialSnapshots3031*>(base+TutorialSnapshotsRva3031);trace->finalStatus=snapshots->final.status;++trace->completed;}
 return accepted;
}

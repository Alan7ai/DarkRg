#define DndTutorialInitialize3048 DndTutorialInitialize3048Baseline3622
#include "../runtime/TutorialMonsterCandidate3622.cpp"
#undef DndTutorialInitialize3048
// Diagnostic record uses verified independent RW tail RVA 0x14561000.
// The standalone 3652 package preserves original 3622 artifacts.
struct TwoModuleObservation3652 {RoleU64 enable,nonce,calls,status,world,gs,gsClass;unsigned generation,slots,modules,nativeLevels;};
extern "C" void DndTwoModuleObserve3652(RoleU64 base,RoleU64 pawn,TwoModuleObservation3652* out){
 if(!out || out->enable!=1 || !out->nonce)return;
 ++out->calls;out->status=1;
 if(!SnapshotLive3031(base,pawn))return;
 auto world=reinterpret_cast<RoleU64 (*)(void*)>(base+0x63e1d70)(reinterpret_cast<void*>(pawn));
 if(!SnapshotLive3031(base,world))return;
 out->world=world;auto gs=*reinterpret_cast<const RoleU64*>(world+0x1b0);
 if(!SnapshotLive3031(base,gs))return;
 out->gs=gs;out->gsClass=*reinterpret_cast<const RoleU64*>(gs+0x10);
 // Class compatibility is not established: fail closed before reading dungeon
 // GS-specific layout offsets. Observation permits a later typed contract.
 out->status=2;
}
// The native player initializer vtable receiver is the Pawn.
extern "C" RoleU64 DndTutorialInitialize3048(void* pawn,const void* input,RoleU64 base){
 const auto result=DndTutorialInitialize3048Baseline3622(pawn,input,base);
 DndTwoModuleObserve3652(base,reinterpret_cast<RoleU64>(pawn),reinterpret_cast<TwoModuleObservation3652*>(base+0x14561000));
 return result;
}

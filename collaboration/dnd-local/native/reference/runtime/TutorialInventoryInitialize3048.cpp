#include "TutorialInventoryNativeInit3044.cpp"
//3048: current player vtableBF14428+A70=BF14E98 points to6805E30.
//Wrap that exact initializer, not one conditional cleanup within its body.
//Original receiver/argument/result are retained; snapshot only after it returns.
extern "C" RoleU64 DndTutorialInitialize3048(void* pawn,const void* input,RoleU64 base){
 using Initialize=RoleU64 (*)(void*,const void*);
 auto result=reinterpret_cast<Initialize>(base+0x6805e30)(pawn,input);
 SnapshotPlayer3031(base,reinterpret_cast<RoleU64>(pawn),false);
 return result;
}

#ifdef DND_TUTORIAL_REPEAT_ROUNDS
// Only the original producer on the game thread can cross this boundary.
// A new published match must follow a complete accepted native snapshot.
static bool ResetTutorialRound3120(RoleU64 base,TutorialInputState2997* state){
 auto snapshots=reinterpret_cast<TutorialSnapshots3031*>(base+TutorialSnapshotsRva3031);
 if(snapshots->nonce!=state->nonce||snapshots->final.status!=100||
    !snapshots->final.sequence||(snapshots->final.sequence&1))return false;
 auto clear=[](void* region,unsigned size){
  auto bytes=static_cast<volatile unsigned char*>(region);
  for(unsigned i=0;i<size;++i)bytes[i]=0;
 };
 clear(snapshots,sizeof(*snapshots));
 clear(reinterpret_cast<void*>(base+TutorialInitRva3044),sizeof(TutorialInit3044));
 clear(reinterpret_cast<void*>(base+0x1452c800),144);
 clear(reinterpret_cast<void*>(base+0x1452c900),64);
 state->attempts=0;
 state->status=0;
 state->nativeSetterCompleted=0;
 state->appliedItemCount=0;
 return true;
}
#endif

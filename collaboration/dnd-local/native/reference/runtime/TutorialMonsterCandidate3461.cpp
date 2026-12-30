// Opt-in async resource completion repair for ordinary native Mummy only.
#include "TutorialMonsterCandidate3432.cpp"
struct alignas(8) MummyAsync3461 {
 RoleU64 calls,wrongThread,status,actor,resource,round,behaviorBefore,behaviorAfter;
 RoleU64 phaseBefore,phaseAfter,behaviorCalls,phaseCalls,specsAfter,thread,world,reserved;
};
static constexpr RoleU64 MummyAsyncRva3461=0x14560800;
static_assert(sizeof(MummyAsync3461)==128,"bounded async receipt");
static_assert(SwordTableRva3350+sizeof(SwordTable3350)<=MummyAsyncRva3461,"async receipt disjoint from per-instance table");
static_assert(MummyAsyncRva3461+sizeof(MummyAsync3461)<=0x14561000,"within existing data section");
extern "C" void DndMummyBehaviorLoaded3461(void* ownerSlot,void* loaded,RoleU64 base){
 // 3460: native lambda thunk67940B0 adds20 then jumps678AD10. Preserve setter.
 reinterpret_cast<void (*)(void*,void*)>(base+0x678ad10)(ownerSlot,loaded);
 auto receipt=reinterpret_cast<MummyAsync3461*>(base+MummyAsyncRva3461);
 __atomic_fetch_add(&receipt->calls,1ull,__ATOMIC_RELAXED);
 if(!SwordThread3350(base)){__atomic_fetch_add(&receipt->wrongThread,1ull,__ATOMIC_RELAXED);return;}
 auto table=SwordTableAt3350(base);
 if(!ownerSlot||!table->world||!SwordWeakIdentity3350(base,table->mode,table->modeKey))return;
 RoleU64 a=*reinterpret_cast<const RoleU64*>(ownerSlot);
 SwordEntry3350* entry=nullptr;
 for(unsigned i=0;i<table->count&&i<256;++i){auto row=&table->entries[i];if(row->init.actor==a&&SwordWeakIdentity3350(base,a,row->actorKey)){entry=row;break;}}
 if(!entry||entry->world!=table->world||entry->mode!=table->mode||entry->modeKey!=table->modeKey)return;
 unsigned family=0;
 if(!TutorialMonsterFamily3183(base,*reinterpret_cast<const RoleU64*>(a+0x10),&family))return;
#ifndef DND_TUTORIAL_BATH_ASYNC
 if(family!=4)return;
#endif
 RoleU64 world=reinterpret_cast<RoleU64 (*)(void*)>(base+0x63e1d70)(reinterpret_cast<void*>(a));
 if(world!=table->world||!SnapshotLive3031(base,world)||*reinterpret_cast<const RoleU64*>(world+0x1a8)!=table->mode)return;
 receipt->status=1;receipt->actor=a;receipt->resource=reinterpret_cast<RoleU64>(loaded);receipt->round=table->round;receipt->world=world;
 __asm__ volatile("movq %%gs:0x48, %0":"=r"(receipt->thread));
 receipt->behaviorBefore=entry->behavior.status;receipt->phaseBefore=entry->phase.status;
 if(entry->behavior.called)return; // Never grant/init twice after a successful dispatch.
 if(*reinterpret_cast<const RoleU64*>(a+0xd88)!=reinterpret_cast<RoleU64>(loaded)||!SnapshotIsA3031(base,reinterpret_cast<RoleU64>(loaded),0x620d1e0)){receipt->status=2;return;}
 if(entry->behavior.status!=0&&entry->behavior.status!=3&&entry->behavior.status!=4){receipt->status=3;return;}
 SwordBehavior3296 freshBehavior{};SwordCopy3350(&entry->behavior,&freshBehavior,sizeof(freshBehavior));
 SwordBehaviorComplete3350(base,a,&entry->init,&entry->behavior);
 receipt->behaviorAfter=entry->behavior.status;receipt->behaviorCalls=entry->behavior.called;receipt->specsAfter=entry->behavior.specsAfter;
 if(entry->behavior.status!=100||entry->behavior.called!=1){receipt->status=4;return;}
 // Data may complete after the real DungeonPlay multicast. No synthetic event.
 RoleU64 gs=*reinterpret_cast<const RoleU64*>(world+0x1b0);
 if(!SnapshotIsA3031(base,gs,0x619e6c0)||*reinterpret_cast<const unsigned char*>(gs+0x378)!=10||*reinterpret_cast<const unsigned char*>(gs+0x398)!=10){receipt->status=5;return;}
 if(((*reinterpret_cast<const unsigned char*>(a+0x5d))&0x18)!=0x10){receipt->status=6;return;}
 // Only the prior missing-readiness failure is retryable; retain other errors.
 if(entry->phase.status==9&&!entry->phase.called){SwordPhase3320 freshPhase{};SwordCopy3350(&entry->phase,&freshPhase,sizeof(freshPhase));}
 if(!entry->phase.status)SwordPhaseComplete3350(base,entry,gs,world,0,table->round);
 receipt->phaseAfter=entry->phase.status;receipt->phaseCalls=entry->phase.called;receipt->status=100;
}

// Opt-in candidate only. The deployed 3408 candidate remains unchanged.
#include "TutorialMonsterCandidate3408.cpp"

// Reuse the previously verified native factory completion boundary (3253/3320).
// Catch up only registered actors in their actual already-applied DungeonPlay.
extern "C" RoleU64 DndMonsterLateFactory3420(void* spawner,void* actor,RoleU64 base){
 RoleU64 result=reinterpret_cast<RoleU64 (*)(void*,void*)>(base+0x6669850)(spawner,actor);
 if(!SwordThread3350(base))return result;
 auto table=SwordTableAt3350(base);
 RoleU64 a=reinterpret_cast<RoleU64>(actor);
 // Registry-first checks precede all retained actor/mode pointer reads.
 if(!table->world||!SwordWeakIdentity3350(base,table->mode,table->modeKey))return result;
 SwordEntry3350* entry=nullptr;
 for(unsigned i=0;i<table->count&&i<256;++i){
  auto candidate=&table->entries[i];
  if(candidate->init.actor==a&&SwordWeakIdentity3350(base,a,candidate->actorKey)){entry=candidate;break;}
 }
 if(!entry||entry->phase.status||entry->world!=table->world||entry->mode!=table->mode||entry->modeKey!=table->modeKey)return result;
 RoleU64 world=reinterpret_cast<RoleU64 (*)(void*)>(base+0x63e1d70)(actor);
 if(world!=table->world||!SnapshotLive3031(base,world)||*reinterpret_cast<const RoleU64*>(world+0x1a8)!=table->mode)return result;
 RoleU64 gs=*reinterpret_cast<const RoleU64*>(world+0x1b0);
 if(!SnapshotIsA3031(base,gs,0x619e6c0)||*reinterpret_cast<const unsigned char*>(gs+0x378)!=10||*reinterpret_cast<const unsigned char*>(gs+0x398)!=10)return result;
 // Leave the record retryable when the factory has not yet completed readiness.
 if(((*reinterpret_cast<const unsigned char*>(a+0x5d))&0x18)!=0x10||!entry->behavior.called||entry->behavior.status!=100)return result;
 RoleU64 asc=*reinterpret_cast<const RoleU64*>(a+0x780);
 if(!SnapshotLive3031(base,asc)||*reinterpret_cast<const RoleU64*>(asc+0xa8)!=a||!*reinterpret_cast<const unsigned char*>(a+0xc78)||*reinterpret_cast<const unsigned char*>(asc+0x12c8)!=1)return result;
 if(!*reinterpret_cast<const unsigned char*>(a+0xe08)&&!SwordOnlyDungeonPending3320(base,a))return result;
 SwordPhaseComplete3350(base,entry,gs,world,result,table->round);
 return result;
}

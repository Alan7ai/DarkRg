#pragma once
#include "TutorialMonsterClass3246.hpp"
#include "SwordWeakIdentity3350.hpp"

// Per-actor adaptation of the actual3340 successful flow. Native configured
// classes, data, original init calls and original phase multicast are retained.
// Only self-owned receipt storage is reset on World change. No actor is read
// across events until the saved native weak identity passes the registry first.
struct alignas(8) SwordBehavior3296 {
 RoleU64 status,actor,resource,tree,asc,called,thread;
 RoleU64 specsBefore,specsAfter,finishBefore,finishAfter;
 RoleU64 dispatchedBefore,dispatchedAfter,pendingBefore,pendingAfter,reserved;
};
static_assert(sizeof(SwordBehavior3296)==128,"bounded behavior completion record");
static constexpr RoleU64 SwordBehaviorRva3296=0x1452cc40;
static_assert(SwordBehaviorRva3296>=0x1452cc40 && SwordBehaviorRva3296+sizeof(SwordBehavior3296)<=0x1452d000,"trace buffers disjoint");

static bool SwordClassName3296(RoleU64 base,RoleU64 object,const char* expected){
 if(!SnapshotLive3031(base,object))return false;
 RoleU64 cls=*reinterpret_cast<const RoleU64*>(object+0x10);
 if(!SnapshotLive3031(base,cls))return false;
 RoleU64 raw=*reinterpret_cast<const RoleU64*>(cls+0x18);
 unsigned id=static_cast<unsigned>(raw),block=id>>16;
 if(block>8191 || (raw>>32))return false;
 RoleU64 storage=*reinterpret_cast<const RoleU64*>(base+0xe164390+8ull*block);
 if(!storage)return false;
 RoleU64 entry=storage+2ull*(id&65535);
 unsigned header=*reinterpret_cast<const unsigned short*>(entry),length=header>>6;
 if((header&1)||!length||length>128)return false;
 auto text=reinterpret_cast<const char*>(entry+2);
 for(unsigned i=0;i<length;++i)if(!expected[i]||text[i]!=expected[i])return false;
 return expected[length]==0;
}

// This is a read of this task's bounded live hash chains, not a mutation.
// Layout and FString semantics:3261,3263-3266; same layout used by3146 reader.
static bool SwordBehaviorPending3296(RoleU64 actor,unsigned* pending){
 RoleU64 task=actor+0xc10,slots=*reinterpret_cast<const RoleU64*>(task+8);
 int count=*reinterpret_cast<const int*>(task+0x10),free=*reinterpret_cast<const int*>(task+0x3c);
 int hashes=*reinterpret_cast<const int*>(task+0x50);
 if(count<0||count>8||free<0||free>count||hashes<1||hashes>16||(hashes&(hashes-1)))return false;
 *pending=static_cast<unsigned>(count-free);
 if(!*pending||!slots)return false;
 RoleU64 buckets=*reinterpret_cast<const RoleU64*>(task+0x48);
 if(!buckets){if(hashes!=1)return false;buckets=task+0x40;}
 static constexpr unsigned short name[]={ 'S','t','e','p','_','M','o','n','s','t','e','r','B','e','h','a','v','i','o','r','D','a','t','a',0 };
 unsigned seen=0,live=0;bool found=false;
 for(int bucket=0;bucket<hashes;++bucket){
  int index=reinterpret_cast<const int*>(buckets)[bucket];
  while(index!=-1){
   if(index<0||index>=count||(seen&(1u<<index)))return false;
   seen|=1u<<index;++live;
   RoleU64 element=slots+24ull*static_cast<unsigned>(index);
   if(*reinterpret_cast<const int*>(element+20)!=bucket)return false;
   int length=*reinterpret_cast<const int*>(element+8),capacity=*reinterpret_cast<const int*>(element+12);
   auto text=*reinterpret_cast<const unsigned short* const*>(element);
   if(!text||length<2||length>64||capacity<length)return false;
   if(length==25){bool match=true;for(unsigned i=0;i<25;++i)if(text[i]!=name[i])match=false;found|=match;}
   index=*reinterpret_cast<const int*>(element+16);
  }
 }
 return live==*pending&&found;
}

struct alignas(8) SwordPhase3320 {
 RoleU64 status,actor,world,gameState,controller,asc,called,thread;
 RoleU64 state,applied,beginPlayFlags,pendingBefore,specsBefore,finishBefore,dispatchedBefore;
 RoleU64 specsAfter,finishAfter,dispatchedAfter,pendingAfter,round;
 RoleU64 mode,modeWorld,originalReturn,reserved,targetQuery[2];
};
static_assert(sizeof(SwordPhase3320)==208,"bounded applied-phase receipt");
static_assert(0x1452cd00+sizeof(SwordPhase3320)<=0x1452d000,"phase record disjoint from inventory");

static bool SwordOnlyDungeonPending3320(RoleU64 base,RoleU64 actor){
 RoleU64 task=actor+0xda0;
 int count=*reinterpret_cast<const int*>(task+0x10),free=*reinterpret_cast<const int*>(task+0x3c);
 int hashes=*reinterpret_cast<const int*>(task+0x50);
 if(count<1||count>8||free!=count-1||hashes<1||hashes>16||(hashes&(hashes-1)))return false;
 RoleU64 slots=*reinterpret_cast<const RoleU64*>(task+8),buckets=*reinterpret_cast<const RoleU64*>(task+0x48);
 if(!slots)return false;
 if(!buckets){if(hashes!=1)return false;buckets=task+0x40;}
 bool found=false;
 for(int bucket=0;bucket<hashes;++bucket){
  int index=reinterpret_cast<const int*>(buckets)[bucket];if(index==-1)continue;
  if(found||index<0||index>=count)return false;
  RoleU64 element=slots+24ull*static_cast<unsigned>(index);
  if(*reinterpret_cast<const int*>(element+16)!=-1||*reinterpret_cast<const int*>(element+20)!=bucket||
     *reinterpret_cast<const int*>(element+8)!=17||*reinterpret_cast<const int*>(element+12)<17)return false;
  auto text=*reinterpret_cast<const unsigned short* const*>(element);
  auto expected=reinterpret_cast<const unsigned short*>(base+0xc18b690);
  if(!text)return false;
  for(unsigned i=0;i<17;++i)if(text[i]!=expected[i])return false;
  found=true;
 }
 return found;
}


struct alignas(8) SwordEntry3350 {
 SwordNativeInit3194 init;
 SwordBehavior3296 behavior;
 SwordPhase3320 phase;
 RoleU64 actorKey,world,mode,modeKey,padding[2];
};
struct alignas(8) SwordTable3350 {
 RoleU64 world,mode,modeKey,round,count,overflow,events,invalidated;
 RoleU64 reserved[8];
 SwordEntry3350 entries[256];
};
static_assert(sizeof(SwordEntry3350)==512,"per-actor independent receipts");
static_assert(__builtin_offsetof(SwordTable3350,entries)==128,"reader table ABI");
static constexpr RoleU64 SwordTableRva3350=0x14540000;
static_assert(SwordTableRva3350>0x1452d000+sizeof(TutorialSnapshots3031),"inventory disjoint");
static_assert(SwordTableRva3350+sizeof(SwordTable3350)<0x14561000,"reserved RW bounds");
static void SwordCopy3350(void* destination,const void* source,unsigned bytes){
 auto out=reinterpret_cast<volatile RoleU64*>(destination);auto in=reinterpret_cast<const RoleU64*>(source);
 for(unsigned i=0;i<bytes/8;++i)out[i]=in[i];
}
static SwordTable3350* SwordTableAt3350(RoleU64 base){return reinterpret_cast<SwordTable3350*>(base+SwordTableRva3350);}
static bool SwordThread3350(RoleU64 base){
 auto state=reinterpret_cast<const TutorialInputState2997*>(base+TutorialInputStateRva2997);
 return state->enable==1&&state->nonce&&*reinterpret_cast<const unsigned char*>(base+0xe1595dc)&&reinterpret_cast<bool (*)()>(base+0x1562d30)();
}
static RoleU64 SwordKey3350(RoleU64 base,RoleU64 object){
 unsigned serial=0;if(!SnapshotLive3031(base,object,&serial))return 0;
 return (RoleU64(serial)<<32)|*reinterpret_cast<const unsigned*>(object+0xc);
}
static void SwordBehaviorComplete3350(RoleU64 base,RoleU64 a,const SwordNativeInit3194* selected,SwordBehavior3296* report){
 if(report->status)return;
 report->status=1;report->actor=a;
 __asm__ volatile("movq %%gs:0x48, %0":"=r"(report->thread));
 if(*reinterpret_cast<const RoleU64*>(a+0x10)!=selected->cls||*reinterpret_cast<const unsigned char*>(a+0x168)!=3){report->status=2;return;}
 RoleU64 resource=*reinterpret_cast<const RoleU64*>(a+0xd88);
 report->resource=resource;
 if(!SnapshotIsA3031(base,resource,0x620d1e0)){report->status=3;return;}
 RoleU64 tree=*reinterpret_cast<const RoleU64*>(resource+0x70);
 report->tree=tree;
 if(!SwordClassName3296(base,tree,"BehaviorTree")){report->status=4;return;}
 RoleU64 asc=*reinterpret_cast<const RoleU64*>(a+0x780);
 report->asc=asc;
 if(!SnapshotLive3031(base,asc)||*reinterpret_cast<const RoleU64*>(asc+0xa8)!=a){report->status=5;return;}
 report->specsBefore=*reinterpret_cast<const unsigned*>(asc+0x528);
 report->finishBefore=*reinterpret_cast<const unsigned char*>(asc+0x12c8);
 report->specsAfter=report->specsBefore;report->finishAfter=report->finishBefore;
 report->dispatchedBefore=*reinterpret_cast<const unsigned char*>(a+0xc78);
 report->dispatchedAfter=report->dispatchedBefore;
 if(report->specsBefore||report->finishBefore||report->dispatchedBefore){report->status=6;return;}
 unsigned pending=0;
 if(!SwordBehaviorPending3296(a,&pending)){report->status=7;return;}
 report->pendingBefore=pending;
 RoleU64 closure=*reinterpret_cast<const RoleU64*>(a+0xc68);
 if(*reinterpret_cast<const int*>(a+0xc70)<=0||!closure||
    *reinterpret_cast<const RoleU64*>(closure)!=base+0xc18c110||
    *reinterpret_cast<const RoleU64*>(closure+0x20)!=a){report->status=8;return;}
 struct String {void* data;int length,capacity;} step{};
 using Construct=void (*)(String*,const void*);
 reinterpret_cast<Construct>(base+0x14e7280)(&step,reinterpret_cast<const void*>(base+0xc18b658));
 if(!step.data||step.length!=25){if(step.data)reinterpret_cast<void (*)(void*)>(base+0x1559a70)(step.data);report->status=9;return;}
 report->called=1;
 reinterpret_cast<void (*)(void*,const String*)>(base+0x63ece90)(reinterpret_cast<void*>(a+0xc10),&step);
 reinterpret_cast<void (*)(void*)>(base+0x1559a70)(step.data);
 report->specsAfter=*reinterpret_cast<const unsigned*>(asc+0x528);
 report->finishAfter=*reinterpret_cast<const unsigned char*>(asc+0x12c8);
 report->dispatchedAfter=*reinterpret_cast<const unsigned char*>(a+0xc78);
 report->pendingAfter=*reinterpret_cast<const int*>(a+0xc20)-*reinterpret_cast<const int*>(a+0xc4c);
 report->status=100;
}

static void SwordPhaseComplete3350(RoleU64 base,SwordEntry3350* entry,RoleU64 gameState,RoleU64 world,RoleU64 result,RoleU64 roundNumber){
 auto r=&entry->phase;const auto selected=&entry->init;RoleU64 a=selected->actor;
 if(r->status)return;
 // This helper is entered only after registry-first actor/mode identity and
 // current World ownership have passed. State/Applied10 comes from native GS.
 r->actor=a;r->round=roundNumber;r->mode=entry->mode;r->modeWorld=world;
 r->world=world;r->gameState=gameState;r->originalReturn=result;
 ++r->reserved;r->state=10;r->applied=10;
 r->status=1;
 __asm__ volatile("movq %%gs:0x48, %0":"=r"(r->thread));
 if(*reinterpret_cast<const RoleU64*>(a+0x10)!=selected->cls||*reinterpret_cast<const unsigned char*>(a+0x168)!=3){r->status=2;return;}
 r->beginPlayFlags=*reinterpret_cast<const unsigned char*>(a+0x5d);
 if((r->beginPlayFlags&0x18)!=0x10){r->status=6;return;}
 RoleU64 controller=*reinterpret_cast<const RoleU64*>(a+0x2d8);r->controller=controller;
 if(!SnapshotLive3031(base,controller)||*reinterpret_cast<const RoleU64*>(controller+0x2e8)!=a){r->status=7;return;}
 RoleU64 asc=*reinterpret_cast<const RoleU64*>(a+0x780);r->asc=asc;
 if(!SnapshotLive3031(base,asc)||*reinterpret_cast<const RoleU64*>(asc+0xa8)!=a){r->status=8;return;}
 r->specsBefore=*reinterpret_cast<const unsigned*>(asc+0x528);r->finishBefore=*reinterpret_cast<const unsigned char*>(asc+0x12c8);
 r->specsAfter=r->specsBefore;r->finishAfter=r->finishBefore;
 r->dispatchedBefore=*reinterpret_cast<const unsigned char*>(a+0xe08);r->dispatchedAfter=r->dispatchedBefore;
 if(!*reinterpret_cast<const unsigned char*>(a+0xc78)||!r->specsBefore||r->specsBefore>256||r->finishBefore!=1){r->status=9;return;}
 if(r->dispatchedBefore){r->status=10;return;}
 if(!SwordOnlyDungeonPending3320(base,a)){r->status=11;return;}
 r->pendingBefore=1;
 RoleU64 closure=*reinterpret_cast<const RoleU64*>(a+0xdf8);
 if(!closure||*reinterpret_cast<const int*>(a+0xe00)<=0||*reinterpret_cast<const RoleU64*>(closure)!=base+0xc18c168||
    *reinterpret_cast<const RoleU64*>(closure+0x20)!=a){r->status=12;return;}
 r->targetQuery[0]=*reinterpret_cast<const RoleU64*>(a+0xd38);r->targetQuery[1]=*reinterpret_cast<const RoleU64*>(a+0xd40);
 struct String {void* data;int length,capacity;} step{};
 reinterpret_cast<void (*)(String*,const void*)>(base+0x14e7280)(&step,reinterpret_cast<const void*>(base+0xc18b690));
 if(!step.data||step.length!=17){if(step.data)reinterpret_cast<void (*)(void*)>(base+0x1559a70)(step.data);r->status=13;return;}
 r->called=1;
 reinterpret_cast<void (*)(void*,const String*)>(base+0x63ece90)(reinterpret_cast<void*>(a+0xda0),&step);
 reinterpret_cast<void (*)(void*)>(base+0x1559a70)(step.data);
 r->specsAfter=*reinterpret_cast<const unsigned*>(asc+0x528);r->finishAfter=*reinterpret_cast<const unsigned char*>(asc+0x12c8);
 r->dispatchedAfter=*reinterpret_cast<const unsigned char*>(a+0xe08);
 r->pendingAfter=*reinterpret_cast<const int*>(a+0xdb0)-*reinterpret_cast<const int*>(a+0xddc);
 r->status=100;

}
#ifdef DND_LOCAL_CONFIGURED_SPAWN_CLASSES
extern "C" bool DungeonConfiguredSpawnFamily3727(RoleU64 base,RoleU64 cls,unsigned* family);
#endif
extern "C" void* DndSwordSelect3350(void* mode,void** output,RoleU64 configuredClass,RoleU64 base){
 auto result=reinterpret_cast<void* (*)(void*,void**)>(base+0x66a8d50)(mode,output);
 unsigned family=0;
#ifdef DND_LOCAL_CONFIGURED_SPAWN_CLASSES
 if(!output||!SwordThread3350(base)||!DungeonConfiguredSpawnFamily3727(base,configuredClass,&family))return result;
#else
 if(!output||!SwordThread3350(base)||!TutorialMonsterFamily3183(base,configuredClass,&family))return result;
#endif
#ifdef DND_TUTORIAL_NATIVE_GUARDMAN
 #ifdef DND_TUTORIAL_NATIVE_MIMIC
 #if defined(DND_TUTORIAL_NATIVE_COMPAT_BATCH)
 #ifndef DND_TUTORIAL_NATIVE_BATH
 if(family>6)return result;
 #endif
 #elif defined(DND_TUTORIAL_NATIVE_FOOTMAN_COMMON)
 if(family>4)return result;
 #else
 if(family>3)return result;
 #endif
 #elif defined(DND_TUTORIAL_NATIVE_LIVING_ARMOR)
 if(family!=0 && family!=1 && family!=2)return result;
 #else
 if(family!=0 && family!=1)return result;
 #endif
#else
 if(family!=1)return result;
#endif
 RoleU64 m=reinterpret_cast<RoleU64>(mode);
 if(!SnapshotIsA3031(base,m,0x629af00))return result;
 RoleU64 world=reinterpret_cast<RoleU64 (*)(void*)>(base+0x63e1d70)(mode);
 if(!SnapshotLive3031(base,world)||*reinterpret_cast<const RoleU64*>(world+0x1a8)!=m)return result;
 RoleU64 key=SwordKey3350(base,m);if(!key)return result;
 auto table=SwordTableAt3350(base);
 if(table->world!=world||table->mode!=m||table->modeKey!=key){
  RoleU64 next=table->round+1;auto bytes=reinterpret_cast<volatile unsigned char*>(table);
  for(unsigned i=0;i<sizeof(*table);++i)bytes[i]=0;
  table->world=world;table->mode=m;table->modeKey=key;table->round=next;
 }
 if(table->count>=256){++table->overflow;return result;}
 // Existing native-init trace wrapper still gets exactly its own class.
 auto select=reinterpret_cast<TutorialMonsterClass3183Trace*>(base+0x1452ca00);
 ++select->calls;select->matched=1;
#if defined(DND_TUTORIAL_NATIVE_FOOTMAN_COMMON) || defined(DND_TUTORIAL_NATIVE_COMPAT_BATCH)
 if(family<4)++select->selected[family];
#else
 ++select->selected[family];
#endif
 select->originalClass=configuredClass;
 select->tutorialClass=reinterpret_cast<RoleU64>(*output);select->returnedClass=0;
 auto trace=reinterpret_cast<unsigned char*>(base+0x1452ca80);
 for(unsigned i=0;i<0x240;++i)trace[i]=0;
 *output=nullptr;
 return result;
}
extern "C" void DndSwordInit3350(void* actor,void* input,RoleU64 base){
 // Same original factory initializer, once. No separate spawn or ability grant.
 DndSwordNativeInit3194(actor,input,base);
 if(!SwordThread3350(base))return;
 auto selected=reinterpret_cast<const SwordNativeInit3194*>(base+0x1452ca80);
 RoleU64 a=reinterpret_cast<RoleU64>(actor);
 if(selected->completed!=1||selected->actor!=a)return;
 auto table=SwordTableAt3350(base);
 if(table->count>=256)return;
 RoleU64 key=SwordKey3350(base,a);if(!key)return;
 RoleU64 world=reinterpret_cast<RoleU64 (*)(void*)>(base+0x63e1d70)(actor);
 if(world!=table->world||!SwordWeakIdentity3350(base,table->mode,table->modeKey))return;
 for(unsigned i=0;i<table->count;++i)if(table->entries[i].actorKey==key)return;
 auto entry=&table->entries[table->count++];
 SwordCopy3350(&entry->init,selected,sizeof(*selected));entry->actorKey=key;entry->world=world;entry->mode=table->mode;entry->modeKey=table->modeKey;
 SwordBehaviorComplete3350(base,a,&entry->init,&entry->behavior);
 SwordCopy3350(reinterpret_cast<void*>(base+0x1452cc40),&entry->behavior,sizeof(entry->behavior));
 // Compatibility summary only. Actual records are per actor in SwordTable.
 auto round=reinterpret_cast<RoleU64*>(base+0x1452ccc0);
 round[0]=table->mode;round[1]=*reinterpret_cast<const RoleU64*>(table->mode+0x20);
 round[2]=static_cast<unsigned>(table->modeKey);round[3]=table->modeKey>>32;
 round[5]=table->round;round[7]=key;
}
extern "C" RoleU64 DndSwordPhaseApplied3350(void* generalDelegate,RoleU64 oldState,RoleU64 base){
 RoleU64 result=reinterpret_cast<RoleU64 (*)(void*,RoleU64)>(base+0x66821c0)(generalDelegate,oldState);
 if(!SwordThread3350(base))return result;
 RoleU64 d=reinterpret_cast<RoleU64>(generalDelegate);if(d<0x103f0)return result;
 RoleU64 gs=d-0x3f0;
 if(!SnapshotIsA3031(base,gs,0x619e6c0))return result;
 // This test precedes every retained actor read (3347 exact crash path).
 if(*reinterpret_cast<const unsigned char*>(gs+0x378)!=10||*reinterpret_cast<const unsigned char*>(gs+0x398)!=10)return result;
 RoleU64 world=reinterpret_cast<RoleU64 (*)(void*)>(base+0x63e1d70)(reinterpret_cast<void*>(gs));
 auto table=SwordTableAt3350(base);
 if(world!=table->world||!SnapshotLive3031(base,world)||*reinterpret_cast<const RoleU64*>(world+0x1b0)!=gs||
    *reinterpret_cast<const RoleU64*>(world+0x1a8)!=table->mode||!SwordWeakIdentity3350(base,table->mode,table->modeKey))return result;
 ++table->events;
 for(unsigned i=0;i<table->count&&i<256;++i){
  auto entry=&table->entries[i];
  if(entry->phase.status)continue;
  if(entry->world!=world||entry->mode!=table->mode||entry->modeKey!=table->modeKey||
     !SwordWeakIdentity3350(base,entry->init.actor,entry->actorKey)){
   entry->phase.status=14;++table->invalidated;continue;
  }
  RoleU64 actorWorld=reinterpret_cast<RoleU64 (*)(void*)>(base+0x63e1d70)(reinterpret_cast<void*>(entry->init.actor));
  if(actorWorld!=world){entry->phase.status=15;continue;}
  SwordPhaseComplete3350(base,entry,gs,world,result,table->round);
  SwordCopy3350(reinterpret_cast<void*>(base+0x1452cd00),&entry->phase,sizeof(entry->phase));
 }
 return result;
}

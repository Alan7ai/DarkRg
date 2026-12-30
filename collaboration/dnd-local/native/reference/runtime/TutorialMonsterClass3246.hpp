#pragma once
#ifdef DND_TUTORIAL_MONSTER_CATALOG
#include "TutorialMonsterCatalog3481.hpp"
#endif
// 3194 single-sword diagnostic; first matching sword only.
// 3182: the native factory already retains the configured monster class in
// RBX before the tutorial override. Preserve that class for these four families.
//3187: return no override, not the configured class. The original factory
// retains configuredClass in RBX and follows 6671D5A -> 67AE280 for normal
// monster initialization. A nonnull override instead selects the tutorial-only
// callback, which accepts only DCTutorialDummyCharacterBase.
struct alignas(8) TutorialMonsterClass3183Trace {
 RoleU64 calls,matched,selected[4],originalClass,tutorialClass,returnedClass,thread;
};
static bool TutorialMonsterFamily3183(RoleU64 base,RoleU64 cls,unsigned* family){
 if(!SnapshotLive3031(base,cls))return false;
 using Class=RoleU64 (*)(bool);
 RoleU64 parent=reinterpret_cast<Class>(base+0x6209dc0)(false);
 if(!parent)return false;
 int depth=*reinterpret_cast<const int*>(parent+0x38);
 if(depth<0||depth>*reinterpret_cast<const int*>(cls+0x38)||depth>128)return false;
 auto chain=*reinterpret_cast<const RoleU64*>(cls+0x30);
 if(!chain||*reinterpret_cast<const RoleU64*>(chain+8*depth)!=parent+0x30)return false;
 RoleU64 raw=*reinterpret_cast<const RoleU64*>(cls+0x18);
 unsigned id=static_cast<unsigned>(raw),block=id>>16;
 if(block>8191||static_cast<unsigned>(raw>>32))return false;
 auto storage=*reinterpret_cast<const RoleU64*>(base+0xe164390+8ull*block);
 if(!storage)return false;
 auto name=storage+2ull*(id&65535);
 unsigned header=*reinterpret_cast<const unsigned short*>(name),length=header>>6;
 if((header&1)||length<1||length>128)return false;
 const char* value=reinterpret_cast<const char*>(name+2);
#ifdef DND_TUTORIAL_MUMMY_VARIANTS
 static constexpr char mummyVariants[][22]={"BP_Mummy_Elite_C","BP_Mummy_Nightmare_C"};
 for(const auto& variant:mummyVariants){
  unsigned n=0;
  while(n<length&&variant[n]&&value[n]==variant[n])++n;
  if(n==length&&!variant[n]){*family=4;return true;}
 }
#endif
#ifdef DND_TUTORIAL_NATIVE_BATH
 static constexpr char bathFamilies[][40]={"BP_GiantDragonfly","BP_LivingStatue","BP_Zombie","BP_SkeletonArcher","BP_SkeletonFootmanFromFakeDeath","BP_SkeletonAxeman","BP_SkeletonSpearman","BP_SkeletonFootman"};
 static constexpr char grades[][13]={"_Common_C","_Elite_C","_Nightmare_C","_Unique_C"};
 for(unsigned f=0;f<8;++f){
  unsigned n=0;
  while(n<length&&bathFamilies[f][n]&&value[n]==bathFamilies[f][n])++n;
  if(bathFamilies[f][n])continue;
  for(auto grade:grades){
   unsigned j=0;
   while(n+j<length&&grade[j]&&grade[j]==value[n+j])++j;
   if(n+j==length&&!grade[j]){*family=7+f;return true;}
  }
 }
#endif
 const char* prefixes[]={"BP_SkeletonGuardman","BP_SkeletonSwordman_","BP_LivingArmor_","BP_Mimic_"
#ifdef DND_TUTORIAL_NATIVE_FOOTMAN_COMMON
 ,"BP_SkeletonFootman_Common_C"
#elif defined(DND_TUTORIAL_NATIVE_COMPAT_BATCH)
 ,"BP_Mummy_Common_C","BP_GiantBat_Common_C","BP_DeathBeetle_Common_C"
#endif
 };
 for(unsigned i=0;i<sizeof(prefixes)/sizeof(prefixes[0]);++i){
  const char* prefix=prefixes[i];unsigned n=0;
  while(prefix[n]&&n<length&&value[n]==prefix[n])++n;
  if(!prefix[n]){*family=i;return true;}
 }
#ifdef DND_TUTORIAL_MONSTER_CATALOG
 if(TutorialCatalogClass3481(value,length)){*family=15;return true;}
#endif
 return false;
}
extern "C" void* DndTutorialMonsterClass3183(void* mode,void** output,RoleU64 configuredClass,RoleU64 base){
 using Original=void* (*)(void*,void**);
 auto result=reinterpret_cast<Original>(base+0x66a8d50)(mode,output);
 auto state=reinterpret_cast<const TutorialInputState2997*>(base+TutorialInputStateRva2997);
 if(!output||state->enable!=1||!state->nonce)return result;
 using Thread=bool (*)();
 if(!*reinterpret_cast<const unsigned char*>(base+0xe1595dc)||!reinterpret_cast<Thread>(base+0x1562d30)())return result;
 auto trace=reinterpret_cast<TutorialMonsterClass3183Trace*>(base+0x1452ca00);
 ++trace->calls;
 unsigned family=0;
 if(!TutorialMonsterFamily3183(base,configuredClass,&family))return result;
 if(family!=1 || trace->matched)return result;
 ++trace->matched;++trace->selected[family];
 trace->originalClass=configuredClass;
 trace->tutorialClass=reinterpret_cast<RoleU64>(*output);
 *output=nullptr;
 trace->returnedClass=0;
 __asm__ volatile("movq %%gs:0x48, %0":"=r"(trace->thread));
 return result;
}


// Fixed 128-byte trace immediately after the existing class-selection trace.
// This wrapper observes the existing normal initializer CALL; it does not
// introduce any additional initializer call or change native gate results.
struct alignas(8) SwordNativeInit3194 {
 RoleU64 completed,actor,cls,input[2],before[2],after[4],roleBefore,roleAfter,gateBefore,gateAfter,thread;
};
static_assert(sizeof(SwordNativeInit3194)==128,"bounded trace");
extern "C" void DndSwordNativeInit3194(void* actor,void* input,RoleU64 base){
 using Original=void (*)(void*,void*);
 auto select=reinterpret_cast<const TutorialMonsterClass3183Trace*>(base+0x1452ca00);
 auto a=reinterpret_cast<RoleU64>(actor);
 bool chosen=actor&&input&&select->matched==1&&select->originalClass==*reinterpret_cast<const RoleU64*>(a+0x10);
 auto trace=reinterpret_cast<SwordNativeInit3194*>(base+0x1452ca80);
 if(chosen){
  // Record the exact virtual dispatch used by 67AE280, without calling it.
  auto table=*reinterpret_cast<const RoleU64*>(a+0xbc0);
  auto slots=reinterpret_cast<RoleU64*>(base+0x1452cb00);
  slots[0]=table;
  if(table>=base+0xb000000 && table<=base+0xdf00000){
   slots[1]=*reinterpret_cast<const RoleU64*>(table+0x10);
   slots[2]=*reinterpret_cast<const RoleU64*>(table+0x18);
  }
  trace->actor=a;trace->cls=select->originalClass;
  trace->input[0]=reinterpret_cast<const RoleU64*>(input)[0];
  trace->input[1]=reinterpret_cast<const RoleU64*>(input)[1];
  trace->before[0]=*reinterpret_cast<const RoleU64*>(a+0xc80);
  trace->before[1]=*reinterpret_cast<const RoleU64*>(a+0xc88);
  trace->roleBefore=*reinterpret_cast<const unsigned char*>(a+0x168);
  trace->gateBefore=*reinterpret_cast<const unsigned char*>(a+0xeb2);
 }
 auto activeAsc=reinterpret_cast<RoleU64*>(base+0x1452cb50);
 if(chosen) *activeAsc=*reinterpret_cast<const RoleU64*>(a+0x780);
 reinterpret_cast<Original>(base+0x67ae280)(actor,input);
 if(chosen) *activeAsc=0;
 if(chosen){
  for(unsigned i=0;i<4;++i)trace->after[i]=reinterpret_cast<const RoleU64*>(a+0xc80)[i];
  trace->roleAfter=*reinterpret_cast<const unsigned char*>(a+0x168);
  trace->gateAfter=*reinterpret_cast<const unsigned char*>(a+0xeb2);
  __asm__ volatile("movq %%gs:0x48, %0":"=r"(trace->thread));
  // Observe the cache and behavior resource after the existing native call.
  auto resource=reinterpret_cast<RoleU64*>(base+0x1452cb20);
  resource[0]=*reinterpret_cast<const RoleU64*>(a+0xca8);
  resource[1]=*reinterpret_cast<const RoleU64*>(a+0xcb0);
  resource[2]=*reinterpret_cast<const unsigned*>(a+0xd50);
  resource[3]=*reinterpret_cast<const unsigned*>(a+0xd60);
  resource[4]=*reinterpret_cast<const RoleU64*>(a+0xd88);
  auto combat=reinterpret_cast<RoleU64*>(base+0x1452cba0);
  auto asc=*reinterpret_cast<const RoleU64*>(a+0x780);
  auto handoff=reinterpret_cast<const RoleU64*>(base+0x1452cb58);
  if(handoff[0] && asc==handoff[1] && SnapshotLive3031(base,asc) &&
     *reinterpret_cast<const RoleU64*>(asc+0xa8)==a){
   combat[1]=*reinterpret_cast<const unsigned*>(asc+0x528);
   combat[2]=*reinterpret_cast<const unsigned char*>(asc+0x12c8);
   combat[0]=1;
  }
  ++trace->completed;
 }
}

extern "C" void DndSwordAsc3226(void* asc,void* first,void* second,RoleU64 base){
 using Original=void (*)(void*,void*,void*);
 auto component=reinterpret_cast<RoleU64>(asc);
 auto active=*reinterpret_cast<const RoleU64*>(base+0x1452cb50);
 bool capture=component && active==component;
 auto trace=reinterpret_cast<RoleU64*>(base+0x1452cb58);
 if(capture){
  trace[1]=component;
  trace[2]=*reinterpret_cast<const unsigned*>(reinterpret_cast<RoleU64>(first)+8);
  trace[3]=*reinterpret_cast<const unsigned*>(reinterpret_cast<RoleU64>(second)+8);
 }
 reinterpret_cast<Original>(base+0x65b9460)(asc,first,second);
 if(capture){
  trace[4]=*reinterpret_cast<const unsigned*>(component+0x1748);
  trace[5]=*reinterpret_cast<const unsigned*>(component+0x1758);
  ++trace[0];
 }
}

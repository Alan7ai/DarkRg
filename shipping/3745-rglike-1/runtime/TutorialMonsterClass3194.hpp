#pragma once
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
 const char* prefixes[]={"BP_SkeletonGuardman","BP_SkeletonSwordman_","BP_LivingArmor_","BP_Mimic_"};
 for(unsigned i=0;i<4;++i){
  const char* prefix=prefixes[i];unsigned n=0;
  while(prefix[n]&&n<length&&value[n]==prefix[n])++n;
  if(!prefix[n]){*family=i;return true;}
 }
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
  trace->actor=a;trace->cls=select->originalClass;
  trace->input[0]=reinterpret_cast<const RoleU64*>(input)[0];
  trace->input[1]=reinterpret_cast<const RoleU64*>(input)[1];
  trace->before[0]=*reinterpret_cast<const RoleU64*>(a+0xc80);
  trace->before[1]=*reinterpret_cast<const RoleU64*>(a+0xc88);
  trace->roleBefore=*reinterpret_cast<const unsigned char*>(a+0x168);
  trace->gateBefore=*reinterpret_cast<const unsigned char*>(a+0xeb2);
 }
 reinterpret_cast<Original>(base+0x67ae280)(actor,input);
 if(chosen){
  for(unsigned i=0;i<4;++i)trace->after[i]=reinterpret_cast<const RoleU64*>(a+0xc80)[i];
  trace->roleAfter=*reinterpret_cast<const unsigned char*>(a+0x168);
  trace->gateAfter=*reinterpret_cast<const unsigned char*>(a+0xeb2);
  __asm__ volatile("movq %%gs:0x48, %0":"=r"(trace->thread));
  ++trace->completed;
 }
}

#include "TutorialMonsterCandidate3592.cpp"

struct HitBloodSwitchRow3593 {
 RoleU64 playback, event, source;
 unsigned surface, accepted;
};
struct HitBloodSwitchTrace3593 {
 unsigned count, dropped;
 HitBloodSwitchRow3593 rows[7];
};
static constexpr RoleU64 HitBloodSwitchRva3593=0x1453f710;
static_assert(HitBloodDirectRva3592+sizeof(HitBloodDirectTrace3592)<=HitBloodSwitchRva3593);
static_assert(HitBloodSwitchRva3593+sizeof(HitBloodSwitchTrace3593)<=MonsterSoundTraceRva3590);

struct HitBloodStages3595 {
 unsigned active, count, dropped, reserved;
 struct Row { RoleU64 input, result; unsigned stage, reserved; } rows[20];
};
static constexpr RoleU64 HitBloodStagesRva3595=0x1453fe08;
static_assert(MonsterSoundTraceRva3590+sizeof(MonsterSoundTrace3590)<=HitBloodStagesRva3595);
static_assert(HitBloodStagesRva3595+sizeof(HitBloodStages3595)<=SwordTableRva3350);

static void RecordHitStage3595(RoleU64 base,unsigned stage,RoleU64 input,RoleU64 result){
 auto trace=reinterpret_cast<HitBloodStages3595*>(base+HitBloodStagesRva3595);
 if(!trace->active||!reinterpret_cast<bool (*)()>(base+0x1562d30)())return;
 const unsigned i=trace->count;
 if(i>=20){++trace->dropped;return;}
 trace->rows[i]={input,result,stage,0};
 __atomic_store_n(&trace->count,i+1,__ATOMIC_RELEASE);
}

extern "C" RoleU64 DndHitPlayback3595(void* target,RoleU64 base){
 const auto result=reinterpret_cast<RoleU64 (*)(void*)>(base+0x63e0f70)(target);
 RecordHitStage3595(base,1,reinterpret_cast<RoleU64>(target),result);
 return result;
}

extern "C" RoleU64 DndHitProviders3595(void* list,void* source,RoleU64 base){
 const auto result=reinterpret_cast<RoleU64 (*)(void*,void*)>(base+0x63e1240)(list,source);
 RecordHitStage3595(base,2,reinterpret_cast<RoleU64>(source),*reinterpret_cast<const unsigned*>(static_cast<const unsigned char*>(list)+8));
 return result;
}

extern "C" bool DndHitBloodSwitch3593(void* playback,void* event,void* source,const void* tag,unsigned surface){
 RoleU64 peb;
 __asm__ volatile("movq %%gs:0x60,%0":"=r"(peb));
 const auto base=*reinterpret_cast<const RoleU64*>(peb+0x10);
 const auto input=reinterpret_cast<const TutorialInputState2997*>(base+TutorialInputStateRva2997);
 auto stages=reinterpret_cast<HitBloodStages3595*>(base+HitBloodStagesRva3595);
 const bool observe=input->enable==1&&input->nonce&&reinterpret_cast<bool (*)()>(base+0x1562d30)();
 if(observe)++stages->active;
 const bool accepted=reinterpret_cast<bool (*)(void*,void*,void*,const void*,unsigned)>(base+0x63e90f0)(playback,event,source,tag,surface);
 if(!observe)return accepted;
 --stages->active;
 auto trace=reinterpret_cast<HitBloodSwitchTrace3593*>(base+HitBloodSwitchRva3593);
 const unsigned index=trace->count;
 if(index>=7){++trace->dropped;return accepted;}
 trace->rows[index]={reinterpret_cast<RoleU64>(playback),reinterpret_cast<RoleU64>(event),reinterpret_cast<RoleU64>(source),surface,accepted};
 __atomic_store_n(&trace->count,index+1,__ATOMIC_RELEASE);
 return accepted;
}

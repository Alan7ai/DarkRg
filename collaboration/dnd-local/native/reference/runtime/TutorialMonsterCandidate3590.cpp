#include "TutorialMonsterCandidate3585.cpp"

struct MonsterSoundRegistration3590 {
 RoleU64 actor, component, soundData;
};
struct MonsterSoundTrace3590 {
 unsigned count, dropped;
 MonsterSoundRegistration3590 rows[64];
};
static constexpr RoleU64 MonsterSoundTraceRva3590=0x1453f800;
static_assert(0x1453f000+sizeof(SwordContext3372)<=MonsterSoundTraceRva3590);
static_assert(MonsterSoundTraceRva3590+sizeof(MonsterSoundTrace3590)<=SwordTableRva3350);

// This site is shared by ready and delayed SoundData completion.
extern "C" void DndMonsterSoundRegistration3590(void* component,void* soundData,RoleU64 base,const RoleU64* context){
 const RoleU64 actor=context[0];
 reinterpret_cast<void (*)(void*,void*)>(base+0x63e31d0)(component,soundData);
 if(!reinterpret_cast<bool (*)()>(base+0x1562d30)())return;
 const auto input=reinterpret_cast<const TutorialInputState2997*>(base+TutorialInputStateRva2997);
 if(input->enable!=1||!input->nonce)return;
 auto trace=reinterpret_cast<MonsterSoundTrace3590*>(base+MonsterSoundTraceRva3590);
 const unsigned index=trace->count;
 if(index>=64){++trace->dropped;return;}
 trace->rows[index]={actor,reinterpret_cast<RoleU64>(component),reinterpret_cast<RoleU64>(soundData)};
 __atomic_store_n(&trace->count,index+1,__ATOMIC_RELEASE);
}

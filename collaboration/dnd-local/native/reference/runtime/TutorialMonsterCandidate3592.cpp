#include "TutorialMonsterCandidate3590.cpp"

struct HitBloodDirectRow3592 {
 RoleU64 playback, event, source;
};
struct HitBloodDirectTrace3592 {
 unsigned count, dropped;
 HitBloodDirectRow3592 rows[64];
};
static constexpr RoleU64 HitBloodDirectRva3592=0x1453f100;
static_assert(0x1453f000+sizeof(SwordContext3372)<=HitBloodDirectRva3592);
static_assert(HitBloodDirectRva3592+sizeof(HitBloodDirectTrace3592)<=MonsterSoundTraceRva3590);

extern "C" void DndHitBloodDirect3592(void* playback,void* event,RoleU64 base,RoleU64 source){
 reinterpret_cast<void (*)(void*,void*)>(base+0x63e8e90)(playback,event);
 if(!reinterpret_cast<bool (*)()>(base+0x1562d30)())return;
 const auto input=reinterpret_cast<const TutorialInputState2997*>(base+TutorialInputStateRva2997);
 if(input->enable!=1||!input->nonce)return;
 auto trace=reinterpret_cast<HitBloodDirectTrace3592*>(base+HitBloodDirectRva3592);
 const unsigned index=trace->count;
 if(index>=64){++trace->dropped;return;}
 trace->rows[index]={reinterpret_cast<RoleU64>(playback),reinterpret_cast<RoleU64>(event),source};
 __atomic_store_n(&trace->count,index+1,__ATOMIC_RELEASE);
}

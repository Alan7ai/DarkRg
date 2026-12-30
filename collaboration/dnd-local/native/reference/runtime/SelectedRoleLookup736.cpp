// CALL66973E2 wrapper; the native lookup still runs exactly once at the end.
// Not packaged or deployable until the exact host allocation/bridge is reviewed.
#define DND_ROLE_LINKAGE static
#include "SelectedRole730.cpp"
#if (defined(DND_ROLE_CLASS_LINK_INPUT) || defined(DND_ROLE_CLASS_INIT_INPUT)) && !defined(DND_ROLE_CLASS_INPUT)
#error Native class adapters require the explicit qualified-class input validator
#endif
using RoleU64=unsigned long long;
struct alignas(8) RoleRecord736 {
 RoleU64 enable,nonce,attempts,status,thread,session,source,sequence;
 RoleU32 level,lengths[4];
 unsigned short values[4][65]; // account, original nickname, character UUID, class design
 RoleU32 observedPhase; // formerly padding604; actual matched-query phase, not a phase write
};
static_assert(sizeof(RoleRecord736)==608);
static RoleU64 RoleQ736(RoleU64 p,unsigned o=0){return *reinterpret_cast<const RoleU64*>(p+o);}
#ifdef DND_ROLE_FAULT_LOG
#include "SelectedRoleFault807.hpp"
#endif
#ifdef DND_ROLE_LOADOUT
#include "SelectedLoadoutRecord1031.hpp"
#endif
#ifdef DND_ROLE_USER_INPUT
#include "SelectedRoleUser850.hpp"
#endif


extern "C" RoleAccount730* DndRoleLookup736(void* session,const RoleString730* key,RoleU64 base) {
 using Lookup=RoleAccount730* (*)(void*,const RoleString730*);
 auto normal=reinterpret_cast<Lookup>(base+0x6686bb0);
 auto record=reinterpret_cast<RoleRecord736*>(base+0x10a57900);
 auto current=reinterpret_cast<const RoleU64*>(base+0x10a57400);
 // Read-only identity inputs must be published before enable; never spin/wait on GameThread.
 if(record->enable==1 && record->nonce && current[0]==1 && record->nonce==current[1]) {

  RoleProfile730 profile;
  RoleString730* fields[4]={&profile.account,&profile.nickname,&profile.character,&profile.design};
  for(unsigned i=0;i<4;++i)*fields[i]={record->values[i],static_cast<int>(record->lengths[i]),65};
  profile.level=record->level;
  // Ignore other native requests without consuming or altering the selected record.
  if(key && RoleEqual730(*key,profile.account) && record->attempts==0) {
   RoleU64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
#ifdef DND_ROLE_FAULT_LOG
   // Refuse native mutation if fault capture cannot be installed on this thread.
   if(thread==current[9] && !InstallRoleFault807(base,record->nonce,thread)){
    record->status=214;return normal(session,key);
   }
#endif
   using Live=bool (*)(RoleU64,RoleU64);
   auto live=reinterpret_cast<Live>(base+0x10a56990);
   RoleU64 mode=current[4],gs=current[5],world=current[6];
   RoleU32 rejected=0,phase=0;
   if(thread!=current[9])rejected=1;
   else if(!live(base,mode))rejected=2;
   else if(!live(base,gs))rejected=3;
   else if(!live(base,world))rejected=4;
   else if(!live(base,reinterpret_cast<RoleU64>(session)))rejected=5;
   else {
    phase=*reinterpret_cast<const unsigned char*>(gs+0x378);
    if(RoleQ736(mode,0x300)!=reinterpret_cast<RoleU64>(session))rejected=6;
    else if(RoleQ736(mode,0x600)!=gs)rejected=7;
    else if(RoleQ736(world,0x1a8)!=mode)rejected=8;
    else if(RoleQ736(world,0x1b0)!=gs)rejected=9;
    else if(RoleQ736(gs,0x740)!=current[8])rejected=10;
    else if(*reinterpret_cast<const unsigned char*>(gs+0x168)!=3)rejected=11;
    // Native668C720 sets991 before firing the real layout-ready event. Account
    // setter722 has no phase>=7 contract; never infer readiness from a phase name.
    else if(*reinterpret_cast<const unsigned char*>(gs+0x991)!=1)rejected=12;
   }
   ++record->sequence;record->thread=thread;record->session=reinterpret_cast<RoleU64>(session);
   record->observedPhase=phase;record->status=200+rejected;++record->sequence;
   if(!rejected) {
    auto find=reinterpret_cast<Lookup>(base+0x6686b20);
    // Native6686BB0 itself passes Session+378 to6686B20. Keep its two receiver
    // contracts distinct; the setter6697730 still receives Session itself.
    auto source=find(reinterpret_cast<void*>(reinterpret_cast<RoleU64>(session)+0x378),key);
    if(!source){record->status=213;}
    // Pre-Super PostLogin can expose an account slot before its native identity
    // fields are ready. Leave the one-shot available for the actual consumer;
    // never bypass identity checks or replace a different account/class.
    else if(!RoleEqual730(RoleField730(source,0),profile.account)){record->status=215;}
    else if(!RoleClassInput730(RoleField730(source,0xa8),profile.design)){record->status=216;}
    else if(__atomic_fetch_add(&record->attempts,1ull,__ATOMIC_SEQ_CST)==0) {
     ++record->sequence;record->source=reinterpret_cast<RoleU64>(source);
     RoleNative730 api{
      reinterpret_cast<decltype(RoleNative730::copyAccount)>(base+0x645f180),
      reinterpret_cast<decltype(RoleNative730::destroyAccount)>(base+0x6045730),
      reinterpret_cast<decltype(RoleNative730::copyString)>(base+0x14e6df0),
      reinterpret_cast<decltype(RoleNative730::freeStringData)>(base+0x1559a70),
      reinterpret_cast<decltype(RoleNative730::submitAccount)>(base+0x6697730),find};
     #ifdef DND_ROLE_LOADOUT
     RoleAbility1020 perks[4],skills[2];RoleLoadout1020 loadout{};
     auto inputRecord=reinterpret_cast<RoleLoadoutRecord1031*>(base+RoleLoadoutRva1031);
     bool prepared=PrepareLoadout1031(base,record->nonce,&profile,&loadout,perks,skills);
     if(prepared){
      RoleResult730 identityResult=RoleResult730::Disabled;
      auto result=DndSelectedLoadout1020(true,session,source,&profile,&loadout,&api,&identityResult);
      inputRecord->accountSubmitted=result==LoadoutResult1020::SubmittedArraysReadBack?1:0;
      inputRecord->status=result==LoadoutResult1020::IdentityRejected?1200+static_cast<RoleU64>(identityResult):1100+static_cast<RoleU64>(result);record->status=inputRecord->accountSubmitted?105:220;
     }else record->status=221;
#else
     record->status=100+static_cast<RoleU32>(DndSelectedRole730(true,true,session,source,&profile,&api));
#endif
#ifdef DND_ROLE_USER_INPUT
     if(record->status==105){
#ifdef DND_ROLE_LOADOUT
      auto selected=find(reinterpret_cast<void*>(reinterpret_cast<RoleU64>(session)+0x378),&profile.account);
      DndSelectedUser850(base,mode,&profile,selected);
      inputRecord->userSubmitted=reinterpret_cast<const UserTrace850*>(base+0x10a575a0)->code==715?1:0;
#else
      DndSelectedUser850(base,mode,&profile,nullptr);
#endif
     }
#ifdef DND_ROLE_LOADOUT
     if(loadout.items.data){auto itemApi=NativeItems1031(base);DestroyNativeItems1027(&loadout.items,&itemApi);}
#endif
#endif
     ++record->sequence;
    }
   }
  }
 }
 return normal(session,key);
}
#ifdef DND_ROLE_FAULT_LOG
#define DND_ROLE_FAULT_BODY
#include "SelectedRoleFault807.hpp"
#endif
#ifdef DND_ROLE_USER_INPUT
#define DND_ROLE_USER_BODY
#include "SelectedRoleUser850.hpp"
#endif
#ifdef DND_ROLE_PRELOGIN_INPUT
// Same selected inputs/native setters, before the original Super::PostLogin.
// 712/1095 prove Controller+AF8 is the account key used by this exact caller.
// Original parent PostLogin ALWAYS runs once, including all refused cases.
extern "C" void DndRolePreLogin1101(void* mode,void* controller,RoleU64 base) {
 auto record=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 auto current=reinterpret_cast<const RoleU64*>(base+0x10a57400);
 if(record->enable==1 && record->nonce && record->attempts==0 && controller &&
    current[0]==1 && current[1]==record->nonce && current[4]==reinterpret_cast<RoleU64>(mode)){
  using Live=bool (*)(RoleU64,RoleU64);auto live=reinterpret_cast<Live>(base+0x10a56990);
  RoleString730 account{record->values[0],static_cast<int>(record->lengths[0]),65};
  RoleU64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
  if(thread==current[9] && live(base,reinterpret_cast<RoleU64>(mode)) && live(base,reinterpret_cast<RoleU64>(controller)) &&
     RoleEqual730(*reinterpret_cast<const RoleString730*>(static_cast<unsigned char*>(controller)+0xaf8),account)){
   auto session=RoleQ736(reinterpret_cast<RoleU64>(mode),0x300);
   if(session)DndRoleLookup736(reinterpret_cast<void*>(session),&account,base);
  }
 }
 using Parent=void (*)(void*,void*);
 reinterpret_cast<Parent>(base+0x30819d0)(mode,controller);
}
#endif
#ifdef DND_ROLE_LOADOUT_TRACE
#include "ActualLoadoutSource1126.hpp"
#endif
#ifdef DND_ROLE_V2_ITEMS_INPUT
#include "SelectedV2Items1302.hpp"
#ifdef DND_ROLE_NATIVE_MESH_ANIMATION_INPUT
#include "NativeMeshAnimation1740.hpp"
#endif
#endif
#ifdef DND_ROLE_CLASS_LINK_INPUT
#include "SelectedClassLink1498.hpp"
#endif
#ifdef DND_ROLE_CLASS_INIT_INPUT
#include "SelectedClassInit1537.hpp"
#endif
#ifdef DND_ROLE_PS_CLASS_COPY_INPUT
#include "SelectedPsClassCopy1624.hpp"
#endif
#ifdef DND_ROLE_SKILL_NOTIFY_TRACE
#include "SkillNotifyTrace2005.hpp"
#endif

// One fixed tutorial producer-input adapter. No new spawn, ability, inventory,
// fade or travel implementation. The caller bridge is not installed by this file.
// Shared profile must enable CLASS_INPUT and LOADOUT; omissions fail compilation.
#if !defined(DND_ROLE_CLASS_INPUT) || !defined(DND_ROLE_LOADOUT)
#error Tutorial inventory input requires the shared class and loadout features
#endif
#include "SelectedRoleLookup736.cpp"
#include "TutorialSelectedAccount2787.hpp"

struct alignas(8) TutorialInputState2997 {
 RoleU64 enable,nonce,sequence,attempts,status,thread,session,accountInput;
 RoleU64 nativeSetterCompleted,selectedItemCount,appliedItemCount,selectionRevision;
 RoleRecord736 selected;
};
static constexpr RoleU64 TutorialInputStateRva2997=0x1452c000;
static_assert(sizeof(RoleLoadoutRecord1031)<=0x9000);
static_assert(sizeof(TutorialInputState2997)<0x1000);
#ifdef DND_TUTORIAL_CURRENT_INPUT
#include "TutorialCurrentInput3053.hpp"
#endif
#ifdef DND_TUTORIAL_NATIVE_INIT_INPUT
static void CaptureTutorialOriginal3044(RoleU64,const RoleAccount730*);
#endif

extern "C" void DndTutorialInventoryInput2997(void* session,RoleAccount730* generated,RoleU64 base){
 using Submit=void (*)(void*,const void*);
 auto submit=reinterpret_cast<Submit>(base+0x6697730);
 auto state=reinterpret_cast<TutorialInputState2997*>(base+TutorialInputStateRva2997);
 auto input=reinterpret_cast<const RoleLoadoutRecord1031*>(base+RoleLoadoutRva1031);
 if(__atomic_load_n(&state->enable,__ATOMIC_ACQUIRE)!=1){submit(session,generated);return;}
 // 2994/2995: actual native IsInGameThread diagnostic uses1562D30.
 // Its early-engine uninitialized shortcut is explicitly NOT accepted here.
 using GameThread=bool (*)();
 if(!*reinterpret_cast<const unsigned char*>(base+0xe1595dc)||
    !reinterpret_cast<GameThread>(base+0x1562d30)()){
  __atomic_store_n(&state->status,2ull,__ATOMIC_RELEASE);submit(session,generated);return;
 }
 if(!session||!generated||!state->nonce||state->selected.enable!=1||
    state->selected.nonce!=state->nonce||input->enable!=1||input->nonce!=state->nonce||
    input->version!=1031){state->status=3;submit(session,generated);return;}
#ifdef DND_TUTORIAL_CURRENT_INPUT
 RoleString730 boundAccount{state->selected.values[0],int(state->selected.lengths[0]),65};
 if(RoleEqual730(RoleField730(generated,0),boundAccount)){
#ifdef DND_TUTORIAL_REPEAT_ROUNDS
  if(state->attempts)LoadTutorialCurrent3053(base,state);
  else
#endif
  if(!state->attempts&&!LoadTutorialCurrent3053(base,state)){
   state->status=70;submit(session,generated);return;
  }
 }
#endif
 RoleProfile730 selected{};
 RoleString730* fields[]={&selected.account,&selected.nickname,&selected.character,&selected.design};
 for(unsigned i=0;i<4;++i)*fields[i]={state->selected.values[i],int(state->selected.lengths[i]),65};
 selected.level=state->selected.level;
 // Ignore unrelated accounts without consuming this selected match's attempt.
 if(!RoleEqual730(RoleField730(generated,0),selected.account)){submit(session,generated);return;}
 if(__atomic_fetch_add(&state->attempts,1ull,__ATOMIC_SEQ_CST)!=0){submit(session,generated);return;}
 ++state->sequence;
 __asm__ volatile("movq %%gs:0x48, %0":"=r"(state->thread));
 state->session=reinterpret_cast<RoleU64>(session);state->accountInput=reinterpret_cast<RoleU64>(generated);
 state->selectedItemCount=input->expectedItems;
#ifdef DND_TUTORIAL_NATIVE_INIT_INPUT
 CaptureTutorialOriginal3044(base,generated);
#endif
 RoleLoadout1020 loadout{};RoleAbility1020 perks[4]{},skills[2]{};
 if(PrepareLoadout1031(base,state->nonce,&selected,&loadout,perks,skills)){
  TutorialAccountCopyApi2787 copies{reinterpret_cast<decltype(TutorialAccountCopyApi2787::constructCopy)>(base+0x645f180),
    reinterpret_cast<decltype(TutorialAccountCopyApi2787::destroy)>(base+0x6045730)};
  auto result=PrepareTutorialAccount2787(true,true,generated,&selected,&loadout,&copies);
  state->status=result==TutorialAccountResult2787::Prepared?6:5;
  if(state->status==6)state->appliedItemCount=reinterpret_cast<RoleArray1020*>(generated->bytes+0xe8)->count;
 }else state->status=4;
 auto api=NativeItems1031(base);DestroyNativeItems1027(&loadout.items,&api);
 // Preserve the original submit exactly once. Its caller next deep-copies THIS
 // SAME owning AccountData at6A5B24B for the normal asynchronous initializer.
 submit(session,generated);state->nativeSetterCompleted=1;
 ++state->sequence;
}


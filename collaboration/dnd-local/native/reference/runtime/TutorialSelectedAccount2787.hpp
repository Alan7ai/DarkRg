#pragma once
// Local tutorial producer INPUT adaptation, not a Session/output repair.
// Caller must prove current selection/account, native resource qualification,
// GameThread and a constructed owning AccountData at the 6A5B234 submission edge.
// The normal caller then performs6697730 and copies THIS SAME owning input into
// its async task at6A5B24B. No submit, event, game-state or Pawn write here.
// Include SelectedRole730.cpp once before this header.
#ifndef DND_ROLE_CLASS_INPUT
#error Tutorial selected account requires qualified cross-class input support
#endif
#include "SelectedLoadout1020.hpp"
struct TutorialAccountCopyApi2787 {
 void (*constructCopy)(void*,const void*); // native645F180, uninitialized destination
 void (*destroy)(void*);                 // native6045730, owning source
};
enum class TutorialAccountResult2787:RoleU32 {
 Disabled,UnverifiedCaller,InvalidInput,AccountMismatch,ClassMismatch,Prepared
};
static TutorialAccountResult2787 PrepareTutorialAccount2787(bool enabled,bool callerVerified,
 RoleAccount730* generated,const RoleProfile730* selected,const RoleLoadout1020* loadout,
 const TutorialAccountCopyApi2787* api){
 if(!enabled)return TutorialAccountResult2787::Disabled;
 if(!callerVerified)return TutorialAccountResult2787::UnverifiedCaller;
 if(!generated||!selected||!loadout||!api||!api->constructCopy||!api->destroy||
    !RoleText730(selected->account)||!RoleText730(selected->nickname)||
    !RoleText730(selected->character)||!RoleText730(selected->design)||
    !selected->level||selected->level>0x7fffffffu||
    (loadout->gender!=1&&loadout->gender!=2)||
    !LoadoutArray1020(loadout->items,64)||!LoadoutArray1020(loadout->perks,4)||
    !LoadoutArray1020(loadout->skills,2)||
    !LoadoutAbilities1020(loadout->perks,false,selected->level)||
    !LoadoutAbilities1020(loadout->skills,true,selected->level))return TutorialAccountResult2787::InvalidInput;
 if(!RoleEqual730(RoleField730(generated,0),selected->account))return TutorialAccountResult2787::AccountMismatch;
 if(!RoleClassInput730(RoleField730(generated,0xa8),selected->design))return TutorialAccountResult2787::ClassMismatch;
 for(int i=0;i<loadout->items.count;++i){
  auto p=loadout->items.data+i*0x188;
  auto id=*reinterpret_cast<const unsigned long long*>(p);
  auto inventory=*reinterpret_cast<const RoleU32*>(p+0x18);
  if(!id||!RoleText730(*reinterpret_cast<const RoleString730*>(p+8))||
     (inventory!=2&&inventory!=3)||!*reinterpret_cast<const RoleU32*>(p+0x20))return TutorialAccountResult2787::InvalidInput;
  for(int j=0;j<i;++j)if(*reinterpret_cast<const unsigned long long*>(loadout->items.data+j*0x188)==id)return TutorialAccountResult2787::InvalidInput;
 }
 // Borrowed view is NEVER destructed. One native copy constructor acquires
 // every owning field/array, including unrelated fields copied from generated.
 RoleAccount730 borrowed;
 for(unsigned i=0;i<sizeof(borrowed);++i)borrowed.bytes[i]=generated->bytes[i];
 RoleField730(&borrowed,0x10)=selected->nickname;
#ifdef DND_TUTORIAL_FULL_NICKNAME
 // The selected lobby44 supplies original and streaming names identically.
 // Do not retain the tutorial's generated StreamingMode#account alias.
 RoleField730(&borrowed,0x20)=selected->nickname;
#endif
 RoleField730(&borrowed,0xc8)=selected->character;
 RoleField730(&borrowed,0xa8)=selected->design;
 *reinterpret_cast<RoleU32*>(borrowed.bytes+0xd8)=loadout->gender;
 *reinterpret_cast<RoleU32*>(borrowed.bytes+0xdc)=selected->level;
 *reinterpret_cast<RoleArray1020*>(borrowed.bytes+0xe8)=loadout->items;
 *reinterpret_cast<RoleArray1020*>(borrowed.bytes+0xf8)=loadout->perks;
 *reinterpret_cast<RoleArray1020*>(borrowed.bytes+0x108)=loadout->skills;
 RoleAccount730 owned;api->constructCopy(&owned,&borrowed);
 api->destroy(generated);
 // Transfer the complete owning aggregate into the original producer's local.
 // Its existing native destructor remains the sole final owner; no second free.
 for(unsigned i=0;i<sizeof(owned);++i){generated->bytes[i]=owned.bytes[i];owned.bytes[i]=0;}
 return TutorialAccountResult2787::Prepared;
}

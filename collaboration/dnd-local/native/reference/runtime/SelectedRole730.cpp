// Default-off identity/level diagnostic core. No loader or process writes.
// Caller must bind the selected snapshot to this host/lease/nonce and prove
// GameThread, live Session, and the current same-key native account slot.
// Native contracts: 722 (6697730), 703 (645F180), 729 (14E6DF0).
using RoleU32 = unsigned int;
struct RoleString730 { const unsigned short* data; int count, capacity; };
struct alignas(8) RoleAccount730 { unsigned char bytes[0x160]; };
static_assert(sizeof(RoleString730)==16 && sizeof(RoleAccount730)==0x160);
struct RoleProfile730 { RoleString730 account, nickname, character, design; RoleU32 level; };
struct RoleNative730 {
 void (*copyAccount)(void*,const void*);
 void (*destroyAccount)(void*);
 void (*copyString)(void*,const void*);
 void (*freeStringData)(void*);
 void (*submitAccount)(void*,const void*);
 // 821:6686B20 takes the account TMap, unlike6686BB0/6697730's Session.
 RoleAccount730* (*findAccountMap)(void*,const RoleString730*);
};
enum class RoleResult730 : RoleU32 { Disabled, InvalidContract, InvalidProfile,
 AccountMismatch, ClassMismatch, SubmittedAndReadBack, SubmissionNotObserved };
static bool RoleText730(const RoleString730& s) {
 if(!s.data || s.count<2 || s.count>65 || s.capacity<s.count) return false;
 for(int i=0;i<s.count-1;++i) if(!s.data[i])return false;
 return !s.data[s.count-1];
}
static bool RoleEqual730(const RoleString730& a,const RoleString730& b) {
 if(a.count!=b.count || !RoleText730(a) || !RoleText730(b))return false;
 for(int i=0;i<a.count;++i) if(a.data[i]!=b.data[i])return false;
 return true;
}
static bool RoleClassInput730(const RoleString730& current,const RoleString730& selected){
#ifdef DND_ROLE_CLASS_INPUT
 //248 extracted human class assets; actual selection/qualification is bound by
 //the backend publisher. Never accept unknown, tutorial or GrandMaster IDs.
 static const char16_t known[][65]={u"DesignDataPlayerCharacter:Id_PlayerCharacter_Barbarian",u"DesignDataPlayerCharacter:Id_PlayerCharacter_Bard",u"DesignDataPlayerCharacter:Id_PlayerCharacter_Cleric",u"DesignDataPlayerCharacter:Id_PlayerCharacter_Druid",u"DesignDataPlayerCharacter:Id_PlayerCharacter_Fighter",u"DesignDataPlayerCharacter:Id_PlayerCharacter_Ranger",u"DesignDataPlayerCharacter:Id_PlayerCharacter_Rogue",u"DesignDataPlayerCharacter:Id_PlayerCharacter_Sorcerer",u"DesignDataPlayerCharacter:Id_PlayerCharacter_Warlock",u"DesignDataPlayerCharacter:Id_PlayerCharacter_Wizard"};
 bool a=false,b=false;
 for(auto value:known){int count=1;while(value[count-1])++count;
  RoleString730 id{reinterpret_cast<const unsigned short*>(value),count,count};
  a=a||RoleEqual730(current,id);b=b||RoleEqual730(selected,id);
 }
 return a&&b;
#else
 return RoleEqual730(current,selected);
#endif
}
static RoleString730& RoleField730(RoleAccount730* a,RoleU32 offset) {
 return *reinterpret_cast<RoleString730*>(a->bytes+offset);
}
static const RoleString730& RoleField730(const RoleAccount730* a,RoleU32 offset) {
 return *reinterpret_cast<const RoleString730*>(a->bytes+offset);
}
#ifndef DND_ROLE_LINKAGE
#define DND_ROLE_LINKAGE extern "C"
#endif
DND_ROLE_LINKAGE RoleResult730 DndSelectedRole730(bool enabled,bool callerContractVerified,
 void* session,RoleAccount730* current,const RoleProfile730* profile,const RoleNative730* api) {
 if(!enabled)return RoleResult730::Disabled;
 if(!callerContractVerified || !session || !current || !profile || !api ||
    !api->copyAccount || !api->destroyAccount || !api->copyString ||
    !api->freeStringData || !api->submitAccount || !api->findAccountMap)return RoleResult730::InvalidContract;
 if(!RoleText730(profile->account) || !RoleText730(profile->nickname) ||
    !RoleText730(profile->character) || !RoleText730(profile->design) ||
    !profile->level || profile->level>0x7fffffffu)
  return RoleResult730::InvalidProfile;
 if(!RoleEqual730(RoleField730(current,0),profile->account))return RoleResult730::AccountMismatch;
 if(!RoleClassInput730(RoleField730(current,0xa8),profile->design))return RoleResult730::ClassMismatch;
 RoleAccount730 temporary;
 api->copyAccount(&temporary,current);
 // Construct new owning strings before replacing only the cloned owning fields.
 // NickName.originalNickName +10; CharacterId +C8. Other nickname metadata,
 // Arrays, flags and unrelated fields remain native copies. The optional class
 //input replaces only the owning clone's design ID, never Pawn/output fields.
#ifdef DND_ROLE_CLASS_INPUT
 const RoleU32 offsets[]={0x10,0xc8,0xa8};
 const RoleString730* inputs[]={&profile->nickname,&profile->character,&profile->design};
#else
 const RoleU32 offsets[]={0x10,0xc8};
 const RoleString730* inputs[]={&profile->nickname,&profile->character};
#endif
 for(RoleU32 i=0;i<sizeof(offsets)/sizeof(offsets[0]);++i) {
  RoleString730 replacement;
  api->copyString(&replacement,inputs[i]);
  auto& old=RoleField730(&temporary,offsets[i]);
  if(old.data)api->freeStringData(const_cast<unsigned short*>(old.data));
  old=replacement;
 }
 *reinterpret_cast<RoleU32*>(temporary.bytes+0xdc)=profile->level;
 api->submitAccount(session,&temporary); // Native setter owns assignment+notification.
 // A notification may invalidate a map-value address. Reacquire by the owning
 // temporary key, and let the outer normal native lookup reacquire for spawn too.
 auto refreshed=api->findAccountMap(reinterpret_cast<void*>(reinterpret_cast<unsigned long long>(session)+0x378),&RoleField730(&temporary,0));
 bool accepted=refreshed && RoleEqual730(RoleField730(refreshed,0),RoleField730(&temporary,0)) &&
  RoleEqual730(RoleField730(refreshed,0x10),RoleField730(&temporary,0x10)) &&
  RoleEqual730(RoleField730(refreshed,0xc8),RoleField730(&temporary,0xc8)) &&
  RoleEqual730(RoleField730(refreshed,0xa8),profile->design) &&
  *reinterpret_cast<const RoleU32*>(refreshed->bytes+0xdc)==
   *reinterpret_cast<const RoleU32*>(temporary.bytes+0xdc);
 api->destroyAccount(&temporary);
 return accepted?RoleResult730::SubmittedAndReadBack:RoleResult730::SubmissionNotObserved;
}

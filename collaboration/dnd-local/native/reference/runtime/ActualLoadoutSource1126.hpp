#pragma once
// Bounded actual loadout consumption. The original getter/predicate always
// runs once. Optional1148 submits the already reviewed account/User inputs at
// the actual perk consumer under same-account/Pawn/World/GameThread guards.
// No phase/output writes or retained borrowed ownership.
struct LoadoutRow1126 {RoleU64 value;unsigned short inventory,slot;RoleU32 count;};
struct LoadoutEvent1126 {
 RoleU64 ordinal,thread,component,owner,input,user,manager,result,roleEnable,roleCode,userCode,accountHash;
 RoleU32 inputCount,userItems,perks,skills,inputCaptured,userCaptured,truncated,reserved;
 LoadoutRow1126 rows[32]; // input items0..11; User items12..23; perks/skills24..29
};
struct LoadoutTrace1126 {RoleU64 magic,nonce,sequence,calls,overflow,foreignThread,reserved[2];LoadoutEvent1126 events[4];};
static_assert(sizeof(LoadoutRow1126)==16 && sizeof(LoadoutEvent1126)==640);
static_assert(sizeof(LoadoutTrace1126)==2624 && 0x8400+sizeof(LoadoutTrace1126)<=0x9000);
static RoleU64 TextHash1126(const RoleString730& s){
 if(!RoleText730(s))return 0;RoleU64 h=14695981039346656037ull;
 for(int i=0;i<s.count-1;++i){h^=s.data[i];h*=1099511628211ull;}return h;
}
static bool ItemsSnapshot1126(const RoleArray1020& a,LoadoutRow1126* rows,RoleU32* truncated){
 if(a.count<0||a.count>64||a.capacity<a.count||a.capacity>4096||(a.count&&!a.data))return false;
 if(a.count>12)*truncated=1;
 for(int i=0;i<a.count&&i<12;++i){auto p=a.data+i*0x188;
  auto inv=*reinterpret_cast<const RoleU32*>(p+0x18),slot=*reinterpret_cast<const RoleU32*>(p+0x1c);
  if(inv>65535||slot>65535)return false;
  rows[i]={*reinterpret_cast<const RoleU64*>(p),static_cast<unsigned short>(inv),static_cast<unsigned short>(slot),*reinterpret_cast<const RoleU32*>(p+0x20)};
 }return true;
}
static void CaptureActualLoadout1126(void* component,const unsigned char* input,RoleU64 base,bool result,
 unsigned char* givenUser=nullptr,RoleU64 givenOwner=0,RoleU32 kind=0){
 auto current=reinterpret_cast<const RoleU64*>(base+0x10a57400);
 if(current[0]!=1||!current[1])return;
 auto t=reinterpret_cast<LoadoutTrace1126*>(base+0x1452b400);
 RoleU64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
 if(current[9]&&thread!=current[9]){__atomic_fetch_add(&t->foreignThread,1ull,__ATOMIC_RELAXED);return;}
 ++t->sequence;t->magic=0x3136323152444c41ull;t->nonce=current[1];auto n=t->calls++;
 if(n>=4){++t->overflow;++t->sequence;return;}
 auto& e=t->events[n];e.ordinal=n+1;e.thread=thread;e.component=reinterpret_cast<RoleU64>(component);
 e.owner=givenOwner?givenOwner:RoleQ736(e.component,0xa8);e.input=reinterpret_cast<RoleU64>(input);e.result=result;e.reserved=kind;
 auto role=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 e.roleEnable=role->enable;e.roleCode=role->status;
 e.userCode=reinterpret_cast<const UserTrace850*>(base+0x10a575a0)->code;
 if(input||givenUser){
  // 1122 proves these exact source fields. The synchronous native caller owns
  // input and every array during this call. Nothing borrowed escapes as owner.
  // 1122 proves input+108 ONLY for66FDC00's argument. The Pawn ability
  // initializer has a different, not fully typed argument: record its address,
  // never reinterpret it as the inventory initializer's owning structure.
  if(input&&!kind){auto& items=*reinterpret_cast<const RoleArray1020*>(input+0x108);e.inputCount=items.count;
   e.inputCaptured=ItemsSnapshot1126(items,e.rows,&e.truncated);}
  auto& key=*reinterpret_cast<const RoleString730*>(givenUser?givenUser:input+0x20);e.accountHash=TextHash1126(key);
  if(e.accountHash){
   using Manager=void* (*)(void*);using Find=unsigned char* (*)(void*,const RoleString730*);
   // Before the captured GameThread is known, only snapshot the synchronous
   // original arguments; do not issue extra manager calls on an unverified thread.
   auto manager=(!givenUser&&current[9])?reinterpret_cast<Manager>(base+0x63dec10)(component):nullptr;e.manager=reinterpret_cast<RoleU64>(manager);
   auto user=givenUser?givenUser:manager?reinterpret_cast<Find>(base+0x6a58a50)(manager,&key):nullptr;e.user=reinterpret_cast<RoleU64>(user);
   if(user){auto& a=*reinterpret_cast<const RoleArray1020*>(user+0x260);e.userItems=a.count;e.userCaptured=ItemsSnapshot1126(a,e.rows+12,&e.truncated);
    for(int kind=0;kind<2;++kind){auto& b=*reinterpret_cast<const RoleArray1020*>(user+0x270+kind*0x10);
     if(b.count<0||b.count>(kind?2:4)||b.capacity<b.count||b.capacity>64||(b.count&&!b.data)){e.userCaptured=0;continue;}
     (kind?e.skills:e.perks)=b.count;
     for(int i=0;i<b.count;++i){auto a=reinterpret_cast<const RoleAbility1020*>(b.data)+i;
      e.rows[24+kind*4+i]={TextHash1126(a->id),static_cast<unsigned short>(kind+1),static_cast<unsigned short>(a->index),static_cast<RoleU32>(a->id.count)};}
    }
   }
  }
 }
 ++t->sequence;
}
extern "C" bool DndActualLoadoutSource1126(void* component,const unsigned char* input,RoleU64 base){
 using Predicate=bool (*)(void*);bool result=reinterpret_cast<Predicate>(base+0x63e2db0)(component);
 CaptureActualLoadout1126(component,input,base,result);return result;
}
#ifdef DND_ROLE_CONSUMER_INPUT
#ifdef DND_ROLE_V2_AT_PAWN_INPUT
extern "C" void DndV2ForPawn1338(unsigned char*,RoleU64,RoleU64);
#endif
// 1119/1122: exact CALL6806242, native Pawn initializer6805E30, R13=Pawn,
// RSI=live initialization argument, RCX=the actual native User record.
// The normal6A56F00 getter still runs exactly once and returns its original array.
static void SubmitActualUser1249(unsigned char* user,RoleU64 base,RoleU64 pawn){
 auto role=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 auto current=reinterpret_cast<const RoleU64*>(base+0x10a57400);
 RoleU64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
 if(role->enable==1&&role->nonce&&role->attempts==0&&current[0]==1&&current[1]==role->nonce&&thread==current[9]&&user&&pawn){
  RoleString730 account{role->values[0],static_cast<int>(role->lengths[0]),65};
  using Live=bool (*)(RoleU64,RoleU64);auto live=reinterpret_cast<Live>(base+0x10a56990);
  using World=RoleU64 (*)(void*);
  if(RoleEqual730(*reinterpret_cast<const RoleString730*>(user),account)&&live(base,pawn)&&
     RoleEqual730(*reinterpret_cast<const RoleString730*>(pawn+0x850),account)&&
     reinterpret_cast<World>(base+0x63e1d70)(reinterpret_cast<void*>(pawn))==current[6]&&live(base,current[4])){
   auto session=RoleQ736(current[4],0x300);
   if(session)DndRoleLookup736(reinterpret_cast<void*>(session),&account,base);
  }
 }
}
extern "C" const RoleArray1020* DndActualAbilitySource1148(unsigned char* user,const unsigned char* input,RoleU64 base,RoleU64 pawn){
 SubmitActualUser1249(user,base,pawn);
 using Getter=const RoleArray1020* (*)(void*);
 auto original=reinterpret_cast<Getter>(base+0x6a56f00)(user);
#ifdef DND_ROLE_V2_AT_PAWN_INPUT
 DndV2ForPawn1338(user,pawn,base);
#endif
 CaptureActualLoadout1126(user,input,base,true,user,pawn,2);return original;
}
#ifdef DND_ROLE_EARLY_USER_INPUT
// 1122: CALL6805FB0 precedes this same Pawn initializer's item/ability setup.
// RCX/RDX are the ORIGINAL manager/account-key arguments; do not replace RDX
// with the differently typed RSI initialization argument. Native manager update
// mutates the existing same-key record in place (850), never inserts/removes it.
extern "C" unsigned char* DndActualUserLookup1249(void* manager,const RoleString730* key,RoleU64 base,RoleU64 pawn){
 using Find=unsigned char* (*)(void*,const RoleString730*);
 auto original=reinterpret_cast<Find>(base+0x6a58a50)(manager,key);
 SubmitActualUser1249(original,base,pawn);
 return original;
}
#endif
#endif

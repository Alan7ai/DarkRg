// Optional selected-user input adapter. Synchronous native manager mutation;
// never writes PlayerState/UI outputs, perk counts, gameplay flags or phases.
#ifndef DND_ROLE_USER_BODY
struct UserTrace850 {
 RoleU64 attempts,code,manager,record,levelBefore,levelAfter,callbacks,sequence;
 RoleU64 thread,nonce,instance,beforeStateMask;
};
static_assert(sizeof(UserTrace850)==96);
struct UserContext850 {
 RoleU64 base; const RoleProfile730* profile; UserTrace850* trace;const RoleAccount730* selected;
#ifdef DND_ROLE_PS_CLASS_COPY_INPUT
 const RoleLoadoutRecord1031* choices;
#endif
};
struct UserHolder850 { void** vtable; UserContext850* context; };
struct UserBorrow850 {
 void (*invoke)(UserContext850*,void*); RoleU64 padding;
 UserHolder850 inlineObject; RoleU64 reserved; void* heapObject;
};
static_assert(sizeof(UserBorrow850)==0x30);
static_assert(__builtin_offsetof(UserBorrow850,inlineObject)==0x10);
static_assert(__builtin_offsetof(UserBorrow850,heapObject)==0x28);
extern "C" void DndSelectedUser850(RoleU64,RoleU64,const RoleProfile730*,const RoleAccount730*);
extern "C" UserContext850* DndUserContext850(UserHolder850*);
extern "C" void DndUserApply850(UserContext850*,void*);
#else
extern "C" UserContext850* DndUserContext850(UserHolder850* self){return self->context;}
extern "C" void DndUserApply850(UserContext850* c,void* record) {
 // Native6A650A0 obtains this borrowed context via holder vtable+8 and calls
 // invoke(context,matchedRecord). 838 proves it is used synchronously, not stored.
 auto trace=c->trace;++trace->callbacks;
 if(trace->callbacks!=1 || reinterpret_cast<RoleU64>(record)!=trace->record){trace->code=711;return;}
 using Assign=void* (*)(void*,const RoleString730*);
 auto assign=reinterpret_cast<Assign>(c->base+0x14e82e0);
 auto p=static_cast<unsigned char*>(record);
#ifdef DND_ROLE_USER_CLASS_INPUT
 //841/1559/1561: the normal class input setter owns User+D8 and maintains
 //native class-key registration/history. Use it inside the existing manager
 //transaction, before its normal compare/subscriber publication.
 auto& oldClass=*reinterpret_cast<const RoleString730*>(p+0xd8);
 //1581: this selected native User can have a zero-initialized class FString.
 //6A61730 explicitly supports initialization; unknown nonempty IDs still refuse.
 bool emptyClass=!oldClass.data&&!oldClass.count&&!oldClass.capacity;
 if(!RoleClassInput730(c->profile->design,c->profile->design)||
    (!emptyClass&&!RoleClassInput730(oldClass,c->profile->design))){trace->code=720;return;}
 trace->beforeStateMask|=16; //qualified native class input, not UI acceptance
 if(!RoleEqual730(oldClass,c->profile->design)){
  using SetClass=void (*)(void*,const RoleString730*);
  reinterpret_cast<SetClass>(c->base+0x6a61730)(record,&c->profile->design);
 }
 if(!RoleEqual730(oldClass,c->profile->design)){trace->code=720;return;}
 trace->beforeStateMask|=32; //native setter readback, not capability acceptance
 //1602/1604 and841: User+D0 is a distinct producer INPUT byte. Normal
 //6A91500 reads it through6A53080 into replicated character data+B0.
 //Use the exact EDCCharacterClass converter already used by native6805FDA;
 //do not invent a class number or write PlayerState/equipment/UI outputs.
 using ClassEnum=unsigned char (*)(const RoleString730*);
 auto nativeClass=reinterpret_cast<ClassEnum>(c->base+0x63e88f0)(&c->profile->design);
 *reinterpret_cast<unsigned char*>(p+0xd0)=nativeClass;
 trace->beforeStateMask|=64|(static_cast<RoleU64>(nativeClass)<<16);
#endif
 assign(p+0x38,&c->profile->nickname); // Owning original nickname, other modes preserved.
 assign(p+0x130,&c->profile->character);
 *reinterpret_cast<RoleU32*>(p+0x144)=c->profile->level; // Proven user INPUT, not PS+394.
#ifdef DND_ROLE_LOADOUT
 if(c->selected){
  RoleNative730 api{};api.copyAccount=reinterpret_cast<decltype(api.copyAccount)>(c->base+0x645f180);
  api.destroyAccount=reinterpret_cast<decltype(api.destroyAccount)>(c->base+0x6045730);
  api.freeStringData=reinterpret_cast<decltype(api.freeStringData)>(c->base+0x1559a70);
  RoleUserArrayApi1020 a{reinterpret_cast<decltype(a.destroyPerks)>(c->base+0x603ebe0),reinterpret_cast<decltype(a.destroySkills)>(c->base+0x603ec60)};
  RoleUserItemsApi1029 i{reinterpret_cast<decltype(i.destroyItems)>(c->base+0x603ea30),reinterpret_cast<decltype(i.recordItem)>(c->base+0x6a5d010),reinterpret_cast<decltype(i.resetUidMap)>(c->base+0x6a4e8b0),reinterpret_cast<decltype(i.allocateUidNode)>(c->base+0x17636d0),reinterpret_cast<decltype(i.findUid)>(c->base+0x1ff7fb0),reinterpret_cast<decltype(i.insertUid)>(c->base+0x1ff5230)};
  if(!DndUserLoadoutArrays1020(true,record,c->selected,&api,&a)){trace->code=718;return;}
  if(!DndUserLoadoutItems1029(true,record,c->selected,&api,&i)){trace->code=719;return;}
 }
#ifdef DND_ROLE_PS_CLASS_COPY_INPUT
 else if(c->choices){
  auto role=reinterpret_cast<const RoleRecord736*>(c->base+0x10a57900);
  if(!UserChoices1031(c->base,record,c->choices,role->nonce,c->profile->level)){trace->code=718;return;}
 }
#endif
#endif
}
extern "C" void DndSelectedUser850(RoleU64 base,RoleU64 mode,const RoleProfile730* profile,const RoleAccount730* selected) {
 auto trace=reinterpret_cast<UserTrace850*>(base+0x10a575a0);
 if(__atomic_fetch_add(&trace->attempts,1ull,__ATOMIC_SEQ_CST)!=0)return;
 ++trace->sequence;trace->code=700;
 RoleU64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
 trace->thread=thread;
 auto role=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 trace->nonce=role->nonce;
 using Live=bool (*)(RoleU64,RoleU64);
 auto live=reinterpret_cast<Live>(base+0x10a56990);
 using Instance=RoleU64 (*)(void*);
 RoleU64 gi=reinterpret_cast<Instance>(base+0x63de730)(reinterpret_cast<void*>(mode));
 trace->instance=gi;
 if(!gi || !live(base,gi)){trace->code=701;++trace->sequence;return;}
 RoleU64 manager=RoleQ736(gi,0x368);trace->manager=manager;
 // Existing registered canonical DCUserManager; derived/unknown types refuse.
 if(!manager || !live(base,manager) || !RoleQ736(base+0xe427dc8) ||
    RoleQ736(manager,0x10)!=RoleQ736(base+0xe427dc8)){
  trace->code=702;++trace->sequence;return;
 }
 using Find=unsigned char* (*)(void*,const RoleString730*);
 auto find=reinterpret_cast<Find>(base+0x6a58a50); // Manager receiver; native adds30.
 auto record=find(reinterpret_cast<void*>(manager),&profile->account);
 trace->record=reinterpret_cast<RoleU64>(record);
 if(!record){trace->code=703;++trace->sequence;return;}
 auto& key=*reinterpret_cast<const RoleString730*>(record);
 auto& character=*reinterpret_cast<const RoleString730*>(record+0x130);
 trace->levelBefore=*reinterpret_cast<const RoleU32*>(record+0x144);
 bool empty=character.count==0 || (character.count==1 && character.capacity>=1 && character.data && !character.data[0]);
 bool sameCharacter=RoleEqual730(character,profile->character);
 trace->beforeStateMask=(empty?1ull:0ull)|(sameCharacter?2ull:0ull)|
  (RoleEqual730(*reinterpret_cast<const RoleString730*>(record+0x38),profile->nickname)?4ull:0ull)|
  (trace->levelBefore==profile->level?8ull:0ull);
 if(!RoleEqual730(key,profile->account) ||
    (!empty && !sameCharacter) ||
    trace->levelBefore>0x7fffffffu){trace->code=704;++trace->sequence;return;}
 UserContext850 context{base,profile,trace,selected};
 void* volatile vtable[2];
 vtable[0]=nullptr;vtable[1]=reinterpret_cast<void*>(&DndUserContext850);
 volatile UserBorrow850 borrow;
 borrow.invoke=DndUserApply850;borrow.padding=0;
 borrow.inlineObject.vtable=const_cast<void**>(vtable);borrow.inlineObject.context=&context;
 borrow.reserved=0;borrow.heapObject=nullptr;
 using Update=void (*)(void*,const RoleString730*,UserBorrow850*);
 trace->code=710;
 // Native old-record copy, mutation, compare, per-key/global business publication,
 // old-record destruction. It does not retain this synchronous borrowed closure.
 reinterpret_cast<Update>(base+0x6a650a0)(reinterpret_cast<void*>(manager),&profile->account,const_cast<UserBorrow850*>(&borrow));
 record=find(reinterpret_cast<void*>(manager),&profile->account);
 if(record){
  trace->levelAfter=*reinterpret_cast<const RoleU32*>(record+0x144);
  bool accepted=trace->callbacks==1 && trace->code!=711 && trace->code!=718 && trace->code!=719 && trace->code!=720 &&
#ifdef DND_ROLE_USER_CLASS_INPUT
   RoleEqual730(*reinterpret_cast<const RoleString730*>(record+0xd8),profile->design) &&
#endif
   RoleEqual730(*reinterpret_cast<const RoleString730*>(record),profile->account) &&
   RoleEqual730(*reinterpret_cast<const RoleString730*>(record+0x38),profile->nickname) &&
   RoleEqual730(*reinterpret_cast<const RoleString730*>(record+0x130),profile->character) &&
   trace->levelAfter==profile->level;
  trace->code=accepted?715:716;
 }else trace->code=717;
 ++trace->sequence;
}
#endif

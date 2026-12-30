#pragma once
//844/847: CALL6843AD8 copies the native User to PS+2B0 via6A91500.
//Only normal User INPUT is updated, through its existing native manager
//transaction. The destination is never written here; original copy runs once.
//1644: dedicated page after all original9000 bytes. Original V2 header48/56
//belongs to bag/equip pointers and is NEVER used by this observer.
struct PsCopyTrace1644 {RoleU64 magic,nonce,sequence,calls,ps,source,thread,stage;
 RoleU64 beforeClass,afterClass,copiedClass,expectedClass,lateAttempts,fullReady,roleStatus,userCode;
 RoleU64 beforePerks,beforeSkills,afterPerks,afterSkills,beforeSkill0,beforeSkill1,afterSkill0,afterSkill1;
 RoleU64 expectedReady,expectedPerks,expectedSkills,expectedSkill0,expectedSkill1,beforeSkillIndices,afterSkillIndices,sourceFlags;};
static_assert(sizeof(PsCopyTrace1644)==256);
static RoleU64 PsSkillHash1644(const unsigned char* user,int index){
 auto& a=*reinterpret_cast<const RoleArray1020*>(user+0x280);
 if(a.count<0||a.count>2||a.capacity<a.count||a.capacity>64||(a.count&&!a.data)||index>=a.count)return 0;
 return ClassLinkHash1498(reinterpret_cast<const RoleAbility1020*>(a.data)[index].id);
}
static RoleU64 PsSkillIndices1644(const unsigned char* user){
 auto& a=*reinterpret_cast<const RoleArray1020*>(user+0x280);
 if(a.count<0||a.count>2||a.capacity<a.count||a.capacity>64||(a.count&&!a.data))return ~0ull;
 auto p=reinterpret_cast<const RoleAbility1020*>(a.data);
 return static_cast<RoleU64>(a.count?p[0].index:0xffffffffu)|(static_cast<RoleU64>(a.count>1?p[1].index:0xffffffffu)<<32);
}
static bool PsSelectedChoices1644(const RoleAccount730* account,const RoleLoadoutRecord1031* input){
 for(int kind=0;kind<2;++kind){
  auto& a=*reinterpret_cast<const RoleArray1020*>(reinterpret_cast<const unsigned char*>(account)+(kind?0x108:0xf8));
  int expected=0;unsigned seen=0;
  for(int i=kind?4:0;i<(kind?6:4);++i){if(input->choices[i].index!=static_cast<RoleU32>(i+1)||input->choices[i].units>65)return false;if(input->choices[i].units)++expected;}
  if(a.count!=expected||a.count<0||a.count>(kind?2:4)||a.capacity<a.count||a.capacity>64||(a.count&&!a.data))return false;
  for(int i=0;i<a.count;++i){
   auto& value=reinterpret_cast<const RoleAbility1020*>(a.data)[i];
   if(value.index<(kind?5u:1u)||value.index>(kind?6u:4u)||(seen&(1u<<value.index)))return false;
   auto& choice=input->choices[value.index-1];
   RoleString730 selected{choice.value,static_cast<int>(choice.units),65};
   if(!RoleEqual730(value.id,selected))return false;seen|=1u<<value.index;
  }
 }
 return true;
}
extern "C" RoleU64 DndPsClassCopy1624(void* destination,void* source,RoleU64 ps,RoleU64 base){
 using Copy=RoleU64 (*)(void*,void*);auto original=reinterpret_cast<Copy>(base+0x6a91500);
 auto role=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 auto current=reinterpret_cast<const RoleU64*>(base+0x10a57400);
 RoleU64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
 if(!ps||!source||reinterpret_cast<RoleU64>(destination)!=ps+0x2b0||
    role->enable!=1||!role->nonce||current[0]!=1||current[1]!=role->nonce||thread!=current[9])return original(destination,source);
 using Live=bool (*)(RoleU64,RoleU64);using Context=RoleU64 (*)(void*);
 auto live=reinterpret_cast<Live>(base+0x10a56990);
 if(!live(base,ps)||*reinterpret_cast<const unsigned char*>(ps+0x168)!=3||
    reinterpret_cast<Context>(base+0x63e1d70)(reinterpret_cast<void*>(ps))!=current[6])return original(destination,source);
 RoleProfile730 profile{{role->values[0],static_cast<int>(role->lengths[0]),65},
  {role->values[1],static_cast<int>(role->lengths[1]),65},
  {role->values[2],static_cast<int>(role->lengths[2]),65},
  {role->values[3],static_cast<int>(role->lengths[3]),65},role->level};
 auto user=reinterpret_cast<unsigned char*>(source);
 auto& character=*reinterpret_cast<const RoleString730*>(user+0x130);
 bool empty=character.count==0||(character.count==1&&character.capacity>=1&&character.data&&!character.data[0]);
 if(!RoleText730(profile.account)||!RoleText730(profile.nickname)||!RoleText730(profile.character)||
    !profile.level||profile.level>0x7fffffffu||!RoleClassInput730(profile.design,profile.design)||
    !RoleEqual730(*reinterpret_cast<const RoleString730*>(user),profile.account)||
    (!empty&&!RoleEqual730(character,profile.character)))return original(destination,source);
 auto gi=reinterpret_cast<Context>(base+0x63de730)(reinterpret_cast<void*>(ps));
 if(!gi||!live(base,gi))return original(destination,source);
 auto manager=RoleQ736(gi,0x368);
 if(!manager||!live(base,manager)||!RoleQ736(base+0xe427dc8)||RoleQ736(manager,0x10)!=RoleQ736(base+0xe427dc8))return original(destination,source);
 using Find=void* (*)(void*,const RoleString730*);auto find=reinterpret_cast<Find>(base+0x6a58a50);
 if(find(reinterpret_cast<void*>(manager),&profile.account)!=source)return original(destination,source);
 auto t=reinterpret_cast<PsCopyTrace1644*>(base+0x1452c000);
 if(!t->magic){t->magic=0x3434363153504350ull;t->nonce=role->nonce;}
 if(t->magic!=0x3434363153504350ull||t->nonce!=role->nonce||t->ps)return original(destination,source);
 using Enum=unsigned char (*)(const RoleString730*);
 auto expected=reinterpret_cast<Enum>(base+0x63e88f0)(&profile.design);
 auto before=*reinterpret_cast<const unsigned char*>(user+0xd0);
 auto late=reinterpret_cast<const UserTrace850*>(base+0x10a575a0)->attempts;
 ++t->sequence;t->calls=1;t->ps=ps;t->source=reinterpret_cast<RoleU64>(source);t->thread=thread;
 t->stage=16240;t->beforeClass=before;t->expectedClass=expected;t->lateAttempts=late;t->roleStatus=role->status;
 t->beforePerks=reinterpret_cast<const RoleArray1020*>(user+0x270)->count;
 t->beforeSkills=reinterpret_cast<const RoleArray1020*>(user+0x280)->count;
 t->beforeSkill0=PsSkillHash1644(user,0);t->beforeSkill1=PsSkillHash1644(user,1);t->beforeSkillIndices=PsSkillIndices1644(user);++t->sequence;
 const RoleAccount730* selected=nullptr;
 auto input=reinterpret_cast<const RoleLoadoutRecord1031*>(base+RoleLoadoutRva1031);
 bool configured=input->enable==1&&input->nonce==role->nonce&&input->version==1031;
 RoleU64 expectedPerks=0,expectedSkills=0;
 for(int i=0;i<6;++i){auto& c=input->choices[i];RoleString730 id{c.value,static_cast<int>(c.units),65};
  if(c.index!=static_cast<RoleU32>(i+1)||c.units>65||(c.units&&!RoleText730(id)))configured=false;
  if(c.units)(i<4?expectedPerks:expectedSkills)++;
 }
 RoleString730 skill0{input->choices[4].value,static_cast<int>(input->choices[4].units),65};
 RoleString730 skill1{input->choices[5].value,static_cast<int>(input->choices[5].units),65};
 ++t->sequence;t->expectedReady=configured?1:0;t->expectedPerks=expectedPerks;t->expectedSkills=expectedSkills;
 t->expectedSkill0=ClassLinkHash1498(skill0);t->expectedSkill1=ClassLinkHash1498(skill1);t->sourceFlags=1;++t->sequence;
 auto mode=current[4],session=role->session;
 if(role->status==105&&input->enable==1&&input->nonce==role->nonce&&input->version==1031&&input->accountSubmitted==1&&
    mode&&session&&live(base,mode)&&live(base,session)&&RoleQ736(mode,0x300)==session){
  using Slot=RoleAccount730* (*)(void*,const RoleString730*);
  auto candidate=reinterpret_cast<Slot>(base+0x6686b20)(reinterpret_cast<void*>(session+0x378),&profile.account);
  auto items=candidate?reinterpret_cast<const RoleArray1020*>(reinterpret_cast<const unsigned char*>(candidate)+0xe8):nullptr;
  if(candidate&&RoleEqual730(RoleField730(candidate,0),profile.account)&&
     RoleEqual730(RoleField730(candidate,0x10),profile.nickname)&&
     RoleEqual730(RoleField730(candidate,0xa8),profile.design)&&RoleEqual730(RoleField730(candidate,0xc8),profile.character)&&
     *reinterpret_cast<const RoleU32*>(reinterpret_cast<const unsigned char*>(candidate)+0xdc)==profile.level&&
     *reinterpret_cast<const RoleU32*>(reinterpret_cast<const unsigned char*>(candidate)+0xd8)==input->gender&&
     PsSelectedChoices1644(candidate,input)&&input->expectedItems<=64&&items->count==static_cast<int>(input->expectedItems)&&
     items->capacity>=items->count&&items->capacity<=4096&&(!items->count||items->data))selected=candidate;
 }
 ++t->sequence;t->fullReady=selected?1:0;t->sourceFlags=selected?0:(role->status!=105?1:(!configured||input->accountSubmitted!=1?2:(!mode||!session?3:4)));++t->sequence;
 auto raw=(!selected&&configured)?input:nullptr;
 ++t->sequence;if(raw)t->sourceFlags|=256;++t->sequence;
 bool needs=selected||raw||before!=expected||!RoleEqual730(*reinterpret_cast<const RoleString730*>(user+0xd8),profile.design)||
  !RoleEqual730(*reinterpret_cast<const RoleString730*>(user+0x38),profile.nickname)||
  !RoleEqual730(character,profile.character)||*reinterpret_cast<const RoleU32*>(user+0x144)!=profile.level;
 RoleU64 stage=16241;
 if(needs){
  //Local trace/context leaves the late full-loadout one-shot untouched.
  //A ready selected Session snapshot supplies full arrays through the SAME
  //native owning conversion. If not ready, preserve the working identity path.
  UserTrace850 trace{};trace.record=reinterpret_cast<RoleU64>(source);trace.code=710;
  UserContext850 context{base,&profile,&trace,selected,raw};
  void* volatile vtable[2];vtable[0]=nullptr;vtable[1]=reinterpret_cast<void*>(&DndUserContext850);
  volatile UserBorrow850 borrow;
  borrow.invoke=DndUserApply850;borrow.padding=0;borrow.inlineObject.vtable=const_cast<void**>(vtable);
  borrow.inlineObject.context=&context;borrow.reserved=0;borrow.heapObject=nullptr;
  using Update=void (*)(void*,const RoleString730*,UserBorrow850*);
  reinterpret_cast<Update>(base+0x6a650a0)(reinterpret_cast<void*>(manager),&profile.account,const_cast<UserBorrow850*>(&borrow));
  stage=trace.callbacks==1&&trace.code==710?16242:16243;
  ++t->sequence;t->userCode=trace.code;++t->sequence;
 }
 //The native manager mutates this exact matched record synchronously (849).
 //Never substitute a raw record or a manually assembled destination snapshot.
 auto result=original(destination,source);
 auto after=*reinterpret_cast<const unsigned char*>(user+0xd0);
 auto copied=*reinterpret_cast<const unsigned char*>(reinterpret_cast<RoleU64>(destination)+0xb0);
 ++t->sequence;t->afterClass=after;t->copiedClass=copied;t->stage=stage;
 t->afterPerks=reinterpret_cast<const RoleArray1020*>(user+0x270)->count;
 t->afterSkills=reinterpret_cast<const RoleArray1020*>(user+0x280)->count;
 t->afterSkill0=PsSkillHash1644(user,0);t->afterSkill1=PsSkillHash1644(user,1);t->afterSkillIndices=PsSkillIndices1644(user);
 ++t->sequence;return result;
}

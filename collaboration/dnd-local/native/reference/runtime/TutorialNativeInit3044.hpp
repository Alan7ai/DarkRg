#pragma once
//3042: retained AccountData alone did not initialize the visible/active role.
//Reuse the already verified base-copy1537 and User transaction850 contracts.
//No PlayerState/UI/output assignment, synthetic completion, or inventory clear.
struct TutorialInitEvent3044 {RoleU64 calls,status,pawn,source,beforeLevel,afterLevel;};
struct alignas(8) TutorialInit3044 {
 RoleU64 magic,nonce;RoleU32 originalCharacterUnits,reserved;
 unsigned short originalCharacter[65];unsigned short padding[3];
 TutorialInitEvent3044 baseCopy,classEnum,psCopy;
 UserTrace850 user;
};
static_assert(sizeof(TutorialInit3044)<0xd00);
static_assert(sizeof(TutorialInit3044)==400);
static_assert(__builtin_offsetof(TutorialInit3044,baseCopy)==160);
static_assert(__builtin_offsetof(TutorialInit3044,classEnum)==208);
static_assert(__builtin_offsetof(TutorialInit3044,psCopy)==256);
static_assert(__builtin_offsetof(TutorialInit3044,user)==304);
static constexpr RoleU64 TutorialInitRva3044=0x1452c300;
static void CaptureTutorialOriginal3044(RoleU64 base,const RoleAccount730* original){
 auto s=reinterpret_cast<const TutorialInputState2997*>(base+TutorialInputStateRva2997);
 auto t=reinterpret_cast<TutorialInit3044*>(base+TutorialInitRva3044);
 if(t->magic||!s->nonce||!original)return;
 t->magic=0x3434303354494e49ull;t->nonce=s->nonce;
 auto& id=RoleField730(original,0xc8);
 if(RoleText730(id)){t->originalCharacterUnits=id.count;for(int i=0;i<id.count;++i)t->originalCharacter[i]=id.data[i];}
}
static const RoleAccount730* TutorialSelectedAccount3044(RoleU64 base,RoleProfile730* profile){
 auto s=reinterpret_cast<const TutorialInputState2997*>(base+TutorialInputStateRva2997);
 auto t=reinterpret_cast<const TutorialInit3044*>(base+TutorialInitRva3044);
 if(s->enable!=1||s->status!=6||!s->nativeSetterCompleted||!s->nonce||t->magic!=0x3434303354494e49ull||t->nonce!=s->nonce)return nullptr;
 using Thread=bool (*)();if(!*reinterpret_cast<const unsigned char*>(base+0xe1595dc)||!reinterpret_cast<Thread>(base+0x1562d30)())return nullptr;
 if(!SnapshotLive3031(base,s->session))return nullptr;
 RoleString730* fields[]={&profile->account,&profile->nickname,&profile->character,&profile->design};
 for(unsigned i=0;i<4;++i)*fields[i]={s->selected.values[i],int(s->selected.lengths[i]),65};
 profile->level=s->selected.level;
 using Find=RoleAccount730* (*)(void*,const RoleString730*);
 //6686B20 is the noninserting map lookup; no absent default account is created.
 auto account=reinterpret_cast<Find>(base+0x6686b20)(reinterpret_cast<void*>(s->session+0x378),&profile->account);
 if(!account||!RoleEqual730(RoleField730(account,0),profile->account)||
    !RoleEqual730(RoleField730(account,0xa8),profile->design)||!RoleEqual730(RoleField730(account,0xc8),profile->character)||
    *reinterpret_cast<const RoleU32*>(account->bytes+0xdc)!=profile->level)return nullptr;
 return account;
}
static bool TutorialPawn3044(RoleU64 base,RoleU64 pawn,const RoleProfile730& profile){
 return SnapshotIsA3031(base,pawn,0x623a460)&&*reinterpret_cast<const unsigned char*>(pawn+0x168)==3&&
  RoleEqual730(*reinterpret_cast<const RoleString730*>(pawn+0x850),profile.account);
}
#ifdef DND_TUTORIAL_FULL_NICKNAME
static void TutorialUserName3052(UserContext850* context,void* record){
 DndUserApply850(context,record);
 if(context->trace->callbacks==1&&context->trace->code==0&&context->trace->record==reinterpret_cast<RoleU64>(record)){
  using Assign=void* (*)(void*,const RoleString730*);
  reinterpret_cast<Assign>(context->base+0x14e82e0)(static_cast<unsigned char*>(record)+0x48,&context->profile->nickname);
 }
}
#endif
static bool ApplyTutorialUser3044(RoleU64 base,RoleU64 manager,unsigned char* source,
 const RoleAccount730* selected,const RoleProfile730& profile){
 auto t=reinterpret_cast<TutorialInit3044*>(base+TutorialInitRva3044);
 using Find=unsigned char* (*)(void*,const RoleString730*);auto find=reinterpret_cast<Find>(base+0x6a58a50);
 if(!source||!SnapshotLive3031(base,manager)||!*reinterpret_cast<const RoleU64*>(base+0xe427dc8)||
    *reinterpret_cast<const RoleU64*>(manager+0x10)!=*reinterpret_cast<const RoleU64*>(base+0xe427dc8)||
    find(reinterpret_cast<void*>(manager),&profile.account)!=source||
    !RoleEqual730(*reinterpret_cast<const RoleString730*>(source),profile.account))return false;
 auto& oldId=*reinterpret_cast<const RoleString730*>(source+0x130);
 bool empty=oldId.count==0||(oldId.count==1&&oldId.data&&!oldId.data[0]);
 RoleString730 generated{t->originalCharacter,int(t->originalCharacterUnits),65};
 if(!empty&&!RoleEqual730(oldId,profile.character)&&!RoleEqual730(oldId,generated))return false;
 if(!t->user.attempts){
  t->user.attempts=1;t->user.record=reinterpret_cast<RoleU64>(source);t->user.manager=manager;
  t->user.levelBefore=*reinterpret_cast<const RoleU32*>(source+0x144);
  UserContext850 context{base,&profile,&t->user,selected};
  void* volatile vtable[2];vtable[0]=nullptr;vtable[1]=reinterpret_cast<void*>(&DndUserContext850);
  volatile UserBorrow850 borrow;
  borrow.invoke=
#ifdef DND_TUTORIAL_FULL_NICKNAME
   TutorialUserName3052;
#else
   DndUserApply850;
#endif
  borrow.padding=0;
  borrow.inlineObject.vtable=const_cast<void**>(vtable);borrow.inlineObject.context=&context;
  borrow.reserved=0;borrow.heapObject=nullptr;
  using Update=void (*)(void*,const RoleString730*,UserBorrow850*);
  reinterpret_cast<Update>(base+0x6a650a0)(reinterpret_cast<void*>(manager),&profile.account,const_cast<UserBorrow850*>(&borrow));
  t->user.levelAfter=*reinterpret_cast<const RoleU32*>(source+0x144);
 }
 return t->user.callbacks==1&&t->user.code!=711&&t->user.code!=718&&t->user.code!=719&&t->user.code!=720&&
  RoleEqual730(*reinterpret_cast<const RoleString730*>(source+0xd8),profile.design)&&
  RoleEqual730(*reinterpret_cast<const RoleString730*>(source+0x130),profile.character)&&
  *reinterpret_cast<const RoleU32*>(source+0x144)==profile.level;
}
extern "C" void* DndTutorialBaseCopy3044(void* pawn,const unsigned char* params,RoleU64 base){
 using Copy=void* (*)(void*,const void*);auto original=reinterpret_cast<Copy>(base+0x64ecb10);
 RoleProfile730 profile{};auto selected=TutorialSelectedAccount3044(base,&profile);
 if(!params||!selected||!TutorialPawn3044(base,reinterpret_cast<RoleU64>(pawn),profile)||
    !RoleEqual730(*reinterpret_cast<const RoleString730*>(params+0x20),profile.account)||
    !RoleClassInput730(*reinterpret_cast<const RoleString730*>(params+0xc8),profile.design))return original(pawn,params);
 auto& e=reinterpret_cast<TutorialInit3044*>(base+TutorialInitRva3044)->baseCopy;
 ++e.calls;e.pawn=reinterpret_cast<RoleU64>(pawn);e.source=reinterpret_cast<RoleU64>(params);
 e.beforeLevel=*reinterpret_cast<const RoleU32*>(params+0xfc);
 //64ECB10 reads ONLY params+20 E8, then tail-calls normal6047C20 owning
 //assignment. The stack view borrows the native selected base block; it is
 //never destroyed or retained. Other task parameters are left untouched.
 alignas(8) unsigned char view[0x108];
 for(unsigned i=0;i<0x20;++i)view[i]=params[i];
 for(unsigned i=0;i<0xe8;++i)view[0x20+i]=selected->bytes[i];
 auto result=original(pawn,view);
 e.afterLevel=*reinterpret_cast<const RoleU32*>(reinterpret_cast<RoleU64>(pawn)+0x94c);
 e.status=RoleEqual730(*reinterpret_cast<const RoleString730*>(reinterpret_cast<RoleU64>(pawn)+0x918),profile.design)&&e.afterLevel==profile.level?100:2;
 return result;
}
extern "C" unsigned char DndTutorialClassEnum3044(const RoleString730* source,RoleU64 pawn,RoleU64 base){
 using Convert=unsigned char (*)(const RoleString730*);auto original=reinterpret_cast<Convert>(base+0x63e88f0);
 RoleProfile730 profile{};auto selected=TutorialSelectedAccount3044(base,&profile);
 if(!source||!selected||!TutorialPawn3044(base,pawn,profile)||!RoleClassInput730(*source,profile.design)||
    reinterpret_cast<RoleU64>(source)<0xa8||!RoleEqual730(*reinterpret_cast<const RoleString730*>(reinterpret_cast<RoleU64>(source)-0xa8),profile.account)||
    !RoleEqual730(*reinterpret_cast<const RoleString730*>(pawn+0x918),profile.design))return original(source);
 auto& e=reinterpret_cast<TutorialInit3044*>(base+TutorialInitRva3044)->classEnum;
 ++e.calls;e.pawn=pawn;e.source=reinterpret_cast<RoleU64>(source);
 auto result=original(&profile.design);e.status=100;return result;
}
extern "C" RoleU64 DndTutorialPsCopy3044(void* destination,unsigned char* source,RoleU64 ps,RoleU64 base){
 using Copy=RoleU64 (*)(void*,void*);auto original=reinterpret_cast<Copy>(base+0x6a91500);
 RoleProfile730 profile{};auto selected=TutorialSelectedAccount3044(base,&profile);
 if(!source||!selected||reinterpret_cast<RoleU64>(destination)!=ps+0x2b0||!SnapshotLive3031(base,ps)||
    !RoleEqual730(*reinterpret_cast<const RoleString730*>(source),profile.account))return original(destination,source);
 auto t=reinterpret_cast<TutorialInit3044*>(base+TutorialInitRva3044);auto& e=t->psCopy;
 ++e.calls;e.pawn=ps;e.source=reinterpret_cast<RoleU64>(source);e.beforeLevel=*reinterpret_cast<const RoleU32*>(source+0x144);
 using Manager=RoleU64 (*)(void*);auto manager=reinterpret_cast<Manager>(base+0x63dec10)(reinterpret_cast<void*>(ps));
 using Find=unsigned char* (*)(void*,const RoleString730*);auto find=reinterpret_cast<Find>(base+0x6a58a50);
 if(!SnapshotLive3031(base,manager)||!*reinterpret_cast<const RoleU64*>(base+0xe427dc8)||
    *reinterpret_cast<const RoleU64*>(manager+0x10)!=*reinterpret_cast<const RoleU64*>(base+0xe427dc8)||
    find(reinterpret_cast<void*>(manager),&profile.account)!=source){e.status=3;return original(destination,source);}
 // Native manager850 performs old-record copy, mutation, comparison,
 // subscriber publication and destruction. Reuse its tested field/array
 // mutation callback instead of directly writing replicated/UI results.
 bool applied=ApplyTutorialUser3044(base,manager,source,selected,profile);
 e.afterLevel=*reinterpret_cast<const RoleU32*>(source+0x144);
 e.status=applied?100:5;
 return original(destination,source);
}

//3112: reuse the most recent same-account native initialization association,
//then require a live possessed/acknowledged actor of the same selected role,
//World and GameMode. No object scan, spawn or notification is introduced.
static RoleU64 TutorialCurrentPawn3112(RoleU64 base,RoleU64 acceptedGameMode){
 auto state=reinterpret_cast<const TutorialInputState2997*>(base+TutorialInputStateRva2997);
 auto init=reinterpret_cast<const TutorialInit3044*>(base+TutorialInitRva3044);
 struct Trace {RoleU64 fields[14],candidatePawn,controller,initializationCalls,selectedCurrentPawn;};
 auto trace=reinterpret_cast<Trace*>(base+0x1452c800);auto pawn=init->baseCopy.pawn;
 trace->candidatePawn=pawn;trace->initializationCalls=init->baseCopy.calls;
 if(init->magic!=0x3434303354494e49ull||init->nonce!=state->nonce)return 0;
 auto owner=reinterpret_cast<const AvatarOwner3112*>(base+AvatarOwnerRva3112);unsigned serial=0;
 bool ownerValid=owner->magic==0x32313133524e574full&&owner->nonce==state->nonce&&
  SnapshotLive3031(base,owner->controller,&serial)&&serial==owner->serial&&
  *reinterpret_cast<const RoleU32*>(owner->controller+0xc)==owner->index&&
  *reinterpret_cast<const RoleU64*>(owner->controller+0x348)==owner->localPlayer&&SnapshotLive3031(base,owner->localPlayer);
 if(ownerValid){auto current=*reinterpret_cast<const RoleU64*>(owner->controller+0x2e8);ownerValid=SnapshotController3112(base,current)==owner->controller;if(ownerValid)pawn=current;}
 if(!ownerValid&&(init->baseCopy.status!=100||init->classEnum.status!=100||init->classEnum.pawn!=pawn))return 0;
 RoleProfile730 profile{};if(!TutorialSelectedAccount3044(base,&profile)||!TutorialPawn3044(base,pawn,profile)||
    !RoleEqual730(*reinterpret_cast<const RoleString730*>(pawn+0x938),profile.character)||
    !RoleEqual730(*reinterpret_cast<const RoleString730*>(pawn+0x918),profile.design))return 0;
 using GetWorld=RoleU64 (*)(void*);
 auto entry=reinterpret_cast<const TutorialSnapshots3031*>(base+TutorialSnapshotsRva3031);
 if(reinterpret_cast<GetWorld>(base+0x63e1d70)(reinterpret_cast<void*>(pawn))!=entry->entry.world||
    reinterpret_cast<GetWorld>(base+0x306f740)(reinterpret_cast<void*>(pawn))!=acceptedGameMode)return 0;
 trace->controller=SnapshotController3112(base,pawn);return trace->controller?pawn:0;
}

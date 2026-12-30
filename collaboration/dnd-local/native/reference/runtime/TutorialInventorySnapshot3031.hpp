#pragma once
// Native inventory snapshots only. No item generation/movement, qualification
// override or synthesized extraction. Values/KeyByIndex:3023; ItemInfo298 and
// native owning ItemData export6973F60:3024. One entry and one accepted-exit
// capture live until this controlled client exits; no borrowed item array escapes.
struct alignas(8) SnapshotRow3031 {RoleU64 uid;RoleU32 inventory,slot;alignas(8) unsigned char data[0x1f0];};
static_assert(sizeof(SnapshotRow3031)==0x200);
struct alignas(8) InventorySnapshot3031 {
 RoleU64 sequence,status,attempts,thread,pawn,world,gameMode,accountSession;
 RoleU32 pawnIndex,pawnSerial,itemCount,bagCount,equipCount,reserved;
 SnapshotRow3031 rows[64];
};
static_assert(__builtin_offsetof(InventorySnapshot3031,rows)==88);
struct alignas(8) TutorialSnapshots3031 {RoleU64 magic,nonce;InventorySnapshot3031 entry,final;};
static_assert(sizeof(TutorialSnapshots3031)<0x11000);
static constexpr RoleU64 TutorialSnapshotsRva3031=0x1452d000;
static bool SnapshotLive3031(RoleU64 base,RoleU64 object,unsigned* serial=nullptr){
 if(object<0x10000||object%8)return false;
 int index=*reinterpret_cast<const int*>(object+0xc),n=*reinterpret_cast<const int*>(base+0xe230008);
 if(index<0||index>=n||n>4000000)return false;
 auto chunks=*reinterpret_cast<const RoleU64*>(base+0xe230000);if(!chunks)return false;
 auto chunk=*reinterpret_cast<const RoleU64*>(chunks+(unsigned(index)>>16)*8);if(!chunk)return false;
 auto row=chunk+(unsigned(index)&65535u)*24;
 if(*reinterpret_cast<const RoleU64*>(row+8)!=object||
    ((*reinterpret_cast<const RoleU64*>(row)>>32)&0x10200000ull))return false;
 // UObject serials are allocated lazily when a weak reference is created.
 //3041: this same-run live Session had a matching registry pointer and serial0.
 // Require a serial only when retaining a Pawn identity across two captures;
 // pointer/index/flags still qualify every ordinary live-object check.
 auto s=*reinterpret_cast<const unsigned*>(row+16);if(serial&&!s)return false;if(serial)*serial=s;return true;
}
static bool SnapshotIsA3031(RoleU64 base,RoleU64 object,RoleU64 getter){
 if(!SnapshotLive3031(base,object))return false;
 using Class=RoleU64 (*)(bool);auto canonical=reinterpret_cast<Class>(base+getter)(false);
 if(!canonical)return false;
 auto actual=*reinterpret_cast<const RoleU64*>(object+0x10);
 int depth=*reinterpret_cast<const int*>(canonical+0x38);
 if(!actual||depth<0||depth>*reinterpret_cast<const int*>(actual+0x38))return false;
 auto supers=*reinterpret_cast<const RoleU64*>(actual+0x30);
 return supers&&*reinterpret_cast<const RoleU64*>(supers+depth*8)==canonical+0x30;
}
static bool SnapshotInventory3031(RoleU64 base,RoleU64 pawn,RoleU64 component,unsigned inv,
 InventorySnapshot3031* out){
 using Find=RoleU64 (*)(void*,unsigned char);
 auto inventory=reinterpret_cast<Find>(base+0x64b9590)(reinterpret_cast<void*>(component),static_cast<unsigned char>(inv));
 if(!SnapshotIsA3031(base,inventory,0x61bf3b0)||
    *reinterpret_cast<const RoleU64*>(inventory+0x20)!=component||
    *reinterpret_cast<const RoleU64*>(inventory+0x140)!=pawn||
    *reinterpret_cast<const unsigned char*>(inventory+0x88)!=inv){out->status=10;return false;}
 // Native complete state: InventoryData148 -> Items110. Each native
 // FDCInventoryDataElement2A8 already supplies IndexC and ItemInfo10;
 // ItemInfo.Id8 is the same FDCItemId8 used by the native inventory key.
 // No occupied-cell traversal, placement reconstruction or size rule here.
 auto elements=*reinterpret_cast<const RoleArray1020*>(inventory+0x258);
 int allocated=*reinterpret_cast<const int*>(inventory+0xf8),free=*reinterpret_cast<const int*>(inventory+0x124);
 if(elements.count<0||elements.count>64||elements.capacity<elements.count||elements.capacity>4096||
    (elements.count&&!elements.data)||allocated<0||allocated>512||free<0||free>allocated||
    allocated-free!=elements.count||out->itemCount+elements.count>64){out->status=11;return false;}
 unsigned observed=0;
 for(int i=0;i<elements.count;++i){
  auto element=elements.data+static_cast<RoleU64>(i)*0x2a8;
  int slot=*reinterpret_cast<const int*>(element+0xc);
  auto info=element+0x10;
  auto uid=*reinterpret_cast<const RoleU64*>(info+8);
  if(!uid){out->status=12;return false;}
  for(unsigned j=0;j<out->itemCount;++j)if(out->rows[j].uid==uid){out->status=13;return false;}
  if(inv==2?(slot<0||slot>=50):(slot<1||slot>23)){
   out->rows[out->itemCount].uid=uid;out->reserved=0x80000000u|(inv<<16)|static_cast<unsigned>(slot&65535);
   out->status=14;return false;
  }
  auto& row=out->rows[out->itemCount];row.uid=uid;row.inventory=inv;row.slot=slot;
  using Export=void* (*)(void*,const void*);
  auto result=reinterpret_cast<Export>(base+0x6973f60)(row.data,info);
  ++out->itemCount; // native owning output exists even if validation fails
  if(result!=row.data||*reinterpret_cast<const RoleU64*>(row.data)!=uid||
     !*reinterpret_cast<const RoleU32*>(row.data+0x20)){out->status=15;return false;}
  ++observed;
 }
 if(observed!=static_cast<unsigned>(elements.count)){out->status=16;return false;}
 if(inv==2)out->bagCount=observed;else out->equipCount=observed;
 return true;
}
//3110/3111: APawn.GetController native exec reads +2D8. Existing direct
//LocalPlayer evidence uses Controller.PawnPrivate2E8/AcknowledgedPawn350.
static RoleU64 SnapshotController3112(RoleU64 base,RoleU64 pawn){
 if(!SnapshotIsA3031(base,pawn,0x623a460))return 0;
 auto controller=*reinterpret_cast<const RoleU64*>(pawn+0x2d8);
 if(!SnapshotLive3031(base,controller)||*reinterpret_cast<const RoleU64*>(controller+0x2e8)!=pawn||
    *reinterpret_cast<const RoleU64*>(controller+0x350)!=pawn||
    !SnapshotLive3031(base,*reinterpret_cast<const RoleU64*>(controller+0x348)))return 0;
 return controller;
}
struct AvatarOwner3112 {RoleU64 magic,nonce,controller,localPlayer;RoleU32 index,serial;RoleU64 reserved[3];};
static_assert(sizeof(AvatarOwner3112)==64);
static constexpr RoleU64 AvatarOwnerRva3112=0x1452c900;
static void SnapshotOwner3112(RoleU64 base,RoleU64 pawn,RoleU64 nonce){
 auto controller=SnapshotController3112(base,pawn);unsigned serial=0;
 if(!controller||!SnapshotLive3031(base,controller,&serial))return;
 auto owner=reinterpret_cast<AvatarOwner3112*>(base+AvatarOwnerRva3112);
 if(owner->magic)return; // keep the first verified local owner; avatar may change
 owner->nonce=nonce;owner->controller=controller;owner->localPlayer=*reinterpret_cast<const RoleU64*>(controller+0x348);
 owner->index=*reinterpret_cast<const RoleU32*>(controller+0xc);owner->serial=serial;
 __atomic_store_n(&owner->magic,0x32313133524e574full,__ATOMIC_RELEASE);
}
static void SnapshotPlayer3031(RoleU64 base,RoleU64 pawn,bool final,RoleU64 acceptedGameMode=0){
 auto state=reinterpret_cast<const TutorialInputState2997*>(base+TutorialInputStateRva2997);
 if(state->enable!=1||!state->nonce||state->status!=6||state->nativeSetterCompleted!=1)return;
 using Thread=bool (*)();if(!*reinterpret_cast<const unsigned char*>(base+0xe1595dc)||!reinterpret_cast<Thread>(base+0x1562d30)())return;
 if(!SnapshotIsA3031(base,pawn,0x623a460))return;
 RoleString730 account{state->selected.values[0],int(state->selected.lengths[0]),65};
 if(!RoleEqual730(*reinterpret_cast<const RoleString730*>(pawn+0x850),account))return;
 RoleString730 characterId{state->selected.values[2],int(state->selected.lengths[2]),65};
 RoleString730 classId{state->selected.values[3],int(state->selected.lengths[3]),65};
 if(!RoleEqual730(*reinterpret_cast<const RoleString730*>(pawn+0x938),characterId)||
    !RoleEqual730(*reinterpret_cast<const RoleString730*>(pawn+0x918),classId)||
    *reinterpret_cast<const RoleU32*>(pawn+0x94c)!=state->selected.level)return;
 auto snapshots=reinterpret_cast<TutorialSnapshots3031*>(base+TutorialSnapshotsRva3031);
 auto out=final?&snapshots->final:&snapshots->entry;
 if(out->attempts++)return;
 ++out->sequence;out->status=1;snapshots->magic=0x31333033564e4954ull;snapshots->nonce=state->nonce;
 __asm__ volatile("movq %%gs:0x48, %0":"=r"(out->thread));
 out->pawn=pawn;out->pawnIndex=*reinterpret_cast<const unsigned*>(pawn+0xc);
 if(!SnapshotLive3031(base,pawn,&out->pawnSerial)){out->status=2;++out->sequence;return;}
 using World=RoleU64 (*)(void*);
 out->world=reinterpret_cast<World>(base+0x63e1d70)(reinterpret_cast<void*>(pawn));
 out->gameMode=reinterpret_cast<World>(base+0x306f740)(reinterpret_cast<void*>(pawn));
 out->accountSession=state->session;
 if(!SnapshotLive3031(base,state->session)){out->status=6;++out->sequence;return;}
 using FindAccount=RoleAccount730* (*)(void*,const RoleString730*);
 auto nativeAccount=reinterpret_cast<FindAccount>(base+0x6686b20)(reinterpret_cast<void*>(state->session+0x378),&account);
 RoleString730 character{state->selected.values[2],int(state->selected.lengths[2]),65};
 if(!nativeAccount||!RoleEqual730(RoleField730(nativeAccount,0xc8),character)||
    !out->world||!out->gameMode||*reinterpret_cast<const unsigned char*>(pawn+0x168)!=3){out->status=3;++out->sequence;return;}
 if(final&&(snapshots->entry.status!=100||out->world!=snapshots->entry.world||
    out->gameMode!=snapshots->entry.gameMode||out->gameMode!=acceptedGameMode||
    out->accountSession!=snapshots->entry.accountSession||!SnapshotController3112(base,pawn))){out->status=4;++out->sequence;return;}
 // An avatar may be replaced within the same World. Correlate its verified
 // selected character, not the lifetime of the original actor pointer.
 out->reserved=1u|(final?2u:0u);
 if(!final)SnapshotOwner3112(base,pawn,state->nonce);
 auto component=*reinterpret_cast<const RoleU64*>(pawn+0xae0);
 //3050: actual DCPlayerInventoryComponent inherits InventoryComponentV2;
 //EquipmentComponentV2 is a separate type. ClassParamsBE14410 ->61BD530.
 if(!SnapshotIsA3031(base,component,0x61bd530)||*reinterpret_cast<const RoleU64*>(component+0xa8)!=pawn){out->status=5;++out->sequence;return;}
 if(SnapshotInventory3031(base,pawn,component,2,out)&&SnapshotInventory3031(base,pawn,component,3,out))out->status=100;
 ++out->sequence;
}

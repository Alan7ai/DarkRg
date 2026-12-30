#pragma once
#include "NativeItemDataV21300.hpp"
// One default-off diagnostic substitution at the proven Blueprint native exec
// CALL61D5A60 ->64AA020. Preserve the native return; no object/phase writes,
// synthesized success or persistent database changes. The direct Pawn mode
// below separately qualifies and clears exactly the two initial inventories.
struct V2ItemsEvent1302 {RoleU64 ordinal,thread,component,pawn,inventory,originalCount,convertedCount,originalUid,selectedUid,result,status,reserved;};
struct V2ItemsTrace1302 {RoleU64 magic,nonce,sequence,calls,overflow,attemptMask,reserved[2];V2ItemsEvent1302 events[4];};
static_assert(sizeof(V2ItemsEvent1302)==96&&sizeof(V2ItemsTrace1302)==448);
static_assert(0x8e40+sizeof(V2ItemsTrace1302)==0x9000);
static RoleU64 EligibleV2Pawn1302(void* component,RoleU64 base,unsigned* rejection=nullptr){
 auto current=reinterpret_cast<const RoleU64*>(base+0x10a57400);
 auto role=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 auto input=reinterpret_cast<const RoleLoadoutRecord1031*>(base+RoleLoadoutRva1031);
 RoleU64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
 auto reject=[&](unsigned code)->RoleU64{if(rejection)*rejection=code;return 0;};
 if(rejection)*rejection=0;
 if(!component)return reject(1);
 if(current[0]!=1)return reject(2);
 if(role->enable!=1)return reject(3);
 if(!role->nonce||role->nonce!=current[1])return reject(4);
 if(input->enable!=1)return reject(5);
 if(input->nonce!=role->nonce)return reject(6);
 if(input->version!=1031)return reject(7);
 if(thread!=current[9])return reject(8);
 using Live=bool (*)(RoleU64,RoleU64);auto live=reinterpret_cast<Live>(base+0x10a56990);
 if(!live(base,reinterpret_cast<RoleU64>(component)))return reject(9);
 auto pawn=RoleQ736(reinterpret_cast<RoleU64>(component),0xa8);
 RoleString730 account{role->values[0],static_cast<int>(role->lengths[0]),65};
 using World=RoleU64 (*)(void*);
 if(!live(base,pawn))return reject(10);
 if(!live(base,current[4]))return reject(11);
 if(RoleQ736(pawn,0xae0)!=reinterpret_cast<RoleU64>(component))return reject(12);
 if(!RoleEqual730(*reinterpret_cast<const RoleString730*>(pawn+0x850),account))return reject(13);
 if(*reinterpret_cast<const unsigned char*>(pawn+0x168)!=3)return reject(14);
 if(reinterpret_cast<World>(base+0x63e1d70)(reinterpret_cast<void*>(pawn))!=current[6])return reject(15);
 return pawn;
}
#ifdef DND_ROLE_V2_EXPLICIT_SLOT
// Only CALL64AA151 in native AddItemDatas supplies ItemData1F0 in its preserved
// RDI. The bridge forwards it as argument5. Never infer it from ItemInfo layout.
extern "C" bool DndV2Slot1423(void* context,void* info,void* inventory,RoleU64 base,const unsigned char* source){
 using Automatic=bool (*)(void*,void*,void*);
 auto automatic=reinterpret_cast<Automatic>(base+0x66ea900);
 auto t=reinterpret_cast<V2ItemsTrace1302*>(base+0x1452be40);auto& scope=t->events[2];
 auto role=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 RoleU64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
 auto address=reinterpret_cast<RoleU64>(source);
 if(t->magic!=0x3230333156325449ull||t->nonce!=role->nonce||scope.status!=1415||
    scope.thread!=thread||!source||!scope.originalUid||address<scope.originalUid||
    scope.convertedCount>64||((address-scope.originalUid)%0x1f0)||
    (address-scope.originalUid)/0x1f0>=scope.convertedCount||
    reinterpret_cast<RoleU64>(inventory)!=scope.reserved||!info||!context||
    EligibleV2Pawn1302(reinterpret_cast<void*>(scope.component),base)!=scope.pawn)
  return automatic(context,info,inventory);
 auto index=(address-scope.originalUid)/0x1f0;
 auto inv=*reinterpret_cast<const RoleU32*>(source+0x18),slot=*reinterpret_cast<const RoleU32*>(source+0x1c);
 // These are input bounds only. Native inventory checks class, footprint,
 // occupation and the actual chosen slot; no qualification result is written.
 if(inv!=scope.inventory||(inv==2?slot>=50:inv!=3||slot<1||slot>23)||
    RoleQ736(scope.reserved,0x20)!=scope.component||
    *reinterpret_cast<const unsigned char*>(scope.reserved+0x88)!=inv||
    (scope.ordinal&(1ull<<index)))return false;
 scope.ordinal|=1ull<<index;++scope.result;scope.selectedUid=*reinterpret_cast<const RoleU64*>(source);
 using Explicit=bool (*)(void*,void*,void*,int);
 //1421 delegates to native66EA5B0 with an owning local out-slot. Same borrowed
 // native context is finalized/destroyed by the unchanged AddItemDatas caller.
 return reinterpret_cast<Explicit>(base+0x66ea590)(context,info,inventory,static_cast<int>(slot));
}
#endif
extern "C" bool DndV2Items1302(void* component,unsigned char inventory,const RoleArray1020* original,RoleU64 base){
 using Consume=bool (*)(void*,unsigned char,const RoleArray1020*);
 auto consume=reinterpret_cast<Consume>(base+0x64aa020);
 auto pawn=original?EligibleV2Pawn1302(component,base):0;
 if(!pawn)return consume(component,inventory,original);
 auto role=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 auto input=reinterpret_cast<const RoleLoadoutRecord1031*>(base+RoleLoadoutRva1031);
 RoleU64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
 auto t=reinterpret_cast<V2ItemsTrace1302*>(base+0x1452be40);
 if(!t->magic){t->magic=0x3230333156325449ull;t->nonce=role->nonce;}
 if(t->magic!=0x3230333156325449ull||t->nonce!=role->nonce)return consume(component,inventory,original);
 ++t->sequence;auto n=t->calls++;V2ItemsEvent1302 scratch{};auto& e=n<4?t->events[n]:scratch;if(n>=4)++t->overflow;
 e.ordinal=n+1;e.thread=thread;e.component=reinterpret_cast<RoleU64>(component);e.pawn=pawn;e.inventory=inventory;e.status=1;
 bool originalValid=original->count>=0&&original->count<=64&&original->capacity>=original->count&&original->capacity<=4096&&(!original->count||original->data);
 if(originalValid){e.originalCount=original->count;if(original->count)e.originalUid=*reinterpret_cast<const RoleU64*>(original->data);}
 bool replaced=false;RoleArray1020 old{},converted{};
 auto oldApi=NativeItems1031(base);
 NativeItemDataApi1300 v2Api{oldApi.allocate,oldApi.free,
  reinterpret_cast<decltype(NativeItemDataApi1300::construct)>(base+0x635a2f0),
  reinterpret_cast<decltype(NativeItemDataApi1300::convert)>(base+0x6714df0),
  reinterpret_cast<decltype(NativeItemDataApi1300::destroy)>(base+0x603f5a0)};
 if(!originalValid)e.status=101;
 else if(inventory!=2&&inventory!=3)e.status=102;
 else if(t->attemptMask&(1ull<<inventory))e.status=103;
 else{
  t->attemptMask|=1ull<<inventory;
  auto parsed=ConvertNativeItems1027(input->wire,input->wireBytes,input->expectedItems,&oldApi,&old);
  e.status=1100+static_cast<RoleU64>(parsed);
  if(parsed==NativeItemsResult1027::Converted){
   auto result=ConvertItemData1300(&old,inventory,&v2Api,&converted);e.status=1200+static_cast<RoleU64>(result);
   if(result==ItemDataResult1300::Converted){replaced=true;e.convertedCount=converted.count;if(converted.count)e.selectedUid=*reinterpret_cast<const RoleU64*>(converted.data);}
  }
 }
 // Exactly one original business call, with either the native original or the
 // same selected inventory's owning native conversion. No fallback second call.
 bool result=consume(component,inventory,replaced?&converted:original);e.result=result;
 if(replaced)e.status=result?1301:1302;
 DestroyItemData1300(&converted,&v2Api);DestroyNativeItems1027(&old,&oldApi);
 ++t->sequence;return result;
}
#ifdef DND_ROLE_V2_AT_PAWN_INPUT
// No script/native-exec call is assumed. At the proven late native User getter,
// Replace ephemeral initial defaults through native ClearInventoryItems then
// the same add API. Both conversions finish before clear; no database writes.
extern "C" void DndV2ForPawn1338(unsigned char* user,RoleU64 pawn,RoleU64 base){
 auto current=reinterpret_cast<const RoleU64*>(base+0x10a57400);
 auto role=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 RoleU64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
 if(!user||!pawn||role->enable!=1||thread!=current[9])return;
 using Live=bool (*)(RoleU64,RoleU64);auto live=reinterpret_cast<Live>(base+0x10a56990);
 if(!live(base,pawn))return;
 RoleString730 account{role->values[0],static_cast<int>(role->lengths[0]),65};
 if(!RoleEqual730(*reinterpret_cast<const RoleString730*>(user),account))return;
 auto component=RoleQ736(pawn,0xae0);if(EligibleV2Pawn1302(reinterpret_cast<void*>(component),base)!=pawn)return;
 auto t=reinterpret_cast<V2ItemsTrace1302*>(base+0x1452be40);
 if(!t->magic){t->magic=0x3230333156325449ull;t->nonce=role->nonce;}
 if(t->magic!=0x3230333156325449ull||t->nonce!=role->nonce||(t->attemptMask&12)==12)return;
#ifdef DND_ROLE_V2_EXPLICIT_SLOT
 if(t->calls)return; // reserve trace events0/1 plus scratch2 without overlap
#endif
 using FindInventory=RoleU64 (*)(void*,unsigned char);
 auto find=reinterpret_cast<FindInventory>(base+0x64b9590);
 auto bag=find(reinterpret_cast<void*>(component),2),equip=find(reinterpret_cast<void*>(component),3);
 ++t->sequence;t->reserved[0]=bag;t->reserved[1]=equip;++t->sequence;
 if(!bag||!equip||!live(base,bag)||!live(base,equip)||RoleQ736(bag,0x20)!=component||RoleQ736(equip,0x20)!=component||
    *reinterpret_cast<const unsigned char*>(bag+0x88)!=2||*reinterpret_cast<const unsigned char*>(equip+0x88)!=3)return;
 // ClearInventoryItems covers every inventory. Refuse additional inventories,
 // duplicates, invalid map counts or a partial previous attempt.
 auto inventories=reinterpret_cast<const RoleArray1020*>(component+0x190);
 if(t->attemptMask||inventories->count!=2||inventories->capacity<2||inventories->capacity>16||!inventories->data)return;
 auto entries=reinterpret_cast<const RoleU64*>(inventories->data);
 if(!((entries[0]==bag&&entries[1]==equip)||(entries[0]==equip&&entries[1]==bag)))return;
 auto itemCount=[](RoleU64 inventory)->int{
  int count=*reinterpret_cast<const int*>(inventory+0xf8),free=*reinterpret_cast<const int*>(inventory+0x124);
  return count>=0&&count<=64&&free>=0&&free<=count?count-free:-1;
 };
 int beforeBag=itemCount(bag),beforeEquip=itemCount(equip);if(beforeBag<0||beforeEquip<0)return;
 auto input=reinterpret_cast<const RoleLoadoutRecord1031*>(base+RoleLoadoutRva1031);
 auto oldApi=NativeItems1031(base);
 NativeItemDataApi1300 api{oldApi.allocate,oldApi.free,
  reinterpret_cast<decltype(NativeItemDataApi1300::construct)>(base+0x635a2f0),
  reinterpret_cast<decltype(NativeItemDataApi1300::convert)>(base+0x6714df0),
  reinterpret_cast<decltype(NativeItemDataApi1300::destroy)>(base+0x603f5a0)};
 RoleArray1020 old{},selected[2]{};
 // One attempt includes preparation failures: never clear/retry on a later tick.
 t->attemptMask=12;
 bool ready=ConvertNativeItems1027(input->wire,input->wireBytes,input->expectedItems,&oldApi,&old)==NativeItemsResult1027::Converted;
 if(ready)ready=ConvertItemData1300(&old,3,&api,&selected[0])==ItemDataResult1300::Converted;
 if(ready)ready=ConvertItemData1300(&old,2,&api,&selected[1])==ItemDataResult1300::Converted;
 if(ready){
  using Clear=void (*)(void*);reinterpret_cast<Clear>(base+0x64b0ac0)(reinterpret_cast<void*>(component));
  // Validate the actual native result, never force map counts or item state.
  if(itemCount(bag)==0&&itemCount(equip)==0){
   using Add=bool (*)(void*,unsigned char,const RoleArray1020*);
   for(unsigned i=0;i<2;++i){
    ++t->sequence;auto n=t->calls++;V2ItemsEvent1302 scratch{};auto& e=n<4?t->events[n]:scratch;if(n>=4)++t->overflow;
    e.ordinal=n+1;e.thread=thread;e.component=component;e.pawn=pawn;e.inventory=i?2:3;
    e.originalCount=i?beforeBag:beforeEquip;e.convertedCount=selected[i].count;
    if(selected[i].count)e.selectedUid=*reinterpret_cast<const RoleU64*>(selected[i].data);
    e.reserved=1; // both native inventories observed empty after native clear
#ifdef DND_ROLE_V2_EXPLICIT_SLOT
    // Event2 is unused scratch while the two inventory events occupy0/1. It
    // borrows the owning converted array only for this synchronous native call.
    auto& scope=t->events[2];scope={};scope.status=1415;scope.thread=thread;
    scope.component=component;scope.pawn=pawn;scope.inventory=e.inventory;
    scope.originalUid=reinterpret_cast<RoleU64>(selected[i].data);
    scope.convertedCount=selected[i].count;scope.reserved=i?bag:equip;
#endif
    e.result=reinterpret_cast<Add>(base+0x64aa020)(reinterpret_cast<void*>(component),static_cast<unsigned char>(e.inventory),&selected[i]);
    e.status=e.result?1301:1302;
#ifdef DND_ROLE_V2_EXPLICIT_SLOT
    e.reserved|=scope.result<<8;
    if(e.result&&scope.result!=static_cast<RoleU64>(selected[i].count))e.status=1418;
    scope={};
#endif
    ++t->sequence;
   }
  }
 }
 DestroyItemData1300(&selected[1],&api);DestroyItemData1300(&selected[0],&api);DestroyNativeItems1027(&old,&oldApi);
}
#endif

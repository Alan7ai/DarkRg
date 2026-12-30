#pragma once
// Default-off preparation only. No ability grants, effects, hooks or process IO.
// Native contracts:2351/2358/2361. Bind only on a validated GameThread with
// resources belonging to the current monster's DesignDataMonster cache.
// Internal linkage keeps the production COFF packager on one .text section.
namespace {
namespace DndMonster2362 {
using U64=unsigned long long;
struct Id { U64 type,name; };
struct Array { void* data; int count,capacity; };
struct Grant { Id id; U64 abilityClass; Array effects; };
static_assert(sizeof(Id)==16 && sizeof(Grant)==40);
static_assert(__builtin_offsetof(Grant,effects)==24);
struct Native {
 void* context;
 // resolve must validate the exact DesignDataAssetGameplayAbility and return
 // its borrowed Item(+68), pinned for this synchronous preparation call.
 const void* (*resolve)(void*,const Id*);
 void (*construct)(Grant*,int);             //6425640
 void (*convert)(const void*,Grant*);        //656A170, no player context
 void (*destroy)(Grant*,int);               //603F290, nested ownership only
 bool (*classLive)(void*,U64);
};
enum class Result { Disabled, InvalidContract, InvalidIds, AlreadyOwned,
                    ResourceUnavailable, AbilityClassUnavailable, Prepared };
struct Batch {
 // Only rows below count are constructed/owned; native construct initializes
 // each one before use. Do not initialize 32 unused slots via a CRT memset.
 Grant rows[32];
 unsigned count=0;
 void (*destroy)(Grant*,int)=nullptr;
 Batch()=default;
 Batch(const Batch&)=delete;
 Batch& operator=(const Batch&)=delete;
 void release(){
  if(count && destroy)destroy(rows,static_cast<int>(count));
  for(unsigned i=0;i<count;++i)rows[i]={};
  count=0;destroy=nullptr;
 }
 ~Batch(){release();}
};
// No partial prepared batch escapes: resolve/class failures release every
// constructed native grant, including the current one. Never aliases an input
// array or overwrites a batch whose caller still owns native allocations.
inline Result prepare(bool enabled,bool validatedGameThread,U64 abilityType,
 const Id* ids,unsigned count,const Native& native,Batch& output){
 if(!enabled)return Result::Disabled;
 if(output.count || output.destroy)return Result::AlreadyOwned;
 if(!validatedGameThread || !abilityType || !native.resolve || !native.construct ||
    !native.convert || !native.destroy || !native.classLive)return Result::InvalidContract;
 if(!ids || !count || count>32)return Result::InvalidIds;
 for(unsigned i=0;i<count;++i){
  if(ids[i].type!=abilityType || !ids[i].name)return Result::InvalidIds;
  for(unsigned j=0;j<i;++j)if(ids[i].name==ids[j].name)return Result::InvalidIds;
 }
 output.destroy=native.destroy;
 for(unsigned i=0;i<count;++i){
  auto design=native.resolve(native.context,ids+i);
  if(!design){output.release();return Result::ResourceUnavailable;}
  auto& grant=output.rows[output.count];
  native.construct(&grant,1);
  ++output.count;
  grant.id=ids[i]; //same value-only FPrimaryAssetId copy as native bulk2353
  native.convert(design,&grant);
  if(!grant.abilityClass || !native.classLive(native.context,grant.abilityClass)){
   output.release();return Result::AbilityClassUnavailable;
  }
 }
 return Result::Prepared;
}
}

} // translation-unit-local adapter types and helpers

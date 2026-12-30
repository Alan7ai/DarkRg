#pragma once
#include "MonsterNativeResources2366.hpp"
// Diagnostic submission of fully prepared native configuration only. Not wired
// into a game hook. Does not activate skills or apply initial monster effects.
// Internal linkage keeps the production COFF packager on one .text section.
namespace {
namespace DndMonster2371 {
using namespace DndMonster2362;
struct alignas(8) Event {
 unsigned char bytes[0xb0];
 Event(){
  // Clear storage/padding, then invoke the native constructor. Volatile stores
  // keep freestanding compilation from silently importing the host CRT.
  volatile unsigned char* p=bytes;
  for(unsigned i=0;i<sizeof(bytes);++i)p[i]=0;
 }
};
struct Handle { int value=-1; };
using Give=Handle* (*)(Handle*,U64,U64,const Grant*,bool,bool,const Event*,U64);
struct Native {
 void* context;
 bool (*admitted)(void*,U64);
 int (*specCount)(void*,U64);
 void (*constructEvent)(Event*); //2368/2369 native5BD2340
 void (*destroyEvent)(Event*);   //2370 native5B69660
 Give give;                    //2360/2347 native6573CD0
};
enum class Result { Disabled, InvalidContract, NotAdmitted, NotFresh,
                    NativeFailure, CountUnproven, Submitted };
struct Report {
 unsigned attempted=0,returned=0;
 Handle handles[32]{};
 int before=-1,after=-1;
};
// A partial native failure is NOT atomic: report valid returned handles and
// stop. Caller must retain evidence and end this isolated diagnostic run rather
// than retrying or clearing unrelated abilities. Batch/Event ownership is still
// cleaned normally; no promise that callbacks are reversible in-place.
inline Result submit(bool enabled,U64 monster,U64 sourceDataAsset,
 const Batch& prepared,const Native& native,Report& report){
 if(!enabled)return Result::Disabled;
 if(!monster || !prepared.count || prepared.count>32 || !prepared.destroy ||
    report.attempted || report.returned || !native.admitted || !native.specCount ||
    !native.constructEvent || !native.destroyEvent || !native.give)return Result::InvalidContract;
 if(!native.admitted(native.context,monster))return Result::NotAdmitted;
 report.before=native.specCount(native.context,monster);
 if(report.before<0)return Result::CountUnproven;
 if(report.before!=0)return Result::NotFresh; //never append to an unknown/prepared ASC
 for(unsigned i=0;i<prepared.count;++i){
  if(!native.admitted(native.context,monster))return Result::NotAdmitted;
  Event event;native.constructEvent(&event);
  Handle handle;
  ++report.attempted;
  // Same source/target actor relationship as native character grant2345.
  // No trigger-only-once or skip-by-class substitution for distinct resource IDs.
  auto returned=native.give(&handle,monster,monster,&prepared.rows[i],false,false,&event,sourceDataAsset);
  native.destroyEvent(&event);
  if(returned!=&handle || handle.value<0)return Result::NativeFailure;
  report.handles[report.returned++]=handle;
 }
 report.after=native.specCount(native.context,monster);
 return report.after==static_cast<int>(prepared.count)?Result::Submitted:Result::CountUnproven;
}
struct Context {
 DndMonster2366::Context resources;
 U64 monster,world;
};
inline U64 validatedAsc(Context* c,U64 monster){
 using namespace DndMonster2366;
 if(!c || monster!=c->monster || !c->world || !allowed(&c->resources) ||
    !c->resources.live(c->resources.imageBase,monster))return 0;
 auto base=c->resources.imageBase;
 if(!derives(&c->resources,q(monster,0x10),q(base+0xe42aa38)) ||
    *reinterpret_cast<const unsigned char*>(monster+0x168)!=3)return 0;
 using World=U64 (*)(void*);
 if(reinterpret_cast<World>(base+0x63e1d70)(reinterpret_cast<void*>(monster))!=c->world)return 0;
 auto asc=q(monster,0x780);
 if(!asc || !c->resources.live(base,asc) || q(asc,0xa8)!=monster ||
    !derives(&c->resources,q(asc,0x10),q(base+0xe41d920)))return 0;
 return asc;
}
inline bool admitted(void* context,U64 monster){return validatedAsc(static_cast<Context*>(context),monster)!=0;}
inline int specCount(void* context,U64 monster){
 auto asc=validatedAsc(static_cast<Context*>(context),monster);
 if(!asc)return -1;
 auto array=reinterpret_cast<const Array*>(asc+0x520);
 auto count=array->count,capacity=array->capacity;
 return count>=0 && count<=256 && capacity>=count && capacity<=4096 &&
        (!count || array->data)?count:-1;
}
inline Native bind(Context& context){
 auto base=context.resources.imageBase;
 if(!base)return {};
 return {&context,admitted,specCount,
  reinterpret_cast<void (*)(Event*)>(base+0x5bd2340),
  reinterpret_cast<void (*)(Event*)>(base+0x5b69660),
  reinterpret_cast<Give>(base+0x6573cd0)};
}
struct ActorInfoLinks { U64 asc=0,info=0,owner=0,avatar=0; };
inline ActorInfoLinks actorInfo(Context& context){
 ActorInfoLinks links;links.asc=validatedAsc(&context,context.monster);
 if(!links.asc)return links;
 links.info=DndMonster2366::q(links.asc,0x408); //2381/2382 exact native consumers
 if(!links.info)return links;
 using Weak=U64 (*)(U64);
 auto weak=reinterpret_cast<Weak>(context.resources.imageBase+0x18d93b0);
 links.owner=weak(links.info+8);links.avatar=weak(links.info+0x10);
 return links;
}
enum class ActorInfoResult { Disabled, Unproven, ForeignAssociation, Ready, Linked };
inline ActorInfoResult ensureActorInfo(bool enabled,Context& context,
 ActorInfoLinks& before,ActorInfoLinks& after){
 if(!enabled)return ActorInfoResult::Disabled;
 before=actorInfo(context);
 if(!before.info)return ActorInfoResult::Unproven;
 auto monster=context.monster;
 if((before.owner && before.owner!=monster) || (before.avatar && before.avatar!=monster))
  return ActorInfoResult::ForeignAssociation;
 if(before.owner==monster && before.avatar==monster){after=before;return ActorInfoResult::Ready;}
 if(specCount(&context,monster)!=0 ||
    (*reinterpret_cast<const unsigned char*>(monster+0x5d)&0x18)!=0x10)return ActorInfoResult::Unproven;
 auto base=context.resources.imageBase;
 auto target=DndMonster2366::q(DndMonster2366::q(before.asc),0x8b0);
 if(target!=base+0x65a1eb0)return ActorInfoResult::Unproven;
 // Same normal owner/avatar relationship as native monster67A76C7-67A76DC.
 // No shared-pointer fabrication or direct writes to ActorInfo fields.
 using Init=void (*)(U64,U64,U64);
 reinterpret_cast<Init>(target)(before.asc,monster,monster);
 after=actorInfo(context);
 return after.owner==monster && after.avatar==monster?ActorInfoResult::Linked:ActorInfoResult::Unproven;
}
}

} // translation-unit-local adapter types and helpers

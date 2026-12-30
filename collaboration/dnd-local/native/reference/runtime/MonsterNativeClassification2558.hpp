#pragma once
#include "MonsterNativeEffects2384.hpp"
// Normal monster678A4E1..678A5A1. Resource values stay owned by the monster;
// temporary container is built with the same native AddTag operation and freed
// with the original two-array cleanup. No direct ASC/tag/phase writes.
namespace {
namespace DndMonster2558 {
using namespace DndMonster2362;
enum class Result { Disabled, InvalidInput, NotAdmitted, ActorInfoUnproven,
                    ModeUnproven, TagsUnproven, Submitted };
struct Report {
 U64 modeTag=0;
 DndMonster2384::NativeReturnElement returned{};
 unsigned inputCount=0;
 bool attempted=false,modeCalled=false,modeReturned=false,tagsCalled=false,returnedToOutput=false;
};
enum class FinishResult { Disabled, NotAdmitted, ActorInfoUnproven, StateUnproven,
                          AlreadyFinished, NativeReturnUnproven, NativeFinished };
struct FinishReport {
 U64 asc=0,actorCallbackRva=0;
 unsigned before=0,after=0;
 bool called=false;
};
// Normal Monster678A683..6EF invokes this same ASC entry after configuration.
// The entry owns its one-shot flag and queued work. Never write that flag here,
// and do not synthesize the later Step_Initialized notification.
inline FinishResult finish(bool enabled,DndMonster2371::Context& context,FinishReport& report){
 if(!enabled)return FinishResult::Disabled;
 if(report.called || !DndMonster2371::admitted(&context,context.monster))return FinishResult::NotAdmitted;
 auto info=DndMonster2371::actorInfo(context);
 if(!info.info || info.owner!=context.monster || info.avatar!=context.monster)return FinishResult::ActorInfoUnproven;
 report.asc=info.asc;
 auto before=*reinterpret_cast<const unsigned char*>(info.asc+0x12c8);report.before=before;report.after=before;
 if(before>1)return FinishResult::StateUnproven;
 if(before==1)return FinishResult::AlreadyFinished;
 auto base=context.resources.imageBase;
 auto vtable=DndMonster2366::q(context.monster);
 if(vtable<base || vtable>base+0x10600000-0x6f0)return FinishResult::StateUnproven;
 auto target=DndMonster2366::q(vtable,0x6e8);
 // Exact inherited Actor callback observed for both admitted ordinary types.
 if(target!=base+0x2b3bef0)return FinishResult::StateUnproven;
 report.actorCallbackRva=target-base;report.called=true;
 reinterpret_cast<void (*)(U64)>(base+0x65b8be0)(info.asc);
 if(DndMonster2371::validatedAsc(&context,context.monster)!=info.asc)return FinishResult::NativeReturnUnproven;
 report.after=*reinterpret_cast<const unsigned char*>(info.asc+0x12c8);
 return report.after==1?FinishResult::NativeFinished:FinishResult::NativeReturnUnproven;
}
struct Tags {
 Array explicitTags{nullptr,0,0},parents{nullptr,0,0};
 U64 base;
 explicit Tags(U64 image):base(image){}
 ~Tags(){
  using Free=void (*)(void*);
  if(parents.data)reinterpret_cast<Free>(base+0x1559a70)(parents.data);
  if(explicitTags.data)reinterpret_cast<Free>(base+0x1559a70)(explicitTags.data);
 }
 Tags(const Tags&)=delete;Tags& operator=(const Tags&)=delete;
};
static_assert(__builtin_offsetof(Tags,parents)==16);
inline Result submit(bool enabled,DndMonster2371::Context& context,Report& report){
 if(!enabled)return Result::Disabled;
 if(report.attempted || !DndMonster2371::admitted(&context,context.monster))return Result::NotAdmitted;
 auto info=DndMonster2371::actorInfo(context);
 if(!info.info || info.owner!=context.monster || info.avatar!=context.monster)return Result::ActorInfoUnproven;
 auto base=context.resources.imageBase,cache=context.monster+0xca8;
 U64 input[35];unsigned n=0;
 for(unsigned i=0;i<3;++i){auto tag=DndMonster2366::q(cache,8*i);if(!tag)return Result::InvalidInput;input[n++]=tag;}
 auto types=*reinterpret_cast<const Array*>(cache+0x18);
 if(types.count<0 || types.count>32 || types.capacity<types.count || types.capacity>4096 ||
    (types.count && reinterpret_cast<U64>(types.data)<0x10000))return Result::InvalidInput;
 for(int i=0;i<types.count;++i){auto tag=static_cast<const U64*>(types.data)[i];if(!tag)return Result::InvalidInput;input[n++]=tag;}
 auto mode=DndMonster2366::q(base+0xe44d4f0);
 if(!mode)return Result::InvalidInput;
 Tags tags(base);
 using Add=void (*)(void*,const U64*);
 for(unsigned i=0;i<n;++i)reinterpret_cast<Add>(base+0x5107800)(&tags,input+i);
 if(tags.explicitTags.count<=0 || tags.explicitTags.count>35 || tags.explicitTags.capacity<tags.explicitTags.count || !tags.explicitTags.data)return Result::InvalidInput;
 if(!DndMonster2371::admitted(&context,context.monster))return Result::NotAdmitted;
 report.attempted=true;report.inputCount=n;report.modeTag=mode;
 using Mode=bool (*)(U64,U64);
 report.modeCalled=true;report.modeReturned=reinterpret_cast<Mode>(base+0x6582030)(context.monster,mode);
 if(!report.modeReturned)return Result::ModeUnproven;
 if(!DndMonster2371::admitted(&context,context.monster))return Result::NotAdmitted;
 using Apply=DndMonster2384::NativeReturnElement* (*)(DndMonster2384::NativeReturnElement*,U64,const void*);
 report.tagsCalled=true;
 auto out=reinterpret_cast<Apply>(base+0x655a540)(&report.returned,context.monster,&tags);
 report.returnedToOutput=out==&report.returned;
 return report.returnedToOutput && ((report.returned.rawSuffix>>32)&0xff)==1?Result::Submitted:Result::TagsUnproven;
}
}
}

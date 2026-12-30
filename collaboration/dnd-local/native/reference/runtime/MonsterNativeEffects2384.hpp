#pragma once
#include "MonsterNativeGrant2371.hpp"
// Internal linkage keeps the production COFF packager on one .text section.
namespace {
namespace DndMonster2384 {
using namespace DndMonster2362;
// Each native return element is 16 bytes (655F179..655F186). Keep only its
// both raw halves in the bounded diagnostic report. Native reflected fields:
// WeakOwningASC+0, Handle+8, execution bool+12 (2433/2434). A negative handle
// alone is not failure. No element destructor is used by the native thunk.
struct Report { bool called=false,returnedToOutput=false;int returnedCount=0;U64 handles[8]{},suffixes[8]{}; };
struct NativeReturnElement { U64 rawPrefix,rawSuffix; };
static_assert(sizeof(NativeReturnElement)==16);
inline void recordRawPrefixes(const void* data,int count,Report& report){
 for(int i=0;i<count;++i){
  const auto& value=static_cast<const NativeReturnElement*>(data)[i];
  report.handles[i]=value.rawPrefix;report.suffixes[i]=value.rawSuffix;
 }
}
enum class Result { Disabled, InvalidIds, NotAdmitted, ActorInfoUnproven,
                    ResourceUnavailable, NativeReturnUnproven, Called };
enum class MmcResult { Disabled, NotAdmitted, ActorInfoUnproven, ClassUnproven,
                       PresenceUnproven, AlreadyPresent, ApplyUnproven, Applied };
struct MmcReport {
 U64 effectClass=0;
 NativeReturnElement returned{};
 int before=-1,after=-1;
 bool called=false,returnedToOutput=false;
};
// effectClass was validated by installMmc. Match the engine's exact CDO,
// not the Actor-only live predicate (which intentionally rejects CDO flags).
//2492/2494 prove the owned container/spec layout;2538/2539 prove ClassDefaultObject.
inline int mmcPresence(DndMonster2371::Context& context,U64 effectClass){
 auto asc=DndMonster2371::validatedAsc(&context,context.monster);
 if(!asc)return -1;
 auto array=*reinterpret_cast<const Array*>(asc+0xa08);
 if(array.count<0 || array.count>96 || array.capacity<array.count || array.capacity>4096 ||
    (array.count && reinterpret_cast<U64>(array.data)<0x10000))return -1;
 auto base=context.resources.imageBase;
 if(!array.count)return 0;
 if(!context.resources.live(base,effectClass))return -1;
 auto expected=DndMonster2366::q(effectClass,0x118);
 if(expected<0x10000 || (expected&7))return -1;
 for(int i=0;i<array.count;++i){
  auto def=DndMonster2366::q(reinterpret_cast<U64>(array.data)+static_cast<U64>(i)*0x328+0x20);
  if(!def)return -1;
  // No arbitrary definition is dereferenced. Both references are engine-owned
  // and compared while the owning ASC/World is admitted on the GameThread.
  if(def==expected)return 1;
 }
 return 0;
}
struct NativeMmcValue {
 U64 base;
 alignas(8) unsigned char bytes[0x2f0];
 explicit NativeMmcValue(U64 image):base(image){
  reinterpret_cast<void (*)(void*)>(base+0x60d3c60)(bytes);
 }
 ~NativeMmcValue(){
  // Same two owned tag arrays freed by normal monster678A392..3AF.
  using Free=void (*)(void*);
  for(unsigned i=0;i<2;++i){
   unsigned off=0x2d0u+16*i;
   auto value=*reinterpret_cast<U64*>(bytes+off);
   if(value)reinterpret_cast<Free>(base+0x1559a70)(reinterpret_cast<void*>(value));
  }
 }
 NativeMmcValue(const NativeMmcValue&)=delete;
 NativeMmcValue& operator=(const NativeMmcValue&)=delete;
};
inline MmcResult installMmc(bool enabled,DndMonster2371::Context& context,MmcReport& report){
 if(!enabled)return MmcResult::Disabled;
 if(report.called || !DndMonster2371::admitted(&context,context.monster))return MmcResult::NotAdmitted;
 auto info=DndMonster2371::actorInfo(context);
 if(!info.info || info.owner!=context.monster || info.avatar!=context.monster)return MmcResult::ActorInfoUnproven;
 auto base=context.resources.imageBase;
 NativeMmcValue value(base);
 //2502/2503: normal monster678A320 selects kind0 and submits a native-
 //constructed DesignDataGameplayEffect with only that class assigned.
 using Select=U64* (*)(U64*,unsigned char);
 U64 selected=0;
 auto result=reinterpret_cast<Select>(base+0x656baa0)(&selected,0);
 if(result!=&selected || !DndMonster2366::allowed(&context.resources) ||
    !DndMonster2366::derives(&context.resources,selected,DndMonster2366::q(base+0xe40f4d0)))return MmcResult::ClassUnproven;
 report.effectClass=selected;
 report.before=mmcPresence(context,selected);
 if(report.before<0)return MmcResult::PresenceUnproven;
 if(report.before==1){report.after=1;return MmcResult::AlreadyPresent;}
 *reinterpret_cast<U64*>(value.bytes)=selected;
 if(!DndMonster2371::admitted(&context,context.monster))return MmcResult::NotAdmitted;
 using Apply=NativeReturnElement* (*)(NativeReturnElement*,U64,const void*,U64,U64);
 report.called=true;
 auto returned=reinterpret_cast<Apply>(base+0x655e520)(&report.returned,context.monster,value.bytes,0,0);
 report.returnedToOutput=returned==&report.returned;
 report.after=mmcPresence(context,selected);
 auto executed=(report.returned.rawSuffix>>32)&0xff;
 return report.returnedToOutput && executed==1 && report.after==1?MmcResult::Applied:MmcResult::ApplyUnproven;
}
// Applies only the caller's existing native Monster Effects IDs. The returned
// count/handles are evidence, not proof that health/damage/AI now works. Instant
// effects can legitimately lack a persistent active handle; do not invent a
// success/failure rule from the handle sign.
inline Result apply(bool enabled,DndMonster2371::Context& context,U64 effectType,
 const Id* ids,unsigned count,Report& report){
 if(!enabled)return Result::Disabled;
 if(!effectType || !ids || !count || count>8 || report.called)return Result::InvalidIds;
 for(unsigned i=0;i<count;++i){
  if(ids[i].type!=effectType || !ids[i].name)return Result::InvalidIds;
  for(unsigned j=0;j<i;++j)if(ids[i].name==ids[j].name)return Result::InvalidIds;
 }
 auto monster=context.monster;
 if(!DndMonster2371::admitted(&context,monster))return Result::NotAdmitted;
 auto info=DndMonster2371::actorInfo(context);
 if(info.owner!=monster || info.avatar!=monster)return Result::ActorInfoUnproven;
 auto& resources=context.resources;auto base=resources.imageBase;
 for(unsigned i=0;i<count;++i){
  auto item=DndMonster2366::resolveEffect(&resources,ids+i);
  if(!item || !DndMonster2366::derives(&resources,
      *static_cast<const U64*>(item),DndMonster2366::q(base+0xe40f4d0)))return Result::ResourceUnavailable;
 }
 Array input{const_cast<Id*>(ids),static_cast<int>(count),static_cast<int>(count)},output{};
 using Apply=Array* (*)(Array*,U64,const Array*,U64);
 using Free=void (*)(void*);
 report.called=true;
 auto returned=reinterpret_cast<Apply>(base+0x655e620)(&output,monster,&input,monster);
 report.returnedToOutput=returned==&output;report.returnedCount=output.count;
 bool bounded=output.count>=0 && output.count<=8 && output.capacity>=output.count &&
              output.capacity<=4096 && (!output.count || output.data);
 if(bounded)recordRawPrefixes(output.data,output.count,report);
 //2376 thunk demonstrates returned handle array is owned and has no element destructor.
 if(output.data)reinterpret_cast<Free>(base+0x1559a70)(output.data);
 return report.returnedToOutput && bounded?Result::Called:Result::NativeReturnUnproven;
}
}

} // translation-unit-local adapter types and helpers

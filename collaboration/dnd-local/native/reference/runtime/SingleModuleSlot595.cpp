// Temporary single-module diagnostic input. This does not commit GS fields,
// invent a generation, call OnRep, travel, or claim a normal layout exists.
using SlotU8=unsigned char;
using SlotU32=unsigned int;
using SlotU64=unsigned long long;
struct alignas(8) NativeLayoutSlot595 {
 SlotU64 module;
 int x,y;
 SlotU8 rotation,exitDisabled;
 SlotU8 padding[6];
};
struct NativeSlotArray595 { NativeLayoutSlot595* data;int count,capacity; };
static_assert(sizeof(NativeLayoutSlot595)==24 && alignof(NativeLayoutSlot595)==8);
static_assert(sizeof(NativeSlotArray595)==16);
using SlotInit595=void (*)(void*);
using SlotCopy595=SlotU8 (*)(void*,const void*,SlotU32);
using SlotResize595=void (*)(int,int,int,int,void*,int,int*);
using SlotFree595=void (*)(void*);
using SlotReference595=void (*)(void*);
enum class SlotResult595:SlotU32 { Disabled,InvalidContract,TargetNotEmpty,InvalidEdgePosition,NativeInitMismatch,AllocationFailed,CopyFailed,Prepared };
extern "C" SlotResult595 DndPrepareSingleModuleSlot595(
 bool enabled,bool typedLiveModuleVerified,void* module,int layoutSize,
 int x,int y,bool referenceCondition,NativeSlotArray595* output,
 SlotInit595 init,SlotCopy595 copy,SlotResize595 resize,SlotFree595 release,
 SlotReference595 reference) {
 if(!enabled)return SlotResult595::Disabled;
 if(!typedLiveModuleVerified || !module || !output || !init || !copy || !resize || !release || !reference)
  return SlotResult595::InvalidContract;
 if(output->data || output->count || output->capacity)return SlotResult595::TargetNotEmpty;
 // Cave_Rooms is a native edge-only1x1 module; keep within the existing5x5
 // NormalTrio footprint. Coordinates are configuration input, not a spawn point.
 if(layoutSize!=5 || x<0 || y<0 || x>=layoutSize || y>=layoutSize || (x!=0 && y!=0 && x!=layoutSize-1 && y!=layoutSize-1))
  return SlotResult595::InvalidEdgePosition;
 NativeLayoutSlot595 slot={};init(&slot);
 //593 native constructor default position is(-1,-1), rotation0, bool0.
 if(slot.module || slot.x!=-1 || slot.y!=-1 || slot.rotation || slot.exitDisabled)
  return SlotResult595::NativeInitMismatch;
 if(referenceCondition)reference(module);
 slot.module=reinterpret_cast<SlotU64>(module);slot.x=x;slot.y=y;
 //239 original24-byte slot assignment uses ResizeAllocation(stride24,align8,
 // newCount,oldCapacity,&Data,newCount,&Capacity). Only the zero-old case here.
 resize(24,8,1,0,output,1,&output->capacity);
 if(!output->data || output->capacity<1) {
  if(output->data)release(output->data);
  *output={};return SlotResult595::AllocationFailed;
 }
 if(!copy(output->data,&slot,1) || output->data->module!=slot.module || output->data->x!=x || output->data->y!=y || output->data->rotation || output->data->exitDisabled) {
  release(output->data);*output={};return SlotResult595::CopyFailed;
 }
 output->count=1;
 //Ownership passes only to caller; caller must free if no lawful commit occurs.
 return SlotResult595::Prepared;
}

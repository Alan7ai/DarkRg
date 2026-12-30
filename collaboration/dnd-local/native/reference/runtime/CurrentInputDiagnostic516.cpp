// Default-off core only. Host integration must validate exact ABI/code hashes,
// GameThread, ordinary authority GM/GS/World identity and typed NormalTrio ID.
// No loader, OnRep, source setter, phase write or guessed UObject API here.
using U8 = unsigned char;
using U32 = unsigned int;
using U64 = unsigned long long;
struct alignas(8) GameInfo516 { U8 bytes[0xA8]; };
static_assert(sizeof(GameInfo516)==0xA8 && alignof(GameInfo516)==8);
using Init516 = void (*)(void*);
using Copy516 = U8 (*)(void*,const void*,U32);
using Destroy516 = void (*)(void*);
using Reference516 = void (*)(void*);
enum class Result516 : U32 {
 Disabled, InvalidContract, NotEmpty, ExistingCurrent, SnapshotCopyFailed,
 SnapshotMismatch, AssignmentFailed, AssignmentMismatch, Submitted
};
static U64 Read64(const U8* p) { U64 x=0; for(U32 i=0;i<8;i++) x|=U64(p[i])<<(8*i); return x; }
static bool EmptyOwners(const U8* p) {
 const U32 offsets[4]={0x30u,0x58u,0x70u,0x98u};
 for(U32 offset : offsets)
  for(U32 i=0;i<16;i++) if(p[offset+i]) return false;
 return true;
}
static bool SameFields(const U8* a,const U8* b) {
 // Native-copy scalar ranges only; padding bytes have no equality contract.
 for(U32 i=0;i<0x2c;i++) if(a[i]!=b[i]) return false;
 for(U32 i=0x48;i<0x58;i++) if(a[i]!=b[i]) return false;
 if(a[0x68]!=b[0x68]) return false;
 for(U32 i=0x80;i<0x96;i++) if(a[i]!=b[i]) return false;
 return EmptyOwners(a) && EmptyOwners(b);
}
extern "C" Result516 DndCurrentInput516(
 bool enabled, bool callerContractVerified, GameInfo516* destination,
 void* typedResource, bool nativeReferenceCondition,
 Init516 init, Copy516 copy, Destroy516 destroy, Reference516 reference) {
 if(!enabled) return Result516::Disabled;
 if(!callerContractVerified || !destination || !typedResource || !init || !copy || !destroy || !reference)
  return Result516::InvalidContract;
 if(!EmptyOwners(destination->bytes)) return Result516::NotEmpty;
 if(Read64(destination->bytes+0x40)) return Result516::ExistingCurrent;
 GameInfo516 temporary;
 init(&temporary);
 Result516 result=Result516::SnapshotCopyFailed;
 if(copy(&temporary,destination,1)) {
  result=Result516::SnapshotMismatch;
  if(SameFields(temporary.bytes,destination->bytes) && !Read64(temporary.bytes+0x40)) {
   U64 pointer=reinterpret_cast<U64>(typedResource);
   // Mirror observed native conditional object-reference processing before
   // publishing the reference. This is not a new GC mode or root operation.
   if(nativeReferenceCondition) reference(typedResource);
   for(U32 i=0;i<8;i++) temporary.bytes[0x40+i]=U8(pointer>>(8*i));
   result=Result516::AssignmentFailed;
   if(copy(destination,&temporary,1)) {
    result=(Read64(destination->bytes+0x40)==pointer && SameFields(destination->bytes,temporary.bytes))
      ? Result516::Submitted : Result516::AssignmentMismatch;
   }
  }
 }
 destroy(&temporary);
 // On assignment failure, stop the owned experiment; never blind-rollback a
 // live World with an old raw pointer or classify the input route as false.
 return result;
}

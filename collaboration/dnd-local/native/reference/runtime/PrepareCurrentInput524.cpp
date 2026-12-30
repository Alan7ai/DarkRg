#include "CurrentInputDiagnostic516.cpp"
// Wrapper source for the original CALL6669AF9. Not a deployed hook. A verified
// bridge supplies image base and this private record; its enable/nonce start 0.
struct alignas(8) PrepareInput524 {
 U64 enable,nonce,attempts,status,mode,state,world,manager,resource,thread;
 U64 expectedThread,oldCurrent,newCurrent,submitted,nativePredicate,sequence;
 U64 primaryType,primaryName,priorMode,priorCount;
};
static U8* At(U64 p) { return reinterpret_cast<U8*>(p); }
static U64 Q(U64 p,U32 o=0) { return Read64(At(p)+o); }
static U32 D(U64 p,U32 o=0) { auto b=At(p)+o;return U32(b[0])|U32(b[1])<<8|U32(b[2])<<16|U32(b[3])<<24; }
static bool Pointer(U64 p) { return p>=0x10000 && p<0x0000800000000000ull && !(p&7); }
static bool LiveObject(U64 base,U64 object) {
 if(!Pointer(object)) return false;
 U32 index=D(object,0x0c),count=D(base+0xe230008);
 if(index>=count || count>524288) return false;
 U64 chunks=Q(base+0xe230000);if(!Pointer(chunks)) return false;
 U64 chunk=Q(chunks,(index>>16)*8);if(!Pointer(chunk)) return false;
 U64 item=chunk+U64(index&65535)*24;
 return Q(item,8)==object && !(D(item,4)&0x10200000u) && !(D(object,8)&0x30u);
}
static bool IsA(U64 object,U64 canonical) {
 if(!Pointer(canonical)) return false;
 U64 cls=Q(object,0x10);if(!Pointer(cls)) return false;
 if(cls==canonical) return true;
 U32 depth=D(canonical,0x38),actual=D(cls,0x38);U64 chain=Q(cls,0x30);
 return depth<=128 && actual>=depth && actual<=128 && Pointer(chain) && Q(chain,depth*8)==canonical+0x30;
}
extern "C" U8 DndPrepareCurrentInput524(U64 mode,U64 base,PrepareInput524* r) {
 using Predicate=U8 (*)(void*);
 auto predicate=reinterpret_cast<Predicate>(base+0x652f340);
 // Native predicate is always called once, including every declined diagnostic.
 if(r->enable==1 && r->nonce && __atomic_fetch_add(&r->attempts,1ull,__ATOMIC_SEQ_CST)==0) {
  ++r->sequence; r->mode=mode;r->status=1;
  U64 tid;__asm__ volatile("movq %%gs:0x48, %0":"=r"(tid));r->thread=tid;
  if(!r->expectedThread || r->expectedThread!=tid || r->priorMode!=mode || !r->priorCount) r->status=2;
  else if(!LiveObject(base,mode) || !IsA(mode,Q(base+0xe423d60))) r->status=3;
  else {
   U64 gs=Q(mode,0x600);r->state=gs;
   if(!LiveObject(base,gs) || !IsA(gs,Q(base+0xe423c58)) || At(mode)[0x168]!=3 || At(gs)[0x168]!=3 || At(gs)[0x378]!=6) r->status=4;
   else {
    U64 level=Q(mode,0x20),gsLevel=Q(gs,0x20);
    if(!Pointer(level) || level!=gsLevel) r->status=5;
    else {
     U64 world=Q(level,0xc8);r->world=world;
     if(!LiveObject(base,world) || Q(world,0x1a8)!=mode || Q(world,0x1b0)!=gs) r->status=6;
     else {
      r->oldCurrent=Q(gs,0x740);
      U64 engine=Q(base+0xe2b8f60),manager=Pointer(engine)?Q(engine,0x3a0):0;r->manager=manager;
      if(!LiveObject(base,manager) || !IsA(manager,Q(base+0xe41f0c0))) r->status=7;
      else {
       using Name=void (*)(void*,U32,const unsigned short*,U32);
       using Resolve=U64 (*)(void*,const void*);
       auto name=reinterpret_cast<Name>(base+0x16bfc70);
       const unsigned short type[]={ 'D','u','n','g','e','o','n','D','a','t','a',0 };
       const unsigned short id[]={ 'I','d','_','D','u','n','g','e','o','n','_','R','a','n','d','o','m','G','o','b','l','i','n','C','a','v','e','_','N','_','T','r','i','o',0 };
       name(&r->primaryType,U32(sizeof(type)/sizeof(type[0])-1),type,1);
       name(&r->primaryName,U32(sizeof(id)/sizeof(id[0])-1),id,1);
       U64 resource=reinterpret_cast<Resolve>(base+0x6963e30)(At(manager),&r->primaryType);r->resource=resource;
       if(!LiveObject(base,resource) || Q(resource,0x10)!=Q(base+0xe423ca0) || Q(resource,0x18)!=r->primaryName || Q(resource,0x38)!=r->primaryType || At(resource)[0xf0]!=4) r->status=8;
       else if(Q(mode,0x600)!=gs || Q(world,0x1b0)!=gs || Q(world,0x1a8)!=mode || At(gs)[0x378]!=6) r->status=9;
       else {
        Result516 result=DndCurrentInput516(true,true,reinterpret_cast<GameInfo516*>(At(gs)+0x700),At(resource),At(base)[0xe2330d8]!=0,reinterpret_cast<Init516>(base+0x6326b40),reinterpret_cast<Copy516>(base+0x6326c70),reinterpret_cast<Destroy516>(base+0x61a49e0),reinterpret_cast<Reference516>(base+0x1957820));
        r->status=100+U32(result);r->submitted=result==Result516::Submitted;r->newCurrent=Q(gs,0x740);
       }
      }
     }
    }
   }
  }
  U8 native=predicate(At(mode));r->nativePredicate=native;++r->sequence;return native;
 }
 return predicate(At(mode));
}

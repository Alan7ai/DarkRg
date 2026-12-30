#pragma once
//1521/1522: native64ECB10 copies params+20 into Pawn+870 via6047C20.
//Only substitute its class FString SOURCE, inside the exact synchronous copy.
//The caller's borrowed params and native classification return stay untouched.
static bool ClassInitEligible1537(RoleU64 pawn,RoleU64 base){
 auto role=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 auto current=reinterpret_cast<const RoleU64*>(base+0x10a57400);
 RoleU64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
 if(!pawn||role->enable!=1||!role->nonce||current[0]!=1||current[1]!=role->nonce||thread!=current[9])return false;
 using Live=bool (*)(RoleU64,RoleU64);using World=RoleU64 (*)(void*);
 RoleString730 account{role->values[0],static_cast<int>(role->lengths[0]),65};
 return reinterpret_cast<Live>(base+0x10a56990)(base,pawn)&&
  RoleEqual730(*reinterpret_cast<const RoleString730*>(pawn+0x850),account)&&
  *reinterpret_cast<const unsigned char*>(pawn+0x168)==3&&
  reinterpret_cast<World>(base+0x63e1d70)(reinterpret_cast<void*>(pawn))==current[6];
}
static V2ItemsTrace1302* ClassInitTrace1537(RoleU64 base){
 auto role=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 auto t=reinterpret_cast<V2ItemsTrace1302*>(base+0x1452be40);
 if(!t->magic){t->magic=0x3230333156325449ull;t->nonce=role->nonce;}
 return t->magic==0x3230333156325449ull&&t->nonce==role->nonce?t:nullptr;
}
extern "C" void* DndClassBaseCopy1537(void* pawn,void* params,RoleU64 base){
 using Original=void* (*)(void*,void*);auto original=reinterpret_cast<Original>(base+0x64ecb10);
 auto p=reinterpret_cast<RoleU64>(pawn),source=reinterpret_cast<RoleU64>(params);
 if(!params||!ClassInitEligible1537(p,base))return original(pawn,params);
 auto role=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 RoleString730 account{role->values[0],static_cast<int>(role->lengths[0]),65};
 RoleString730 selected{role->values[3],static_cast<int>(role->lengths[3]),65};
 //Read only the E8 base block consumed by this native call. No caller ownership
 //is assumed, and neither params nor its strings are mutated.
 if(!RoleEqual730(*reinterpret_cast<const RoleString730*>(source+0x20),account)||
    !RoleClassInput730(*reinterpret_cast<const RoleString730*>(source+0xc8),selected))return original(pawn,params);
 auto t=ClassInitTrace1537(base);if(!t||t->events[2].status)return original(pawn,params);
 auto& scope=t->events[2];scope={};scope.status=1537;scope.pawn=p;scope.inventory=source;
 __asm__ volatile("movq %%gs:0x48, %0":"=r"(scope.thread));
 auto result=original(pawn,params);
 scope={};return result;
}
extern "C" void* DndClassStringSource1537(void* destination,const RoleString730* source,RoleU64 base){
 using Assign=void* (*)(void*,const RoleString730*);auto assign=reinterpret_cast<Assign>(base+0x14e82e0);
 auto t=reinterpret_cast<V2ItemsTrace1302*>(base+0x1452be40);auto& scope=t->events[2];
 auto role=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 RoleU64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
 //This is a shared native copy site. Check the scope and exact addresses BEFORE
 //dereferencing a Pawn or interpreting a source from an unrelated caller.
 if(t->magic!=0x3230333156325449ull||t->nonce!=role->nonce||scope.status!=1537||
    thread!=scope.thread||reinterpret_cast<RoleU64>(destination)!=scope.pawn+0x918||
    reinterpret_cast<RoleU64>(source)!=scope.inventory+0xc8||!ClassInitEligible1537(scope.pawn,base))return assign(destination,source);
 RoleString730 selected{role->values[3],static_cast<int>(role->lengths[3]),65};
 if(!RoleClassInput730(*source,selected))return assign(destination,source);
 auto result=assign(destination,&selected);
 ++t->sequence;
 auto code=RoleEqual730(*reinterpret_cast<const RoleString730*>(destination),selected)?1ull:2ull;
 t->events[3].reserved=(t->events[3].reserved&~(0xffffull<<16))|(code<<16);
 ++t->sequence;return result;
}
extern "C" unsigned char DndClassEnumSource1537(const RoleString730* source,RoleU64 pawn,RoleU64 base){
 using Convert=unsigned char (*)(const RoleString730*);auto convert=reinterpret_cast<Convert>(base+0x63e88f0);
 if(!source||!ClassInitEligible1537(pawn,base))return convert(source);
 //Source is the same base-class input in RSI+C8. Native owning copy must have
 //already accepted selected class on this Pawn; never hand-write an enum.
 auto role=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 RoleString730 selected{role->values[3],static_cast<int>(role->lengths[3]),65};
 auto address=reinterpret_cast<RoleU64>(source);
 RoleString730 account{role->values[0],static_cast<int>(role->lengths[0]),65};
 if(address<0xa8||!RoleEqual730(*reinterpret_cast<const RoleString730*>(address-0xa8),account)||
    !RoleClassInput730(*source,selected)||!RoleEqual730(*reinterpret_cast<const RoleString730*>(pawn+0x918),selected))return convert(source);
 auto t=ClassInitTrace1537(base);if(!t)return convert(source);
 auto result=convert(&selected); //normal enum conversion, unchanged native result
 ++t->sequence;t->events[3].reserved=(t->events[3].reserved&~(0xffffull<<32))|(1ull<<32);
 ++t->sequence;return result;
}

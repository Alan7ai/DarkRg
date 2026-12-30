#pragma once
//1497: native64671A0 returns borrowed AccountLink+118. CALL6805F01 consumes
//its class+A8 before resource resolution and before the later User lookup.
//Only the owning cached INPUT FString is assigned; no Pawn/UI/stat output.
static RoleU64 ClassLinkHash1498(const RoleString730& s){
 if(!RoleText730(s))return 0;
 RoleU64 h=14695981039346656037ull;
 for(int i=0;i<s.count-1;++i){h^=s.data[i];h*=1099511628211ull;}
 return h;
}
extern "C" RoleAccount730* DndSelectedClassLink1498(void* link,RoleU64 pawn,RoleU64 base){
 using Get=RoleAccount730* (*)(void*);
 auto original=reinterpret_cast<Get>(base+0x64671a0)(link); // always once
 auto role=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 auto current=reinterpret_cast<const RoleU64*>(base+0x10a57400);
 RoleU64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
 if(!link||!pawn||role->enable!=1||!role->nonce||current[0]!=1||current[1]!=role->nonce||thread!=current[9])return original;
 using Live=bool (*)(RoleU64,RoleU64);auto live=reinterpret_cast<Live>(base+0x10a56990);
 using World=RoleU64 (*)(void*);
 RoleString730 account{role->values[0],static_cast<int>(role->lengths[0]),65};
 RoleString730 selected{role->values[3],static_cast<int>(role->lengths[3]),65};
 //Link's type is not guessed from a UObject header: its lifetime is the native
 //borrowed call, tied to the live Pawn's exact AccountLink pointer and account.
 if(!live(base,pawn)||RoleQ736(pawn,0x860)!=reinterpret_cast<RoleU64>(link)||
    !RoleEqual730(*reinterpret_cast<const RoleString730*>(pawn+0x850),account)||
    *reinterpret_cast<const unsigned char*>(pawn+0x168)!=3||
    reinterpret_cast<World>(base+0x63e1d70)(reinterpret_cast<void*>(pawn))!=current[6])return original;
 auto t=reinterpret_cast<V2ItemsTrace1302*>(base+0x1452be40);
 if(!t->magic){t->magic=0x3230333156325449ull;t->nonce=role->nonce;}
 if(t->magic!=0x3230333156325449ull||t->nonce!=role->nonce)return original;
 //Direct mode uses only events0/1 and temporary scope2. Event3 has this one
 //specific owner, with no allocation and no overlap with publisher input.
 auto& e=t->events[3];if(e.ordinal)return original;
 ++t->sequence;e.ordinal=1;e.thread=thread;e.component=reinterpret_cast<RoleU64>(link);e.pawn=pawn;
 e.inventory=reinterpret_cast<RoleU64>(original);e.reserved=(e.reserved&~0xffffull)|1498;e.status=14981;
 if(reinterpret_cast<RoleU64>(original)==reinterpret_cast<RoleU64>(link)+0x118){
  e.status=14982;
  if(RoleEqual730(RoleField730(original,0),account)){
   auto& cached=RoleField730(original,0xa8);e.originalCount=cached.count;
   e.originalUid=ClassLinkHash1498(cached);e.selectedUid=ClassLinkHash1498(selected);e.status=14983;
   if(RoleClassInput730(cached,selected)){
    if(RoleEqual730(cached,selected))e.status=14985;
    else{
     //14E82E0 is the same initialized owning FString assignment used by850.
     //Do not move Session/User submission earlier or consume their one-shot.
     using Assign=void* (*)(void*,const RoleString730*);
     reinterpret_cast<Assign>(base+0x14e82e0)(&cached,&selected);
     e.status=RoleEqual730(cached,selected)?14986:14984;
    }
    e.convertedCount=cached.count;e.result=ClassLinkHash1498(cached);
   }
  }
 }
 ++t->sequence;return original;
}

#pragma once
#include "MonsterAbilityPreparation2362.hpp"
// Fixed baseline native resource binding, not a dispatch hook. The caller must
// supply the existing owned-run/World/GameThread admission and object-liveness
// guard. No global mutable context and no game calls from construction.
// Internal linkage keeps the production COFF packager on one .text section.
namespace {
namespace DndMonster2366 {
using namespace DndMonster2362;
struct Context {
 U64 imageBase;
 bool (*admitted)(const Context*);
 bool (*live)(U64 imageBase,U64 object);
};
inline bool allowed(const Context* c){
 return c && c->imageBase && c->admitted && c->live && c->admitted(c);
}
inline U64 q(U64 p,unsigned offset=0){return *reinterpret_cast<const U64*>(p+offset);}
inline bool derives(const Context* c,U64 actual,U64 expected){
 if(!actual || !expected || !c->live(c->imageBase,actual) ||
    !c->live(c->imageBase,expected))return false;
 if(actual==expected)return true;
 auto depth=*reinterpret_cast<const int*>(expected+0x38);
 auto actualDepth=*reinterpret_cast<const int*>(actual+0x38);
 auto chain=q(actual,0x30);
 return depth>=0 && depth<=actualDepth && actualDepth<=128 && chain>=0x10000 &&
        q(chain,static_cast<unsigned>(depth)*8)==expected+0x30;
}
inline const void* resolveItem(void* context,const Id* id,unsigned classGlobal){
 auto c=static_cast<Context*>(context);
 if(!allowed(c) || !id)return nullptr;
 using Manager=void* (*)();
 using Find=U64 (*)(void*,const Id*);
 auto manager=reinterpret_cast<Manager>(c->imageBase+0x6965cf0)();
 if(!manager)return nullptr;
 auto asset=reinterpret_cast<Find>(c->imageBase+0x6963e30)(manager,id);
 if(!asset || !c->live(c->imageBase,asset))return nullptr;
 auto expected=q(c->imageBase+classGlobal);
 if(!derives(c,q(asset,0x10),expected))return nullptr;
 // Native 696F240 consumes this exact Item. Borrow only; no destruct/copy of
 // the asset's owned text/arrays. Synchronous conversion retains no Item ptr.
 return reinterpret_cast<const void*>(asset+0x68);
}
inline const void* resolve(void* context,const Id* id){return resolveItem(context,id,0xe4330d0);}
inline const void* resolveEffect(void* context,const Id* id){return resolveItem(context,id,0xe433130);}
inline bool classLive(void* context,U64 abilityClass){
 auto c=static_cast<Context*>(context);
 return allowed(c) && derives(c,abilityClass,q(c->imageBase+0xe40c758));
}
inline Native bind(Context& c){
 if(!c.imageBase || !c.admitted || !c.live)return {};
 return {&c,resolve,
  reinterpret_cast<void (*)(Grant*,int)>(c.imageBase+0x6425640),
  reinterpret_cast<void (*)(const void*,Grant*)>(c.imageBase+0x656a170),
  reinterpret_cast<void (*)(Grant*,int)>(c.imageBase+0x603f290),classLive};
}
}

} // translation-unit-local adapter types and helpers

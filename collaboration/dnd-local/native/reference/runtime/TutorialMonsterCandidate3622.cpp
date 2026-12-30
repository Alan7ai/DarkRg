#include "TutorialMonsterCandidate3595.cpp"

static bool SoundRepairMonster3622(RoleU64 base,RoleU64 actor){
 if(!SnapshotLive3031(base,actor))return false;
 const auto cls=*reinterpret_cast<const RoleU64*>(actor+0x10);
 unsigned family=0;
 return TutorialMonsterFamily3183(base,cls,&family);
}

extern "C" RoleU64 DndHitResolve3611(void* provider,const void* tag,unsigned surface,void* source){
 RoleU64 peb;
 __asm__ volatile("movq %%gs:0x60,%0":"=r"(peb));
 const auto base=*reinterpret_cast<const RoleU64*>(peb+0x10);
 const auto vtable=*reinterpret_cast<const RoleU64* const*>(provider);
 const auto resolve=reinterpret_cast<RoleU64 (*)(void*,const void*,unsigned)>(vtable[0x30/8]);
 auto result=resolve(provider,tag,surface);
 const auto a=reinterpret_cast<RoleU64>(source);
 const auto stages=reinterpret_cast<const HitBloodStages3595*>(base+HitBloodStagesRva3595);
 if(!result && stages->active && reinterpret_cast<bool (*)()>(base+0x1562d30)() &&
    vtable[0x30/8]==base+0x63e1480 &&
    SoundRepairMonster3622(base,a)){
  const auto world=reinterpret_cast<RoleU64 (*)(void*)>(base+0x63e1d70)(source);
  const auto component=reinterpret_cast<RoleU64>(provider)-0x4b8;
  if(SnapshotLive3031(base,world) &&
     SnapshotIsA3031(base,*reinterpret_cast<const RoleU64*>(world+0x1a8),0x629af00) &&
     SnapshotIsA3031(base,component,0x60c6f20) &&
     reinterpret_cast<RoleU64 (*)(void*)>(base+0x63e0f70)(source)==component){
   bool empty=true;
   for(unsigned offset=0x530;offset<=0x620;offset+=0x50)
    empty &= *reinterpret_cast<const unsigned*>(component+offset+8)==0;
   if(empty){
    alignas(16) RoleU64 key[2]={*reinterpret_cast<const RoleU64*>(a+0xd00),*reinterpret_cast<const RoleU64*>(a+0xd08)};
    if(reinterpret_cast<bool (*)(const void*)>(base+0x6983d90)(key)){
     auto manager=reinterpret_cast<void* (*)()>(base+0x6965cf0)();
     if(manager){
      const auto managerTable=*reinterpret_cast<const RoleU64* const*>(manager);
      const auto sound=reinterpret_cast<RoleU64 (*)(void*,const void*)>(managerTable[0x310/8])(manager,key);
      if(SnapshotIsA3031(base,sound,0x639bbc0)){
       reinterpret_cast<void (*)(RoleU64,RoleU64)>(base+0x63e31d0)(component,sound);
       RecordHitStage3595(base,5,component,sound);
       result=resolve(provider,tag,surface);
      }else RecordHitStage3595(base,6,component,0);
     }
    }
   }
  }
 }
 RecordHitStage3595(base,3,reinterpret_cast<RoleU64>(provider),result);
 return result;
}

extern "C" unsigned DndHitPost3596(void* component,void* event,unsigned flags,void* options){
 RoleU64 peb;
 __asm__ volatile("movq %%gs:0x60,%0":"=r"(peb));
 const auto base=*reinterpret_cast<const RoleU64*>(peb+0x10);
 const auto vtable=*reinterpret_cast<const RoleU64* const*>(component);
 const auto result=reinterpret_cast<unsigned (*)(void*,void*,unsigned,void*)>(vtable[0x640/8])(component,event,flags,options);
 RecordHitStage3595(base,4,reinterpret_cast<RoleU64>(event),result);
 return result;
}

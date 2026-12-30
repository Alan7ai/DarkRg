#pragma once
// Experimental selector input. Only the reviewed 666F9CF call may bridge here.
// Candidate deployment is disabled until the normal packaging checks pass.
static int TutorialSpawnerGrade(void* spawner,void* resource,int grade,RoleU64 base){
 auto input=reinterpret_cast<const TutorialInputState2997*>(base+TutorialInputStateRva2997);
 int selected=grade;
 if(input->enable==1 && input->nonce &&
    *reinterpret_cast<const unsigned char*>(base+0xe1595dc) &&
    reinterpret_cast<bool (*)()>(base+0x1562d30)() &&
    SnapshotIsA3031(base,reinterpret_cast<RoleU64>(spawner),0x619fda0) &&
    SnapshotIsA3031(base,reinterpret_cast<RoleU64>(resource),0x6288f60)){
  RoleU64 world=reinterpret_cast<RoleU64 (*)(void*)>(base+0x63e1d70)(spawner);
  if(SnapshotLive3031(base,world)){
   RoleU64 mode=*reinterpret_cast<const RoleU64*>(world+0x1a8);
   if(SnapshotIsA3031(base,mode,0x629af00)){
    // DCSpawnerDataAsset.Items is an E8-stride native array at 68/70.
    // Require every candidate to identify a monster via its native soft path.
    RoleU64 asset=reinterpret_cast<RoleU64>(resource);
    RoleU64 rows=*reinterpret_cast<const RoleU64*>(asset+0x68);
    int count=*reinterpret_cast<const int*>(asset+0x70);
    bool monsters=rows && count>0 && count<=1024;
    for(int index=0;monsters && index<count;++index){
     const auto row=rows+0xe8ull*index;
#ifdef DND_TUTORIAL_SPAWN_GRADE_PATH
     // 666EDAC resolves the cached pointer first, then 666EDC0 checks
     // the path at spawner+3D0 (selected row+68) before loading it.
     monsters=*reinterpret_cast<const RoleU64*>(row+0x68)!=0 &&
              *reinterpret_cast<const RoleU64*>(row+0x90)==0;
#else
     monsters=*reinterpret_cast<const RoleU64*>(row+0x60)!=0;
#endif
    }
    if(monsters)selected=3021;
   }
  }
 }
 return selected;
}

extern "C" void DndTutorialSpawnerGrade3520(void* spawner,void* resource,int grade,RoleU64 base){
 using Setter=void (*)(void*,void*,int);
 reinterpret_cast<Setter>(base+0x666ff30)(spawner,resource,TutorialSpawnerGrade(spawner,resource,grade,base));
}

#ifdef DND_TUTORIAL_SPAWN_GRADE_DIRECT
#ifdef DND_TUTORIAL_SPAWN_GRADE_TRACE
struct TutorialGradeCall {
 RoleU64 spawner, caller;
 int originalGrade, selectedGrade, candidateCount, reserved;
};
struct TutorialGradeTrace {
 unsigned count, reserved;
 TutorialGradeCall rows[7];
};
static_assert(0x1452cd00+sizeof(SwordPhase3320)<=0x1452cf00);
static_assert(0x1452cf00+sizeof(TutorialGradeTrace)<=0x1452d000);
#endif
extern "C" void DndTutorialSpawnerGradeDirect(void* resource,int grade,void* output,RoleU64 base){
 // Both reviewed direct callers pass the owning spawner's array at +368.
 auto spawner=reinterpret_cast<void*>(reinterpret_cast<RoleU64>(output)-0x368);
 using Selector=void (*)(void*,int,void*);
 const int selected=TutorialSpawnerGrade(spawner,resource,grade,base);
 reinterpret_cast<Selector>(base+0x69cdb10)(resource,selected,output);
#ifdef DND_TUTORIAL_SPAWN_GRADE_TRACE
 if(selected==3021 && grade!=selected){
  auto trace=reinterpret_cast<TutorialGradeTrace*>(base+0x1452cf00);
  const unsigned index=trace->count;
  if(index<7){
   trace->rows[index]={reinterpret_cast<RoleU64>(spawner),reinterpret_cast<RoleU64>(__builtin_return_address(0))-base,grade,selected,*reinterpret_cast<const int*>(reinterpret_cast<RoleU64>(output)+8),0};
   __atomic_store_n(&trace->count,index+1,__ATOMIC_RELEASE);
  }
 }
#endif
}
#endif

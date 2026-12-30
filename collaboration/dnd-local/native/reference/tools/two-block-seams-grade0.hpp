#pragma once
// Include after the 3622 chain with both old export names renamed to Legacy3021.
// This candidate is exclusively ordinary two-block grade group 0.
// No legacy input-enable gate: every invocation of either native consumer uses 0.
extern "C" void DndTutorialSpawnerGrade3520(void* spawner,void* resource,int grade,RoleU64 base){
 (void)grade;
 using Setter=void (*)(void*,void*,int);
 reinterpret_cast<Setter>(base+0x666ff30)(spawner,resource,0);
}
extern "C" void DndTutorialSpawnerGradeDirect(void* resource,int grade,void* output,RoleU64 base){
 (void)grade;
 using Selector=void (*)(void*,int,void*);
 reinterpret_cast<Selector>(base+0x69cdb10)(resource,0,output);
}

#define DND_ROLE_LINKAGE static
#include "SelectedRole730.cpp"
#include "TutorialSelectedAccount2787.hpp"
extern "C" RoleU32 DndTutorialAccountInput2787(bool enabled,bool callerVerified,
 RoleAccount730* generated,const RoleProfile730* selected,const RoleLoadout1020* loadout,
 const TutorialAccountCopyApi2787* api){
 return static_cast<RoleU32>(PrepareTutorialAccount2787(enabled,callerVerified,generated,selected,loadout,api));
}

 if(!SnapshotLive3031(base,cls))return false;
 using Class=RoleU64 (*)(bool);
 RoleU64 parent=reinterpret_cast<Class>(base+0x6209dc0)(false);
 if(!parent)return false;
 int depth=*reinterpret_cast<const int*>(parent+0x38);
 if(depth<0||depth>*reinterpret_cast<const int*>(cls+0x38)||depth>128)return false;
 auto chain=*reinterpret_cast<const RoleU64*>(cls+0x30);
 if(!chain||*reinterpret_cast<const RoleU64*>(chain+8*depth)!=parent+0x30)return false;

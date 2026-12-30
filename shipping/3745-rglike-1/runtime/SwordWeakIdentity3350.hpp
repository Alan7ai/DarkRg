#pragma once
// Registry first: never dereference a retained actor to discover its identity.
static bool SwordWeakIdentity3350(RoleU64 base,RoleU64 object,RoleU64 key){
 unsigned index=static_cast<unsigned>(key),serial=static_cast<unsigned>(key>>32);
 if(object<0x10000||object%8||!serial)return false;
 int count=*reinterpret_cast<const int*>(base+0xe230008);
 if(count<=0||count>4000000||index>=static_cast<unsigned>(count))return false;
 RoleU64 chunks=*reinterpret_cast<const RoleU64*>(base+0xe230000);if(!chunks)return false;
 RoleU64 chunk=*reinterpret_cast<const RoleU64*>(chunks+8ull*(index>>16));if(!chunk)return false;
 RoleU64 row=chunk+24ull*(index&65535);
 return *reinterpret_cast<const RoleU64*>(row+8)==object&&
   !((*reinterpret_cast<const RoleU64*>(row)>>32)&0x10200000ull)&&
   *reinterpret_cast<const unsigned*>(row+16)==serial;
}

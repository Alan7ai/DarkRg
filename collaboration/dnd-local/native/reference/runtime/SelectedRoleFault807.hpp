// Optional owned-offline-host fault log. Uses existing Windows IAT entries.
// No debugger, exception suppression, context edits, loader, or game API call.
// Static callback code remains mapped for the entire owned process lifetime;
// Windows closes the one file handle and removes its callback on process exit.
#ifndef DND_ROLE_FAULT_BODY
struct FaultException807 {
 RoleU32 code,flags; void* nested; RoleU64 address; RoleU32 count,padding;
 RoleU64 information[15];
};
struct FaultPointers807 { FaultException807* exception; unsigned char* context; };
static_assert(__builtin_offsetof(FaultException807,address)==16);
static_assert(__builtin_offsetof(FaultException807,information)==32);
extern "C" RoleAccount730* DndRoleLookup736(void*,const RoleString730*,RoleU64);
extern "C" long DndRoleFault807(FaultPointers807*);
static RoleU64 FaultContext807(const unsigned char* p,unsigned n){return *reinterpret_cast<const RoleU64*>(p+n);}
// Optional historical diagnostic sink is excluded from this source export.
static bool InstallRoleFault807(RoleU64,RoleU64,RoleU64) { return false; }

#else
extern "C" long DndRoleFault807(FaultPointers807* p) {
 // Packager independently verifies lookup entry RVA before this constant is used.
 RoleU64 base=reinterpret_cast<RoleU64>(&DndRoleLookup736)-340897792ull;
 auto state=reinterpret_cast<volatile RoleU64*>(base+0x10a578d8);
 RoleU64 tid;__asm__ volatile("movq %%gs:0x48, %0":"=r"(tid));
 if(!p || !p->exception || !p->context || p->exception->code!=0xc0000005u ||
    state[0]!=base || state[2]!=tid || !state[1])return 0;
 RoleU64 expected=0;if(!__atomic_compare_exchange_n(&state[4],&expected,1ull,false,__ATOMIC_SEQ_CST,__ATOMIC_SEQ_CST))return 0;
 auto role=reinterpret_cast<const volatile RoleU64*>(base+0x10a57900);
 volatile RoleU64 data[32];
 data[0]=0x31544c46454c4f52ull; // little-endian ROLEFLT1
 data[1]=base;data[2]=tid;data[3]=p->exception->code;data[4]=p->exception->address;
 data[5]=p->exception->count>=2?p->exception->information[0]:0;
 data[6]=p->exception->count>=2?p->exception->information[1]:0;
 data[7]=role[2];data[8]=role[3];data[9]=role[7];
 data[10]=*reinterpret_cast<const volatile RoleU32*>(base+0x10a57900+604);
 for(unsigned i=0;i<17;++i)data[11+i]=FaultContext807(p->context,120+i*8);
 data[28]=state[3];data[29]=state[4];data[30]=0;data[31]=0;
 using Write=int (*)(void*,const void*,RoleU32,RoleU32*,void*);
 using Flush=int (*)(void*);RoleU32 written=0;
 (*reinterpret_cast<Write*>(base+0xf6973b8))(reinterpret_cast<void*>(state[1]),const_cast<const RoleU64*>(data),sizeof(data),&written,nullptr);
 (*reinterpret_cast<Flush*>(base+0xf697418))(reinterpret_cast<void*>(state[1]));
 return 0; // EXCEPTION_CONTINUE_SEARCH, including when logging fails.
}
#endif

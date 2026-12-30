#pragma once
// One bounded read of the run-local file at the ORIGINAL tutorial producer.
// Win32 IAT contracts3053; no network, remote thread or new game function.
struct alignas(8) TutorialSourceRoute3053 {
 RoleU64 enable,nonce,consumedGeneration,characterRevision,equipmentRevision,status;
 RoleU32 pathUnits,reserved;unsigned short path[260];unsigned char matchHash[16];
};
static_assert(sizeof(TutorialSourceRoute3053)==592);
static_assert(__builtin_offsetof(TutorialSourceRoute3053,path)==56);
static_assert(__builtin_offsetof(TutorialSourceRoute3053,matchHash)==576);
static constexpr RoleU64 TutorialRouteRva3053=0x1452c500;
#ifdef DND_TUTORIAL_REPEAT_ROUNDS
static bool ResetTutorialRound3120(RoleU64 base,TutorialInputState2997* state);
#endif
static bool LoadTutorialCurrent3053(RoleU64 base,TutorialInputState2997* state){
 auto route=reinterpret_cast<TutorialSourceRoute3053*>(base+TutorialRouteRva3053);
 if(route->enable!=1||route->nonce!=state->nonce||route->pathUnits<2||route->pathUnits>260||route->path[route->pathUnits-1]){route->status=1;return false;}
 // The route is armed once by the strict owned-process publisher. Backend
 // writes a temporary complete file and atomically replaces only this path.
 using Open=void* (*)(const unsigned short*,unsigned,unsigned,void*,unsigned,unsigned,void*);
 using Size=int (*)(void*,long long*);using Read=int (*)(void*,void*,unsigned,unsigned*,void*);using Close=int (*)(void*);
 auto open=reinterpret_cast<Open>(*reinterpret_cast<RoleU64*>(base+0xf697400));
 auto size=reinterpret_cast<Size>(*reinterpret_cast<RoleU64*>(base+0xf697438));
 auto read=reinterpret_cast<Read>(*reinterpret_cast<RoleU64*>(base+0xf6973c0));
 auto close=reinterpret_cast<Close>(*reinterpret_cast<RoleU64*>(base+0xf697488));
 auto handle=open(route->path,0x80000000u,5,nullptr,3,0x80,nullptr);
 if(handle==reinterpret_cast<void*>(~RoleU64(0))){route->status=2;return false;}
 constexpr unsigned bytes=64+608+0x9000;
 long long length=0;if(!size(handle,&length)||length!=bytes){close(handle);route->status=3;return false;}
 using Allocate=void* (*)(RoleU64,unsigned);using Free=void (*)(void*);
 auto buffer=static_cast<unsigned char*>(reinterpret_cast<Allocate>(base+0x1563bf0)(bytes,16));
 if(!buffer){close(handle);route->status=4;return false;}
 unsigned got=0;bool complete=read(handle,buffer,bytes,&got,nullptr)&&got==bytes;close(handle);
 auto release=[&](){reinterpret_cast<Free>(base+0x1559a70)(buffer);};
 if(!complete){release();route->status=5;return false;}
 auto q=[&](unsigned n){return *reinterpret_cast<const RoleU64*>(buffer+n);};
 auto d=[&](unsigned n){return *reinterpret_cast<const RoleU32*>(buffer+n);};
 if(q(0)!=0x31303533444e444cull||q(8)!=state->nonce||d(16)!=bytes||d(20)!=3053||!q(24)){
  release();route->status=6;return false;
 }
 bool sameMatch=true;
 for(unsigned i=0;i<16;++i)if(buffer[48+i]!=route->matchHash[i])sameMatch=false;
#ifdef DND_TUTORIAL_REPEAT_ROUNDS
 const bool next=route->consumedGeneration&&q(24)>route->consumedGeneration&&!sameMatch;
#ifdef DND_TUTORIAL_FOLLOW_SELECTION
 const bool initialSwitch=!route->consumedGeneration&&!sameMatch;
#else
 const bool initialSwitch=false;
#endif
 if(!next&&!initialSwitch&&(!sameMatch||route->consumedGeneration)){release();return false;}
#else
 if(!sameMatch||route->consumedGeneration){release();route->status=7;return false;}
#endif
 auto role=reinterpret_cast<const RoleRecord736*>(buffer+64);
 auto input=reinterpret_cast<const RoleLoadoutRecord1031*>(buffer+64+608);
 if(role->enable!=1||role->nonce!=state->nonce||!role->level||role->level>0x7fffffffu||
    input->enable!=1||input->nonce!=state->nonce||input->version!=1031||input->expectedItems>64||input->wireBytes<1||input->wireBytes>32768){
  release();route->status=8;return false;
 }
 RoleString730 strings[4];
 for(unsigned i=0;i<4;++i){strings[i]={role->values[i],int(role->lengths[i]),65};if(!RoleText730(strings[i])){release();route->status=9;return false;}}
 RoleString730 account{state->selected.values[0],int(state->selected.lengths[0]),65};
 RoleString730 character{state->selected.values[2],int(state->selected.lengths[2]),65};
 RoleString730 design{state->selected.values[3],int(state->selected.lengths[3]),65};
 bool sameRole=RoleEqual730(strings[2],character)&&RoleEqual730(strings[3],design);
#ifdef DND_TUTORIAL_REPEAT_ROUNDS
 // A newly published match may carry another selected role of this account.
 // The old round must still pass the native completion check below.
 if(next||initialSwitch)sameRole=true;
#endif
 if(!RoleEqual730(strings[0],account)||!sameRole||!RoleClassInput730(strings[3],strings[3])){
  release();route->status=10;return false;
 }
#ifdef DND_TUTORIAL_REPEAT_ROUNDS
 if(next){
  if(!ResetTutorialRound3120(base,state)){release();return false;}
 }
 if(next||initialSwitch)for(unsigned i=0;i<16;++i)route->matchHash[i]=buffer[48+i];
#endif
 // Only this GameThread consumer writes the already allocated input records
 // now. No external publisher rewrites a buffer while gameplay reads it.
 for(unsigned i=0;i<608;++i)reinterpret_cast<unsigned char*>(&state->selected)[i]=buffer[64+i];
 for(unsigned i=0;i<0x9000;++i)reinterpret_cast<unsigned char*>(base+RoleLoadoutRva1031)[i]=buffer[64+608+i];
 state->selectionRevision=q(24);route->consumedGeneration=q(24);
 route->characterRevision=q(32);route->equipmentRevision=q(40);route->status=100;
 release();return true;
}




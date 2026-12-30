#pragma once
// Bounded headless-host INPUT experiment. Native enum/field1721-1729,
// actual typed same-Pawn host/client value1 in run100436. No ability/tag writes.
struct MeshAnimationTrace1740 {
 RoleU64 magic,nonce,sequence,attempts,thread,pawn,mesh,canonical,actualClass,owner,outer,before,after,status,reserved[2];
};
static_assert(sizeof(MeshAnimationTrace1740)==128);
static_assert(0x9100+sizeof(MeshAnimationTrace1740)<=0xa000);
struct RestartCompletionTrace1774 {RoleU64 magic,nonce,sequence,calls,mode,controller,pawn,status;};
static_assert(sizeof(RestartCompletionTrace1774)==64);
static_assert(0x9180+sizeof(RestartCompletionTrace1774)<=0xa000);
static void ApplyMeshAnimation1740(RoleU64 pawn,RoleU64 mesh,RoleU64 canonical,bool meshLive,MeshAnimationTrace1740* t){
 if(!meshLive||!mesh||!canonical){t->status=17401;return;}
 t->actualClass=RoleQ736(mesh,0x10);t->owner=RoleQ736(mesh,0xa8);t->outer=RoleQ736(mesh,0x20);
 // The observed exact native SkeletalMeshComponent is sufficient; unknown
 // subclasses are refused rather than walking arbitrary unvalidated memory.
 if(t->actualClass!=canonical||t->owner!=pawn||t->outer!=pawn){t->status=17402;return;}
 auto policy=reinterpret_cast<volatile unsigned char*>(mesh+0x85c);
 t->before=*policy;t->after=t->before;
 if(t->before==0){t->status=17403;return;}
 // Only the actually observed native AlwaysTickPose input is eligible.
 if(t->before!=1){t->status=17404;return;}
 *policy=0; // Native AlwaysTickPoseAndRefreshBones; NOT an animation completion.
 t->after=*policy;t->status=t->after==0?17405:17406;
}
extern "C" void DndConfigureNativeMesh1740(RoleU64 pawn,RoleU64 base){
 auto role=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 auto current=reinterpret_cast<const RoleU64*>(base+0x10a57400);
 using Live=bool (*)(RoleU64,RoleU64);auto live=reinterpret_cast<Live>(base+0x10a56990);
 RoleU64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
 // Record only the already published owned run, on its GameThread.
 if(role->enable!=1||!role->nonce||current[0]!=1||role->nonce!=current[1]||thread!=current[9])return;
 auto t=reinterpret_cast<MeshAnimationTrace1740*>(base+0x1452c100);
 if(t->attempts)return;
 ++t->sequence;t->magic=0x303437314d494e41ull;t->nonce=role->nonce;t->attempts=1;
 t->thread=thread;t->pawn=pawn;
 if(!pawn||!live(base,pawn)){t->status=17410;++t->sequence;return;}
 auto component=RoleQ736(pawn,0xae0);
 // Reuse existing selected-account/nonce/GameThread/live World/authority guard.
 unsigned rejection=0;
 auto eligible=EligibleV2Pawn1302(reinterpret_cast<void*>(component),base,&rejection);
 if(eligible!=pawn){t->reserved[0]=rejection;t->reserved[1]=eligible;t->status=17411;++t->sequence;return;}
 t->mesh=RoleQ736(pawn,0x328);
 t->canonical=RoleQ736(base+0xe27f480);
 ApplyMeshAnimation1740(pawn,t->mesh,t->canonical,live(base,t->mesh),t);
 ++t->sequence;
 // The normal getter/ability initializer proceeds. All native activation,
 // montage, notify, cancellation and end logic stays responsible for completion.
}
extern "C" void DndRestartCompletion1774(void* mode,void* controller,RoleU64 base){
 // Native exec309F890 marshals exactly these two arguments and calls slot890.
 // The bound DungeonCrawl table uses3088D30. It invokes the native spawn path
 // at898 and returns. Original spawning/possession ALWAYS runs once first.
 using Restart=void (*)(void*,void*);
 reinterpret_cast<Restart>(base+0x3088d30)(mode,controller);
 auto role=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 auto current=reinterpret_cast<const RoleU64*>(base+0x10a57400);
 RoleU64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
 if(role->enable!=1||!role->nonce||current[0]!=1||role->nonce!=current[1]||
    thread!=current[9]||reinterpret_cast<RoleU64>(mode)!=current[4]||!controller)return;
 using Live=bool (*)(RoleU64,RoleU64);auto live=reinterpret_cast<Live>(base+0x10a56990);
 if(!live(base,current[4])||!live(base,reinterpret_cast<RoleU64>(controller)))return;
 RoleString730 account{role->values[0],static_cast<int>(role->lengths[0]),65};
 if(!RoleEqual730(*reinterpret_cast<const RoleString730*>(static_cast<unsigned char*>(controller)+0xaf8),account))return;
 auto t=reinterpret_cast<RestartCompletionTrace1774*>(base+0x1452c180);
 ++t->sequence;t->magic=0x3437373154534552ull;t->nonce=role->nonce;++t->calls;
 t->mode=reinterpret_cast<RoleU64>(mode);t->controller=reinterpret_cast<RoleU64>(controller);
 t->pawn=RoleQ736(t->controller,0x2e8);t->status=t->pawn?17742:17741;
 if(t->calls>4)t->status=17743;
 // Diagnostic only: this Pawn can precede the actual selected-player Pawn.
 ++t->sequence;
}

// CALL68068FA, after normal selected-Pawn initialization. RCX remains the
// original cleanup argument; a leaf bridge separately forwards RSI as Pawn.
extern "C" void DndPawnInitializationComplete1837(void* cleanup,RoleU64 pawn,RoleU64 base){
 using Cleanup=void (*)(void*);
 reinterpret_cast<Cleanup>(base+0x60b2dc0)(cleanup);
 // Bootstrap/foreign initializers must not consume the selected attempt.
 using Live=bool (*)(RoleU64,RoleU64);
 auto live=reinterpret_cast<Live>(base+0x10a56990);
 if(!pawn||!live(base,pawn))return;
 auto component=RoleQ736(pawn,0xae0);
 if(EligibleV2Pawn1302(reinterpret_cast<void*>(component),base)!=pawn)return;
 DndConfigureNativeMesh1740(pawn,base);
}

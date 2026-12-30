#pragma once
// One proven call only:64911A6, native notify -> SendGameplayEventToActor.
// Arguments and native execution remain unchanged. No synthetic notification.
struct SkillNotifyRow2005 {
 RoleU64 thread,pawn,tag,payload,phase,reserved[3];
};
struct SkillNotifyTrace2005 {
 RoleU64 magic,nonce,sequence,calls,returned,dropped,reserved[2];
 SkillNotifyRow2005 rows[32];
};
static_assert(sizeof(SkillNotifyRow2005)==64);
static_assert(sizeof(SkillNotifyTrace2005)==2112);
static_assert(0x9200+sizeof(SkillNotifyTrace2005)<=0xa000);
static bool SkillNotifyName2073(RoleU64 base,RoleU64 tag){
 // Same verified FName pool layout used by Read-Name. Fixed business event
 // only; ordinary attacks must never consume its diagnostic capacity.
 static const char name[]="Event.Skill.Active.Notify";
 if(tag>>32)return false;
 unsigned id=static_cast<unsigned>(tag),block=id>>16;
 if(block>8191)return false;
 auto pool=RoleQ736(base+0xe164390,8*block);if(!pool)return false;
 auto entry=pool+2*(id&0xffff);
 unsigned header=*reinterpret_cast<const unsigned short*>(entry);
 if((header>>6)!=sizeof(name)-1)return false;
 for(unsigned i=0;i<sizeof(name)-1;++i){
  unsigned ch=(header&1)?reinterpret_cast<const unsigned short*>(entry+2)[i]:reinterpret_cast<const unsigned char*>(entry+2)[i];
  if(ch!=static_cast<unsigned char>(name[i]))return false;
 }
 return true;
}
static bool SkillRecipientClass2073(RoleU64 actual,RoleU64 canonical){
 if(actual<0x10000||canonical<0x10000)return false;
 if(actual==canonical)return true;
 int expected=*reinterpret_cast<const int*>(canonical+0x38),depth=*reinterpret_cast<const int*>(actual+0x38);
 auto chain=RoleQ736(actual,0x30);
 return expected>=0&&expected<=depth&&depth<=128&&chain>=0x10000&&RoleQ736(chain,8*expected)==canonical+0x30;
}
extern "C" void DndSkillNotify2005(void* pawn,RoleU64 tag,void* payload,RoleU64 base){
 auto role=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 auto current=reinterpret_cast<const RoleU64*>(base+0x10a57400);
 RoleU64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
 SkillNotifyTrace2005* trace=nullptr;SkillNotifyRow2005* row=nullptr;RoleU64 previous=0;bool scoped=false;
 if(role->enable==1&&role->nonce&&current[0]==1&&role->nonce==current[1]&&thread==current[9]){
  using Live=bool (*)(RoleU64,RoleU64);auto live=reinterpret_cast<Live>(base+0x10a56990);
  auto address=reinterpret_cast<RoleU64>(pawn);
  if(address&&live(base,address)&&EligibleV2Pawn1302(reinterpret_cast<void*>(RoleQ736(address,0xae0)),base)==address){
   trace=reinterpret_cast<SkillNotifyTrace2005*>(base+0x1452c200);
   ++trace->sequence;trace->magic=0x35303032594e5446ull;trace->nonce=role->nonce;
   previous=trace->reserved[0];trace->reserved[0]=0;scoped=SkillNotifyName2073(base,tag);
   if(scoped){auto ordinal=trace->calls++;
    if(ordinal<32){row=&trace->rows[ordinal];row->thread=thread;row->pawn=address;row->tag=tag;
     row->payload=0;row->phase=1;trace->reserved[0]=ordinal+1;
    }else ++trace->dropped;
   }else ++trace->reserved[1];
   ++trace->sequence;
  }
 }
 // Native call owns/consumes its original payload. Never dereference it after.
 using Original=void (*)(void*,RoleU64,void*);
 reinterpret_cast<Original>(base+0x5b9feb0)(pawn,tag,payload);
 if(trace){++trace->sequence;if(scoped)++trace->returned;if(row)row->phase=2;trace->reserved[0]=previous;++trace->sequence;}
}
// CALL5B9FF1C is the original recipient resolver, inside the original send.
// Observe its actual return; never invoke a second lookup or replace the result.
extern "C" RoleU64 DndSkillRecipient2026(void* pawn,unsigned char lookup,RoleU64 base){
 using Original=RoleU64 (*)(void*,unsigned char);
 RoleU64 asc=reinterpret_cast<Original>(base+0x5bfc8b0)(pawn,lookup);
 auto role=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 auto current=reinterpret_cast<const RoleU64*>(base+0x10a57400);
 RoleU64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
 auto trace=reinterpret_cast<SkillNotifyTrace2005*>(base+0x1452c200);
 if(role->enable!=1||!role->nonce||current[0]!=1||current[1]!=role->nonce||thread!=current[9]||
    trace->magic!=0x35303032594e5446ull||trace->nonce!=role->nonce||trace->reserved[0]<1||trace->reserved[0]>32)return asc;
 auto row=&trace->rows[trace->reserved[0]-1];
 if(row->phase!=1||row->thread!=thread||row->pawn!=reinterpret_cast<RoleU64>(pawn))return asc;
 ++trace->sequence;row->reserved[0]=asc;row->reserved[1]=~RoleU64(0);row->reserved[2]=~RoleU64(0);row->payload=0;
 using Live=bool (*)(RoleU64,RoleU64);auto live=reinterpret_cast<Live>(base+0x10a56990);
 if(asc&&live(base,asc)&&SkillRecipientClass2073(RoleQ736(asc,0x10),RoleQ736(base+0xe41d920))&&RoleQ736(asc,0xa8)==row->pawn){
  // All delegates, not just exact matching callbacks. Zero is decisive only
  // for this concrete branch; nonzero does not prove a matching subscriber.
  row->reserved[1]=*reinterpret_cast<const unsigned*>(asc+0x560);
  row->reserved[2]=*reinterpret_cast<const unsigned*>(asc+0x2d0);
  // Native GameplayAbilityLocalAnimMontage.AnimatingAbility weak handle1992.
  // Captured while resolving this send, not inferred from a late snapshot.
  row->payload=RoleQ736(asc,0x82c);
 }
 ++trace->sequence;return asc;
}
struct SkillCallbackRow2033 {RoleU64 notifyOrdinal,branch,thread,instance,target,first,second,result,boundWeak,boundMethod,taskAscWeak;};
struct SkillCallbackTrace2033 {RoleU64 magic,nonce,sequence,calls,returned,dropped,reserved[2];SkillCallbackRow2033 rows[16];};
static_assert(sizeof(SkillCallbackRow2033)==88);
static_assert(sizeof(SkillCallbackTrace2033)==1472);
static_assert(0x9a40+sizeof(SkillCallbackTrace2033)<=0xa000);
static RoleU64 SkillTaskASC2086(RoleU64 base,RoleU64 weak,RoleU64 method){
 unsigned index=static_cast<unsigned>(weak),serial=static_cast<unsigned>(weak>>32);
 int count=*reinterpret_cast<const int*>(base+0xe230008);
 if(!serial||count<0||count>2000000||index>=static_cast<unsigned>(count))return 0;
 auto table=RoleQ736(base+0xe230000);if(!table)return 0;
 auto chunk=RoleQ736(table,8*(index>>16));if(!chunk)return 0;
 auto item=chunk+24*(index&0xffff);
 if(*reinterpret_cast<const unsigned*>(item+16)!=serial||(*reinterpret_cast<const unsigned*>(item+4)&0x10200000))return 0;
 auto object=RoleQ736(item,8);if(!object)return 0;
 auto vt=RoleQ736(object);if(vt-base>0x1452d000-0x308)return 0;
 // Only the observed AsyncTaskWaitGameplayEvent contract2071/2085:
 // its native GetASC resolves weak+30; its exact receive handler is6566D60.
 if(RoleQ736(vt,0x2e0)==base+0x5b89d80&&RoleQ736(vt,0x300)==base+0x6566d60)return RoleQ736(object,0x30);
 //2149: the actually observed native AbilityTask event callback65482F0
 // checks its owning GameplayAbility at+68 (2128/2129). No game calls.
 // Validate the strong owner against GUObjectArray before reading its
 // proven skill override and native ActorInfo ASC weak2147/2148.
 if(method!=base+0x65482f0)return 0;
 auto owner=RoleQ736(object,0x68);if(owner<0x10000||(owner&7))return 0;
 unsigned oi=*reinterpret_cast<const unsigned*>(owner+0xc);if(oi>=static_cast<unsigned>(count))return 0;
 auto oc=RoleQ736(table,8*(oi>>16));if(!oc)return 0;
 auto it=oc+24*(oi&0xffff);
 if(RoleQ736(it,8)!=owner||!(*reinterpret_cast<const unsigned*>(it+16))||(*reinterpret_cast<const unsigned*>(it+4)&0x10200000))return 0;
 auto ov=RoleQ736(owner);if(ov-base>0x1452d000-0x4a0)return 0;
 auto activate=RoleQ736(ov,0x498);if(activate!=base+0x6606320&&activate!=base+0x66065a0)return 0;
 auto info=RoleQ736(owner,0x328);if(info<0x10000||(info&7))return 0;
 return RoleQ736(info,0x20);
}
static unsigned char SkillCallback2033(void* instance,RoleU64 first,RoleU64 second,RoleU64 base,RoleU64 branch){
 // Same native delegate virtual invocation, exactly once, same arguments.
 auto target=RoleQ736(RoleQ736(reinterpret_cast<RoleU64>(instance)),0x50);
 auto role=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 auto current=reinterpret_cast<const RoleU64*>(base+0x10a57400);
 auto parent=reinterpret_cast<const SkillNotifyTrace2005*>(base+0x1452c200);
 RoleU64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
 SkillCallbackTrace2033* trace=nullptr;SkillCallbackRow2033* row=nullptr;
 if(role->enable==1&&role->nonce&&current[0]==1&&current[1]==role->nonce&&thread==current[9]&&
    parent->magic==0x35303032594e5446ull&&parent->nonce==role->nonce&&parent->reserved[0]>=1&&parent->reserved[0]<=32){
  auto active=&parent->rows[parent->reserved[0]-1];
  if(active->phase==1&&active->thread==thread){
   trace=reinterpret_cast<SkillCallbackTrace2033*>(base+0x1452ca40);
   ++trace->sequence;trace->magic=0x333330324b424353ull;trace->nonce=role->nonce;auto ordinal=trace->calls++;
   if(ordinal<16){row=&trace->rows[ordinal];row->notifyOrdinal=parent->reserved[0];row->branch=branch;row->thread=thread;
    row->instance=reinterpret_cast<RoleU64>(instance);row->target=target;row->first=first;row->second=second;row->result=~RoleU64(0);
    row->boundWeak=0;row->boundMethod=0;row->taskAscWeak=0;
    // Only these two actually observed native delegate layouts are proven
    // by2063/2066 to read weak+18 and method+20. Unknown layouts stay unknown.
    if(target==base+0x6564eb0||target==base+0x6541930){row->boundWeak=RoleQ736(reinterpret_cast<RoleU64>(instance),0x18);row->boundMethod=RoleQ736(reinterpret_cast<RoleU64>(instance),0x20);
#ifndef DND_ROLE_TASK_QUALIFICATION_TRACE
     row->taskAscWeak=SkillTaskASC2086(base,row->boundWeak,row->boundMethod);
#endif
    }
   }else ++trace->dropped;
   ++trace->sequence;
  }
 }
 using Invoke=unsigned char (*)(void*,RoleU64,RoleU64);
 auto result=reinterpret_cast<Invoke>(target)(instance,first,second);
 if(trace){++trace->sequence;++trace->returned;if(row)row->result=result;++trace->sequence;}
 return result;
}
extern "C" unsigned char DndSkillExactCallback2033(void* instance,RoleU64 first,RoleU64 second,RoleU64 base){return SkillCallback2033(instance,first,second,base,1);}
extern "C" unsigned char DndSkillContainerCallback2033(void* instance,RoleU64 first,RoleU64 second,RoleU64 base){return SkillCallback2033(instance,first,second,base,2);}

#ifdef DND_ROLE_TASK_QUALIFICATION_TRACE
//2190: exact CALL654831D -> native AbilityTask eligibility5BA33E0.
// Two existing header reserved words are16-bit seen/result masks. No new buffer.
// Prior2178 actual task ASC relation remains evidence; this mode leaves that
// optional row field unknown, to keep the fixed code allocation unchanged.
extern "C" unsigned char DndSkillTaskQualification2190(void* task,RoleU64 base){
 using Original=unsigned char (*)(void*);
 auto result=reinterpret_cast<Original>(base+0x5ba33e0)(task);
 auto role=reinterpret_cast<const RoleRecord736*>(base+0x10a57900);
 auto current=reinterpret_cast<const RoleU64*>(base+0x10a57400);
 auto parent=reinterpret_cast<const SkillNotifyTrace2005*>(base+0x1452c200);
 auto trace=reinterpret_cast<SkillCallbackTrace2033*>(base+0x1452ca40);
 RoleU64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
 if(role->enable!=1||!role->nonce||current[0]!=1||current[1]!=role->nonce||thread!=current[9]||
    parent->magic!=0x35303032594e5446ull||parent->nonce!=role->nonce||!parent->reserved[0]||
    trace->magic!=0x333330324b424353ull||trace->nonce!=role->nonce||!trace->calls||trace->calls>16)return result;
 auto row=&trace->rows[trace->calls-1];
 if(row->thread!=thread||row->notifyOrdinal!=parent->reserved[0]||row->result!=~RoleU64(0)||row->boundMethod!=base+0x65482f0)return result;
 auto address=reinterpret_cast<RoleU64>(task);if(!address)return result;
 auto index=*reinterpret_cast<const unsigned*>(address+0xc);
 int count=*reinterpret_cast<const int*>(base+0xe230008);
 if(count<0||count>2000000||index>=static_cast<unsigned>(count)||index!=static_cast<unsigned>(row->boundWeak))return result;
 auto table=RoleQ736(base+0xe230000);if(!table)return result;
 auto chunk=RoleQ736(table,8*(index>>16));if(!chunk)return result;
 auto item=chunk+24*(index&0xffff);
 if(RoleQ736(item,8)!=address||*reinterpret_cast<const unsigned*>(item+16)!=static_cast<unsigned>(row->boundWeak>>32))return result;
 auto bit=RoleU64(1)<<(trace->calls-1);++trace->sequence;trace->reserved[0]|=bit;if(result)trace->reserved[1]|=bit;++trace->sequence;
 return result;
}
#endif

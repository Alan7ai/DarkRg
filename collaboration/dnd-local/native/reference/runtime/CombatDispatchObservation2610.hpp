#pragma once
// Two fixed native entries only. No input, skill activation, damage or state
// override. Original functions always run once, including disabled diagnostics.
namespace {
struct CombatRow2610 {
 U64 ordinal,kind,thread,object,argument,output,associatedAsc,pawn,result,state;
};
struct CombatTrace2610 {
 U64 sequence,count,dropped,enteredAction,enteredDamage,returnedAction,returnedDamage,reserved;
 CombatRow2610 rows[8];
};
static_assert(sizeof(CombatTrace2610)==704);
static_assert(sizeof(Trace)<=0xa00 && 0xa00+sizeof(CombatTrace2610)<=4096);
struct ActionAdmission2610 {U64 sequence,calls,component,asc,pawn,recorded;};
static_assert(0xd00+sizeof(ActionAdmission2610)<=4096);
static bool combatEnabled2610(U64 base){
 auto control=reinterpret_cast<const Trace*>(base+0x15006000);
 auto input=reinterpret_cast<const U64*>(base+0x10a57400);
 U64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
 return control->enabled==1 && control->nonce && input[0]==1 && control->nonce==input[1] && thread==input[9];
}
static CombatRow2610* reserveCombat2610(U64 base,U64 kind,U64 object,U64 argument,U64 output,U64 asc,U64 pawn){
 auto control=reinterpret_cast<const Trace*>(base+0x15006000);
 auto input=reinterpret_cast<const U64*>(base+0x10a57400);
 U64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
 if(control->enabled!=1 || !control->nonce || input[0]!=1 || control->nonce!=input[1] || thread!=input[9])return nullptr;
 auto world=input[6],mode=input[4],gs=input[5];
 if(!live(base,world)||!live(base,mode)||!live(base,gs)||!live(base,pawn)||!live(base,asc))return nullptr;
 if(DndMonster2366::q(world,0x1a8)!=mode || DndMonster2366::q(world,0x1b0)!=gs || DndMonster2366::q(mode,0x600)!=gs || DndMonster2366::q(asc,0xa8)!=pawn)return nullptr;
 using World=U64 (*)(void*);
 if(reinterpret_cast<World>(base+0x63e1d70)(reinterpret_cast<void*>(pawn))!=world)return nullptr;
 auto trace=reinterpret_cast<CombatTrace2610*>(base+0x15006a00);
 // Native initialization also runs damage calculations. Preserve those calls,
 // but reserve the bounded event window for the first admitted action onward.
 // If no action is admitted, damage coverage remains explicitly unknown.
 if(kind==2 && trace->enteredAction==0){++trace->sequence;++trace->reserved;++trace->sequence;return nullptr;}
 ++trace->sequence;if(kind==1)++trace->enteredAction;else ++trace->enteredDamage;
 auto index=trace->count++;
 if(index>=8){++trace->dropped;++trace->sequence;return nullptr;}
 auto& row=trace->rows[index];
 row.ordinal=index+1;row.kind=kind;row.thread=thread;row.object=object;row.argument=argument;
 row.output=output;row.associatedAsc=asc;row.pawn=pawn;row.result=0;row.state=1;
 ++trace->sequence;return &row;
}
static void completeCombat2610(U64 base,CombatRow2610* row,U64 result){
 if(!row)return;
 auto trace=reinterpret_cast<CombatTrace2610*>(base+0x15006a00);
 ++trace->sequence;row->result=result;
 if(row->kind==1)++trace->returnedAction;else ++trace->returnedDamage;
 __atomic_store_n(&row->state,2,__ATOMIC_RELEASE);++trace->sequence;
}
}
extern "C" bool DndCombatAction2610(void* component,void* asc,U64 action,U64 base){
 CombatRow2610* row=nullptr;
 ActionAdmission2610* admission=nullptr;
 if(combatEnabled2610(base)){
  admission=reinterpret_cast<ActionAdmission2610*>(base+0x15006d00);
  ++admission->sequence;++admission->calls;
  admission->component=reinterpret_cast<U64>(component);admission->asc=reinterpret_cast<U64>(asc);
  admission->pawn=0;admission->recorded=0;++admission->sequence;
 }
 if(combatEnabled2610(base) && live(base,reinterpret_cast<U64>(component)) && live(base,reinterpret_cast<U64>(asc))){
  auto pawn=DndMonster2366::q(reinterpret_cast<U64>(component),0xa8);
  row=reserveCombat2610(base,1,reinterpret_cast<U64>(component),action,0,reinterpret_cast<U64>(asc),pawn);
  if(admission){++admission->sequence;admission->pawn=pawn;admission->recorded=row?1:0;++admission->sequence;}
 }
 using Original=bool (*)(void*,void*,U64);
 bool result=reinterpret_cast<Original>(base+0x66a4920)(component,asc,action);
 completeCombat2610(base,row,result?1:0);return result;
}
// Preserve the native RAX result as well as output-object writes. Raw argument
// pointers are event associations, not proof of a complete damage calculation.
extern "C" U64 DndCombatDamage2610(void* calculation,void* parameters,void* output,U64 base){
 CombatRow2610* row=nullptr;
 if(combatEnabled2610(base) && parameters){
  //2608 original Execute body first resolves parameters+A8 via this exact getter.
  using Asc=U64 (*)(void*);
  auto asc=reinterpret_cast<Asc>(base+0x5c4cb20)(parameters);
  if(live(base,asc)){
   auto pawn=DndMonster2366::q(asc,0xa8);
   row=reserveCombat2610(base,2,reinterpret_cast<U64>(calculation),reinterpret_cast<U64>(parameters),reinterpret_cast<U64>(output),asc,pawn);
  }
 }
 using Original=U64 (*)(void*,void*,void*);
 U64 result=reinterpret_cast<Original>(base+0x65d1500)(calculation,parameters,output);
 completeCombat2610(base,row,result);return result;
}
extern "C" const U64 DndCombatLayout2610[]={0x15006a00,sizeof(CombatTrace2610),sizeof(CombatRow2610),8,64};

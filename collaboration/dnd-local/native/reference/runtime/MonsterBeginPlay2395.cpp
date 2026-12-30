#include "MonsterInitialization2386.hpp"
using U64=DndMonster2362::U64;
using U32=unsigned int;
namespace {
struct Health {U64 attribute;U32 healthBase,healthCurrent,maxBase,maxCurrent;};
struct Row {
 U64 actor;U32 index,serial;U32 state,result;
 Health before,after;
 DndMonster2386::Report report;
};
struct Trace {U64 enabled,nonce,calls,scopeDenied,matched,count,dropped,reserved;Row rows[4];};
static_assert(sizeof(Trace)<=4096);
struct Scope {DndMonster2371::Context context;U64 nonce;};
static_assert(__builtin_offsetof(Scope,context)==0);
static_assert(__builtin_offsetof(DndMonster2371::Context,resources)==0);
static bool live(U64 base,U64 object){
 using Check=bool (*)(U64,U64);return reinterpret_cast<Check>(base+0x10a56990)(base,object);
}
static bool admitted(const DndMonster2366::Context* resources){
 auto scope=reinterpret_cast<const Scope*>(resources);auto base=resources->imageBase;
 auto input=reinterpret_cast<const U64*>(base+0x10a57400);
 auto trace=reinterpret_cast<const Trace*>(base+0x15006000);
 U64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
 if(trace->enabled!=1 || !trace->nonce || trace->nonce!=scope->nonce ||
    input[0]!=1 || input[1]!=scope->nonce ||
    thread!=input[9] || scope->context.world!=input[6])return false;
 auto mode=input[4],gs=input[5],world=input[6];
 return live(base,mode)&&live(base,gs)&&live(base,world)&&live(base,scope->context.monster)&&
  DndMonster2366::q(world,0x1a8)==mode && DndMonster2366::q(world,0x1b0)==gs &&
  DndMonster2366::q(mode,0x600)==gs;
}
static Health health(Scope& scope){
 using namespace DndMonster2366;
 Health result{};auto asc=DndMonster2371::validatedAsc(&scope.context,scope.context.monster);
 if(!asc)return result;
 auto base=scope.context.resources.imageBase;
 auto data=reinterpret_cast<const DndMonster2362::Array*>(asc+0x1080);
 if(data->count<0 || data->count>64 || data->capacity<data->count || data->capacity>4096 ||
    (data->count && !data->data))return result;
 auto expected=q(base+0xe41f468);
 for(int i=0;i<data->count;++i){
  auto set=static_cast<const U64*>(data->data)[i];
  if(!set || !live(base,set) || !derives(&scope.context.resources,q(set,0x10),expected))continue;
  result.attribute=set;
  result.healthBase=*reinterpret_cast<const U32*>(set+0x828);
  result.healthCurrent=*reinterpret_cast<const U32*>(set+0x82c);
  result.maxBase=*reinterpret_cast<const U32*>(set+0x848);
  result.maxCurrent=*reinterpret_cast<const U32*>(set+0x84c);
  break;
 }
 return result;
}
static bool target(U64 base,U64 actor){
 using Name=void (*)(U64*,const char16_t*);
 auto name=reinterpret_cast<Name>(base+0x16c0170);
 U64 cls=0,axeman=0,type=0,id=0;
 name(&cls,u"BP_GoblinWarrior_Common_C");
 auto actual=DndMonster2366::q(DndMonster2366::q(actor,0x10),0x18);
 if(actual==cls){name(&id,u"Id_Monster_GoblinWarrior_Common");}
 else{
  name(&axeman,u"BP_GoblinAxeman_Common_C");
  if(actual!=axeman)return false;
  name(&id,u"Id_Monster_GoblinAxeman_Common");
 }
 name(&type,u"DesignDataMonster");
 return DndMonster2366::q(actor,0xc80)==type&&DndMonster2366::q(actor,0xc88)==id;
}
}
// Exact CALL678DA6D normally invokes DCCharacterBase::BeginPlay64DCB20.
// Always retain that call exactly once, even when disabled or not admitted.
extern "C" void DndMonsterBeginPlay2395(void* object,U64 base){
 using Parent=void (*)(void*);reinterpret_cast<Parent>(base+0x64dcb20)(object);
 auto trace=reinterpret_cast<Trace*>(base+0x15006000);
 if(trace->enabled!=1 || !trace->nonce)return;
 __atomic_fetch_add(&trace->calls,1,__ATOMIC_RELAXED);
 auto input=reinterpret_cast<const U64*>(base+0x10a57400);
 Scope scope{{{base,admitted,live},reinterpret_cast<U64>(object),input[6]},trace->nonce};
 if(!admitted(&scope.context.resources)){
  U64 thread;__asm__ volatile("movq %%gs:0x48, %0":"=r"(thread));
  U64 mask=(input[0]!=1?1:0)|(input[1]!=trace->nonce?2:0)|(thread!=input[9]?4:0);
  __atomic_fetch_add(&trace->scopeDenied,1,__ATOMIC_RELAXED);
  __atomic_store_n(&trace->reserved,mask?mask:32,__ATOMIC_RELAXED);return;
 }
 if(!DndMonster2371::validatedAsc(&scope.context,scope.context.monster)){++trace->scopeDenied;return;}
 if(!target(base,scope.context.monster))return;
 ++trace->matched;
 for(U64 i=0;i<trace->count&&i<4;++i)if(trace->rows[i].actor==scope.context.monster)return;
 if(trace->count>=4){++trace->dropped;return;}
 auto& row=trace->rows[trace->count++];row.actor=scope.context.monster;row.state=1;
 row.index=*reinterpret_cast<const U32*>(row.actor+12);
 auto table=DndMonster2366::q(base+0xe230000);
 auto chunk=DndMonster2366::q(table,(row.index>>16)*8);
 row.serial=*reinterpret_cast<const U32*>(chunk+24ull*(row.index&65535)+16);
 // Fresh per-process section is zeroed; initialize nonzero report defaults.
 row.report.grantReport.before=-1;row.report.grantReport.after=-1;
 for(auto& handle:row.report.grantReport.handles)handle.value=-1;
 row.before=health(scope);
 row.result=static_cast<U32>(DndMonster2386::run(true,scope.context,0,row.report));
 row.after=health(scope);__atomic_store_n(&row.state,2,__ATOMIC_RELEASE);
}
extern "C" const U64 DndMonsterTraceLayout2395[]={
 sizeof(Trace),sizeof(Row),__builtin_offsetof(Trace,rows),__builtin_offsetof(Row,report),
 __builtin_offsetof(Row,before),__builtin_offsetof(Row,after),sizeof(DndMonster2386::Report)
};
#ifdef DND_COMBAT_OBSERVATION_2610
#include "CombatDispatchObservation2610.hpp"
#endif

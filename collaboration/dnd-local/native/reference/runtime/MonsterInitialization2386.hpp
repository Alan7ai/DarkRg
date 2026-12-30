#pragma once
#include "MonsterNativeEffects2384.hpp"
#include "MonsterNativeClassification2558.hpp"
// Synchronous native-input adapter. No hook, traversal, scheduling or enable
// policy here: the owned-run GameThread caller must admit the intended monster
// class and same World before this entry can read its cache or mutate the ASC.
// Internal linkage keeps the production COFF packager on one .text section.
namespace {
namespace DndMonster2386 {
using namespace DndMonster2362;
enum class Result { Disabled, AlreadyAttempted, NotAdmitted, MissingInput,
 PreparationFailed, ActorInfoUnproven, EffectsUnproven, GrantsUnproven, InputsSubmitted, MmcUnproven, ClassificationUnproven, FinishUnproven };
struct Report {
 bool attempted=false,requiresRunCleanup=false;
 unsigned abilityCount=0,effectCount=0;
 DndMonster2362::Result preparation=DndMonster2362::Result::Disabled;
 DndMonster2371::ActorInfoResult actorInfo=DndMonster2371::ActorInfoResult::Disabled;
 DndMonster2371::ActorInfoLinks before{},after{};
 DndMonster2384::Result effects=DndMonster2384::Result::Disabled;
 DndMonster2384::Report effectReport{};
 DndMonster2371::Result grants=DndMonster2371::Result::Disabled;
 DndMonster2371::Report grantReport{};
 DndMonster2384::MmcResult mmc=DndMonster2384::MmcResult::Disabled;
 DndMonster2384::MmcReport mmcReport{};
 DndMonster2558::Result classification=DndMonster2558::Result::Disabled;
 DndMonster2558::Report classificationReport{};
 DndMonster2558::FinishResult finish=DndMonster2558::FinishResult::Disabled;
 DndMonster2558::FinishReport finishReport{};
};
inline bool bounded(const Array& a,int maximum){
 return a.count>0 && a.count<=maximum && a.capacity>=a.count && a.capacity<=4096 &&
        reinterpret_cast<U64>(a.data)>=0x10000;
}
inline Result run(bool enabled,DndMonster2371::Context& context,U64 sourceDataAsset,Report& report){
 if(!enabled)return Result::Disabled;
 if(report.attempted)return Result::AlreadyAttempted;
 if(!DndMonster2371::admitted(&context,context.monster))return Result::NotAdmitted;
 report.attempted=true;
 //679DE60 returns this exact borrowed DesignDataMonster(+CA8);2300 fields.
 auto cache=context.monster+0xca8;
 auto abilities=*reinterpret_cast<const Array*>(cache+0xa0);
 auto effects=*reinterpret_cast<const Array*>(cache+0xb0);
 if(!bounded(abilities,32)||!bounded(effects,8))return Result::MissingInput;
 // Exactly count entries are copied and consumed; unused tail is never read.
 Id abilityIds[32],effectIds[8];
 for(int i=0;i<abilities.count;++i)abilityIds[i]=static_cast<const Id*>(abilities.data)[i];
 for(int i=0;i<effects.count;++i)effectIds[i]=static_cast<const Id*>(effects.data)[i];
 report.abilityCount=static_cast<unsigned>(abilities.count);
 report.effectCount=static_cast<unsigned>(effects.count);
 Batch prepared;
 auto resources=DndMonster2366::bind(context.resources);
 report.preparation=prepare(true,true,abilityIds[0].type,abilityIds,report.abilityCount,resources,prepared);
 if(report.preparation!=DndMonster2362::Result::Prepared)return Result::PreparationFailed;
 report.actorInfo=DndMonster2371::ensureActorInfo(true,context,report.before,report.after);
 report.requiresRunCleanup=report.actorInfo==DndMonster2371::ActorInfoResult::Linked;
 if(report.actorInfo!=DndMonster2371::ActorInfoResult::Ready &&
    report.actorInfo!=DndMonster2371::ActorInfoResult::Linked)return Result::ActorInfoUnproven;
 report.mmc=DndMonster2384::installMmc(true,context,report.mmcReport);
 report.requiresRunCleanup|=report.mmcReport.called;
 if(report.mmc!=DndMonster2384::MmcResult::Applied &&
    report.mmc!=DndMonster2384::MmcResult::AlreadyPresent)return Result::MmcUnproven;
 report.effects=DndMonster2384::apply(true,context,effectIds[0].type,effectIds,report.effectCount,report.effectReport);
 report.requiresRunCleanup|=report.effectReport.called;
 if(report.effects!=DndMonster2384::Result::Called)return Result::EffectsUnproven;
 auto grants=DndMonster2371::bind(context);
 report.grants=DndMonster2371::submit(true,context.monster,sourceDataAsset,prepared,grants,report.grantReport);
 report.requiresRunCleanup|=report.grantReport.attempted!=0;
 if(report.grants!=DndMonster2371::Result::Submitted)return Result::GrantsUnproven;
 report.classification=DndMonster2558::submit(true,context,report.classificationReport);
 report.requiresRunCleanup|=report.classificationReport.attempted;
 if(report.classification!=DndMonster2558::Result::Submitted)return Result::ClassificationUnproven;
 report.finish=DndMonster2558::finish(true,context,report.finishReport);
 report.requiresRunCleanup|=report.finishReport.called;
 if(report.finish!=DndMonster2558::FinishResult::NativeFinished &&
    report.finish!=DndMonster2558::FinishResult::AlreadyFinished)return Result::FinishUnproven;
 //This result proves only calls/count, not effect acceptance, AI, damage or replication.
 return Result::InputsSubmitted;
}
}

} // translation-unit-local adapter types and helpers

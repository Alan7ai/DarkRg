#pragma once
// The local actor and loot selectors share one cache for the current floor.
// The observation records the catalog band. A T3-only bitmap records the
// spawners for which the selector instead received the dedicated grade.
// It makes no claim about which random variant or rarity the game rolls.
namespace dnd_round3701 {
// Mixed spawners and arrays containing an empty alternative require an
// explicit per-floor rule. Only ordinary monsters and loot have a fallback.
enum class GradeInput { Invalid, Monster, ListedSpawner, Loot };

inline bool IsRglGrade3745(const State& state) {
#ifdef DND_RGL_STAGE_BINDING_3745
    return HasRglOpening(state);
#else
    (void)state;
    return false;
#endif
}

inline bool UsesNormalBands3745(const State& state) {
#ifdef DND_FULL_DUNGEON_GRADES_3745
    if(state.normalDungeon)return true;
#endif
#ifdef DND_RGL_STAGE_BINDING_3745
    return RglTier3745(state)==1;
#else
    return false;
#endif
}

inline void ObserveGenerationGrade(State& state,unsigned slot,int actual) {
    auto& word=state.inInferno ? state.infernoGradeObservations[slot] :
        state.gradeObservations[state.inCrypt?1:0][slot];
    const unsigned count=word>>16;
    unsigned code=actual<0 || actual>=65535 ? 65535u : unsigned(actual);
    if(count && (word&65535u)!=code)code=65535u;
    word=((count<65535u?count+1:count)<<16)|code;
    state.gradeCatalog=gradeConfig::catalog;
#if defined(DND_FULL_DUNGEON_GRADES_3745) || defined(DND_RGL_STAGE_BINDING_3745)
    if(UsesNormalBands3745(state))state.gradeCatalog=gradeConfig::rglCatalog;
#endif
    state.gradeRevision=1;
    if(state.inInferno)state.infernoGradeRevision=1;
}

template<class ResolveName>
inline int ResourceGrade(State& state,Address name,GradeInput input,int original,int fallback,ResolveName lookup) {
    if(input==GradeInput::Invalid)return original;
    const bool spawner=input!=GradeInput::Loot;
    const auto* rows=state.inInferno ? gradeConfig::infernoRules :
        state.inCrypt ? gradeConfig::cryptRules : gradeConfig::ruinsRules;
    const unsigned n=state.inInferno ? sizeof(gradeConfig::infernoRules)/sizeof(*rows) :
        state.inCrypt ? sizeof(gradeConfig::cryptRules)/sizeof(*rows) : sizeof(gradeConfig::ruinsRules)/sizeof(*rows);
    const unsigned wanted=state.inInferno?3:state.inCrypt?2:1;
    // Preserve the published state layout. Slots 192 and 193 remain reserved
    // for unknowns. Additional named rules can be looked up on demand.
    constexpr unsigned cached=sizeof(State::gradeNames)/sizeof(Address);
    static_assert(sizeof(gradeConfig::ruinsRules)/sizeof(*rows)<=192);
    static_assert(sizeof(gradeConfig::cryptRules)/sizeof(*rows)<=192);
    static_assert(sizeof(gradeConfig::infernoRules)/sizeof(*rows)<=192);
    if(state.gradeCacheFloor!=wanted) {
        for(unsigned i=0;i<n && i<cached;++i)state.gradeNames[i]=lookup(rows[i].id);
        state.gradeCacheFloor=wanted;
    }
    if(name)for(unsigned i=0;i<n;++i) {
        if(rows[i].spawner!=spawner)continue;
        if(name!=(i<cached ? state.gradeNames[i] : lookup(rows[i].id)))continue;
        // Both catalogs are compared row-for-row at build time. Every
        // scalable low-tier source on this floor shares one normal-dungeon band.
        const int selected=rows[i].grade ? (UsesNormalBands3745(state)?fallback:rows[i].grade) : original;
        ObserveGenerationGrade(state,i,selected);
#ifdef DND_RGL_STAGE_BINDING_3745
        if(spawner && rows[i].grade==3020u+wanted && selected==int(rows[i].grade) &&
           RglTier3745(state)==3) {
            const unsigned bit=state.inInferno ? gradeConfig::infernoNightmareBits[i] :
                state.inCrypt ? gradeConfig::cryptNightmareBits[i] : gradeConfig::ruinsNightmareBits[i];
            if(bit<64) {
                // RGL only: shop ends at byte 15, tier lives at 31. StorePlan
                // clears all bits between runs. Bits follow nightmare.json.
                state.gradeSealDigest[16+bit/8]|=static_cast<unsigned char>(1u<<(bit%8));
                return selected+4300;
            }
        }
#endif
        return selected;
    }
    if(input==GradeInput::ListedSpawner)return original;
    ObserveGenerationGrade(state,spawner?192:193,fallback);
    return fallback;
}

#ifndef DND_TEST_CLASS_3744
inline int ChooseGenerationGrade(Address image,Address resource,GradeInput input,int original,Address level) {
    if(input==GradeInput::Invalid || !resource)return original;
    auto& state=LayoutState(image);
    const int fallback=FloorGrade(image,state,input!=GradeInput::Loot,level);
    if(!fallback)return original;
    return ResourceGrade(state,Read<portal_round::Name>(resource,0x18),input,original,fallback,
        [image](const char* id)->Address {
            char16_t text[64];
            unsigned n=0;
            for(;n<63 && id[n];++n)text[n]=char16_t(id[n]);
            text[n]=0;
            return portal_round::GradeName(image,text,n+1);
        });
}
#endif
}

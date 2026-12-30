#pragma once
#include "floor-grades.generated.inc"
#define DND_FULL_DUNGEON_GRADES_3745 1
namespace dnd_round3701 {
inline unsigned RglTier3745(const State& state) {
#ifdef DND_RGL_STAGE_BINDING_3745
    if (HasRglOpening(state)) {
        const unsigned tier=state.gradeSealDigest[31];
        return tier==2 || tier==3 ? tier : 1;
    }
#else
    (void)state;
#endif
    return 0;
}
inline int HighFloorGrade3745(const State& state, bool actor) {
    if(state.inInferno) return actor ? gradeConfig::infernoActor : gradeConfig::infernoLoot;
    if(state.inCrypt) return actor ? gradeConfig::cryptActor : gradeConfig::cryptLoot;
    return actor ? gradeConfig::ruinsActor : gradeConfig::ruinsLoot;
}
inline int NormalFloorGrade(const State& state) {
    return state.inInferno ? gradeConfig::rglInferno :
        state.inCrypt ? gradeConfig::rglCrypt : gradeConfig::rglRuins;
}
inline unsigned SealHex(char c) {
    if(c>='0' && c<='9')return unsigned(c-'0');
    if(c>='a' && c<='f')return unsigned(c-'a')+10;
    return 16;
}
inline bool ReadSealedVisit(Address image,const Key& key,unsigned visit,unsigned char (&digest)[32]) {
    if(!ValidKey(key) || visit<1 || visit>2) return false;
    static constexpr char16_t first[]=u"@PROFILE@/DNDCourierSeal3744Visit1.sav";
    static constexpr char16_t second[]=u"@PROFILE@/DNDCourierSeal3744Visit2.sav";
    unsigned generation=static_cast<unsigned>(key.generation);
    char digits[10];unsigned count=0;
    do{digits[count++]=char('0'+generation%10);generation/=10;}while(generation);
    // These strings are serialized in the fixed GVAS array by the server.
    // The generation is variable-length, with a NUL, followed by the
    // length-prefixed 64-character digest and the one-character visit.
    const unsigned digestAt=gradeConfig::generation+count+5;
    const unsigned visitAt=digestAt+69;
    const unsigned bytes=visitAt+2;
    char prefix[gradeConfig::generation+10+76];
    static_assert(sizeof(prefix)<3072);
    if (!ReadVisitMarker(image,visit==1?first:second,prefix,bytes,bytes)) return false;
    constexpr char version[]="DNDSEAL3744.1";
    for(unsigned i=0;i<sizeof(version);++i) if(prefix[gradeConfig::start+i]!=version[i])return false;
    const auto data=reinterpret_cast<const unsigned char*>(&key.matchLow);
    constexpr char hex[]="0123456789abcdef";
    for(unsigned i=0;i<16;++i) {
        const auto at=gradeConfig::match+i*2;
        if(prefix[at]!=hex[data[i]>>4] || prefix[at+1]!=hex[data[i]&15])return false;
    }
    if(prefix[gradeConfig::match+32])return false;
    for(unsigned i=0;i<count;++i)if(prefix[gradeConfig::generation+i]!=digits[count-1-i])return false;
    if(prefix[gradeConfig::generation+count] || prefix[digestAt-4]!=65 ||
        prefix[digestAt-3] || prefix[digestAt-2] || prefix[digestAt-1] || prefix[digestAt+64] ||
        prefix[visitAt-4]!=2 || prefix[visitAt-3] || prefix[visitAt-2] || prefix[visitAt-1] ||
        prefix[visitAt]!=char('0'+visit) || prefix[visitAt+1])return false;
    unsigned char decoded[32];
    for(unsigned i=0;i<32;++i) {
        const unsigned hi=SealHex(prefix[digestAt+2*i]),lo=SealHex(prefix[digestAt+2*i+1]);
        if(hi>15 || lo>15)return false;
        decoded[i]=static_cast<unsigned char>(hi*16+lo);
    }
    for(unsigned i=0;i<32;++i)digest[i]=decoded[i];
    return true;
}
inline bool FirstRoomSealed(Address image,const Key& key) {
    unsigned char digest[32];
    return ReadSealedVisit(image,key,1,digest);
}
inline bool SecondRoomSealed(Address image,const Key& key,const unsigned char (&first)[32]) {
    unsigned char digest[32];
    if(!ReadSealedVisit(image,key,2,digest))return false;
    for(unsigned i=0;i<32;++i)if(digest[i]!=first[i])return false;
    return true;
}
inline int FloorGrade(Address image, State& state, bool actor, Address level=0) {
    if(!ValidKey(state.key))return 0;
#ifdef DND_RGL_STAGE_BINDING_3745
    // A one-room run has no ordinary courier seals. Its stage is selected
    // before each block streams, so even early monster and loot rolls agree.
    if(const unsigned tier=RglTier3745(state))
        return tier==1 ? NormalFloorGrade(state) : HighFloorGrade3745(state,actor);
#endif
    // Probe at most once per new actor layer. For the legacy loot selector
    // there is no spawner parameter. After transition both use the cached floor.
    if(!state.inInferno && (!level || level!=state.lastGradeLevel)) {
        if (level) state.lastGradeLevel=level;
        if(!state.inCrypt) {
            if(ReadSealedVisit(image,state.key,1,state.gradeSealDigest))state.inCrypt=1;
        } else if(SecondRoomSealed(image,state.key,state.gradeSealDigest))state.inInferno=1;
    }
    // Full normal runs share the low bands, but advance only through sealed visits.
    if(state.normalDungeon)return NormalFloorGrade(state);
    return HighFloorGrade3745(state,actor);
}
}

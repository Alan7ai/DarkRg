#pragma once
// Only the project-owned 2997/3031/3044/3053 records are retired here.
// No live pawn, inventory, reward or successful exit is written.
namespace dnd_round3701 {
struct RoundEndReceipt3745 {
    char magic[8];
    Key previous;
};
static_assert(sizeof(RoundEndReceipt3745)==40);
using DeathReceipt3744=RoundEndReceipt3745;
inline bool ConfirmedRoundEnd3745(const RoundEndReceipt3745& r, Key previous, const char (&tag)[9]) {
    for (unsigned i=0;i<8;++i) if(r.magic[i]!=tag[i]) return false;
    return ValidKey(previous) && SameKey(r.previous,previous);
}
inline bool ConfirmedDeath3744(const DeathReceipt3744& r, Key previous) {
    return ConfirmedRoundEnd3745(r,previous,"DNDDEAD1");
}

inline bool ReadRoundEnd3745(Address image,Key previous) {
    Key next{};
    const char16_t* file=nullptr;
    unsigned units=0;
    if(!ReadSource(image,next,file,units) || next.nonce!=previous.nonce ||
       next.generation<=previous.generation || SameMatch(next,previous)) return false;
    constexpr char16_t input[]=u"native-current-input.bin";
    if(units<=sizeof(input)/2 || units>260) return false;
    const unsigned base=units-sizeof(input)/2;
    if(file[base-1]!=u'/' && file[base-1]!=u'\\') return false;
    for(unsigned i=0;i<sizeof(input)/2;++i) if(file[base+i]!=input[i]) return false;
    char16_t path[260];
    for(unsigned i=0;i<base;++i) path[i]=file[i];
    auto confirmed=[&](const auto& name,const char (&tag)[9]) {
        static_assert(sizeof(name)<=sizeof(input));
        for(unsigned i=0;i<sizeof(name)/2;++i) path[base+i]=name[i];
        RoundEndReceipt3745 r{};
        return ReadBoundFile(image,path,&r,sizeof(r),sizeof(r)) && ConfirmedRoundEnd3745(r,previous,tag);
    };
    return confirmed(u"death-ready.bin","DNDDEAD1") || confirmed(u"abandon-ready.bin","DNDQUIT1");
}

// The existing producer reuses its native entry-only path for the next match.
// The account and the selected role stay intact until that producer validates
// and consumes the subsequent publication. Keep every normal escape unchanged.
struct RoundRecords3744 {
    struct Input {
        Address enabled,nonce,sequence,attempts,status,thread,session,accountInput;
        Address setter,itemCount,applied,revision;
    } input;
    unsigned char selectedAndPadding[0x300-sizeof(Input)];
    unsigned char init[400], gap1[0x200-400];
    struct Route {
        Address enabled,nonce,consumed,characterRevision,equipmentRevision,status;
        unsigned pathUnits,reserved;
        char16_t path[260];
        Address matchLow,matchHigh;
    } route;
    unsigned char gap2[0x300-sizeof(Route)];
    unsigned char escape[144], gap3[0x100-144], owner[64], gap4[0x700-64];
    struct Snapshots {
        Address magic,nonce;
        struct Frame {
            Address sequence,status,attempts,thread,pawn,world;
            unsigned char other[0x8058-48];
        } entry,final;
    } captures;
};
static_assert(__builtin_offsetof(RoundRecords3744,init)==0x300);
static_assert(__builtin_offsetof(RoundRecords3744,route)==0x500);
static_assert(__builtin_offsetof(RoundRecords3744,route.matchLow)==0x740);
static_assert(__builtin_offsetof(RoundRecords3744,escape)==0x800);
static_assert(__builtin_offsetof(RoundRecords3744,owner)==0x900);
static_assert(__builtin_offsetof(RoundRecords3744,captures)==0x1000);
static_assert(__builtin_offsetof(RoundRecords3744,captures.final)==0x9068);
inline bool RetireRoundEnd3745(RoundRecords3744& state, Key previous,Key next,Address oldWorld,Address travelWorld) {
    auto& input=state.input;
    auto& route=state.route;
    auto& snapshots=state.captures;
    if(!CanAdopt(next,previous,true,oldWorld,travelWorld) || !ValidKey(previous) ||
       input.enabled!=1 || input.nonce!=previous.nonce || input.status!=6 || input.setter!=1 ||
       !input.attempts || input.revision!=previous.generation ||
       route.enabled!=1 || route.status!=100 || route.nonce!=previous.nonce ||
       route.consumed!=previous.generation || route.matchLow!=previous.matchLow ||
       route.matchHigh!=previous.matchHigh ||
       snapshots.magic!=0x31333033564e4954ULL || snapshots.nonce!=previous.nonce ||
       !snapshots.entry.sequence || (snapshots.entry.sequence&1) || snapshots.entry.status!=100 ||
       snapshots.entry.world!=oldWorld || snapshots.final.sequence || snapshots.final.status) return false;
    auto clear=[](auto& region) {
        auto bytes=reinterpret_cast<volatile unsigned char*>(&region);
        for(unsigned i=0;i<sizeof(region);++i) bytes[i]=0;
    };
    clear(snapshots);
    clear(state.init);
    clear(state.escape);
    clear(state.owner);
    input.attempts=input.status=input.setter=input.applied=0;
    route.consumed=route.status=0;
    return true;
}
inline bool RetireDeath3744(RoundRecords3744& state, Key previous,Key next,Address oldWorld,Address travelWorld) {
    return RetireRoundEnd3745(state,previous,next,oldWorld,travelWorld);
}
}

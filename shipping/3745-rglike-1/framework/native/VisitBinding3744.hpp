#pragma once
#include "VisitSelection.hpp"
namespace dnd_round3701 {
inline bool VisitOpen(Address image,const Key& key,unsigned visit) {
    if(visit<1 || visit>2 || !ValidKey(key)) return false;
    constexpr char16_t prefix[]=u"@PROFILE@/DNDOpen3744_";
    constexpr char16_t hex[]=u"0123456789abcdef";
    char16_t path[260];
    unsigned at=0;
    static_assert(sizeof(prefix)/2+40<260);
    while(prefix[at]) {path[at]=prefix[at];++at;}
    const auto data=reinterpret_cast<const unsigned char*>(&key.matchLow);
    for(unsigned i=0;i<16;++i) {
        path[at++]=hex[data[i]>>4];
        path[at++]=hex[data[i]&15];
    }
    path[at++]=u'_';path[at++]=u'0'+visit;
    for(auto c:u".sav") path[at++]=c;
    unsigned magic=0;
    return ReadVisitMarker(image,path,&magic,sizeof(magic),sizeof(magic)) && magic==0x53415647;
}
struct RegistrationScope {
    unsigned& lock;
    explicit RegistrationScope(unsigned& value):lock(value){lock=1;}
    ~RegistrationScope(){lock=0;}
};

// One append-only record for each confirmed courier F activation. The path is
// scoped to the consumed match; no carried items or raw object addresses.
enum class CourierStage : unsigned {
    Actor=1, World, Room, Controller, Page, Permit, Owner, Scan,
    ForeignActive, MissingOwnedBox, Create, Register, Bind,
    Bound, WrongPage, WrongBoxShape, PreviousStillOpen, DuplicateCreated,
};
struct CourierAttempt {
    Key key;
    unsigned visit, stage;
    unsigned count, active, wanted, previous;
    Address activeName, wantedName, createdName;
};
static_assert(sizeof(CourierAttempt)==80);

inline void AppendCourierAttempt(Address image,const CourierAttempt& attempt) {
    if(!ValidKey(attempt.key)) return;
    constexpr char16_t prefix[]=u"@PROFILE@/DNDVisitTrace3744_";
    constexpr char16_t hex[]=u"0123456789abcdef";
    char16_t path[260];
    unsigned at=0;
    static_assert(sizeof(prefix)/2+37<260);
    while(prefix[at]) {path[at]=prefix[at];++at;}
    const auto data=reinterpret_cast<const unsigned char*>(&attempt.key.matchLow);
    for(unsigned i=0;i<16;++i) {
        path[at++]=hex[data[i]>>4];
        path[at++]=hex[data[i]&15];
    }
    for(auto c:u".bin") path[at++]=c;
    using OpenFile=Address(*)(const char16_t*,unsigned,unsigned,void*,unsigned,unsigned,Address);
    using WriteFile=int(*)(Address,const void*,unsigned,unsigned*,void*);
    using CloseFile=int(*)(Address);
    const auto open=reinterpret_cast<OpenFile>(Read<Address>(image,0xf697400));
    const auto write=reinterpret_cast<WriteFile>(Read<Address>(image,0xf6973b8));
    const auto close=reinterpret_cast<CloseFile>(Read<Address>(image,0xf697488));
    if(!open || !write || !close) return;
    // FILE_APPEND_DATA, FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,
    // OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL.
    const auto handle=open(path,4,7,nullptr,4,0x80,0);
    if(handle==~Address(0) || !handle) return;
    unsigned written=0;
    write(handle,&attempt,sizeof(attempt),&written,nullptr);
    close(handle);
}

struct CourierTrace {
    Address image;
    CourierAttempt attempt;
    CourierTrace(Address source,Key key):image(source),attempt{key} {mark(CourierStage::Actor);}
    ~CourierTrace(){AppendCourierAttempt(image,attempt);}
    void mark(CourierStage value) {attempt.stage=static_cast<unsigned>(value);}
};
}

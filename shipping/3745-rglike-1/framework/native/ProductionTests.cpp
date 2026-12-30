// The real generated header and the two payloads from the production publisher.
// Only the file system and the game-thread event source are replaced here.
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string_view>
#include <array>
namespace portal_round {
using Address=std::uint64_t;
template<class T> T Read(Address,unsigned);
}
#include "map-ui-3701-round.hpp"
#include "DenseActors3744.hpp"
namespace dnd_round3701 {
static std::u16string_view match;
static unsigned live{};
static std::array<unsigned char,2230> receipt{};
static std::array<unsigned char,2230> secondReceipt{};
static bool secondAvailable{};
static bool mockVisit(Address,const char16_t* file,void* out,unsigned bytes,unsigned expected) {
    const std::u16string_view name(file);
    if(name.find(u"DNDCourierSeal3744Visit1.sav")!=name.npos){
        assert(bytes<=receipt.size());
        std::memcpy(out,receipt.data(),bytes);
        return true;
    }
    if(name.find(u"DNDCourierSeal3744Visit2.sav")!=name.npos){
        if(!secondAvailable)return false;
        assert(bytes<=secondReceipt.size());
        std::memcpy(out,secondReceipt.data(),bytes);
        return true;
    }
    const auto pos=name.find(u"DNDOpen3744_");
    assert(pos!=name.npos && name.substr(pos+12,32)==match);
    auto suffix=name.substr(pos+44);
    if((live==1 && suffix==u"_1.sav") || (live==2 && suffix==u"_2.sav")){
        assert(bytes==4 && expected==4);
        *static_cast<unsigned*>(out)=0x53415647;
        return true;
    }
    return false;
}
}
#define ReadVisitMarker mockVisit
#include "VisitBinding3744.hpp"
#include "FloorGrades3744.hpp"
#include "GradeResource3744.hpp"
#undef ReadVisitMarker
using namespace dnd_round3701;
extern "C" bool DndFixedResourceActorCatalog3744(const char*, unsigned);

// Only the world and type registry are simulated. Run the emitted class check
// and family classifier against real and previously unseen class names.
namespace {
using U64=unsigned long long;
struct TestClass {
    U64 pad[3]{}, name{}, unused[2]{}, supers{};
    int depth{};
};
static_assert(offsetof(TestClass,name)==0x18 && offsetof(TestClass,supers)==0x30
              && offsetof(TestClass,depth)==0x38);
U64 liveClass{}, canonical{};
}
extern "C" bool TestLive3744(U64,U64 cls){ return cls==liveClass; }
extern "C" U64 TestParent3744(U64){ return canonical; }
extern "C" bool DndFixedConfiguredSpawnFamily3744(U64,U64,unsigned*);

static void verifyConfiguredActors() {
    TestClass parent{},child{};
    canonical=reinterpret_cast<U64>(&parent);
    liveClass=reinterpret_cast<U64>(&child);
    parent.depth=1;
    child.depth=3;
    U64 chain[]{0,canonical+0x30,0,0};
    child.supers=reinterpret_cast<U64>(chain);
    struct { unsigned short header; char value[132]; } text{};
    U64 names=reinterpret_cast<U64>(&text);
    const auto image=reinterpret_cast<U64>(&names)-0xe164390;
    unsigned id=66;
    auto check=[&](){return DndFixedConfiguredSpawnFamily3744(image,liveClass,&id);};
    auto type=[&](const char* name,unsigned family){
        std::strcpy(text.value,name);
        text.header=static_cast<unsigned short>(std::strlen(name)<<6);
        // Same class at factory selection and in the resource callback.
        for (int stage=0;stage<2;stage++) {
            id=66;
            assert(check() && id==family);
        }
    };
    type("BP_SkeletonGuardman_Nightmare_C",0);
    type("BP_Mummy_Elite_C",4);
    type("BP_Zombie_Common_C",9);
    type("BP_UnconfiguredActor_C",15);
    type("BP_FutureCourier_C",15);
    child.name=1ull<<32; // A numbered name is not a failed type check.
    id=66;
    assert(check() && id==15);
    child.name=0;
    type("BP_SkeletonGuardman_Common_C",0);
    assert(!DndFixedConfiguredSpawnFamily3744(0,liveClass,&id));
    assert(!DndFixedConfiguredSpawnFamily3744(image,liveClass,nullptr));
    assert(!DndFixedConfiguredSpawnFamily3744(image,liveClass+8,&id));
    assert(!DndFixedConfiguredSpawnFamily3744(image,0,&id));
    chain[1]=0;
    assert(!check()); // Even a recognized name must pass the ancestry check.
    chain[1]=canonical+0x30;
    child.depth=129;
    assert(!check());
    child.depth=parent.depth;
    assert(!check());
    child.depth=3;
    child.supers=0;
    assert(!check());
    child.supers=reinterpret_cast<U64>(chain);
    parent.depth=-1;
    assert(!check());
    canonical=liveClass;
    assert(!check());
    canonical=0;
    assert(!check());
    std::puts("3744 configured-class eligibility, legacy families and invalid ancestry OK");
}

static void verifyActorCatalog() {
    constexpr std::string_view names[]={
#include "actor-classes.inc"
    };
    for (auto name : names)
        assert(DndFixedResourceActorCatalog3744(name.data(), name.size()));
    constexpr std::string_view unknown="BP_UnconfiguredActor_C";
    assert(!DndFixedResourceActorCatalog3744(unknown.data(), unknown.size()));
    constexpr std::string_view partial="BP_skeletonFootmanFromFakeDeath_Unique";
    assert(!DndFixedResourceActorCatalog3744(partial.data(), partial.size()));
}

static void verifyDeathRelease() {
    const Key old{123,3,7,8}, next{123,4,9,10};
    DeathReceipt3744 receipt{{'D','N','D','D','E','A','D','1'},old};
    assert(ConfirmedDeath3744(receipt,old));
    assert(!ConfirmedDeath3744(receipt,next));
    receipt.magic[7]='0';
    assert(!ConfirmedDeath3744(receipt,old));
    RoundRecords3744 records{};
    auto& in=records.input;
    auto& r=records.route;
    auto& cap=records.captures;
    in.enabled=r.enabled=1;
    in.nonce=r.nonce=cap.nonce=old.nonce;
    in.status=6; in.attempts=in.setter=1;
    r.status=100; in.revision=r.consumed=old.generation;
    r.matchLow=old.matchLow; r.matchHigh=old.matchHigh;
    cap.magic=0x31333033564e4954ULL;
    cap.entry.sequence=2;cap.entry.status=100;cap.entry.world=13;
    r.path[0]=u'J';records.selectedAndPadding[0]=5;
    records.init[1]=records.escape[2]=records.owner[3]=1;
    assert(!RetireDeath3744(records,old,old,13,14));
    assert(!RetireDeath3744(records,old,next,13,13));
    assert(!RetireDeath3744(records,old,next,12,14));
    cap.final.sequence=2;cap.final.status=100;
    assert(!RetireDeath3744(records,old,next,13,14));
    cap.final.sequence=cap.final.status=0;
    assert(RetireDeath3744(records,old,next,13,14));
    assert(!RetireDeath3744(records,old,next,13,14));
    assert(r.path[0]==u'J' && r.enabled && in.enabled && records.selectedAndPadding[0]==5);
    assert(!in.attempts && !r.consumed && !cap.entry.status && !cap.final.status);
    assert(!records.init[1] && !records.escape[2] && !records.owner[3]);
}
static State state{};
static unsigned rounds=0;
static void verifyGrades(unsigned floor){
    assert(state.inCrypt==(floor!=0) && state.inInferno==(floor==2));
    const auto* rows=floor==2?gradeConfig::infernoRules:floor?gradeConfig::cryptRules:gradeConfig::ruinsRules;
    const unsigned count=floor==2?sizeof(gradeConfig::infernoRules)/sizeof(*rows):
        floor?sizeof(gradeConfig::cryptRules)/sizeof(*rows):sizeof(gradeConfig::ruinsRules)/sizeof(*rows);
    auto& observations=floor==2?state.infernoGradeObservations:state.gradeObservations[floor];
    unsigned mask=0,lookups=0;
    auto name=[&](const char* s)->Address{
        ++lookups;
        for(unsigned i=0;i<count;i++)if(!std::strcmp(s,rows[i].id))return i+1+floor*500;
        assert(false);
        return 0;
    };
    for(unsigned i=0;i<count;i++){
        const auto& row=rows[i];
        assert(row.spawner==(std::strncmp(row.id,"Id_Spawner_",11)==0));
        const auto input=row.spawner?GradeInput::ListedSpawner:GradeInput::Loot;
        const unsigned actual=row.grade?row.grade:0;
        assert(!observations[i]);
        for(unsigned n=1;n<=2;n++) {
            const int grade=ResourceGrade(state,i+1+floor*500,input,0,999,name);
            assert(unsigned(grade)==actual);
            assert(observations[i]==(n<<16|actual));
        }
        if(row.grade){
            mask|=1u<<row.source;
            const bool lower=(row.source==1 || row.source==3 || row.source==4 || row.source==7);
#ifdef DND_TEST_SPLIT_GRADES
            assert(actual==(floor<2 && lower?2021u:3021u)+floor);
#else
            (void)lower;
#endif
        }
    }
    constexpr unsigned cache=sizeof(state.gradeNames)/sizeof(state.gradeNames[0]);
    assert(mask==255 && (count<=cache ? lookups==count : lookups>cache));
    assert(ResourceGrade(state,0,GradeInput::Invalid,17,678,name)==17);
    assert(ResourceGrade(state,9901,GradeInput::ListedSpawner,0,678,name)==0);
    assert(ResourceGrade(state,1+floor*500,GradeInput::Invalid,12,678,name)==12);
    assert(!observations[192] && !observations[193]);
    assert(ResourceGrade(state,0,GradeInput::Loot,123,345,name)==345);
    assert(ResourceGrade(state,9901,GradeInput::Monster,0,678,name)==678);
    assert(observations[192]==(1u<<16|678));
    assert(observations[193]==(1u<<16|345));
    assert(state.gradeRevision==1 && state.gradeCatalog==gradeConfig::catalog);
    assert(state.infernoGradeRevision==(floor==2));
}
static void verifyPlan(std::array<unsigned char,256> bytes,std::array<unsigned char,25> colors,
                       const char16_t* matchKey, std::array<unsigned char,2230> seal){
    LayoutInput layout{};
    std::memcpy(&layout,bytes.data(),sizeof(layout));
    assert(ValidateInput(layout,layout.key));
    const auto key=layout.key;
    auto wrong=key;
    ++wrong.generation;
    assert(!ValidateInput(layout,wrong));
    if(rounds) assert(!SameMatch(key,state.key));
    StorePlan(state,layout,100,101);
    assert(state.box[0]==0 && state.box[1]==0 && !state.inventory);
    assert(!state.gradeRevision && !state.gradeCacheFloor);
    assert(!state.inInferno && !state.infernoGradeRevision);
    for(auto count:state.infernoGradeObservations)assert(!count);
    for(unsigned i=0;i<layout.count;++i){
        assert(colors[i]==state.colors[i]);
        assert(layout.rows[i].portalActorNumber==state.plan[i].portalActorNumber);
        assert(layout.rows[i].rotation==state.plan[i].rotation);
    }
    match=matchKey;
    receipt={};
    // Fixture generations are one decimal digit. The native receipt parser
    // also handles the variable-length production generation string.
    const unsigned digestAt=gradeConfig::generation+1+5;
    const unsigned visitAt=digestAt+69;
    secondReceipt=seal;
    secondReceipt[visitAt]='2';
    secondAvailable=true;
    assert(FloorGrade(1,state,true,7)==gradeConfig::ruinsActor);
    assert(FloorGrade(1,state,false)==gradeConfig::ruinsLoot);
    verifyGrades(0);
    receipt=seal;
    secondAvailable=false;
    assert(!FirstRoomSealed(1,wrong));
    assert(FirstRoomSealed(1,key));
    assert(FloorGrade(1,state,true,8)==gradeConfig::cryptActor);
    assert(FloorGrade(1,state,false)==gradeConfig::cryptLoot);
    verifyGrades(1);
    const auto ruinsCount=state.gradeObservations[0][0],cryptCount=state.gradeObservations[1][0];
    secondAvailable=true;
    secondReceipt[visitAt]='1';
    assert(FloorGrade(1,state,false)==gradeConfig::cryptLoot);
    secondReceipt[visitAt]='2';
    secondReceipt[digestAt]='c';
    assert(FloorGrade(1,state,false)==gradeConfig::cryptLoot);
    secondReceipt[digestAt]='e';
    secondReceipt[gradeConfig::generation]='9';
    assert(FloorGrade(1,state,false)==gradeConfig::cryptLoot);
    secondReceipt[gradeConfig::generation]=seal[gradeConfig::generation];
    assert(FloorGrade(1,state,true,8)==gradeConfig::cryptActor);
    assert(FloorGrade(1,state,true,9)==gradeConfig::infernoActor);
    assert(FloorGrade(1,state,false)==gradeConfig::infernoLoot);
    verifyGrades(2);
    assert(state.gradeObservations[0][0]==ruinsCount && state.gradeObservations[1][0]==cryptCount);
    assert(state.gradeObservations[0][0]);
    for(unsigned visit=1;visit<=2;++visit){
        live=visit;
        assert(VisitOpen(1,state.key,visit));
        assert(!VisitOpen(1,state.key,3-visit));
        state.box[visit-1]=visit+30;
        state.inventory=17;
        StorePlan(state,layout,100,101);
        assert(state.box[visit-1]==visit+30 && state.inventory==17);
        live=0;
        assert(!VisitOpen(1,state.key,visit));
    }
    layout.rows[0].reserved=0;
    assert(!ValidateInput(layout,key));
    for(unsigned i=0;i<layout.count;++i)layout.rows[i].reserved=2;
    assert(!ValidateInput(layout,key));
    ++rounds;
}
struct Table{
    unsigned count{};
    struct Entry {unsigned id;bool destroyed;} entries[512]{};
};
int main(){
    verifyActorCatalog();
    verifyConfiguredActors();
    verifyDeathRelease();
#include "plans.inc"
    assert(rounds==2);
    Table t{};
    auto collect=[&](){return dnd::native::compactActors(t,[](auto& r){return r.destroyed;},
        [](auto& a,auto& b){a=b;},[](auto& r){r={};});};
    for(unsigned i=0;i<375;++i)t.entries[t.count++]={i+1,i%3!=0};
    for(unsigned i=0;i<98;++i)t.entries[t.count++]={376+i,false};
    assert(t.count==473 && collect()==250 && t.count==223);
    for(unsigned i=0;i<125;++i)assert(t.entries[i].id==3*i+1);
    for(unsigned i=223;i<512;++i)assert(!t.entries[i].id);
    for(unsigned i=0;i<289;++i)t.entries[t.count++]={474+i,false};
    assert(t.count==512 && collect()==0);
    for(auto& r:t.entries)r.destroyed=true;
    assert(collect()==512 && t.count==0 && collect()==0);
    std::puts("2 production plans, both room keys, 762 registrations, 512 live slots, repeat cleanup OK");
}

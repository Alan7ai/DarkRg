#include "LiveSlots.hpp"
#include "VisitSelection.hpp"
#ifdef NDEBUG
#undef NDEBUG
#endif
#include <cassert>
#include <cstdint>
#include <cstdio>
#include "PortalFixtures.generated.hpp"

using namespace dnd::native;
using Id=std::uint64_t;
extern "C" const void* DungeonActorStats3744();
extern "C" bool DungeonEndActor3744(Id,Id);
extern "C" void DndFixedLocalCourierInteraction3740(Id);

struct Table {
    Id world{1},mode{2},modeKey{3};
    unsigned count{};
    struct Record {
        Id world{},mode{},modeKey{},actorKey{};
    } entries[512]{};
};
int main(){
    verifyPublishedPortals();
    // Link with all project translation units. Exercise the registration
    // boundary without manufacturing a game process or an engine actor.
    assert(DungeonActorStats3744()!=nullptr);
    assert(!DungeonEndActor3744(0,0));
    assert(!DungeonEndActor3744(1,1));
    DndFixedLocalCourierInteraction3740(0);
    Table t{};
    auto add=[&](Id key){
        const int at=availableSlot(t);
        assert(at>=0);
        if(static_cast<unsigned>(at)==t.count) ++t.count;
        t.entries[at]={1,2,3,key};
        return at;
    };
    for (Id i=1;i<=512;++i)add(i);
    assert(availableSlot(t)==-1);
    const auto retired=retireGone(t,[](const auto& entry){
        if(entry.actorKey==1) return WeakState::Unknown;
        if(entry.actorKey>=2 && entry.actorKey<=375)return WeakState::Gone;
        return WeakState::Alive;
    },[](auto& e){e={};});
    assert(retired==374 && t.count==512 && availableSlot(t)==1);
    unsigned probed = 0;
    const auto* last = findOccupiedSlot(t, [&](const auto& entry) {
        assert(entry.actorKey != 0);
        ++probed;
        return entry.actorKey == 512;
    });
    assert(last == &t.entries[511] && probed == 138);
    assert(!findOccupiedSlot(t, [](const auto& entry) { return entry.actorKey == 2; }));
    for(Id i=513;i<=886;++i)add(i);
    assert(availableSlot(t)==-1 && t.entries[0].actorKey==1);
    assert(t.entries[1].actorKey==513 && t.entries[511].actorKey==512);
    assert(!DungeonBindCourier3744({}));
    CourierHost host{[](ObjectId,ObjectId,ObjectId,unsigned,VisitPermit*){return false;},
                     [](ObjectId key){return key;}};
    assert(DungeonBindCourier3744(host) && DungeonBindCourier3744(host));
    Visits rooms{};
    VisitPermit one{1,3,4,5,1,1000,31000,false};
    VisitPermit two{1,3,4,6,2,40000,70000,false};
    assert(rooms.enter(one) && rooms.created(101));
    assert(rooms.enter(one) && rooms.wanted()==101);
    auto bad=one; ++bad.inventoryKey;
    assert(!rooms.enter(bad));
    bad=one; ++bad.deadlineMs;
    assert(!rooms.enter(bad));
    one.nowMs=31000;
    assert(!rooms.enter(one));
    assert(rooms.enter(two) && !rooms.wanted() && !rooms.created(101));
    RegisteredBoxes empty{rooms.wanted()};
    assert(empty.observe(10,101));
    assert(empty.select(10).action==BoxAction::Reject);
    assert(empty.select(0).action==BoxAction::Allocate);
    assert(rooms.created(102) && !rooms.created(103));
    assert(rooms.enter(two) && rooms.wanted()==102);
    RegisteredBoxes reversed{rooms.wanted()};
    assert(reversed.observe(20,102) && reversed.observe(10,101));
    assert(reversed.select(0).box==20 && reversed.select(20).action==BoxAction::AlreadyActive);
    assert(reversed.select(10).action==BoxAction::Reject);
    RegisteredBoxes missing{rooms.wanted()};
    assert(missing.observe(20,911) && missing.select(0).action==BoxAction::Reject);
    assert(!rooms.enter(one));
    two.sealed=true;
    assert(!rooms.enter(two));
    two.sealed=false;
    assert(!rooms.enter(two));
    two.round=2;
    assert(rooms.enter(two) && !rooms.wanted() && rooms.created(103));
    assert(!rooms.enter(one));
    std::puts("Linked actor and courier translation units; slot reuse and visit selection passed");
}

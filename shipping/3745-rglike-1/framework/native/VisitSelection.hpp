#pragma once
#include <cstdint>

// Only the local host can bind an interaction to the active game-thread
// visit. Query on each F press, never derive its identity from list order.
namespace dnd::native {
using ObjectId=std::uint64_t;
struct VisitPermit {
    ObjectId round{}, playerKey{}, inventoryKey{}, courierKey{};
    unsigned visit{};
    ObjectId nowMs{}, deadlineMs{};
    bool sealed{};
};
struct CourierHost {
    // Caller validates the live receiver, scene and player in the current
    // round and returns monotonic time on the room's existing 30s clock.
    bool (*permit)(ObjectId player,ObjectId inventory,ObjectId receiver,unsigned visit,VisitPermit* result){};
    ObjectId (*weakKey)(ObjectId object){};
};
enum class BoxAction { Reject, Allocate, Resume, AlreadyActive };
struct Selection { BoxAction action{}; ObjectId box{}; };
struct Visits {
    VisitPermit current{};
    ObjectId keys[2]{};
    bool expired{};
    bool enter(const VisitPermit& p) {
        if(!p.round || !p.playerKey || !p.inventoryKey || !p.courierKey ||
           p.visit<1 || p.visit>2 || !p.deadlineMs || p.round<current.round) return false;
        if(p.round!=current.round) {
            *this=Visits{};
        } else {
            if(p.playerKey!=current.playerKey || p.inventoryKey!=current.inventoryKey ||
               p.visit<current.visit || p.nowMs<current.nowMs) return false;
            if(p.visit==current.visit) {
                if(expired || p.courierKey!=current.courierKey || p.deadlineMs!=current.deadlineMs) return false;
            } else if(p.courierKey==current.courierKey || p.nowMs<current.deadlineMs) return false;
        }
        current=p;
        expired=p.sealed || p.nowMs>=p.deadlineMs || p.deadlineMs-p.nowMs>30000;
        return !expired;
    }
    bool created(ObjectId key) {
        if(!current.visit || expired || !key || keys[0]==key || keys[1]==key || keys[current.visit-1]) return false;
        keys[current.visit-1]=key;
        return true;
    }
    ObjectId wanted() const { return current.visit && !expired ? keys[current.visit-1] : 0; }
};
struct RegisteredBoxes {
    ObjectId wanted{}, match{};
    bool invalid{};
    bool observe(ObjectId box,ObjectId weakKey) {
        if(!box || !weakKey || invalid || (weakKey==wanted && match)) {invalid=true; return false;}
        if(weakKey==wanted) match=box;
        return true;
    }
    Selection select(ObjectId active) const {
        if(invalid || (active && active!=match) || (wanted && !match)) return {};
        if(active) return {BoxAction::AlreadyActive,active};
        return match?Selection{BoxAction::Resume,match}:Selection{BoxAction::Allocate};
    }
};
} // namespace dnd::native
extern "C" bool DungeonBindCourier3744(dnd::native::CourierHost);

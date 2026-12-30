#include "CourierRooms.hpp"
#include "../native/DungeonRuntime.hpp"

#include <cstdlib>
#include <iostream>
#include <vector>

namespace {
using namespace dnd::courier;
using Manifest = std::vector<Id>;

#define CHECK(condition) do { if (!(condition)) { \
    std::cerr << "Failed at line " << __LINE__ << ": " << #condition << '\n'; std::exit(1); \
} } while (false)

constexpr Player player{1, 10, 100, 1000};
constexpr Room first{{1, 2}, player, 12, 1};
constexpr Room second{{1, 4}, player, 14, 2};

struct Host {
    Id identities[2]{501, 502};
    Manifest cargo[2]{{321}, {654}};
    Panel panel{PanelState::Closed, 0};
    Grid grid{receiverGrid};
    unsigned creates{};
    unsigned opens{};
    unsigned closes{};
    unsigned captures{};
    unsigned publishes{};
    unsigned commits{};
    bool factoryAvailable{true};
    bool hideOpened{};
    bool delayClose{};
    bool rejectCapture{};
    bool failBeforeCommit{};
    bool loseAcknowledgement{};
    bool changeOwner{};
    Milliseconds observedDeadline{};
    std::optional<Id> recorded[2]{};
    Manifest dispatched[2]{};

    std::optional<Box> createBox(Room room, Grid requested) {
        ++creates;
        CHECK(requested == receiverGrid);
        if (!factoryAvailable) return std::nullopt;
        return readBox(room, identities[room.visit - 1]);
    }

    std::optional<Box> readBox(Room room, Id id) const {
        CHECK(id == identities[room.visit - 1]);
        if (changeOwner) room.player.pawn += 1;
        return Box{room, id, grid};
    }

    Panel readPanel(Room) const { return panel; }

    void openPanel(Box box, Milliseconds deadline) {
        ++opens;
        observedDeadline = deadline;
        CHECK(box.grid == receiverGrid);
        if (!hideOpened) panel = {PanelState::Open, box.identity};
    }

    void closePanel(Room room, Id box) {
        ++closes;
        CHECK(box == identities[room.visit - 1]);
        if (!delayClose) panel = {PanelState::Closed, 0};
    }

    std::optional<Capture<Manifest>> capture(Room room, Id box) {
        ++captures;
        CHECK(panel.state == PanelState::Closed);
        CHECK(!box || box == identities[room.visit - 1]);
        Manifest parcels = box ? cargo[room.visit - 1] : Manifest{};
        return Capture<Manifest>{room, box, !rejectCapture, parcels.size(), std::move(parcels)};
    }

    std::optional<Id> publish(Room room, Milliseconds deadline, const Capture<Manifest>& observation) {
        ++publishes;
        CHECK(room == observation.room);
        CHECK(deadline >= roomDuration);
        CHECK(panel.state == PanelState::Closed);
        if (failBeforeCommit) return std::nullopt;
        auto& receipt = recorded[room.visit - 1];
        if (!receipt) {
            ++commits;
            receipt = 900 + room.visit;
            dispatched[room.visit - 1] = observation.parcels;
        }
        CHECK(dispatched[room.visit - 1] == observation.parcels);
        return loseAcknowledgement ? std::nullopt : receipt;
    }
};

void twoVisits() {
    CourierRooms<Manifest> rooms;
    Host host;
    CHECK(rooms.beginRound(1, player) == Status::Ok);
    CHECK(rooms.beginRound(1, player) == Status::Replay);
    CHECK(rooms.beginRound(2, player) == Status::Stale);
    CHECK(rooms.arrive(second, 50) == Status::PreviousRoomPending);
    CHECK(rooms.arrive(first, 100) == Status::Ok);
    CHECK(rooms.arrive(first, 101) == Status::Replay);
    CHECK(rooms.deadline(first) == 30'100);

    Room foreign = first;
    foreign.player.playerState = 1001;
    CHECK(rooms.open(foreign, 25'000, host).status == Status::Stale);
    foreign = first;
    foreign.scene.scene = 3;
    CHECK(rooms.open(foreign, 25'000, host).status == Status::Stale);
    foreign = first;
    foreign.receiver += 1;
    CHECK(rooms.open(foreign, 25'000, host).status == Status::Stale);
    CHECK(host.creates == 0);

    host.factoryAvailable = false;
    CHECK(rooms.open(first, 200, host).status == Status::InventoryUnavailable);
    host.factoryAvailable = true;
    host.grid = {40, 10, 5};
    CHECK(rooms.open(first, 300, host).status == Status::InventoryMismatch);
    host.grid = {41, 6, 5};
    CHECK(rooms.open(first, 400, host).status == Status::InventoryMismatch);
    host.grid = receiverGrid;
    host.changeOwner = true;
    CHECK(rooms.open(first, 500, host).status == Status::InventoryMismatch);
    host.changeOwner = false;
    host.hideOpened = true;
    const auto pending = rooms.open(first, 600, host);
    CHECK(pending.status == Status::PanelUnconfirmed && pending.box == 501);
    CHECK(!rooms.canTransfer(first, 601, host));
    const unsigned factoryCalls = host.creates;
    host.hideOpened = false;
    CHECK(rooms.open(first, 700, host).status == Status::Ok);
    CHECK(rooms.open(first, 800, host).status == Status::Replay);
    CHECK(rooms.canTransfer(first, 900, host));
    CHECK(rooms.close(first, 1000, host).status == Status::Ok);
    CHECK(rooms.close(first, 1001, host).status == Status::Replay);
    CHECK(!rooms.canTransfer(first, 1002, host));
    CHECK(rooms.open(first, 1100, host).box == 501);
    CHECK(host.creates == factoryCalls && host.observedDeadline == 30'100);

    CHECK(rooms.expire(first, 30'099, host).status == Status::BeforeDeadline);
    CHECK(rooms.leave(first) == Status::PreviousRoomPending);
    CHECK(!rooms.canTransfer(first, 30'100, host));
    CHECK(rooms.open(first, 30'099, host).status == Status::Stale);
    CHECK(rooms.open(first, 30'100, host).status == Status::DeadlineReached);
    host.delayClose = true;
    CHECK(rooms.expire(first, 30'100, host).status == Status::PanelUnconfirmed);
    CHECK(host.captures == 0 && host.publishes == 0);
    host.panel = {PanelState::Unknown, 0};
    CHECK(rooms.expire(first, 30'101, host).status == Status::PanelUnconfirmed);
    host.panel = {PanelState::Open, 778};
    const unsigned closeAttempts = host.closes;
    CHECK(rooms.expire(first, 30'102, host).status == Status::PanelUnconfirmed);
    CHECK(host.closes == closeAttempts);
    host.panel = {PanelState::Open, 501};
    host.delayClose = false;
    host.rejectCapture = true;
    CHECK(rooms.expire(first, 30'103, host).status == Status::CaptureUnconfirmed);
    CHECK(host.captures == 1 && host.publishes == 0);
    host.rejectCapture = false;
    host.failBeforeCommit = true;
    CHECK(rooms.expire(first, 30'104, host).status == Status::SealUnconfirmed);
    CHECK(host.captures == 2 && host.commits == 0);
    // A committed seal whose acknowledgement was lost must replay the same
    // manifest even if an unrelated native inventory read would now differ.
    host.cargo[0].push_back(322);
    host.failBeforeCommit = false;
    host.loseAcknowledgement = true;
    CHECK(rooms.expire(first, 30'105, host).status == Status::SealUnconfirmed);
    CHECK(host.captures == 2 && host.commits == 1);
    CHECK(host.dispatched[0] == Manifest{321});
    host.loseAcknowledgement = false;
    CHECK(rooms.expire(first, 30'106, host).seal == 901);
    CHECK(rooms.arrive(second, 31'000) == Status::PreviousRoomPending);
    CHECK(rooms.leave(first) == Status::Ok);
    CHECK(rooms.leave(first) == Status::Replay);

    foreign = second;
    foreign.receiver = first.receiver;
    CHECK(rooms.arrive(foreign, 31'000) == Status::Invalid);
    CHECK(rooms.arrive(second, 31'000) == Status::Ok);
    CHECK(rooms.deadline(second) == 61'000);
    host.identities[1] = host.identities[0];
    CHECK(rooms.open(second, 31'100, host).status == Status::InventoryMismatch);
    host.identities[1] = 502;
    CHECK(rooms.open(second, 31'200, host).box == 502);
    CHECK(rooms.open(first, 32'000, host).status == Status::Stale);
    CHECK(rooms.expire(first, 32'000, host).status == Status::Replay);
    CHECK(host.panel.box == 502);
    CHECK(rooms.expire(second, 61'000, host).seal == 902);
    CHECK(host.commits == 2 && host.dispatched[1] == Manifest{654});
    CHECK(rooms.expire(second, 62'000, host).status == Status::Replay);
    CHECK(host.commits == 2 && host.publishes == 4);
    CHECK(rooms.endRound(1, player, host) == Status::Ok);

    const Player newPlayer{2, 20, 200, 2000};
    const Room newRoom{{2, 6}, newPlayer, 16, 1};
    CHECK(rooms.beginRound(1, player) == Status::Stale);
    CHECK(rooms.beginRound(2, newPlayer) == Status::Ok);
    CHECK(rooms.arrive(newRoom, 0) == Status::Ok);
    CHECK(rooms.expire(second, 62'000, host).status == Status::Stale);
    host.identities[0] = 601;
    CHECK(rooms.open(newRoom, 1, host).box == 601);
    CHECK(rooms.canTransfer(newRoom, 2, host));
    CHECK(rooms.deadline(newRoom) == 30'000);
    host.delayClose = true;
    CHECK(rooms.endRound(2, newPlayer, host) == Status::PanelUnconfirmed);
    host.delayClose = false;
    CHECK(rooms.endRound(2, newPlayer, host) == Status::Ok);
    CHECK(host.commits == 2);
}

void unopenedRoom() {
    CourierRooms<Manifest> rooms;
    Host host;
    CHECK(rooms.beginRound(1, player) == Status::Ok);
    Room chunk = first;
    chunk.scene.chunk = 7;
    CHECK(rooms.arrive(chunk, 0) == Status::Invalid);
    CHECK(rooms.arrive(first, std::numeric_limits<Milliseconds>::max()) == Status::Invalid);
    CHECK(rooms.arrive(first, 0) == Status::Ok);
    CHECK(rooms.open(first, 30'000, host).status == Status::DeadlineReached);
    CHECK(rooms.expire(first, 30'000, host).seal == 901);
    CHECK(host.dispatched[0].empty() && host.creates == 0 && host.opens == 0);
}

void runtimeLifecycle() {
    using namespace dnd::native;
    namespace actor = dnd::actors;
    unsigned removed = 0;
    const actor::Hooks hooks{
        &removed,
        [](void*, actor::ObjectIdentity) noexcept { return actor::Liveness::Alive; },
        [](void* context, actor::Handle, actor::ObjectIdentity, actor::Removal) noexcept {
            ++*static_cast<unsigned*>(context);
        },
        nullptr,
    };
    DungeonRuntime<Manifest, 1> runtime(hooks);
    Host host;
    CHECK(runtime.beginRound(1, player) == Status::Ok);
    CHECK(runtime.openScope(first.scene));
    CHECK(runtime.openScope(second.scene));

    const actor::Intent intent{100, actor::Role::Npc, {200}, 1};
    unsigned factoryCalls = 0;
    CHECK(runtime.spawn(first.scene, intent, [&factoryCalls](const actor::Intent&) noexcept {
        ++factoryCalls;
        return std::optional<InitializedActor>{};
    }).status == actor::Status::FactoryFailed);
    CHECK(runtime.actorStats().pending == 0);
    const auto spawn = [&](Scope scope, actor::ObjectIdentity object) {
        return runtime.spawn(scope, intent, [&](const actor::Intent& selected) noexcept {
            ++factoryCalls;
            CHECK(selected.expected[actor::Class] == 200);
            actor::Receipt receipt{};
            receipt.observed[actor::Class] = {true, 200};
            receipt.nativeInitCompleted = true;
            return std::optional<InitializedActor>{{object, receipt}};
        });
    };
    const auto receiver1 = spawn(first.scene, {111, 1, 1});
    CHECK(receiver1.status == actor::Status::Ok);
    CHECK(spawn(first.scene, {112, 2, 1}).actor.handle == receiver1.actor.handle);
    CHECK(spawn(second.scene, {111, 1, 2}).status == actor::Status::Capacity);
    CHECK(factoryCalls == 2);

    Room room1 = first;
    room1.receiver = actor::weakKey(receiver1.actor.identity);
    CHECK(runtime.arrive(room1, receiver1.actor, 100) == Status::Ok);
    Visits visits{};
    VisitPermit permit{};
    CHECK(runtime.permit(room1, receiver1.actor, 71, 100, permit));
    CHECK(visits.enter(permit) && permit.deadlineMs == 30'100 && visits.created(501));
    CHECK(runtime.interact(room1, {}, 101, host).status == Status::Stale);
    CHECK(runtime.interact(room1, receiver1.actor, 200, host).box == 501);
    CHECK(runtime.closePanel(room1, 210, host).status == Status::Ok);
    CHECK(runtime.interact(room1, receiver1.actor, 300, host).box == 501);
    CHECK(host.creates == 1 && host.cargo[0] == Manifest{321});
    CHECK(runtime.expire(room1, 30'100, host).seal == 901);
    CHECK(!runtime.permit(room1, receiver1.actor, 71, 30'100, permit));
    CHECK(!permit.round);
    CHECK(runtime.leave(room1) == Status::Ok);
    CHECK(runtime.closeScope(room1.scene));
    CHECK(!runtime.canRunPhase(receiver1.actor));
    CHECK(runtime.endPlay(receiver1.actor));
    CHECK(removed == 1 && runtime.actorStats().alive == 0);

    const auto receiver2 = spawn(second.scene, {111, 1, 2});
    CHECK(receiver2.status == actor::Status::Ok && factoryCalls == 3);
    CHECK(!runtime.endPlay(receiver1.actor) && runtime.canRunPhase(receiver2.actor));
    Room room2 = second;
    room2.receiver = actor::weakKey(receiver2.actor.identity);
    CHECK(runtime.arrive(room2, receiver2.actor, 31'000) == Status::Ok);
    CHECK(!runtime.permit(room2, receiver1.actor, 71, 31'000, permit));
    CHECK(runtime.permit(room2, receiver2.actor, 71, 31'000, permit));
    CHECK(visits.enter(permit) && permit.deadlineMs == 61'000 && !visits.wanted());
    CHECK(!visits.created(501) && visits.created(502));
    CHECK(runtime.interact(room2, receiver2.actor, 31'100, host).box == 502);
    CHECK(runtime.canTransfer(room2, 31'200, host));
    CHECK(runtime.closePanel(room2, 31'300, host).status == Status::Ok);
    CHECK(runtime.interact(room2, receiver2.actor, 31'400, host).box == 502);
    CHECK(host.creates == 2 && host.cargo[1] == Manifest{654});
    CHECK(runtime.expire(room2, 61'000, host).seal == 902);
    CHECK(!runtime.permit(room2, receiver2.actor, 71, 61'001, permit));
    CHECK(!runtime.canTransfer(room2, 61'001, host));
    CHECK(host.dispatched[0] == Manifest{321} && host.dispatched[1] == Manifest{654});
    CHECK(runtime.endRound(1, player, host) == Status::Ok);
    CHECK(!runtime.canRunPhase(receiver2.actor));
    CHECK(runtime.endPlay(receiver2.actor));
    CHECK(removed == 2 && runtime.actorStats().alive == 0);
}

}  // namespace

int main() {
    twoVisits();
    unopenedRoom();
    runtimeLifecycle();
    std::cout << "Native lifecycle and courier acceptance passed: actor reclaim, independent boxes, durable retry\n";
}

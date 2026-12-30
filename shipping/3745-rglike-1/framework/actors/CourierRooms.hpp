#pragma once

#include "ActorRegistry.hpp"

#include <array>
#include <cstdint>
#include <limits>
#include <optional>
#include <utility>

namespace dnd::courier {

using actors::Id;
using actors::Scope;
using Milliseconds = std::uint64_t;

inline constexpr Milliseconds roomDuration = 30'000;

struct Player {
    Id character{};
    Id pawn{};
    Id controller{};
    Id playerState{};

    constexpr explicit operator bool() const noexcept {
        return character && pawn && controller && playerState;
    }
};

constexpr bool operator==(Player a, Player b) noexcept {
    return a.character == b.character && a.pawn == b.pawn &&
           a.controller == b.controller && a.playerState == b.playerState;
}

struct Room {
    Scope scene{};
    Player player{};
    Id receiver{};
    unsigned visit{};
};

constexpr bool operator==(Room a, Room b) noexcept {
    return a.scene == b.scene && a.player == b.player && a.receiver == b.receiver && a.visit == b.visit;
}

struct Grid {
    unsigned inventory{};
    unsigned columns{};
    unsigned rows{};
};

constexpr bool operator==(Grid a, Grid b) noexcept {
    return a.inventory == b.inventory && a.columns == b.columns && a.rows == b.rows;
}

inline constexpr Grid receiverGrid{40, 6, 5};

struct Box {
    Room room{};
    Id identity{};
    Grid grid{};
};

enum class PanelState { Unknown, Closed, Open };

struct Panel {
    PanelState state{};
    Id box{};
};

template<class Manifest>
struct Capture {
    Room room{};
    Id box{};
    bool complete{};
    std::size_t parcelCount{};
    Manifest parcels;
};

enum class Status {
    Ok, Replay, Stale, Invalid, PreviousRoomPending, BeforeDeadline, DeadlineReached,
    InventoryUnavailable, InventoryMismatch, PanelUnconfirmed, CaptureUnconfirmed, SealUnconfirmed,
};

struct Result {
    Status status{};
    Id box{};
    Id seal{};
};

// Game-thread adapter. Host calls are synchronous and use live, generation-aware
// identities. Host callbacks do not call back into this adapter.
//
// createBox(room, grid) and readBox(room, id) return optional<Box>. Creation
// retries are idempotent by Room, and the host owns cleanup of rejected objects.
// readPanel(room) returns Panel for the native courier surface. An ordinary
// backpack counts as Closed. openPanel(box, deadline) and closePanel(room, id)
// are requests. Only the immediately following observation confirms either.
// capture(room, id) returns optional<Capture<Manifest>>. Zero id requests an
// empty manifest for an unopened room. publish(room, deadline, capture) returns
// optional<Id> with a durable seal receipt and deduplicates by Room. A failed
// acknowledgement can be retried after the destination has committed.
template<class Manifest>
class CourierRooms {
public:
    CourierRooms() = default;
    CourierRooms(const CourierRooms&) = delete;
    CourierRooms& operator=(const CourierRooms&) = delete;

    Status beginRound(Id round, Player player) noexcept {
        if (!player || !round) return Status::Invalid;
        if (round == round_ && player == player_) return Status::Replay;
        if (round_ || round <= lastRound_) return Status::Stale;
        round_ = lastRound_ = round;
        player_ = player;
        now_ = 0;
        return Status::Ok;
    }

    Status arrive(Room room, Milliseconds now) noexcept {
        if (!bound(room)) return Status::Stale;
        if (!validRoom(room) || now > std::numeric_limits<Milliseconds>::max() - roomDuration)
            return Status::Invalid;
        auto& slot = rooms_[room.visit - 1];
        if (slot.room.visit) {
            if (!(slot.room == room) || slot.left || !advance(now)) return Status::Stale;
            return Status::Replay;
        }
        if (room.visit == 2) {
            const auto& first = rooms_[0];
            if (!first.left) return Status::PreviousRoomPending;
            if (room.scene.scene <= first.room.scene.scene || room.receiver == first.room.receiver)
                return Status::Invalid;
        }
        if (!advance(now)) return Status::Stale;
        slot.room = room;
        slot.deadline = now + roomDuration;
        return Status::Ok;
    }

    std::optional<Milliseconds> deadline(Room room) const noexcept {
        const auto* slot = find(room);
        if (!slot) return std::nullopt;
        return slot->deadline;
    }

    std::optional<Milliseconds> openDeadline(Room room, Milliseconds now) noexcept {
        auto* slot = active(room, now);
        if (!slot || slot->seal || now >= slot->deadline) return std::nullopt;
        return slot->deadline;
    }

    template<class Host>
    Result open(Room room, Milliseconds now, Host& host) {
        auto* slot = active(room, now);
        if (!slot) return {Status::Stale};
        if (now >= slot->deadline) return result(Status::DeadlineReached, *slot);
        const auto panel = host.readPanel(room);
        if (panel.state == PanelState::Unknown ||
            (panel.state == PanelState::Open && (!slot->box || panel.box != slot->box)))
            return result(Status::PanelUnconfirmed, *slot);
        if (slot->box) {
            const auto status = verifyBox(*slot, host);
            if (status != Status::Ok) return result(status, *slot);
        } else {
            const auto receipt = host.createBox(room, receiverGrid);
            if (!receipt) return result(Status::InventoryUnavailable, *slot);
            if (!validBox(*receipt, room) || (room.visit == 2 && receipt->identity == rooms_[0].box))
                return result(Status::InventoryMismatch, *slot);
            slot->box = receipt->identity;
        }

        if (panel.state == PanelState::Open) return result(Status::Replay, *slot);
        host.openPanel(Box{room, slot->box, receiverGrid}, slot->deadline);
        return result(ownsPanel(*slot, host.readPanel(room)) ? Status::Ok : Status::PanelUnconfirmed, *slot);
    }

    template<class Host>
    bool canTransfer(Room room, Milliseconds now, Host& host) {
        const auto* slot = active(room, now);
        return slot && slot->box && now < slot->deadline &&
               ownsPanel(*slot, host.readPanel(room)) && verifyBox(*slot, host) == Status::Ok;
    }

    template<class Host>
    Result close(Room room, Milliseconds now, Host& host) {
        auto* slot = active(room, now);
        if (!slot) return {Status::Stale};
        return result(closePanel(*slot, host), *slot);
    }

    template<class Host>
    Result expire(Room room, Milliseconds now, Host& host) {
        auto* slot = find(room);
        if (!slot) return {Status::Stale};
        if (slot->seal) return result(Status::Replay, *slot);
        if (!advance(now)) return result(Status::Stale, *slot);
        if (now < slot->deadline) return result(Status::BeforeDeadline, *slot);
        const auto closed = closePanel(*slot, host);
        if (closed != Status::Ok && closed != Status::Replay) return result(closed, *slot);
        if (!slot->capture) {
            if (slot->box) {
                const auto status = verifyBox(*slot, host);
                if (status != Status::Ok) return result(status, *slot);
            }
            auto capture = host.capture(room, slot->box);
            if (!capture || !capture->complete || !(capture->room == room) || capture->box != slot->box ||
                capture->parcelCount > receiverGrid.columns * receiverGrid.rows || (!slot->box && capture->parcelCount))
                return result(Status::CaptureUnconfirmed, *slot);
            slot->capture.emplace(std::move(*capture));
        }
        const auto seal = host.publish(room, slot->deadline, std::as_const(*slot->capture));
        if (!seal || !*seal) return result(Status::SealUnconfirmed, *slot);
        slot->seal = *seal;
        return result(Status::Ok, *slot);
    }

    Status leave(Room room) noexcept {
        auto* slot = find(room);
        if (!slot) return Status::Stale;
        if (slot->left) return Status::Replay;
        if (!slot->seal) return Status::PreviousRoomPending;
        slot->left = true;
        return Status::Ok;
    }

    template<class Host>
    Status endRound(Id round, Player player, Host& host) {
        if (!round_ || round != round_ || !(player == player_)) return Status::Stale;
        for (auto& slot : rooms_) {
            if (slot.room.visit && !slot.left) {
                const auto closed = closePanel(slot, host);
                if (closed != Status::Ok && closed != Status::Replay) return closed;
            }
        }
        for (auto& slot : rooms_) {
            slot.capture.reset();
            slot.room = {};
            slot.deadline = slot.box = slot.seal = 0;
            slot.left = false;
        }
        round_ = 0;
        player_ = {};
        return Status::Ok;
    }

private:
    struct Slot {
        Room room{};
        Milliseconds deadline{};
        Id box{};
        Id seal{};
        bool left{};
        std::optional<Capture<Manifest>> capture{};
    };

    static bool validRoom(Room room) noexcept {
        return room.scene.scene && !room.scene.chunk && !room.scene.load &&
               room.receiver && room.visit >= 1 && room.visit <= 2;
    }

    bool bound(Room room) const noexcept {
        return round_ && room.scene.round == round_ && room.player == player_;
    }

    const Slot* find(Room room) const noexcept {
        if (!bound(room) || !validRoom(room)) return nullptr;
        const auto& slot = rooms_[room.visit - 1];
        return slot.room == room ? &slot : nullptr;
    }

    Slot* find(Room room) noexcept {
        if (!bound(room) || !validRoom(room)) return nullptr;
        auto& slot = rooms_[room.visit - 1];
        return slot.room == room ? &slot : nullptr;
    }

    bool advance(Milliseconds now) noexcept {
        if (now < now_) return false;
        now_ = now;
        return true;
    }

    Slot* active(Room room, Milliseconds now) noexcept {
        auto* slot = find(room);
        return slot && !slot->left && advance(now) ? slot : nullptr;
    }

    static bool validBox(const Box& box, Room room) noexcept {
        return box.room == room && box.identity && box.grid == receiverGrid;
    }

    template<class Host>
    static Status verifyBox(const Slot& slot, Host& host) {
        const auto receipt = host.readBox(slot.room, slot.box);
        if (!receipt) return Status::InventoryUnavailable;
        return validBox(*receipt, slot.room) && receipt->identity == slot.box
            ? Status::Ok : Status::InventoryMismatch;
    }

    static bool ownsPanel(const Slot& slot, Panel panel) noexcept {
        return panel.state == PanelState::Open && slot.box && panel.box == slot.box;
    }

    template<class Host>
    static Status closePanel(const Slot& slot, Host& host) {
        const auto panel = host.readPanel(slot.room);
        if (panel.state == PanelState::Closed) return Status::Replay;
        if (!ownsPanel(slot, panel)) return Status::PanelUnconfirmed;
        host.closePanel(slot.room, slot.box);
        return host.readPanel(slot.room).state == PanelState::Closed ? Status::Ok : Status::PanelUnconfirmed;
    }

    static Result result(Status status, const Slot& slot) noexcept {
        return {status, slot.box, slot.seal};
    }

    Id round_{};
    Id lastRound_{};
    Player player_{};
    Milliseconds now_{};
    std::array<Slot, 2> rooms_{};
};

}  // namespace dnd::courier

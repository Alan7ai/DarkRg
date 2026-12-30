#pragma once

#include "ActorRegistry.hpp"

namespace dnd::actors {

// Encode the existing native snapshot key (serial in the high 32 bits).
constexpr ObjectIdentity fromWeakKey(std::uintptr_t address, Id key) noexcept {
    return {address, static_cast<std::uint32_t>(key), static_cast<std::uint32_t>(key >> 32)};
}

constexpr Id weakKey(ObjectIdentity object) noexcept {
    return (Id{object.serial} << 32) | object.index;
}

enum class SpawnAction { UseConfiguredClass, BlockManagedSpawn, ReuseReservation };

struct SpawnDecision {
    SpawnAction action{};
    Status status{};
    Handle ticket{};
};

template<class Registry>
class NativeActorAdapter {
public:
    explicit NativeActorAdapter(Registry& registry) noexcept : registry_(registry) {}

    // Call from the existing supported-family selection path, before changing
    // the native selector's output. A blocked request must stop that managed
    // factory invocation, including any tutorial fallback.
    SpawnDecision beforeSelection(Scope owner, const Intent& intent) noexcept {
        const auto result = registry_.reserve(owner, intent);
        if (result.status == Status::Duplicate) return {SpawnAction::ReuseReservation, result.status, result.handle};
        const auto action = result.status == Status::Ok ? SpawnAction::UseConfiguredClass : SpawnAction::BlockManagedSpawn;
        return {action, result.status, result.handle};
    }

    // The native initializer runs once in its existing factory. Pass the key
    // captured from the fresh actor and the initializer's actual observations.
    Result afterInitialization(Handle ticket, std::uintptr_t address, Id key, const Receipt& receipt) noexcept {
        const auto result = registry_.commit(ticket, fromWeakKey(address, key), receipt);
        if (result.status != Status::Ok && result.status != Status::Duplicate && result.status != Status::IdentityUnknown) {
            registry_.cancelUnclaimed(ticket);
        }
        return result;
    }

    bool spawnFailed(Handle ticket) noexcept { return registry_.cancel(ticket); }

    // Gate native phase/AI work before accessing an actor retained by a delayed
    // callback. Capture its handle and key when scheduling the callback.
    bool canRunPhase(Handle handle, std::uintptr_t address, Id key) noexcept {
        return registry_.authorize(handle, fromWeakKey(address, key)) == Status::Ok;
    }

    Status recordPhase(Handle handle, std::uintptr_t address, Id key, const Receipt& receipt) noexcept {
        return registry_.observe(handle, fromWeakKey(address, key), receipt);
    }

    bool endPlay(Handle handle, std::uintptr_t address, Id key) noexcept {
        return registry_.end(handle, fromWeakKey(address, key));
    }

    std::size_t collectAfterUnload() noexcept { return registry_.sweep(); }

private:
    Registry& registry_;
};

}  // namespace dnd::actors

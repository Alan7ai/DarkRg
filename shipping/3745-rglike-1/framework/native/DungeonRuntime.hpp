#pragma once

#include "../actors/CourierRooms.hpp"
#include "../actors/NativeActorAdapter.hpp"
#include "VisitSelection.hpp"

namespace dnd::native {

struct InitializedActor {
    actors::ObjectIdentity identity{};
    actors::Receipt receipt{};
};

struct ActorRef {
    actors::Handle handle{};
    actors::ObjectIdentity identity{};
};

struct SpawnResult {
    actors::Status status{};
    ActorRef actor{};
};

// One instance per game-thread host, retained across rounds. The host provides
// its own actor factory and weak-object probe through the supported engine API.
// Unmanaged factory calls keep their existing path.
template<class Manifest, std::size_t ActorCapacity = 512, std::size_t ScopeCapacity = 128>
class DungeonRuntime {
public:
    explicit DungeonRuntime(actors::Hooks hooks) noexcept : registry_(hooks), actors_(registry_) {}

    courier::Status beginRound(actors::Id round, courier::Player player) noexcept {
        const auto status = courier_.beginRound(round, player);
        if (status == courier::Status::Ok) registry_.openRound(round);
        return status;
    }

    template<class Host>
    courier::Status endRound(actors::Id round, courier::Player player, Host& host) {
        const auto status = courier_.endRound(round, player, host);
        if (status == courier::Status::Ok) {
            registry_.closeRound(round);
            actors_.collectAfterUnload();
        }
        return status;
    }

    bool openScope(actors::Scope scope) noexcept { return registry_.openScope(scope); }
    bool closeScope(actors::Scope scope) noexcept { return registry_.closeScope(scope); }
    std::size_t collectAfterUnload() noexcept { return actors_.collectAfterUnload(); }
    actors::Stats actorStats() const noexcept { return registry_.stats(); }

    // The factory receives the explicit selected class through intent and
    // returns the newly initialized object. Nullopt confirms no object was
    // created. Returning an identity with serial zero retains the ticket for
    // retry. The caller owns disposal when the result rejects a created actor.
    template<class Factory>
    SpawnResult spawn(actors::Scope scope, const actors::Intent& intent, Factory&& factory) noexcept {
        static_assert(noexcept(factory(intent)), "factory must return nullopt on recoverable failure");
        const auto decision = actors_.beforeSelection(scope, intent);
        if (decision.action != actors::SpawnAction::UseConfiguredClass) {
            actors::Record record;
            registry_.lookup(decision.ticket, record);
            return {decision.status, {decision.ticket, record.object}};
        }
        const auto instance = factory(intent);
        if (!instance) {
            actors_.spawnFailed(decision.ticket);
            return {actors::Status::FactoryFailed, {}};
        }
        return confirm(decision.ticket, *instance);
    }

    SpawnResult confirm(actors::Handle ticket, InitializedActor actor) noexcept {
        const auto result = actors_.afterInitialization(
            ticket, actor.identity.address, actors::weakKey(actor.identity), actor.receipt);
        return {result.status, {result.handle, actor.identity}};
    }

    bool abandonUnidentified(actors::Handle ticket) noexcept { return actors_.spawnFailed(ticket); }

    bool endPlay(ActorRef actor) noexcept {
        return actors_.endPlay(actor.handle, actor.identity.address, actors::weakKey(actor.identity));
    }

    bool canRunPhase(ActorRef actor) noexcept {
        return actors_.canRunPhase(actor.handle, actor.identity.address, actors::weakKey(actor.identity));
    }

    actors::Status recordPhase(ActorRef actor, const actors::Receipt& receipt) noexcept {
        return actors_.recordPhase(actor.handle, actor.identity.address, actors::weakKey(actor.identity), receipt);
    }

    // The receiver is the registered NPC in this scene. The host forwards
    // the live player's identity and the hit actor for each F interaction.
    courier::Status arrive(courier::Room room, ActorRef receiver, courier::Milliseconds now) noexcept {
        if (!currentReceiver(room, receiver)) return courier::Status::Stale;
        return courier_.arrive(room, now);
    }

    // Resolve the native F request on the same room clock as capture and
    // sealing. Do not issue a ticket for a stale NPC or an expired visit.
    bool permit(courier::Room room, ActorRef receiver, actors::Id inventoryKey,
                courier::Milliseconds now, VisitPermit& result) noexcept {
        result = {};
        if (!inventoryKey || !currentReceiver(room, receiver)) return false;
        const auto deadline = courier_.openDeadline(room, now);
        if (!deadline) return false;
        result = {room.scene.round, room.player.pawn, inventoryKey, room.receiver, room.visit,
                  now, *deadline, false};
        return true;
    }

    template<class Host>
    courier::Result interact(courier::Room room, ActorRef hit, courier::Milliseconds now, Host& host) {
        if (!currentReceiver(room, hit)) return {courier::Status::Stale};
        return courier_.open(room, now, host);
    }

    template<class Host>
    bool canTransfer(courier::Room room, courier::Milliseconds now, Host& host) {
        return registry_.isOpen(room.scene) && courier_.canTransfer(room, now, host);
    }

    template<class Host>
    courier::Result closePanel(courier::Room room, courier::Milliseconds now, Host& host) {
        return courier_.close(room, now, host);
    }

    template<class Host>
    courier::Result expire(courier::Room room, courier::Milliseconds now, Host& host) {
        return courier_.expire(room, now, host);
    }

    courier::Status leave(courier::Room room) noexcept { return courier_.leave(room); }

private:
    bool currentReceiver(courier::Room room, ActorRef receiver) noexcept {
        actors::Record actor;
        return room.receiver == actors::weakKey(receiver.identity) &&
               registry_.lookup(receiver.handle, actor) && actor.intent.role == actors::Role::Npc &&
               actor.scope.round == room.scene.round && actor.scope.scene == room.scene.scene &&
               canRunPhase(receiver);
    }

    using Registry = actors::ActorRegistry<ActorCapacity, ScopeCapacity>;
    Registry registry_;
    actors::NativeActorAdapter<Registry> actors_;
    courier::CourierRooms<Manifest> courier_;
};

}  // namespace dnd::native

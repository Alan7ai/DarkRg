#include "NativeActorAdapter.hpp"

#include <cstdlib>
#include <iostream>
#include <vector>

using namespace dnd::actors;

#define CHECK(condition)                                                               \
    do {                                                                               \
        if (!(condition)) {                                                            \
            std::cerr << "line " << __LINE__ << ": " << #condition << '\n';              \
            std::exit(1);                                                               \
        }                                                                               \
    } while (false)

struct FakeEngine {
    struct Row {
        ObjectIdentity object{};
        Liveness state{};
    };

    std::array<Row, 2400> rows{};
    std::size_t cacheRemovals{};
    std::size_t observations{};
    Handle evictedHandle{};
    Event latest{};

    Hooks hooks() {
        return {
            this,
            [](void* context, ObjectIdentity identity) noexcept {
                const auto& rows = static_cast<FakeEngine*>(context)->rows;
                if (identity.index >= rows.size()) return Liveness::Unknown;
                const auto& row = rows[identity.index];
                if (row.state == Liveness::Unknown) return Liveness::Unknown;
                return row.object == identity ? row.state : Liveness::Gone;
            },
            [](void* context, Handle handle, ObjectIdentity, Removal) noexcept {
                auto* engine = static_cast<FakeEngine*>(context);
                engine->evictedHandle = handle;
                ++engine->cacheRemovals;
            },
            [](void* context, const Event& event) noexcept {
                auto* engine = static_cast<FakeEngine*>(context);
                engine->latest = event;
                if (event.kind == EventKind::Observed) ++engine->observations;
            }
        };
    }

    ObjectIdentity create(std::uint32_t index, std::uint32_t serial = 1) {
        const ObjectIdentity object{0x10000 + std::uintptr_t{index} * 64, index, serial};
        rows[index] = {object, Liveness::Alive};
        return object;
    }
};

constexpr Intent guard{7, Role::Monster, {513, 27, 29, 38, 71, 91}};
constexpr Intent player{1, Role::Player, {123, 15}};
constexpr Intent pet{2, Role::Pet, {811, 28}};

Receipt initialized(const Intent& intent) {
    Receipt receipt{};
    receipt.observed[Class] = {true, intent.expected[Class]};
    receipt.observed[Controller] = {true, intent.expected[Controller]};
    receipt.nativeInitCompleted = true;
    return receipt;
}

template<class Adapter>
Handle spawn(Adapter& adapter, Scope scope, ObjectIdentity object, const Intent& intent = guard) {
    const auto selection = adapter.beforeSelection(scope, intent);
    CHECK(selection.action == SpawnAction::UseConfiguredClass);
    const auto result = adapter.afterInitialization(selection.ticket, object.address, weakKey(object), initialized(intent));
    CHECK(result.status == Status::Ok);
    return result.handle;
}

void capacityAndWeakIdentity() {
    FakeEngine engine;
    ActorRegistry<3> registry(engine.hooks());
    NativeActorAdapter adapter(registry);
    const Scope scene{1, 1};
    const Scope chunk{1, 1, 10, 1};
    CHECK(registry.openRound(1));
    CHECK(registry.openScope(scene));
    CHECK(registry.openScope(chunk));

    const auto actor = engine.create(1);
    const auto handle = spawn(adapter, chunk, actor);
    const auto duplicate = adapter.beforeSelection(chunk, guard);
    CHECK(duplicate.action == SpawnAction::UseConfiguredClass);
    const auto duplicateResult = adapter.afterInitialization(duplicate.ticket, actor.address, weakKey(actor), initialized(guard));
    CHECK(duplicateResult.status == Status::Duplicate);
    CHECK(duplicateResult.handle == handle);
    CHECK(registry.stats().created == 1 && registry.stats().pending == 0);

    const auto livePlayer = engine.create(2);
    const auto livePet = engine.create(3);
    auto playerHandle = spawn(adapter, {1}, livePlayer, player);
    const auto petHandle = spawn(adapter, scene, livePet, pet);
    engine.rows[livePet.index].state = Liveness::Unknown;
    const auto full = adapter.beforeSelection(chunk, guard);
    CHECK(full.action == SpawnAction::BlockManagedSpawn);
    CHECK(full.status == Status::Capacity && !full.ticket);
    CHECK(engine.latest.kind == EventKind::Rejected && engine.latest.stats.overflow == 1);
    CHECK(engine.latest.record.scope == chunk && engine.latest.record.intent.source == guard.source);
    CHECK(registry.stats().alive == 3);

    // The same engine index and address are now a different object. The old
    // cache must be removed without reading the retained address.
    const auto replacement = engine.create(1, 2);
    CHECK(!adapter.canRunPhase(handle, actor.address, weakKey(actor)));
    const auto replacementHandle = spawn(adapter, chunk, replacement);
    CHECK(replacementHandle.slot == handle.slot && replacementHandle.generation != handle.generation);
    CHECK(engine.cacheRemovals == 1 && engine.evictedHandle == handle);
    CHECK(!adapter.endPlay(handle, actor.address, weakKey(actor)));
    CHECK(!adapter.endPlay(replacementHandle, actor.address, weakKey(actor)));
    CHECK(adapter.canRunPhase(replacementHandle, replacement.address, weakKey(replacement)));
    CHECK(!adapter.canRunPhase(petHandle, livePet.address, weakKey(livePet)));
    CHECK(adapter.canRunPhase(playerHandle, livePlayer.address, weakKey(livePlayer)));

    Receipt observation{};
    observation.observed[Animation] = {true, 72};
    CHECK(adapter.recordPhase(replacementHandle, replacement.address, weakKey(replacement), observation) == Status::Ok);
    Record record{};
    CHECK(registry.lookup(replacementHandle, record));
    CHECK(compare(guard.expected[Class], record.receipt.observed[Class]) == Comparison::Match);
    CHECK(compare(guard.expected[Animation], record.receipt.observed[Animation]) == Comparison::Mismatch);
    CHECK(compare(guard.expected[Sound], record.receipt.observed[Sound]) == Comparison::Unknown);
    CHECK(record.receipt.nativeInitCompleted);

    CHECK(registry.closeScope(scene));
    CHECK(registry.stats().alive == 3);
    CHECK(adapter.collectAfterUnload() == 0);
    CHECK(!adapter.canRunPhase(replacementHandle, replacement.address, weakKey(replacement)));
    CHECK(adapter.canRunPhase(playerHandle, livePlayer.address, weakKey(livePlayer)));
    CHECK(adapter.endPlay(replacementHandle, replacement.address, weakKey(replacement)));
    CHECK(engine.latest.removal == Removal::Ended);
    CHECK(registry.stats().alive == 2);
}

void reloadAndLateCallbacks() {
    FakeEngine engine;
    ActorRegistry<4> registry(engine.hooks());
    NativeActorAdapter adapter(registry);
    CHECK(registry.openRound(1));
    CHECK(registry.openScope({1, 1}));
    const Scope chunk{1, 1, 8, 1};
    const Scope reloaded{1, 1, 8, 2};
    CHECK(registry.openScope(chunk));
    CHECK(!registry.openScope(reloaded));
    const auto pending = adapter.beforeSelection(chunk, guard);
    const auto cancelled = adapter.beforeSelection(chunk, guard);
    CHECK(adapter.spawnFailed(cancelled.ticket));
    CHECK(adapter.beforeSelection(chunk, {}).status == Status::InvalidIntent);
    const auto oldActor = engine.create(4);
    const auto oldHandle = spawn(adapter, chunk, oldActor);

    CHECK(registry.closeScope(chunk));
    CHECK(registry.stats().pending == 0 && registry.stats().alive == 1);
    CHECK(!registry.openScope(chunk));
    CHECK(registry.openScope(reloaded));
    const auto newActor = engine.create(5);
    CHECK(adapter.afterInitialization(pending.ticket, newActor.address, weakKey(newActor), initialized(guard)).status == Status::Stale);
    const auto newHandle = spawn(adapter, reloaded, newActor);
    CHECK(!adapter.canRunPhase(oldHandle, oldActor.address, weakKey(oldActor)));
    CHECK(adapter.canRunPhase(newHandle, newActor.address, weakKey(newActor)));
    const auto sameActor = adapter.beforeSelection(reloaded, guard);
    CHECK(adapter.afterInitialization(sameActor.ticket, oldActor.address, weakKey(oldActor), initialized(guard)).status == Status::IdentityConflict);
    CHECK(registry.stats().alive == 2 && registry.stats().pending == 0);

    CHECK(registry.openRound(2));
    CHECK(registry.openScope({2, 2}));
    CHECK(!registry.openScope({2, 2, 8, 1}));
    CHECK(adapter.beforeSelection(reloaded, guard).status == Status::Stale);
    CHECK(!adapter.canRunPhase(newHandle, newActor.address, weakKey(newActor)));
    CHECK(adapter.endPlay(oldHandle, oldActor.address, weakKey(oldActor)));
    CHECK(registry.stats().alive == 1);
}

void duplicateRequestsAndProvisionalIdentity() {
    FakeEngine engine;
    ActorRegistry<2> registry(engine.hooks());
    NativeActorAdapter adapter(registry);
    const Scope scene{1, 1};
    const Scope chunk{1, 1, 4, 1};
    const Scope reload{1, 1, 4, 2};
    CHECK(registry.openRound(1));
    CHECK(registry.openScope(scene));
    CHECK(registry.openScope(chunk));
    auto intent = guard;
    intent.request = 17;
    const auto first = adapter.beforeSelection(chunk, intent);
    auto repeated = adapter.beforeSelection(chunk, intent);
    CHECK(first.action == SpawnAction::UseConfiguredClass);
    CHECK(repeated.action == SpawnAction::ReuseReservation && repeated.ticket == first.ticket);
    CHECK(registry.stats().pending == 1);
    auto conflictingSource = intent;
    ++conflictingSource.source;
    CHECK(adapter.beforeSelection(chunk, conflictingSource).status == Status::IntentConflict);

    const auto actor = engine.create(1);
    engine.rows[actor.index].state = Liveness::Unknown;
    CHECK(adapter.afterInitialization(first.ticket, actor.address, 0, initialized(intent)).status == Status::IdentityUnknown);
    const auto waiting = adapter.afterInitialization(first.ticket, actor.address, weakKey(actor), initialized(intent));
    CHECK(waiting.status == Status::IdentityUnknown && waiting.handle == first.ticket);
    CHECK(!adapter.spawnFailed(first.ticket));
    CHECK(!adapter.canRunPhase(first.ticket, actor.address, weakKey(actor)));
    CHECK(adapter.collectAfterUnload() == 0);
    CHECK(registry.stats().alive == 0 && registry.stats().pending == 1);

    const auto alternate = engine.create(2);
    CHECK(adapter.afterInitialization(first.ticket, alternate.address, weakKey(alternate), initialized(intent)).status == Status::IdentityConflict);
    engine.rows[actor.index].state = Liveness::Alive;
    CHECK(adapter.afterInitialization(first.ticket, actor.address, weakKey(actor), {}).status == Status::Ok);
    CHECK(registry.stats().alive == 1 && registry.stats().pending == 0);
    CHECK(adapter.canRunPhase(first.ticket, actor.address, weakKey(actor)));
    const auto alternativeSelection = adapter.beforeSelection(chunk, guard);
    CHECK(adapter.beforeSelection(chunk, guard).status == Status::Capacity);
    CHECK(adapter.beforeSelection(chunk, intent).action == SpawnAction::ReuseReservation);

    Receipt animation{};
    animation.observed[Animation] = {true, 75};
    CHECK(adapter.recordPhase(first.ticket, actor.address, weakKey(actor), animation) == Status::Ok);
    CHECK(adapter.recordPhase(first.ticket, actor.address, weakKey(actor), animation) == Status::Ok);
    CHECK(engine.observations == 1);
    Receipt delayedInit{};
    delayedInit.observed[Animation] = {true, 71};
    delayedInit.observed[Sound] = {true, 91};
    CHECK(adapter.afterInitialization(first.ticket, actor.address, weakKey(actor), delayedInit).status == Status::Duplicate);
    CHECK(engine.observations == 2);
    Record record{};
    CHECK(registry.lookup(first.ticket, record) && record.confirmed);
    CHECK(record.receipt.observed[Animation].value == 75 && record.receipt.observed[Sound].value == 91);
    CHECK(record.receipt.nativeInitCompleted);

    engine.rows[alternate.index].state = Liveness::Unknown;
    CHECK(adapter.afterInitialization(alternativeSelection.ticket, alternate.address, weakKey(alternate), {}).status == Status::IdentityUnknown);
    CHECK(registry.closeScope(chunk));
    CHECK(registry.openScope(reload));
    CHECK(!adapter.spawnFailed(alternativeSelection.ticket));
    CHECK(adapter.afterInitialization(alternativeSelection.ticket, alternate.address, weakKey(alternate), {}).status == Status::Stale);
    CHECK(adapter.collectAfterUnload() == 0);
    CHECK(adapter.beforeSelection(reload, guard).status == Status::Capacity);
    engine.rows[alternate.index].state = Liveness::Gone;
    const auto replacement = adapter.beforeSelection(reload, intent);
    CHECK(replacement.status == Status::Ok && replacement.ticket.slot == alternativeSelection.ticket.slot);
    CHECK(!adapter.spawnFailed(alternativeSelection.ticket));
    CHECK(!adapter.endPlay(alternativeSelection.ticket, alternate.address, weakKey(alternate)));
    CHECK(registry.stats().pending == 1 && registry.stats().alive == 1);
    const auto keyless = engine.create(3);
    CHECK(adapter.afterInitialization(replacement.ticket, keyless.address, 0, {}).status == Status::IdentityUnknown);
    CHECK(registry.closeScope(reload));
    CHECK(registry.stats().pending == 1);
    CHECK(adapter.afterInitialization(replacement.ticket, keyless.address, weakKey(keyless), {}).status == Status::Stale);
    CHECK(registry.stats().pending == 1);
    CHECK(adapter.spawnFailed(replacement.ticket));
    CHECK(engine.cacheRemovals == 1);
}

void twoRoundReplay(const std::array<int, 6>& checkpoints) {
    FakeEngine engine;
    ActorRegistry registry(engine.hooks());
    NativeActorAdapter adapter(registry);
    struct LiveActor { Handle handle; ObjectIdentity object; };
    std::uint32_t objectIndex = 0;
    std::vector<LiveActor> batch;

    auto add = [&](Scope owner, int count) {
        for (int i = 0; i < count; ++i) {
            const auto object = engine.create(++objectIndex);
            batch.push_back({spawn(adapter, owner, object), object});
        }
    };
    auto retire = [&](int remaining) {
        for (auto i = static_cast<std::size_t>(remaining); i < batch.size(); ++i) {
            engine.rows[batch[i].object.index].state = Liveness::Gone;
        }
        CHECK(adapter.collectAfterUnload() == batch.size() - static_cast<std::size_t>(remaining));
        batch.resize(static_cast<std::size_t>(remaining));
    };

    const int firstFloor[] = {checkpoints[0], checkpoints[4]};
    const int secondFloor[] = {checkpoints[1] - checkpoints[0], checkpoints[5] - checkpoints[4]};
    const int extendedCrypt = checkpoints[2] - checkpoints[1] + checkpoints[3];
    for (Id round = 1; round <= 2; ++round) {
        const auto playerObject = engine.create(++objectIndex);
        CHECK(registry.openRound(round));
        const auto character = spawn(adapter, {round}, playerObject, player);
        const Scope ruins{round, 3 * round - 2};
        const Scope transit{round, 3 * round - 1};
        const Scope crypt{round, 3 * round};
        const Scope ruinsChunk{round, ruins.scene, round + 2, 2 * round - 1};
        const Scope cryptChunk{round, crypt.scene, round + 7, 2 * round};
        CHECK(registry.openScope(ruins));
        CHECK(registry.openScope(ruinsChunk));
        add(ruinsChunk, firstFloor[round - 1]);
        const auto late = batch.back();
        CHECK(registry.openScope(transit));
        CHECK(registry.closeScope(ruins));
        CHECK(!adapter.canRunPhase(late.handle, late.object.address, weakKey(late.object)));
        retire(10);
        CHECK(registry.stats().alive == 11);
        CHECK(registry.openScope(crypt));
        CHECK(registry.openScope(cryptChunk));
        CHECK(registry.closeScope(transit));
        add(cryptChunk, secondFloor[round - 1] + extendedCrypt);
        CHECK(registry.stats().created > 512);
        CHECK(registry.stats().overflow == 0);
        CHECK(adapter.canRunPhase(character, playerObject.address, weakKey(playerObject)));
        CHECK(registry.closeRound(round));
        CHECK(registry.stats().alive == batch.size() + 1);
        retire(0);
        CHECK(adapter.endPlay(character, playerObject.address, weakKey(playerObject)));
        CHECK(registry.stats().alive == 0);
    }
    CHECK(registry.stats().created == registry.stats().reclaimed);
    CHECK(engine.cacheRemovals == registry.stats().reclaimed);
    std::cout << "two rounds: " << registry.stats().created << " registrations, "
              << registry.stats().peak << " peak occupancy, " << registry.stats().overflow << " overflows\n";
}

int main(int argc, char** argv) {
    capacityAndWeakIdentity();
    reloadAndLateCallbacks();
    duplicateRequestsAndProvisionalIdentity();
    std::array<int, 6> sample{375, 473, 512, 50, 386, 477};
    if (argc == 7) {
        for (std::size_t i = 0; i < sample.size(); ++i) sample[i] = std::atoi(argv[i + 1]);
    } else {
        CHECK(argc == 1);
    }
    CHECK(sample[0] >= 10 && sample[4] >= 10);
    CHECK(sample[0] <= sample[1] && sample[1] <= sample[2] && sample[4] <= sample[5]);
    CHECK(sample[3] > 0 && sample[2] + sample[3] > 512 && sample[5] + sample[2] - sample[1] + sample[3] > 512);
    twoRoundReplay(sample);
    std::cout << "actor lifecycle checks passed\n";
}

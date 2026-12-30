#pragma once

#include <array>
#include <cstddef>
#include <cstdint>

namespace dnd::actors {

using Id = std::uint64_t;

struct Scope {
    Id round{};
    Id scene{};
    Id chunk{};
    Id load{};
};

constexpr bool operator==(Scope a, Scope b) noexcept {
    return a.round == b.round && a.scene == b.scene && a.chunk == b.chunk && a.load == b.load;
}

struct ObjectIdentity {
    std::uintptr_t address{};
    std::uint32_t index{};
    std::uint32_t serial{};

    constexpr explicit operator bool() const noexcept { return address && serial; }
};

constexpr bool operator==(ObjectIdentity a, ObjectIdentity b) noexcept {
    return a.address == b.address && a.index == b.index && a.serial == b.serial;
}

struct Handle {
    std::size_t slot{};
    Id generation{};

    constexpr explicit operator bool() const noexcept { return slot && generation; }
};

constexpr bool operator==(Handle a, Handle b) noexcept {
    return a.slot == b.slot && a.generation == b.generation;
}

enum class Role { Unknown, Player, Monster, Boss, FeignedDeath, Ambush, Summon, Npc, Pet, TrainingDummy };

// Attribute identifiers come from the caller's asset resolver. Zero in an
// intent means there is no exact value to compare. A known zero in a receipt
// means the caller observed that the component or action was absent.
enum Attribute { Class, Controller, Ai, Skills, Animation, Sound, AttributeCount };
struct Evidence {
    bool known{};
    Id value{};
};
using Expected = std::array<Id, AttributeCount>;
using Observed = std::array<Evidence, AttributeCount>;

struct Intent {
    Id source{};
    Role role{};
    Expected expected{};
    Id request{};  // Optional stable per-spawn identifier within the scope.
};

struct Receipt {
    Observed observed{};
    bool nativeInitCompleted{};
};

enum class Comparison { Unknown, Observed, Match, Mismatch };
constexpr Comparison compare(Id expected, Evidence actual) noexcept {
    if (!actual.known) return Comparison::Unknown;
    if (!expected) return Comparison::Observed;
    return expected == actual.value ? Comparison::Match : Comparison::Mismatch;
}

struct Record {
    Handle handle{};
    Scope scope{};
    Intent intent{};
    ObjectIdentity object{};
    Receipt receipt{};
    bool confirmed{};
    std::uintptr_t unverifiedAddress{};
};

enum class Liveness { Unknown, Alive, Gone };
enum class Status {
    Ok, Duplicate, Stale, InvalidIntent, InvalidIdentity, IdentityConflict, Capacity, GenerationExhausted,
    IdentityUnknown, IntentConflict, FactoryFailed
};
enum class Removal { None, Ended, Invalidated };
enum class EventKind { Reserved, Registered, Observed, Cancelled, Reclaimed, Rejected };

struct Stats {
    std::size_t capacity{};
    std::size_t alive{};    // Committed records, including those awaiting liveness confirmation.
    std::size_t pending{};
    std::size_t peak{};     // Committed records plus pending reservations.
    Id created{};
    Id reclaimed{};
    Id overflow{};
    Id stale{};
};

struct Event {
    EventKind kind{};
    Status status{};
    Record record{};
    Stats stats{};
    Removal removal{};
};

struct Hooks {
    void* context{};
    Liveness (*probe)(void*, ObjectIdentity) noexcept{};
    void (*removed)(void*, Handle, ObjectIdentity, Removal) noexcept{};
    void (*report)(void*, const Event&) noexcept{};
};

struct Result {
    Status status{};
    Handle handle{};
};

// Owned by the game thread. Hooks are synchronous and may not mutate this
// registry. Keep the instance across rounds so old handles never repeat.
template<std::size_t Capacity = 512, std::size_t ScopeCapacity = 128>
class ActorRegistry {
    static_assert(Capacity && ScopeCapacity, "registry capacities must be positive");

public:
    explicit ActorRegistry(Hooks hooks) noexcept : hooks_(hooks), stats_{Capacity} {}
    ActorRegistry(const ActorRegistry&) = delete;
    ActorRegistry& operator=(const ActorRegistry&) = delete;

    bool openRound(Id round) noexcept {
        if (round <= lastRound_) return false;
        closeRound(round_);
        round_ = lastRound_ = round;
        return true;
    }

    bool closeRound(Id round) noexcept {
        if (!round || round != round_) return false;
        round_ = 0;
        for (auto& scope : scopes_) scope = {};
        cancelStale();
        return true;
    }

    bool openScope(Scope scope) noexcept {
        if (!scope.round || scope.round != round_ || !scope.scene) return false;
        if (!scope.chunk) {
            if (scope.load || scope.scene <= lastScene_) return false;
        } else {
            if (scope.load <= lastLoad_ || !isOpen({scope.round, scope.scene, 0, 0})) return false;
            for (const auto& open : scopes_) {
                if (open.scene == scope.scene && open.chunk == scope.chunk) return false;
            }
        }
        for (auto& open : scopes_) {
            if (open.round) continue;
            open = scope;
            if (scope.chunk) lastLoad_ = scope.load;
            else lastScene_ = scope.scene;
            return true;
        }
        return false;
    }

    bool closeScope(Scope scope) noexcept {
        if (!scope.scene || !isOpen(scope)) return false;
        for (auto& open : scopes_) {
            if (open == scope || (!scope.chunk && open.scene == scope.scene)) open = {};
        }
        cancelStale();
        return true;
    }

    bool isOpen(Scope scope) const noexcept {
        if (!scope.round || scope.round != round_) return false;
        if (!scope.scene) return !scope.chunk && !scope.load;
        for (const auto& open : scopes_) {
            if (open == scope) return true;
        }
        return false;
    }

    Result reserve(Scope scope, const Intent& intent) noexcept {
        Record record{{}, scope, intent};
        if (!isOpen(scope)) return reject(Status::Stale, record);
        if (!intent.source || intent.role == Role::Unknown || !intent.expected[Class]) {
            return reject(Status::InvalidIntent, record);
        }
        if (intent.request) {
            for (auto& entry : slots_) {
                if (!entry.handle || !(entry.scope == scope) || entry.intent.request != intent.request) continue;
                if (!sameIntent(entry.intent, intent)) return reject(Status::IntentConflict, record);
                if (!entry.object || liveness(entry.object) != Liveness::Gone) return {Status::Duplicate, entry.handle};
                reclaim(entry, Removal::Invalidated);
                break;
            }
        }
        if (stats_.alive + stats_.pending == Capacity) sweep();
        if (stats_.alive + stats_.pending == Capacity) return reject(Status::Capacity, record);
        if (generation_ == UINT64_MAX) return reject(Status::GenerationExhausted, record);
        for (std::size_t i = 0; i < Capacity; ++i) {
            auto& entry = slots_[i];
            if (entry.handle) continue;
            record.handle = {i + 1, ++generation_};
            entry = record;
            ++stats_.pending;
            if (stats_.alive + stats_.pending > stats_.peak) stats_.peak = stats_.alive + stats_.pending;
            emit(EventKind::Reserved, Status::Ok, entry);
            return {Status::Ok, entry.handle};
        }
        return reject(Status::Capacity, record);
    }

    Result commit(Handle ticket, ObjectIdentity object, const Receipt& receipt) noexcept {
        auto* entry = find(ticket);
        if (!entry) return reject(Status::Stale, {ticket, {}, {}, object});
        if (!isOpen(entry->scope)) return reject(Status::Stale, *entry);
        if (!object.address) return reject(Status::InvalidIdentity, *entry);
        if ((entry->unverifiedAddress && entry->unverifiedAddress != object.address) ||
            (entry->object && entry->object.address != object.address)) return reject(Status::IdentityConflict, *entry);
        if (!object.serial) {
            if (!entry->object) entry->unverifiedAddress = object.address;
            emit(EventKind::Rejected, Status::IdentityUnknown, *entry);
            return {Status::IdentityUnknown, ticket};
        }
        if (entry->object && !(entry->object == object)) return reject(Status::IdentityConflict, *entry);
        const auto state = liveness(object);
        if (state == Liveness::Gone) {
            const auto result = reject(Status::InvalidIdentity, *entry);
            if (entry->object) reclaim(*entry, Removal::Invalidated);
            else if (entry->unverifiedAddress) cancel(ticket);
            return result;
        }
        for (auto& other : slots_) {
            if (&other == entry || !other.object ||
                (other.object.address != object.address && other.object.index != object.index)) continue;
            if (other.object == object && other.scope == entry->scope && sameIntent(other.intent, entry->intent)) {
                const auto handle = other.handle;
                cancel(ticket);
                if (other.confirmed && state == Liveness::Alive) updateReceipt(other, receipt, false);
                return {Status::Duplicate, handle};
            }
            if (other.object == object || liveness(other.object) != Liveness::Gone) {
                return reject(Status::IdentityConflict, *entry);
            }
            reclaim(other, Removal::Invalidated);
        }
        if (state == Liveness::Unknown) {
            entry->object = object;
            entry->unverifiedAddress = 0;
            if (!entry->confirmed) mergeReceipt(entry->receipt, receipt, false);
            emit(EventKind::Rejected, Status::IdentityUnknown, *entry);
            return {Status::IdentityUnknown, ticket};
        }
        if (entry->confirmed) {
            updateReceipt(*entry, receipt, false);
            return {Status::Duplicate, ticket};
        }
        entry->object = object;
        entry->unverifiedAddress = 0;
        mergeReceipt(entry->receipt, receipt, true);
        entry->confirmed = true;
        --stats_.pending;
        ++stats_.alive;
        ++stats_.created;
        emit(EventKind::Registered, Status::Ok, *entry);
        return {Status::Ok, ticket};
    }

    bool cancel(Handle ticket) noexcept {
        auto* entry = find(ticket);
        if (!entry || entry->object) return false;
        const auto record = *entry;
        *entry = {};
        --stats_.pending;
        emit(EventKind::Cancelled, Status::Ok, record);
        return true;
    }

    bool cancelUnclaimed(Handle ticket) noexcept {
        const auto* entry = find(ticket);
        return entry && !entry->unverifiedAddress && cancel(ticket);
    }

    Status observe(Handle handle, ObjectIdentity object, const Receipt& receipt) noexcept {
        const auto status = authorize(handle, object);
        if (status != Status::Ok) return status;
        updateReceipt(*find(handle), receipt, true);
        return Status::Ok;
    }

    // Only pass a terminal engine lifecycle notification here. A dead or
    // sleeping pawn may still be a live object and remain in the registry.
    bool end(Handle handle, ObjectIdentity object) noexcept {
        auto* entry = find(handle);
        if (!entry || !object || !(entry->object == object)) {
            reject(Status::Stale, {handle, {}, {}, object});
            return false;
        }
        reclaim(*entry, Removal::Ended);
        return true;
    }

    std::size_t sweep() noexcept {
        std::size_t removed = 0;
        for (auto& entry : slots_) {
            if (entry.object && liveness(entry.object) == Liveness::Gone) {
                reclaim(entry, Removal::Invalidated);
                ++removed;
            }
        }
        return removed;
    }

    // Copies metadata only. For work against an engine object, also require
    // its scope and weak identity to be current (or use the adapter).
    bool lookup(Handle handle, Record& record) const noexcept {
        if (const auto* entry = find(handle)) {
            record = *entry;
            return true;
        }
        return false;
    }

    Status authorize(Handle handle, ObjectIdentity object) noexcept {
        const auto* entry = find(handle);
        if (!entry || !object || !(entry->object == object)) {
            return reject(Status::Stale, {handle, {}, {}, object}).status;
        }
        if (!isOpen(entry->scope)) return reject(Status::Stale, *entry).status;
        const auto state = liveness(object);
        if (state == Liveness::Gone) return reject(Status::InvalidIdentity, *entry).status;
        if (!entry->confirmed || state == Liveness::Unknown) return reject(Status::IdentityUnknown, *entry).status;
        return Status::Ok;
    }

    Stats stats() const noexcept { return stats_; }

private:
    static bool sameIntent(const Intent& left, const Intent& right) noexcept {
        return left.source == right.source && left.role == right.role && left.expected == right.expected &&
            left.request == right.request;
    }

    static bool mergeReceipt(Receipt& stored, const Receipt& latest, bool updateKnown) noexcept {
        bool changed = latest.nativeInitCompleted && !stored.nativeInitCompleted;
        stored.nativeInitCompleted |= latest.nativeInitCompleted;
        for (std::size_t i = 0; i < AttributeCount; ++i) {
            const auto input = latest.observed[i];
            auto& saved = stored.observed[i];
            if (input.known && (!saved.known || (updateKnown && saved.value != input.value))) {
                saved = input;
                changed = true;
            }
        }
        return changed;
    }

    void updateReceipt(Record& entry, const Receipt& receipt, bool updateKnown) noexcept {
        if (mergeReceipt(entry.receipt, receipt, updateKnown)) emit(EventKind::Observed, Status::Ok, entry);
    }

    const Record* find(Handle handle) const noexcept {
        if (handle && handle.slot <= Capacity && slots_[handle.slot - 1].handle == handle) {
            return &slots_[handle.slot - 1];
        }
        return nullptr;
    }

    Record* find(Handle handle) noexcept {
        return const_cast<Record*>(static_cast<const ActorRegistry&>(*this).find(handle));
    }

    void cancelStale() noexcept {
        for (auto& entry : slots_) {
            if (entry.handle && !isOpen(entry.scope)) cancelUnclaimed(entry.handle);
        }
    }

    Liveness liveness(ObjectIdentity object) const noexcept {
        return hooks_.probe ? hooks_.probe(hooks_.context, object) : Liveness::Unknown;
    }

    Result reject(Status status, const Record& record) noexcept {
        if (status == Status::Capacity) ++stats_.overflow;
        if (status == Status::Stale) ++stats_.stale;
        emit(EventKind::Rejected, status, record);
        return {status, {}};
    }

    void emit(EventKind kind, Status status, const Record& record, Removal removal = Removal::None) const noexcept {
        if (hooks_.report) hooks_.report(hooks_.context, {kind, status, record, stats_, removal});
    }

    void reclaim(Record& entry, Removal reason) noexcept {
        const auto record = entry;
        entry = {};
        if (record.confirmed) {
            --stats_.alive;
            ++stats_.reclaimed;
        } else {
            --stats_.pending;
        }
        if (hooks_.removed) hooks_.removed(hooks_.context, record.handle, record.object, reason);
        emit(EventKind::Reclaimed, Status::Ok, record, reason);
    }

    Hooks hooks_;
    Stats stats_;
    Id round_{};
    Id lastRound_{};
    Id lastScene_{};
    Id lastLoad_{};
    Id generation_{};
    std::array<Scope, ScopeCapacity> scopes_{};
    std::array<Record, Capacity> slots_{};
};

}  // namespace dnd::actors

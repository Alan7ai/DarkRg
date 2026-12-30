#pragma once

#include <cstddef>
#include <cstdint>

namespace dnd::rglike {

struct Token {
    std::uint64_t upper;
    std::uint64_t lower;

    constexpr bool valid() const { return upper || lower; }
    constexpr bool operator==(const Token& other) const {
        return upper == other.upper && lower == other.lower;
    }
};

struct Scope {
    Token match;
    std::uint64_t generation;
    std::uint64_t pawn;

    constexpr bool valid() const { return match.valid() && generation && pawn; }
    constexpr bool operator==(const Scope& other) const {
        return match == other.match && generation == other.generation && pawn == other.pawn;
    }
};

struct Offer {
    Scope scope;
    Token stageNonce;
    std::uint64_t uid;
    std::uint8_t stage;
    std::uint8_t card;
};

struct NativeItem {
    const unsigned char* wire;
    std::size_t wireBytes;
    const char* itemId;
};

enum class GrantStatus : std::uint8_t {
    Stale, Busy, Granted, Retry, Blocked
};

enum class NativeResult : std::uint8_t {
    Added, Unchanged, Unknown
};

constexpr unsigned RewardStages = 14;
constexpr unsigned RewardOptions = 18;

// Call only on the authority game thread. The caller uses its already validated
// plan to arm each stage's reserved offers for the original pawn.
class RewardGrant {
public:
    bool begin(Scope scope) {
        if (!scope.valid() || scope_.valid()) return false;
        scope_ = scope;
        return true;
    }

    bool end(Scope scope) {
        if (busy_ || !(scope == scope_) || !scope_.valid()) return false;
        scope_ = {};
        for (auto& row : rows_) row = {};
        return true;
    }

    // The host retains these immutable bytes and the item ID until end().
    bool arm(const Offer& offer, NativeItem item) {
        if (!matches(offer) || busy_ || !item.itemId || !item.wire ||
            !item.wireBytes || item.wireBytes > 32768) return false;
        auto& stage = rows_[offer.stage - 1];
        auto& row = stage.cards[offer.card - 1];
        if (row.offer.uid) return same(row.offer, offer);
        for (const auto& room : rows_) {
            for (const auto& other : room.cards) {
                if (other.offer.uid == offer.uid) return false;
            }
        }
        row.offer = offer;
        row.item = item;
        return true;
    }

    template<class Add>
    GrantStatus claim(const Offer& offer, Add&& add) {
        if (!matches(offer)) return GrantStatus::Stale;
        auto& stage = rows_[offer.stage - 1];
        const auto& row = stage.cards[offer.card - 1];
        if (!same(row.offer, offer)) return GrantStatus::Stale;
        if (busy_) return GrantStatus::Busy;
        if (stage.settledCard) {
            return stage.settledCard == offer.card ? stage.status : GrantStatus::Blocked;
        }

        static_assert(noexcept(add(offer, row.item)), "Inventory mutation must return a result");
        busy_ = true;
        const auto result = add(offer, row.item);
        busy_ = false;
        if (result == NativeResult::Unchanged) return GrantStatus::Retry;
        stage.settledCard = offer.card;
        stage.status = result == NativeResult::Added ? GrantStatus::Granted : GrantStatus::Blocked;
        return stage.status;
    }

private:
    struct Row { Offer offer{}; NativeItem item{}; };
    struct Stage { Row cards[RewardOptions]{}; std::uint8_t settledCard{}; GrantStatus status{}; };

    bool matches(const Offer& offer) const {
        return scope_.valid() && offer.scope == scope_ && offer.stage >= 1 && offer.stage <= RewardStages &&
               offer.card >= 1 && offer.card <= RewardOptions && offer.stageNonce.valid() && offer.uid;
    }

    static bool same(const Offer& left, const Offer& right) {
        return left.scope == right.scope && left.stageNonce == right.stageNonce && left.uid == right.uid &&
               left.stage == right.stage && left.card == right.card;
    }

    Scope scope_{};
    Stage rows_[RewardStages]{};
    bool busy_{};
};

} // namespace dnd::rglike

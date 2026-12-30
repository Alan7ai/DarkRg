#pragma once

#include <string_view>
#include "RewardGrant.hpp"

namespace dnd::rglike {

using Text = std::string_view;

struct GearPlanBinding {
    Scope scope;
    Text matchKey;
    Text planDigest;
    Text deckDigest;
};

struct GearSelection {
    std::uint8_t stage;
    Token nonce;
    std::uint8_t option;
    Text itemId;
};

struct GearReceipt {
    GrantStatus status;
    unsigned requestId;

    constexpr Text result() const {
        switch (status) {
            case GrantStatus::Granted: return "granted";
            case GrantStatus::Retry: return "retry";
            case GrantStatus::Blocked: return "blocked";
            default: return {};
        }
    }
};

namespace gear_mailbox {

constexpr Text DeckMagic = "DNDRGL3745.3";
constexpr Text PlanMagic = "DND3745.RglGear.Plan.3";
constexpr unsigned DeckStageWidth = 7 + 3 * 17 + RewardOptions * 5;
constexpr unsigned DeckLength = 6 + (RewardStages + 1) * DeckStageWidth;
constexpr unsigned PlanRowCount = RewardStages * RewardOptions;
constexpr unsigned PlanLength = 6 + PlanRowCount * 6;

inline int digit(char value) {
    if (value >= '0' && value <= '9') return value - '0';
    return value >= 'a' && value <= 'f' ? value - 'a' + 10 : -1;
}

inline __attribute__((always_inline)) bool hex(Text value, std::size_t length) {
    if (value.size() != length) return false;
    for (char character : value) if (digit(character) < 0) return false;
    return true;
}

inline __attribute__((always_inline)) std::uint64_t number(Text value, std::uint64_t maximum) {
    if (value.empty() || value.front() == '0') return 0;
    std::uint64_t result = 0;
    for (char character : value) {
        if (character < '0' || character > '9') return 0;
        const auto amount = std::uint64_t(character - '0');
        if (amount > maximum || result > (maximum - amount) / 10) return 0;
        result = result * 10 + amount;
    }
    return result;
}

inline __attribute__((always_inline)) Token token(Text value) {
    if (!hex(value, 32)) return {};
    Token result{};
    auto word = &result.upper;
    for (std::size_t i = 0; i < value.size(); ++i) {
        if (i == 16) word = &result.lower;
        *word = *word * 16 + static_cast<unsigned>(digit(value[i]));
    }
    return result;
}

inline __attribute__((always_inline)) bool validItem(Text value) {
    constexpr Text prefix = "DesignDataItem:Id_Item_";
    if (value.size() <= prefix.size() || value.size() > 64 || value.substr(0, prefix.size()) != prefix) return false;
    for (const auto character : value.substr(prefix.size())) {
        if (!(character >= 'a' && character <= 'z') && !(character >= 'A' && character <= 'Z') &&
            !(character >= '0' && character <= '9') && character != '_') return false;
    }
    return true;
}

} // namespace gear_mailbox

// Bindings and selection originate on the same admitted authority pawn. The
// plan is a trusted staging input and is loaded once into this game-thread object.
class GearMailbox {
public:
    bool bind(const GearPlanBinding& expected, const Text* events, std::size_t count) {
        using namespace gear_mailbox;
        if (bound_ || !expected.scope.valid() || !events || count != PlanLength ||
            events[0] != PlanMagic || events[1] != expected.matchKey ||
            !(token(events[1]) == expected.scope.match) ||
            number(events[2], UINT64_MAX) != expected.scope.generation ||
            events[3] != expected.planDigest || !hex(events[3], 64) ||
            events[4] != expected.deckDigest || !hex(events[4], 64) ||
            number(events[5], PlanRowCount) != PlanRowCount) return false;

        for (unsigned i = 0; i < PlanRowCount; ++i) {
            const auto* input = events + 6 + i * 6;
            auto& row = rows_[i];
            const auto stage = number(input[0], RewardStages);
            const auto nonce = token(input[1]);
            const auto option = number(input[2], RewardOptions);
            const auto uid = number(input[3], INT64_MAX);
            const auto& item = input[4];
            const auto& wire = input[5];
            if (stage != i / RewardOptions + 1 || option != i % RewardOptions + 1 ||
                !nonce.valid() || uid <= INT32_MAX || !validItem(item) ||
                wire.empty() || wire.size() % 2 || wire.size() > 2 * sizeof(row.wire) || !hex(wire, wire.size())) return false;
            for (unsigned previous = 0; previous < i; ++previous) {
                const auto& other = rows_[previous];
                if (other.offer.uid == uid) return false;
                if (other.offer.stage == stage) {
                    if (!(other.offer.stageNonce == nonce) || item == other.id) return false;
                } else if (other.offer.stageNonce == nonce) return false;
            }
            row.offer = {expected.scope, nonce, uid, static_cast<std::uint8_t>(stage), static_cast<std::uint8_t>(option)};
            for (unsigned j = 0; j < item.size(); ++j) row.id[j] = item[j];
            row.id[item.size()] = '\0';
            row.wireBytes = wire.size() / 2;
            for (unsigned j = 0; j < row.wireBytes; ++j) {
                row.wire[j] = static_cast<unsigned char>(16 * digit(wire[2 * j]) + digit(wire[2 * j + 1]));
            }
        }
        if (!grant_.begin(expected.scope)) return false;
        for (const auto& row : rows_) {
            if (!grant_.arm(row.offer, {row.wire, row.wireBytes, row.id})) {
                grant_.end(expected.scope);
                return false;
            }
        }
        copy(matchKey_, expected.matchKey);
        copy(digest_, expected.planDigest);
        scope_ = expected.scope;
        bound_ = true;
        return true;
    }

    bool stop(const Scope& scope) {
        if (!bound_ || processing_ || !grant_.end(scope)) return false;
        bound_ = false;
        last_ = {};
        return true;
    }

    template<class Inspect>
    auto examine(Scope scope, GearSelection selection, Inspect&& inspect) const {
        using Return = decltype(inspect(Offer{}, NativeItem{}));
        if (!bound_ || !(scope == scope_) || selection.stage < 1 || selection.stage > RewardStages ||
            selection.option < 1 || selection.option > RewardOptions) return Return{};
        const auto& row = rows_[(selection.stage - 1) * RewardOptions + selection.option - 1];
        if (!(row.offer.stageNonce == selection.nonce) || row.offer.card != selection.option || selection.itemId != row.id) {
            return Return{};
        }
        return inspect(row.offer, NativeItem{row.wire, row.wireBytes, row.id});
    }

    template<class Add>
    GearReceipt consume(Scope scope, GearSelection authorized, const Text* events, std::size_t count, Add&& add) {
        using namespace gear_mailbox;
        if (!bound_ || !(scope == scope_) || !events || count != 9 ||
            events[0] != "DND3745.RglGear.Request.1" || events[1] != matchKey_ ||
            number(events[2], UINT64_MAX) != scope.generation || events[3] != digest_) return {};
        const auto stage = number(events[4], RewardStages);
        const auto nonce = token(events[5]);
        const auto option = number(events[6], RewardOptions);
        const auto requestId = static_cast<unsigned>(number(events[8], INT32_MAX));
        if (!stage || !option || !requestId || stage != authorized.stage || !(nonce == authorized.nonce) ||
            option != authorized.option || events[7] != authorized.itemId) return {};
        const auto& row = rows_[(stage - 1) * RewardOptions + option - 1];
        if (!(row.offer.stageNonce == nonce) || row.offer.card != option || events[7] != row.id) return {};
        if (processing_) return {GrantStatus::Busy, requestId};
        if (requestId < last_.requestId) return {};
        if (requestId == last_.requestId) return row.offer.uid == lastUid_ ? last_ : GearReceipt{};

        processing_ = true;
        const auto status = grant_.claim(row.offer, add);
        processing_ = false;
        last_ = {status, requestId};
        lastUid_ = row.offer.uid;
        return last_;
    }

private:
    struct Row {
        Offer offer{};
        std::size_t wireBytes{};
        unsigned char wire[1024]{};
        char id[65]{};
    };

    static void copy(char* target, Text value) {
        for (unsigned i = 0; i < value.size(); ++i) target[i] = value[i];
        target[value.size()] = '\0';
    }

    Scope scope_{};
    RewardGrant grant_{};
    char matchKey_[33]{};
    char digest_[65]{};
    Row rows_[gear_mailbox::PlanRowCount]{};
    GearReceipt last_{};
    std::uint64_t lastUid_{};
    bool bound_{};
    bool processing_{};
};

} // namespace dnd::rglike

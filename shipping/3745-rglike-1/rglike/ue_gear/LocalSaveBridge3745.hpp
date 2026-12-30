#pragma once

// Include after the existing TutorialInventoryCurrent3053 implementation,
// which provides the local GameThread, lease and live inventory adapters.
#include <new>
#include "GearMailbox.hpp"
#include "LocalBackpack3745.hpp"
#ifdef DND_RGL_CARRY_FRAME3745
#include "ShopInventory3745.hpp"
#endif
#include "SaveEvents.hpp"

namespace dnd::rglike::save_bridge3745 {

constexpr RoleU64 SaveReturn = 0x30a0013;
constexpr unsigned StageWidth = gear_mailbox::DeckStageWidth;
constexpr unsigned DeckSize = gear_mailbox::DeckLength;

struct SaveBuffer {
    RoleArray1020 bytes{};
    void (*release)(void*);
    ~SaveBuffer() { if (bytes.data) release(const_cast<unsigned char*>(bytes.data)); }
    SaveBuffer(const SaveBuffer&) = delete;
    SaveBuffer& operator=(const SaveBuffer&) = delete;
    explicit SaveBuffer(const NativeItemsApi1027& memory) : release(memory.free) {}
};

struct PlatformSlots {
    void* system;

    template<class Method>
    Method get(unsigned index) const {
        return reinterpret_cast<Method>((*static_cast<void***>(system))[index]);
    }

    bool load(const char16_t* slot, SaveBuffer& buffer, unsigned limit = DefaultSaveBytes) const {
        using Load = bool (*)(void*, bool, const char16_t*, int, RoleArray1020*);
        return get<Load>(6)(system, false, slot, 0, &buffer.bytes) && validBuffer(buffer.bytes, limit);
    }

    bool save(const char16_t* slot, const RoleArray1020& buffer) const {
        using Save = bool (*)(void*, bool, const char16_t*, int, const RoleArray1020*);
        return get<Save>(5)(system, false, slot, 0, &buffer);
    }

    bool definitelyMissing(const char16_t* slot) const {
        using Exists = int (*)(void*, const char16_t*, int);
        return get<Exists>(3)(system, slot, 0) == 1; // ESaveExistsResult::DoesNotExist
    }

    static bool validBuffer(const RoleArray1020& bytes, unsigned limit) {
        return bytes.data && bytes.count > 0 && static_cast<unsigned>(bytes.count) <= limit &&
               bytes.capacity >= bytes.count;
    }
};

static PlatformSlots platformSlots(RoleU64 image) {
    using GetModule = void* (*)();
    using GetSystem = void* (*)(void*);
    const auto module = reinterpret_cast<GetModule>(image + 0x306d760)();
    if (!module) return {};
    return {reinterpret_cast<GetSystem>((*static_cast<void***>(module))[8])(module)};
}

struct StageWorkspace {
    Text deck[DeckSize];
    unsigned char receipt[16384];
};

struct Workspace : StageWorkspace {
    Text gear[gear_mailbox::PlanLength];
    GearMailbox mailbox;
};

template<class State>
struct WorkspaceOwner {
    void (*release)(void*);
    State* state;
    ~WorkspaceOwner() { if (state) { state->~State(); release(state); } }
};

template<std::size_t N>
static inline __attribute__((always_inline)) bool checkTypedSlot3745(const RoleString730& slot, char (&match)[33], const char16_t (&prefix)[N]) {
    constexpr int size = N - 1;
    if (slot.count != size + 33 || slot.capacity < slot.count || !slot.data || slot.data[slot.count - 1]) return false;
    for (int i = 0; i < size; ++i) if (slot.data[i] != prefix[i]) return false;
    for (int i = 0; i < 32; ++i) {
        const auto character = slot.data[size + i];
        if (character > 127 || gear_mailbox::digit(static_cast<char>(character)) < 0) return false;
        match[i] = static_cast<char>(character);
    }
    match[32] = '\0';
    return true;
}

static bool checkSlotName(const RoleString730& slot, char (&match)[33]) {
    return checkTypedSlot3745(slot,match,u"DNDRglGearReq3745_");
}

static bool activeSource(RoleU64 image, Text matchKey, Text generation, LocalBackpackContext3745& context) {
    using namespace gear_mailbox;
    using IsGameThread = bool (*)();
    if (!*reinterpret_cast<const unsigned char*>(image + 0xe1595dc) ||
        !reinterpret_cast<IsGameThread>(image + 0x1562d30)()) return false;

    const auto route = reinterpret_cast<const TutorialSourceRoute3053*>(image + TutorialRouteRva3053);
    const auto owner = reinterpret_cast<const TutorialInputState2997*>(image + TutorialInputStateRva2997);
    const auto snapshots = reinterpret_cast<const TutorialSnapshots3031*>(image + TutorialSnapshotsRva3031);
    const auto& entry = snapshots->entry;
    const auto current = number(generation, UINT64_MAX);
    if (route->enable != 1 || route->status != 100 || !current || route->consumedGeneration != current ||
        !route->nonce || route->nonce != owner->nonce || snapshots->nonce != owner->nonce ||
        entry.status != 100 || !entry.pawn || !entry.pawnSerial || snapshots->final.status == 100) return false;
    for (unsigned i = 0; i < 16; ++i) {
        if (route->matchHash[i] != 16 * digit(matchKey[2 * i]) + digit(matchKey[2 * i + 1])) return false;
    }
    const RoleString730 selected{owner->selected.values[3], int(owner->selected.lengths[3]), 65};
    constexpr char16_t barbarian[] = u"DesignDataPlayerCharacter:Id_PlayerCharacter_Barbarian";
    constexpr int units = sizeof(barbarian) / sizeof(barbarian[0]);
    if (!RoleEqual730(selected, {reinterpret_cast<const unsigned short*>(barbarian), units, units})) return false;

    context = {image, {token(matchKey), current, RoleU64(entry.pawnSerial) << 32 | entry.pawnIndex},
               entry.pawn, entry.world, entry.pawnIndex, entry.pawnSerial};
    return activeBackpack3745(&context, context.scope) != nullptr;
}

// These leaf checks are part of the caller's validation. Inline them so the
// offline build, including the courier, fits its reserved unwind table.
static inline __attribute__((always_inline)) bool bindDeck(Workspace& state, LocalBackpackContext3745& context, const Text (&request)[9]) {
    using namespace gear_mailbox;
    const auto& deck = state.deck;
    const auto& gear = state.gear;
    if (deck[0] != DeckMagic || deck[1] != request[1] || deck[2] != request[2] ||
        deck[3] != request[3] || deck[5] != "15") return false;
    for (unsigned i = 0; i < PlanRowCount; ++i) {
        const auto stageAt = 6 + StageWidth * (i / RewardOptions);
        const auto row = gear + 6 + 6 * i;
        const auto card = number(row[2], RewardOptions);
        if (!card || row[0] != deck[stageAt + 1] || row[1] != deck[stageAt]) return false;
        const auto cardAt = stageAt + 7 + 3 * 17 + (card - 1) * 5;
        const auto kind = deck[cardAt];
        // The generic inventory transport retains stack reconciliation. The
        // v3 offer generator and its server-side verifier admit equipment only.
        if ((kind != "gear" && kind != "consumable") || deck[cardAt + 1] != row[4]) return false;
    }
    for (unsigned i = DeckSize - RewardOptions * 5; i < DeckSize; ++i) {
        if (!deck[i].empty()) return false;
    }
    return state.mailbox.bind({context.scope, deck[1], deck[3], deck[4]}, gear, PlanLength);
}

static inline __attribute__((always_inline)) void composeSlot(char16_t* output, const char16_t* prefix, const char* match, unsigned stage = 0) {
    while (*prefix) *output++ = *prefix++;
    while (*match) *output++ = static_cast<unsigned char>(*match++);
    if (stage) {
        *output++ = u'_';
        if (stage >= 10) *output++ = u'1';
        *output++ = static_cast<char16_t>(u'0' + stage % 10);
    }
    *output = 0;
}

static inline __attribute__((always_inline)) bool matchesReceipt(const Text (&receipt)[10], const Text* source, unsigned lastField) {
    if (receipt[0] != "DND3745.RglGear.Receipt.1") return false;
    for (unsigned i = 1; i <= lastField; ++i) if (receipt[i] != source[i]) return false;
    return true;
}

static void completeSavedRequest(RoleU64 image, const RoleArray1020& saved, const char (&match)[33]) {
    using namespace gear_mailbox;
    Text request[9];
    SaveEventHeader header{};
    if (!readSaveEvents(saved.data, saved.count, request, 9, &header) ||
        request[0] != "DND3745.RglGear.Request.1" || request[1] != match || !hex(request[3], 64)) return;
    const auto stage = number(request[4], RewardStages);
    const auto nonce = token(request[5]);
    const auto option = number(request[6], RewardOptions);
    const auto requestId = number(request[8], INT32_MAX);
    if (!stage || !nonce.valid() || !option || !validItem(request[7]) || !requestId) return;

    LocalBackpackContext3745 context{};
    if (!activeSource(image, request[1], request[2], context)) return;
    const auto slots = platformSlots(image);
    if (!slots.system) return;

    const auto memory = NativeItems1031(image);
    SaveBuffer deck(memory), gear(memory), journal(memory), savedAck(memory);
    if (!slots.load(u"DNDRglPlan3745", deck) || !slots.load(u"DNDRglGear3745", gear, GearPlanSaveBytes)) return;
    auto storage = memory.allocate(sizeof(Workspace), alignof(Workspace));
    if (!storage) return;
    const WorkspaceOwner<Workspace> workspace{memory.free, new (storage) Workspace};
    auto& state = *workspace.state;
    if (!readSaveEvents(deck.bytes.data, deck.bytes.count, state.deck, DeckSize) ||
        !readSaveEvents(gear.bytes.data, gear.bytes.count, state.gear, PlanLength, nullptr, GearPlanSaveBytes) ||
        !bindDeck(state, context, request)) return;

    const auto stageRows = state.gear + 6 + 6 * (stage - 1) * RewardOptions;
    const auto row = stageRows + 6 * (option - 1);
    if (row[1] != request[5] || row[2] != request[6] || row[4] != request[7]) return;
    const GearSelection selection{static_cast<std::uint8_t>(stage), nonce, static_cast<std::uint8_t>(option), request[7]};
    auto backpack = bindBackpack3745(context);
    auto examine = [&] {
        return state.mailbox.examine(context.scope, selection, [&](const Offer& offer, const NativeItem& item) {
            return backpack.readReward(offer, item);
        });
    };

    char16_t response[64], stageJournal[64];
    composeSlot(response, u"DNDRglGearAck3745_", match);
    composeSlot(stageJournal, u"DNDRglGearJ3745_", match, static_cast<unsigned>(stage));
    auto publish = [&](const char16_t* slot, Text result) {
        const auto bytes = buildGearReceipt(saved.data, saved.count, header, request, result,
                                           state.receipt, sizeof(state.receipt));
        if (!bytes) return false;
        const RoleArray1020 buffer{state.receipt, static_cast<int>(bytes), static_cast<int>(bytes)};
        return slots.save(slot, buffer);
    };
    if (slots.load(stageJournal, journal)) {
        Text previous[10];
        if (!readSaveEvents(journal.bytes.data, journal.bytes.count, previous, 10) ||
            !matchesReceipt(previous, request, 5)) {
            publish(response, "blocked");
            return;
        }
        const auto previousOption = number(previous[6], RewardOptions);
        const auto previousId = number(previous[8], INT32_MAX);
        if (!previousOption || previous[7] != stageRows[6 * (previousOption - 1) + 4] || !previousId) {
            publish(response, "blocked");
            return;
        }
        const bool sameCard = previousOption == option;
        if (requestId < previousId || (requestId == previousId && !sameCard)) return;
        auto previousResult = previous[9];
        if (previousResult == "pending" || previousResult == "blocked") {
            Text ack[10];
            if (previousResult == "pending" && slots.load(response, savedAck) &&
                readSaveEvents(savedAck.bytes.data, savedAck.bytes.count, ack, 10) &&
                matchesReceipt(ack, previous, 8) && (ack[9] == "granted" || ack[9] == "retry")) {
                previousResult = ack[9];
                // Preserve the original successful acknowledgement before replacing its slot.
                if (previousResult == "granted" && !slots.save(stageJournal, savedAck.bytes)) return;
            } else {
                const auto presence = sameCard ? examine() : ItemPresence::Unknown;
                if (presence == ItemPresence::InBackpack || presence == ItemPresence::InOtherInventory) {
                    publish(stageJournal, "granted");
                    publish(response, "granted");
                } else {
                    publish(response, "blocked");
                }
                return;
            }
        }
        if (previousResult != "retry") {
            publish(response, previousResult == "granted" && sameCard ? "granted" : "blocked");
            return;
        }
        if (requestId == previousId) {
            publish(response, "retry");
            return;
        }
    } else if (!slots.definitelyMissing(stageJournal)) {
        publish(response, "blocked");
        return;
    }

    // If the process stops between the two journal writes, the next request
    // must fail closed. The original item can already exist or have been moved.
    if (examine() != ItemPresence::Absent || !publish(stageJournal, "pending")) return;
    const auto receipt = state.mailbox.consume(context.scope, selection, request, 9, backpack);
    const auto result = receipt.result();
    if (!result.empty()) {
        publish(stageJournal, result);
        publish(response, result);
    }
}

} // namespace dnd::rglike::save_bridge3745

#ifdef DND_RGL_STAGE_BINDING_3745
#include "StageSave3745.hpp"
#include "RglShopSession3745.hpp"
#endif

// Verified 3745-only call site. The original synchronous SaveGameToSlot has
// already written its bytes; its own success result remains in BL. The engine
// still releases this exact allocation once, regardless of its slot or result.
extern "C" __attribute__((noinline)) void DndRglSavedBuffer3745(void* allocation, const unsigned char* frame,
                                                               unsigned saved, unsigned userIndex) {
    using namespace dnd::rglike::save_bridge3745;
    const auto image = reinterpret_cast<RoleU64>(__builtin_return_address(0)) - SaveReturn;
    const auto& slot = *reinterpret_cast<const RoleString730*>(frame + 0x30);
    const auto& bytes = *reinterpret_cast<const RoleArray1020*>(frame + 0x40);
    char match[33];
    if (saved == 1 && userIndex == 0 && allocation == bytes.data &&
        PlatformSlots::validBuffer(bytes, 16384)) {
        if (checkSlotName(slot, match)) completeSavedRequest(image, bytes, match);
#ifdef DND_RGL_STAGE_BINDING_3745
        else if (checkTypedSlot3745(slot,match,u"DNDRglFloorReq3745_")) acceptStage(image,bytes,match);
        else if (checkTypedSlot3745(slot,match,u"DNDRglBoothReq3745_")) acceptBooth(image,bytes,match);
#endif
    }
    reinterpret_cast<void (*)(void*)>(image + 0x1559a70)(allocation);
}

extern "C" __attribute__((naked)) void DndFixedRglRequestSave3745() {
    __asm__ volatile("leaq 8(%rsp), %rdx\n\t"
                     "movzbl %bl, %r8d\n\t"
                     "movl %edi, %r9d\n\t"
                     "jmp DndRglSavedBuffer3745");
}

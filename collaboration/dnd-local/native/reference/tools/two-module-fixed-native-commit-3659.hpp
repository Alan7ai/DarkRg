#pragma once
#include "two-module-fixed-native-slots.hpp"

using FixedRuinsConsume3659 = void (*)(void*, const NativeSlotArray595*);
using FixedRuinsExcluded3659 = SlotU8 (*)(void*);

enum class FixedRuinsCommit3659 { Rejected, Submitted };

struct FixedRuinsTicket3659 {
    void* world;
    void* gameMode;
    void* gameState;
    SlotU32 generation;
    bool removedExactStaticLayers;
    bool committed;
};

template<class T>
inline T& FixedRuinsField3659(void* object, unsigned offset) {
    return *reinterpret_cast<T*>(static_cast<unsigned char*>(object) + offset);
}

inline bool FixedRuinsEmptyArray3659(void* object, unsigned offset) {
    const auto& array = FixedRuinsField3659<NativeSlotArray595>(object, offset);
    return !array.data && !array.count && !array.capacity;
}

// Entry contract: game thread, between InitializeActorsForPlay and second
// LoadMap streaming flush, canonical live World/GM/GS checked by caller.
// Prepared assets must remain retained by their native owners through commit.
// The caller owns a monotonic, nonzero generation and proves absence of
// the removed streaming objects before setting removedExactStaticLayers.
inline FixedRuinsCommit3659 CommitFixedRuins3659(
    FixedRuinsTicket3659& ticket, NativeSlotArray595& prepared,
    FixedRuinsConsume3659 consume, FixedRuinsExcluded3659 excluded,
    bool referenceBarrierActive, SlotReference595 reference, SlotU32& rejectMask) {
    rejectMask = 0;
    void* const state = ticket.gameState;
    if (!ticket.world || !ticket.gameMode || !state || !ticket.generation ||
        !ticket.removedExactStaticLayers || ticket.committed || !consume || !excluded ||
        (referenceBarrierActive && !reference) ||
        !prepared.data || prepared.count != 2 || prepared.capacity < 2) {
        rejectMask = 1;
        return FixedRuinsCommit3659::Rejected;
    }
    const auto& bath = prepared.data[0];
    const auto& stables = prepared.data[1];
    if (!bath.module || !stables.module || bath.module == stables.module ||
        bath.x != 0 || stables.x != 1 || bath.y || stables.y ||
        bath.rotation || stables.rotation || bath.exitDisabled || stables.exitDisabled) {
        rejectMask = 2;
        return FixedRuinsCommit3659::Rejected;
    }
    const auto nativeGameType = FixedRuinsField3659<SlotU8>(state, 0x724);
    const auto dungeonState = FixedRuinsField3659<void*>(ticket.gameMode, 0x600);
    const bool wrongOwner =
        FixedRuinsField3659<void*>(ticket.world, 0x1A8) != ticket.gameMode ||
        FixedRuinsField3659<void*>(ticket.world, 0x1B0) != state ||
        FixedRuinsField3659<void*>(ticket.gameMode, 0x308) != state ||
        (dungeonState && dungeonState != state) ||
        FixedRuinsField3659<void*>(state, 0x2B0) != ticket.gameMode;
    if (wrongOwner) rejectMask |= 4;
    if (nativeGameType > 1) rejectMask |= 8;
    if (FixedRuinsField3659<SlotU8>(state, 0x991)) rejectMask |= 16;
    if (FixedRuinsField3659<SlotU32>(state, 0xB48) ||
        FixedRuinsField3659<SlotU32>(state, 0xB54)) rejectMask |= 32;
    if (FixedRuinsField3659<int>(state, 0xB60) ||
        FixedRuinsField3659<int>(state, 0xB70) ||
        FixedRuinsField3659<int>(state, 0xB80)) rejectMask |= 64;
    if (!FixedRuinsEmptyArray3659(state, 0xBB8)) rejectMask |= 128;
    // Native C90 lookup at 667A795 compares sparse Num to NumFreeIndices.
    if (FixedRuinsField3659<int>(state, 0xC98) !=
        FixedRuinsField3659<int>(state, 0xCC4)) rejectMask |= 256;
    if (excluded(state)) rejectMask |= 512;
    if (rejectMask) return FixedRuinsCommit3659::Rejected;

    if (referenceBarrierActive) {
        reference(reinterpret_cast<void*>(bath.module));
        reference(reinterpret_cast<void*>(stables.module));
    }
    // DCGameInfo native initializer 6326B6F sets ordinary GameType to 1.
    if (!nativeGameType) FixedRuinsField3659<SlotU8>(state, 0x724) = 1;
    FixedRuinsField3659<SlotU32>(state, 0x984) = 2;
    FixedRuinsField3659<SlotU32>(state, 0x988) = 1;
    FixedRuinsField3659<SlotU32>(state, 0xB48) = ticket.generation;
    FixedRuinsField3659<NativeSlotArray595>(state, 0xBB8) = prepared;
    prepared = {};
    ticket.committed = true;
    NativeSlotArray595 oldSlots{};
    consume(state, &oldSlots);
    return FixedRuinsCommit3659::Submitted;
}

// Observation after native flush. These bytes prove native publication for
// this generation only. The caller must independently census the six expected
// World-owned, loaded and visible instances and their completion callbacks.
inline bool FixedRuinsNativePublished3659(const FixedRuinsTicket3659& ticket) {
    auto* const state = ticket.gameState;
    return ticket.committed && ticket.generation &&
        FixedRuinsField3659<void*>(ticket.world, 0x1B0) == state &&
        FixedRuinsField3659<SlotU32>(state, 0xB48) == ticket.generation &&
        FixedRuinsField3659<SlotU32>(state, 0xB4C) == ticket.generation &&
        FixedRuinsField3659<SlotU8>(state, 0xB50) == 1 &&
        FixedRuinsField3659<SlotU8>(state, 0x991) == 1;
}


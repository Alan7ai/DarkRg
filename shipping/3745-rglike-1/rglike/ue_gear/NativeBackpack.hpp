#pragma once

#include <new>
#include <string_view>
#include "RewardGrant.hpp"
#include "../../../../runtime/SelectedLoadout1020.hpp"
#include "../../../../runtime/NativeItems1027.hpp"
#include "../../../../runtime/NativeItemDataV21300.hpp"

namespace dnd::rglike {

enum class ItemPresence : std::uint8_t {
    Unknown, Absent, InBackpack, InOtherInventory
};

struct NativeLootState {
    unsigned char loot;
    unsigned char tradable;
    unsigned char origin;

    static NativeLootState read(const unsigned char* data) {
        // Native ItemData fields used by the existing owning snapshot decoder.
        return {data[0x2d], data[0x1d8], data[0x138]};
    }

    bool operator==(const NativeLootState& other) const {
        return loot == other.loot && tradable == other.tradable && origin == other.origin;
    }
};

constexpr NativeLootState DungeonLoot{2, 1, 0};

namespace backpack_stack {

constexpr unsigned Capacity = 70;
constexpr unsigned Backpack = 2;

struct Template {
    std::uint64_t type;
    std::uint64_t name;
    bool valid() const { return type && name; }
    bool operator==(Template other) const { return type == other.type && name == other.name; }
};

enum class ItemAssetType { Other, DesignDataItem, ItemData };

// The input uses DesignDataItem. The native inventory export can use ItemData
// for the same named item. Keep the full FName, including its instance number.
template<class Classify>
inline bool sameRewardResource(Template expected, Template observed, Classify&& classify) {
    if (!expected.valid() || !observed.valid() || expected.name != observed.name) return false;
    if (expected.type == observed.type) return true;
    const auto before = classify(expected.type);
    const auto after = classify(observed.type);
    return (before == ItemAssetType::DesignDataItem && after == ItemAssetType::ItemData) ||
           (before == ItemAssetType::ItemData && after == ItemAssetType::DesignDataItem);
}

struct Item {
    std::uint64_t uid;
    Template resource;
    unsigned inventory;
    unsigned slot;
    unsigned count;
    unsigned fields[4];
    NativeLootState loot;
};

struct Snapshot {
    unsigned size;
    Item rows[Capacity];
};

inline bool eligible(const char* id) {
    if (!id) return false;
    const std::string_view value(id);
    constexpr std::string_view prefix = "DesignDataItem:Id_Item_";
    constexpr unsigned suffixSize = 5;
    if (value.size() <= prefix.size() + suffixSize || std::string_view(id, prefix.size()) != prefix) return false;
    const auto* suffix = id + value.size() - suffixSize;
    if (suffix[0] != '_' || suffix[1] < '2' || suffix[1] > '6' || std::string_view(suffix + 2, 3) != "001") {
        return false;
    }
    const std::string_view family(id + prefix.size(), value.size() - prefix.size() - suffixSize);
    return family == "HealingPotion" || family == "Bandage" || family == "ProtectionPotion" ||
           family == "MagicProtectionPotion";
}

inline const Item* find(const Snapshot& frame, std::uint64_t uid) {
    for (unsigned i = 0; i < frame.size; ++i) if (frame.rows[i].uid == uid) return &frame.rows[i];
    return nullptr;
}

inline bool complete(const Snapshot& frame) {
    if (frame.size > Capacity) return false;
    for (unsigned i = 0; i < frame.size; ++i) {
        const auto& row = frame.rows[i];
        const bool validSlot = row.inventory == Backpack ? row.slot < 50 :
            row.inventory == 3 && row.slot >= 1 && row.slot <= 23;
        if (!row.uid || !row.resource.valid() || !row.count || !validSlot) return false;
        if (find(frame, row.uid) != &row) return false;
    }
    return true;
}

inline bool sameItem(const Item& before, const Item& after) {
    if (!(before.resource == after.resource) || before.inventory != after.inventory || before.slot != after.slot) {
        return false;
    }
    for (unsigned i = 0; i < 4; ++i) if (before.fields[i] != after.fields[i]) return false;
    return true;
}

// The caller validates the before frame and rules out the reserved UID before
// mutation. Both frames observe the same pawn and component across the call.
template<class SameResource>
inline NativeResult settle(const Snapshot& before, const Snapshot& after, std::uint64_t reservedUid,
                           Template offered, bool added, SameResource&& sameResource) {
    if (!complete(after) || after.size < before.size || after.size > before.size + 1) return NativeResult::Unknown;
    bool grew = false;
    for (unsigned i = 0; i < before.size; ++i) {
        const auto& old = before.rows[i];
        const auto* current = find(after, old.uid);
        if (!current || !sameItem(old, *current)) return NativeResult::Unknown;
        if (current->count == old.count) {
            if (!(old.loot == current->loot)) return NativeResult::Unknown;
            continue;
        }
        if (grew || old.inventory != Backpack || !sameResource(offered, old.resource) ||
            old.count >= 3 || current->count != old.count + 1) return NativeResult::Unknown;
        grew = true;
    }
    if (after.size != before.size) {
        const auto* inserted = find(after, reservedUid);
        return !grew && inserted && inserted->inventory == Backpack && inserted->count == 1 &&
               sameResource(offered, inserted->resource)
            ? NativeResult::Added : NativeResult::Unknown;
    }
    if (grew) return NativeResult::Added;
    return added ? NativeResult::Unknown : NativeResult::Unchanged;
}

} // namespace backpack_stack

// These callbacks are bound by the owned local host, on its game thread, to
// the selected pawn. inspect examines all inventories of that exact pawn and
// validates the resource and quantity for a matching UID.
struct NativeBackpack {
    NativeItemsApi1027 accountItems;
    NativeItemDataApi1300 itemData;
    void* context;
    void* (*ownedInventory)(void* context, Scope scope) noexcept;
    ItemPresence (*inspect)(void* context, void* inventory, std::uint64_t uid, const void* expectedItemData) noexcept;
    bool (*addItemDatas)(void* inventory, unsigned char inventoryId, const RoleArray1020* items);
    bool (*capture)(void* context, void* inventory, backpack_stack::Snapshot&) noexcept = nullptr;
    bool (*sameResource)(void* context, backpack_stack::Template expected, backpack_stack::Template observed)
        noexcept = nullptr;
    mutable bool adding = false;

    ItemPresence readReward(const Offer& offer, const NativeItem& item) const noexcept {
        if (!ownedInventory || !inspect) return ItemPresence::Unknown;
        auto inventory = ownedInventory(context, offer.scope);
        RoleArray1020 converted{};
        if (!inventory || !materialize(offer, item, converted)) return ItemPresence::Unknown;
        const auto status = ownedInventory(context, offer.scope) == inventory
            ? inspect(context, inventory, offer.uid, converted.data) : ItemPresence::Unknown;
        const bool loot = NativeLootState::read(converted.data) == DungeonLoot;
        DestroyItemData1300(&converted, &itemData);
        if (status == ItemPresence::Absent && !loot) return ItemPresence::Unknown;
        // A separate item retains its reserved UID. A merge into another UID
        // still depends on the synchronous before/after inventory proof.
        return status;
    }

    NativeResult operator()(const Offer& offer, const NativeItem& item) const noexcept {
        if (!ownedInventory || !inspect || !addItemDatas || adding) return NativeResult::Unknown;
        auto inventory = ownedInventory(context, offer.scope);
        if (!inventory) return NativeResult::Unknown;
        const bool trackStack = backpack_stack::eligible(item.itemId);
        if (trackStack ? !capture : inspect(context, inventory, offer.uid, nullptr) != ItemPresence::Absent) {
            return NativeResult::Unknown;
        }

        struct Reset { bool& busy; ~Reset() { busy = false; } };
        adding = true;
        const Reset reset{adding};
        RoleArray1020 converted{};
        if (!materialize(offer, item, converted)) return NativeResult::Unknown;
        if (!(NativeLootState::read(converted.data) == DungeonLoot)) {
            DestroyItemData1300(&converted, &itemData);
            return NativeResult::Unknown;
        }

        if (trackStack) {
            const auto result = addStack(offer, inventory, converted);
            DestroyItemData1300(&converted, &itemData);
            return result;
        }

        // One item per native call. Recheck owner after conversion, immediately
        // before mutation. The native function handles occupancy and notification.
        if (ownedInventory(context, offer.scope) != inventory) {
            DestroyItemData1300(&converted, &itemData);
            return NativeResult::Unknown;
        }
        const bool added = addItemDatas(inventory, Backpack, &converted);
        const auto stored = ownedInventory(context, offer.scope) == inventory
            ? inspect(context, inventory, offer.uid, converted.data) : ItemPresence::Unknown;
        DestroyItemData1300(&converted, &itemData);

        // AddItemDatas includes downstream notifications in its return value.
        // The complete same-owner readback proves the reserved UID was inserted.
        if (stored == ItemPresence::InBackpack || stored == ItemPresence::InOtherInventory) {
            return NativeResult::Added;
        }
        if (!added && stored == ItemPresence::Absent) return NativeResult::Unchanged;
        return NativeResult::Unknown;
    }

private:
    static constexpr unsigned char Backpack = backpack_stack::Backpack;

    NativeResult addStack(const Offer& offer, void* inventory, const RoleArray1020& converted) const noexcept {
        using namespace backpack_stack;
        struct Frames { Snapshot before, after; };
        auto* storage = itemData.allocate(sizeof(Frames), alignof(Frames));
        if (!storage) return NativeResult::Unknown;
        struct Release { void (*free)(void*); void* data; ~Release() { free(data); } };
        const Release release{itemData.free, storage};
        auto& frames = *new (storage) Frames;
        const auto* words = reinterpret_cast<const RoleU64*>(converted.data);
        const Template offered{words[1], words[2]};
        auto observe = [&](Snapshot& out) {
            out.size = Capacity + 1;
            return ownedInventory(context, offer.scope) == inventory && capture(context, inventory, out) &&
                   ownedInventory(context, offer.scope) == inventory;
        };
        if (!offered.valid() || !observe(frames.before) || !complete(frames.before) || find(frames.before, offer.uid)) {
            return NativeResult::Unknown;
        }
        const bool added = addItemDatas(inventory, Backpack, &converted);
        if (!observe(frames.after)) return NativeResult::Unknown;
        auto matchesOfferedResource = [&](Template expected, Template observed) {
            return sameResource ? sameResource(context, expected, observed) : expected == observed;
        };
        return settle(frames.before, frames.after, offer.uid, offered, added, matchesOfferedResource);
    }

    bool materialize(const Offer& offer, const NativeItem& item, RoleArray1020& output) const noexcept {
        RoleArray1020 account{};
        if (!item.wire || !item.wireBytes || item.wireBytes > 32768 || !item.itemId) return false;
        const auto status = ConvertNativeItems1027(item.wire, static_cast<unsigned>(item.wireBytes),
                                                   1, &accountItems, &account);
        const auto prepared = status == NativeItemsResult1027::Converted &&
                              matchesAccountItem(account, offer.uid, item.itemId) &&
                              ConvertItemData1300(&account, Backpack, &itemData, &output) == ItemDataResult1300::Converted;
        DestroyNativeItems1027(&account, &accountItems);
        return prepared;
    }

    static bool matchesAccountItem(const RoleArray1020& account, std::uint64_t uid, const char* itemId) {
        if (account.count != 1 || !account.data) return false;
        const auto* item = account.data;
        if (*reinterpret_cast<const RoleU64*>(item) != uid ||
            *reinterpret_cast<const RoleU32*>(item + 0x18) != Backpack ||
            *reinterpret_cast<const RoleU32*>(item + 0x20) != 1) return false;
        const auto& id = *reinterpret_cast<const RoleString730*>(item + 8);
        if (!RoleText730(id)) return false;
        for (int i = 0; i < id.count - 1; ++i) {
            if (!itemId[i] || id.data[i] != static_cast<unsigned char>(itemId[i])) return false;
        }
        return !itemId[id.count - 1];
    }
};

} // namespace dnd::rglike

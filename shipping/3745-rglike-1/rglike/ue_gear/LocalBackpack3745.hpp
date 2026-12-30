#pragma once

// Include after the existing local tutorial inventory adapter in its own
// translation unit. This uses its already linked role, thread and snapshot APIs.
#include "NativeBackpack.hpp"

namespace dnd::rglike {

struct LocalBackpackContext3745 {
    RoleU64 image;
    Scope scope;
    RoleU64 pawn;
    RoleU64 world;
    unsigned pawnIndex;
    unsigned pawnSerial;
};

static void* activeBackpack3745(void* context, Scope scope) noexcept {
    const auto& binding = *static_cast<const LocalBackpackContext3745*>(context);
    const auto image = binding.image;
    const auto pawn = binding.pawn;
    const auto owner = reinterpret_cast<const TutorialInputState2997*>(image + TutorialInputStateRva2997);
    using OnGameThread = bool (*)();
    if (!(scope == binding.scope) || !binding.pawnSerial || !binding.world ||
        !*reinterpret_cast<const unsigned char*>(image + 0xe1595dc) ||
        !reinterpret_cast<OnGameThread>(image + 0x1562d30)() ||
        owner->enable != 1 || owner->status != 6 || owner->nativeSetterCompleted != 1) return nullptr;

    const auto snapshots = reinterpret_cast<const TutorialSnapshots3031*>(image + TutorialSnapshotsRva3031);
    const auto& entry = snapshots->entry;
    if (snapshots->nonce != owner->nonce || entry.status != 100 || entry.world != binding.world ||
        entry.accountSession != owner->session || entry.pawn != pawn || entry.pawnIndex != binding.pawnIndex ||
        entry.pawnSerial != binding.pawnSerial) return nullptr;

    unsigned serial = 0;
    using GetWorld = RoleU64 (*)(void*);
    if (!SnapshotLive3031(image, pawn, &serial) || serial != binding.pawnSerial ||
        *reinterpret_cast<const unsigned*>(pawn + 0xc) != binding.pawnIndex ||
        !SnapshotController3112(image, pawn) || *reinterpret_cast<const unsigned char*>(pawn + 0x168) != 3 ||
        reinterpret_cast<GetWorld>(image + 0x63e1d70)(reinterpret_cast<void*>(pawn)) != binding.world) return nullptr;

    const RoleString730 account{owner->selected.values[0], int(owner->selected.lengths[0]), 65};
    const RoleString730 character{owner->selected.values[2], int(owner->selected.lengths[2]), 65};
    if (!RoleEqual730(*reinterpret_cast<const RoleString730*>(pawn + 0x850), account) ||
        !RoleEqual730(*reinterpret_cast<const RoleString730*>(pawn + 0x938), character)) return nullptr;

    const auto component = *reinterpret_cast<const RoleU64*>(pawn + 0xae0);
    if (!SnapshotIsA3031(image, component, 0x61bd530) ||
        *reinterpret_cast<const RoleU64*>(component + 0xa8) != pawn) return nullptr;
    return reinterpret_cast<void*>(component);
}

static NativeItemDataApi1300 itemDataApi3745(RoleU64 image, const NativeItemsApi1027& accountItems) {
    return {accountItems.allocate, accountItems.free,
            reinterpret_cast<decltype(NativeItemDataApi1300::construct)>(image + 0x635a2f0),
            reinterpret_cast<decltype(NativeItemDataApi1300::convert)>(image + 0x6714df0),
            reinterpret_cast<decltype(NativeItemDataApi1300::destroy)>(image + 0x603f5a0)};
}

static backpack_stack::ItemAssetType itemAssetType3745(RoleU64 image, std::uint64_t name) {
    using backpack_stack::ItemAssetType;
    // Same FName pool contract as SkillNotifyName2073 and the existing
    // inventory export reader. Primary asset type names are unnumbered.
    const auto id = static_cast<unsigned>(name);
    const auto block = id >> 16;
    if (!id || name >> 32 || block > 8191 ||
        !*reinterpret_cast<const unsigned char*>(image + 0xe164108)) return ItemAssetType::Other;
    const auto page = *reinterpret_cast<const RoleU64*>(image + 0xe164390 + 8 * block);
    if (page < 0x10000) return ItemAssetType::Other;
    const auto offset = 2 * (id & 0xffff);
    const auto entry = page + offset;
    const auto header = *reinterpret_cast<const unsigned short*>(entry);
    auto equals = [&](std::string_view text) {
        const auto stride = (header & 1) ? 2 : 1;
        if ((header >> 6) != text.size() || stride * text.size() > 0x20000 - offset - 2) return false;
        for (unsigned i = 0; i < text.size(); ++i) {
            const auto value = (header & 1) ? reinterpret_cast<const unsigned short*>(entry + 2)[i]
                                            : reinterpret_cast<const unsigned char*>(entry + 2)[i];
            if (value != static_cast<unsigned char>(text[i])) return false;
        }
        return true;
    };
    if (equals("DesignDataItem")) return ItemAssetType::DesignDataItem;
    if (equals("ItemData")) return ItemAssetType::ItemData;
    return ItemAssetType::Other;
}

static bool sameRewardAsset3745(void* context, backpack_stack::Template expected,
                                backpack_stack::Template observed) noexcept {
    const auto image = static_cast<const LocalBackpackContext3745*>(context)->image;
    return backpack_stack::sameRewardResource(expected, observed, [&](std::uint64_t type) {
        return itemAssetType3745(image, type);
    });
}

template<class Read>
static bool readBackpack3745(void* context, void* inventory, Read&& read) noexcept {
    const auto& binding = *static_cast<const LocalBackpackContext3745*>(context);
    if (activeBackpack3745(context, binding.scope) != inventory) return false;
    const auto memory = NativeItems1031(binding.image);
    const auto itemData = itemDataApi3745(binding.image, memory);
#ifdef DND_RGL_CARRY_FRAME3745
    using InspectorFrame = RglCarrySnapshot3745;
#else
    using InspectorFrame = InventorySnapshot3031;
#endif
    auto* rows = static_cast<InspectorFrame*>(memory.allocate(sizeof(InspectorFrame), 8));
    if (!rows) return false;

    rows->itemCount = 0;
    const auto component = reinterpret_cast<RoleU64>(inventory);
    const bool complete = SnapshotInventory3031(binding.image, binding.pawn, component, 2, rows) &&
                          SnapshotInventory3031(binding.image, binding.pawn, component, 3, rows) &&
                          activeBackpack3745(context, binding.scope) == inventory;
    if (complete) read(*rows);
    for (unsigned i = 0; i < rows->itemCount; ++i) {
        itemData.destroy(rows->rows[i].data, 1);
    }
    memory.free(rows);
    return complete;
}

static ItemPresence inspectBackpack3745(void* context, void* inventory, std::uint64_t uid,
                                       const void* expectedItemData) noexcept {
    auto result = ItemPresence::Unknown;
    readBackpack3745(context, inventory, [&](const auto& frame) {
        result = ItemPresence::Absent;
        for (unsigned i = 0; i < frame.itemCount; ++i) {
            const auto& row = frame.rows[i];
            if (row.uid != uid) continue;
            result = ItemPresence::Unknown;
            const auto* expected = static_cast<const RoleU64*>(expectedItemData);
            const auto* actual = reinterpret_cast<const RoleU64*>(row.data);
            if (expected && sameRewardAsset3745(context, {expected[1], expected[2]}, {actual[1], actual[2]}) &&
                *reinterpret_cast<const RoleU32*>(row.data + 0x20) == 1) {
                result = row.inventory == 2 ? ItemPresence::InBackpack : ItemPresence::InOtherInventory;
            }
        }
    });
    return result;
}

static bool captureBackpack3745(void* context, void* inventory, backpack_stack::Snapshot& result) noexcept {
    return readBackpack3745(context, inventory, [&](const auto& frame) {
        result.size = frame.itemCount;
        if (result.size > backpack_stack::Capacity) return;
        for (unsigned i = 0; i < result.size; ++i) {
            const auto& row = frame.rows[i];
            const auto* asset = reinterpret_cast<const RoleU64*>(row.data);
            // The existing owning ItemData conversion documents these five scalar fields.
            const auto* fields = reinterpret_cast<const RoleU32*>(row.data + 0x18);
            result.rows[i] = {row.uid, {asset[1], asset[2]}, row.inventory, row.slot, fields[2],
                              {fields[0], fields[1], fields[3], fields[4]}, NativeLootState::read(row.data)};
        }
    });
}

static NativeBackpack bindBackpack3745(LocalBackpackContext3745& context) {
    const auto items = NativeItems1031(context.image);
    return {items, itemDataApi3745(context.image, items), &context, activeBackpack3745, inspectBackpack3745,
            reinterpret_cast<decltype(NativeBackpack::addItemDatas)>(context.image + 0x64aa020), captureBackpack3745,
            sameRewardAsset3745};
}

} // namespace dnd::rglike

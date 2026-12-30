#include <cassert>
#include <cstdlib>
#include <cstring>
#include <utility>

#define DND_ROLE_LINKAGE static
#include "../../../../runtime/SelectedRole730.cpp"
using RoleU64 = unsigned long long;
#include "NativeBackpack.hpp"

using namespace dnd::rglike;

namespace {
constexpr char resource[] = "DesignDataItem:Id_Item_BattleAxe_1001";
constexpr char16_t resourceWide[] = u"DesignDataItem:Id_Item_BattleAxe_1001";
constexpr char potion[] = "DesignDataItem:Id_Item_HealingPotion_2001";
constexpr char16_t potionWide[] = u"DesignDataItem:Id_Item_HealingPotion_2001";
constexpr unsigned char sample[]{0x08, 0x01};
constexpr NativeItem potionItem{sample, sizeof(sample), potion};
constexpr RoleU64 rewardUid = 3050000000;
constexpr Scope scope{{3, 7}, 2, 8};
constexpr Offer offer{scope, {6, 7}, rewardUid, 1, 2};

struct FakeBackpack {
    bool active = true;
    bool nativeResult = false;
    bool nativeStores = false;
    bool stored = false;
    backpack_stack::Template storedResource{3, 2};
    unsigned calls = 0;
    backpack_stack::Snapshot frames[2]{};
    unsigned captures = 0;
    unsigned unavailableCapture = 2;
    bool loseOwnerOnAdd = false;
    const NativeBackpack* reenter = nullptr;
};

unsigned outstanding = 0;
RoleU64 decodedUid = rewardUid;
const char16_t* decodedName = resourceWide;
int decodedNameSize = sizeof(resourceWide) / sizeof(resourceWide[0]);
NativeLootState decodedLoot = DungeonLoot;

void* allocate(RoleU64 bytes, unsigned alignment) {
    assert(alignment == 8);
    ++outstanding;
    return std::malloc(bytes);
}

void release(void* memory) {
    assert(outstanding);
    --outstanding;
    std::free(memory);
}

void constructMessage(void* buffer, void*, bool) { std::memset(buffer, 0, 32); }
void constructStream(void*, const void*, int, int) {}
void destroyMessage(void*, unsigned) {}
void constructOld(void* buffer) { std::memset(buffer, 0, 0x188); }
void constructNew(void* buffer) { std::memset(buffer, 0, 0x1f0); }
void destroyRows(void*, int) {}

bool parseOne(void* message, void*) {
    static unsigned char element = 0;
    alignas(8) static unsigned char proto[40]{};
    static void* repeated[2]{nullptr, &element};
    *reinterpret_cast<unsigned*>(proto + 0x18) = 1;
    *reinterpret_cast<void**>(proto + 0x20) = repeated;
    auto data = static_cast<unsigned char*>(message);
    *reinterpret_cast<void**>(data + 0x10) = proto;
    *reinterpret_cast<unsigned*>(data + 0x18) = 1;
    return true;
}

void* decodeItem(void*, void* output, const void*) {
    constructOld(output);
    auto item = static_cast<unsigned char*>(output);
    *reinterpret_cast<RoleU64*>(item) = decodedUid;
    *reinterpret_cast<RoleString730*>(item + 8) = {reinterpret_cast<const unsigned short*>(decodedName),
                                                    decodedNameSize, decodedNameSize};
    *reinterpret_cast<RoleU32*>(item + 0x18) = 2;
    *reinterpret_cast<RoleU32*>(item + 0x20) = 1;
    item[0x2c] = decodedLoot.loot;
    item[0x170] = decodedLoot.tradable;
    item[0x148] = decodedLoot.origin;
    return output;
}

void* convertItem(void* destination, const void* source) {
    auto item = static_cast<unsigned char*>(destination);
    const auto from = static_cast<const unsigned char*>(source);
    std::memcpy(item, from, 8);
    *reinterpret_cast<RoleU64*>(item + 8) = 1;
    *reinterpret_cast<RoleU64*>(item + 16) = 2;
    std::memcpy(item + 0x18, from + 0x18, 0x14);
    item[0x2d] = from[0x2c];
    item[0x1d8] = from[0x170];
    item[0x138] = from[0x148];
    return destination;
}

void* active(void* context, Scope expected) noexcept {
    return expected == scope && static_cast<FakeBackpack*>(context)->active ? context : nullptr;
}

bool sameResource(void*, backpack_stack::Template expected, backpack_stack::Template observed) noexcept {
    using backpack_stack::ItemAssetType;
    return backpack_stack::sameRewardResource(expected, observed, [](std::uint64_t type) {
        if (type == 1) return ItemAssetType::DesignDataItem;
        if (type == 3) return ItemAssetType::ItemData;
        return ItemAssetType::Other;
    });
}

ItemPresence examine(void* context, void* component, std::uint64_t uid, const void* expected) noexcept {
    assert(context == component && uid == rewardUid);
    const auto& bag = *static_cast<FakeBackpack*>(context);
    if (!bag.stored) return ItemPresence::Absent;
    if (!expected) return ItemPresence::Unknown;
    const auto words = static_cast<const RoleU64*>(expected);
    assert(words[0] == rewardUid && words[1] == 1 && words[2] == 2);
    return sameResource(context, {words[1], words[2]}, bag.storedResource)
        ? ItemPresence::InBackpack : ItemPresence::Unknown;
}

bool add(void* component, unsigned char inventory, const RoleArray1020* items) {
    auto& bag = *static_cast<FakeBackpack*>(component);
    ++bag.calls;
    assert(inventory == 2 && items->count == 1 && *reinterpret_cast<const RoleU64*>(items->data) == rewardUid);
    assert(NativeLootState::read(items->data) == DungeonLoot);
    bag.stored = bag.nativeStores;
    if (bag.loseOwnerOnAdd) bag.active = false;
    if (bag.reenter) assert((*bag.reenter)(offer, potionItem) == NativeResult::Unknown);
    return bag.nativeResult;
}

bool capture(void* context, void* component, backpack_stack::Snapshot& state) noexcept {
    auto& bag = *static_cast<FakeBackpack*>(context);
    assert(context == component && bag.captures < 2);
    const auto step = bag.captures++;
    if (step == bag.unavailableCapture) return false;
    state = bag.frames[step];
    return true;
}

NativeBackpack adapter(FakeBackpack& bag) {
    return {{constructMessage, constructStream, parseOne, destroyMessage, allocate, release, constructOld,
             decodeItem, destroyRows}, {allocate, release, constructNew, convertItem, destroyRows},
            &bag, active, examine, add, capture, sameResource};
}

void verifyStacking() {
    using namespace backpack_stack;
    assert(eligible(potion));
    assert(eligible("DesignDataItem:Id_Item_Bandage_3001"));
    assert(eligible("DesignDataItem:Id_Item_ProtectionPotion_4001"));
    assert(eligible("DesignDataItem:Id_Item_MagicProtectionPotion_6001"));
    assert(!eligible("DesignDataItem:Id_Item_HealingPotion_1001"));
    assert(!eligible("DesignDataItem:Id_Item_Bandage_7001"));
    assert(!eligible("DesignDataItem:Id_Item_Bandage_6002"));
    assert(!eligible("DesignDataItem:Id_Item_HealingPotion_Fake_5001"));
    assert(!eligible("DesignDataItem:Id_Item_SurgicalKit_2001"));

    decodedName = potionWide;
    decodedNameSize = sizeof(potionWide) / sizeof(potionWide[0]);
    FakeBackpack bag;
    const auto native = adapter(bag);
    const Item existing{42, {3, 2}, 2, 4, 2, {2, 4, 0, 0}, DungeonLoot};
    const Item other{43, {3, 3}, 2, 8, 1, {2, 8, 0, 0}, DungeonLoot};
    const Item incoming{rewardUid, {3, 2}, 2, 7, 1, {2, 7, 0, 0}, DungeonLoot};
    const Snapshot initial{2, {existing, other}};
    auto run = [&](const Snapshot& before, const Snapshot& after, bool nativeResult, NativeResult expected,
                   unsigned failedCapture = 2, unsigned expectedAdds = 1) {
        bag = {};
        bag.nativeResult = nativeResult;
        bag.unavailableCapture = failedCapture;
        bag.frames[0] = before;
        bag.frames[1] = after;
        bag.reenter = &native;
        assert(native(offer, potionItem) == expected && bag.calls == expectedAdds && outstanding == 0);
        assert(bag.captures == (expectedAdds ? 2u : 1u));
    };

    auto merged = initial;
    ++merged.rows[0].count;
    std::swap(merged.rows[0], merged.rows[1]);
    run(initial, merged, true, NativeResult::Added);
    run(initial, merged, false, NativeResult::Added);
    run(initial, initial, false, NativeResult::Unchanged);
    run(initial, initial, true, NativeResult::Unknown);
    run(initial, merged, true, NativeResult::Unknown, 0, 0);
    run(initial, merged, true, NativeResult::Unknown, 1);

    auto inserted = initial;
    inserted.rows[inserted.size++] = incoming;
    run(initial, inserted, true, NativeResult::Added);
    run(initial, inserted, false, NativeResult::Added);
    run(inserted, inserted, true, NativeResult::Unknown, 2, 0);
    inserted.rows[2].count = 2;
    run(initial, inserted, true, NativeResult::Unknown);
    inserted.rows[2] = incoming;
    inserted.rows[0].count = 3;
    run(initial, inserted, true, NativeResult::Unknown);

    auto changed = initial;
    ++changed.rows[1].count; // Different quality/template.
    run(initial, changed, true, NativeResult::Unknown);
    ++changed.rows[0].count;
    run(initial, changed, true, NativeResult::Unknown);
    auto twoStacks = initial;
    twoStacks.rows[1].resource = existing.resource;
    changed = twoStacks;
    ++changed.rows[0].count;
    ++changed.rows[1].count;
    run(twoStacks, changed, true, NativeResult::Unknown);
    changed = merged;
    changed.rows[0].slot = 9;
    run(initial, changed, true, NativeResult::Unknown);
    changed = merged;
    changed.rows[0].fields[3] = 1;
    run(initial, changed, true, NativeResult::Unknown);
    auto nonLoot = initial;
    nonLoot.rows[0].loot = {};
    changed = nonLoot;
    ++changed.rows[0].count;
    run(nonLoot, changed, true, NativeResult::Added);
    changed.rows[0].loot = DungeonLoot;
    run(nonLoot, changed, true, NativeResult::Added);
    changed.rows[1].loot = {};
    run(nonLoot, changed, true, NativeResult::Unknown);
    changed = merged;
    changed.rows[1].count = 4;
    run(initial, changed, true, NativeResult::Unknown);
    changed = merged;
    changed.rows[1].uid = other.uid;
    run(initial, changed, true, NativeResult::Unknown);
    changed = initial;
    changed.size = Capacity + 1;
    run(changed, merged, true, NativeResult::Unknown, 2, 0);
    run(initial, changed, true, NativeResult::Unknown);
    Snapshot empty{};
    Snapshot single{1, {incoming}};
    run(empty, single, true, NativeResult::Added);
    single.rows[0].uid = other.uid;
    run(empty, single, true, NativeResult::Unknown);
    auto worn = initial;
    worn.rows[0].inventory = 3;
    auto changedWorn = worn;
    ++changedWorn.rows[0].count;
    run(worn, changedWorn, true, NativeResult::Unknown);

    bag = {};
    bag.nativeResult = true;
    bag.frames[0] = initial;
    bag.frames[1] = merged;
    bag.loseOwnerOnAdd = true;
    assert(native(offer, potionItem) == NativeResult::Unknown && bag.calls == 1 && bag.captures == 1 && outstanding == 0);
    bag.active = true;
    bag.stored = true;
    assert(native.readReward(offer, potionItem) == ItemPresence::InBackpack && outstanding == 0);
}
} // namespace

int main() {
    FakeBackpack bag;
    const auto native = adapter(bag);
    const NativeItem item{sample, sizeof(sample), resource};
    assert(native(offer, item) == NativeResult::Unchanged && bag.calls == 1 && outstanding == 0);
    bag.nativeResult = true;
    assert(native(offer, item) == NativeResult::Unknown && bag.calls == 2 && outstanding == 0);
    bag.nativeStores = true;
    assert(native(offer, item) == NativeResult::Added && bag.calls == 3 && outstanding == 0);
    assert(native.readReward(offer, item) == ItemPresence::InBackpack && bag.calls == 3 && outstanding == 0);
    bag.storedResource = {4, 2};
    assert(native.readReward(offer, item) == ItemPresence::Unknown);
    bag.storedResource = {3, (1ull << 32) | 2};
    assert(native.readReward(offer, item) == ItemPresence::Unknown);
    bag.storedResource = {3, 2};
    decodedLoot = {};
    assert(native.readReward(offer, item) == ItemPresence::InBackpack && outstanding == 0);
    bag.stored = false;
    assert(native.readReward(offer, item) == ItemPresence::Unknown);
    assert(native(offer, item) == NativeResult::Unknown && bag.calls == 3 && outstanding == 0);
    decodedLoot = DungeonLoot;
    bag.stored = true;
    assert(native(offer, item) == NativeResult::Unknown && bag.calls == 3);
    bag.stored = false;
    bag.nativeResult = false;
    assert(native(offer, item) == NativeResult::Added && bag.calls == 4 && outstanding == 0);
    bag.stored = false;
    decodedUid += 1;
    assert(native(offer, item) == NativeResult::Unknown && bag.calls == 4 && outstanding == 0);
    decodedUid = rewardUid;
    bag.active = false;
    assert(native(offer, item) == NativeResult::Unknown && bag.calls == 4 && outstanding == 0);
    assert(bag.captures == 0);
    verifyStacking();
}

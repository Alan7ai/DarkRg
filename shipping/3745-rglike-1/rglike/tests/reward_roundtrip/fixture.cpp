#include <algorithm>
#include <cassert>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <iterator>
#include <map>
#include <new>
#include <string>
#include <utility>
#include <vector>

#define DND_ROLE_LINKAGE static
#include "SelectedRole730.cpp"
using RoleU64 = unsigned long long;
#include "NativeBackpack.hpp"
#include "GearMailbox.hpp"
#include "SaveEvents.hpp"

namespace dnd::rglike::save_bridge3745 {
namespace {

using Bytes = std::vector<unsigned char>;
constexpr char16_t DeckSlot[] = u"DNDRglPlan3745";
constexpr char16_t GearSlot[] = u"DNDRglGear3745";
constexpr char16_t AckPrefix[] = u"DNDRglGearAck3745_";
constexpr char16_t FloorPrefix[] = u"DNDRglFloorAck3745_";
constexpr char16_t JournalPrefix[] = u"DNDRglGearJ3745_";

struct WireItem {
    RoleU64 uid;
    std::vector<unsigned short> itemId;
    RoleU64 itemToken;
    unsigned inventory;
    unsigned count;
    NativeLootState loot;
};

enum class Outcome { Insert, Full, Partial, Merge, MergeReject, BadMerge, NoBeforeFrame, NoAfterFrame };

struct Game {
    std::map<std::u16string, Bytes> slots;
    std::map<Bytes, WireItem> wireItems;
    std::map<RoleU64, backpack_stack::Item> inventory;
    std::map<std::string, RoleU64> itemTokens;
    std::vector<RoleU64> notifications;
    Scope active;
    std::string match;
    Outcome outcome{};
    unsigned adds = 0;
    unsigned nextSlot = 0;
    unsigned nextEquipmentSlot = 1;
    unsigned addsAtRequest = 0;
    std::size_t allocations = 0;
};

Game game{};

struct PlatformSlots {
    Game* system;

    template<class SaveBuffer>
    bool load(const char16_t* name, SaveBuffer& buffer, unsigned limit = DefaultSaveBytes) const {
        const auto slot = system->slots.find(name);
        if (slot == system->slots.end()) return false;
        const auto size = slot->second.size();
        if (!size || size > limit) return false;
        auto* bytes = static_cast<unsigned char*>(allocate(size, 8));
        std::memcpy(bytes, slot->second.data(), size);
        buffer.bytes = {bytes, static_cast<int>(size), static_cast<int>(size)};
        return true;
    }

    bool save(const char16_t* name, const RoleArray1020& buffer) const {
        assert(buffer.data && buffer.count > 0 && buffer.capacity >= buffer.count);
        auto& bytes = system->slots[name];
        bytes.assign(buffer.data, buffer.data + buffer.count);
        if (std::u16string_view(name).substr(0, std::size(AckPrefix) - 1) == AckPrefix ||
            std::u16string_view(name).substr(0, std::size(FloorPrefix) - 1) == FloorPrefix) {
            writtenAck = bytes;
            ++ackWrites;
        }
        return true;
    }

    bool definitelyMissing(const char16_t* name) const {
        return system->slots.find(name) == system->slots.end();
    }

    static void* allocate(RoleU64 bytes, unsigned alignment) {
        assert(alignment <= alignof(std::max_align_t));
        auto* result = std::malloc(bytes);
        assert(result);
        ++game.allocations;
        return result;
    }

    static void free(void* memory) {
        assert(game.allocations);
        --game.allocations;
        std::free(memory);
    }

    static inline Bytes writtenAck;
    static inline unsigned ackWrites{};
};

PlatformSlots platformSlots(RoleU64) { return {&game}; }

struct LocalBackpackContext3745 { Scope scope; };

bool activeSource(RoleU64, Text matchKey, Text generation, LocalBackpackContext3745& context) {
    if (!game.active.valid() || matchKey != game.match ||
        gear_mailbox::number(generation, UINT64_MAX) != game.active.generation) return false;
    context.scope = game.active;
    return true;
}

void constructMessage(void* storage, void*, bool) { std::memset(storage, 0, 32); }
void destroyMessage(void*, unsigned) {}
void constructOld(void* storage) { std::memset(storage, 0, 0x188); }
void constructNew(void* storage) { std::memset(storage, 0, 0x1f0); }
void destroyRows(void*, int) {}

struct WireStream { const unsigned char* bytes; int count; };

void constructStream(void* storage, const void* bytes, int count, int) {
    new (storage) WireStream{static_cast<const unsigned char*>(bytes), count};
}

bool parseOne(void* message, void* stream) {
    const auto& input = *static_cast<WireStream*>(stream);
    const auto found = game.wireItems.find(Bytes(input.bytes, input.bytes + input.count));
    if (found == game.wireItems.end()) return false;

    // Same one-item callback seam as ue_gear/test_backpack.cpp. The real
    // descriptor codec decoded these exact wire bytes in the Node driver.
    alignas(8) static unsigned char proto[40]{};
    static const void* repeated[2]{};
    repeated[1] = &found->second;
    *reinterpret_cast<int*>(proto + 0x18) = 1;
    *reinterpret_cast<const void**>(proto + 0x20) = repeated;
    auto* storage = static_cast<unsigned char*>(message);
    *reinterpret_cast<void**>(storage + 0x10) = proto;
    *reinterpret_cast<unsigned*>(storage + 0x18) = 1;
    return true;
}

void* decodeItem(void*, void* output, const void* element) {
    const auto& decoded = *static_cast<const WireItem*>(element);
    auto* bytes = static_cast<unsigned char*>(output);
    constructOld(bytes);
    *reinterpret_cast<RoleU64*>(bytes) = decoded.uid;
    const auto count = static_cast<int>(decoded.itemId.size());
    *reinterpret_cast<RoleString730*>(bytes + 8) = {decoded.itemId.data(), count, count};
    *reinterpret_cast<RoleU32*>(bytes + 0x18) = decoded.inventory;
    *reinterpret_cast<RoleU32*>(bytes + 0x20) = decoded.count;
    bytes[0x2c] = decoded.loot.loot;
    bytes[0x170] = decoded.loot.tradable;
    bytes[0x148] = decoded.loot.origin;
    return output;
}

void* convertItem(void* destination, const void* source) {
    auto* bytes = static_cast<unsigned char*>(destination);
    const auto* old = static_cast<const unsigned char*>(source);
    const auto& id = *reinterpret_cast<const RoleString730*>(old + 8);
    const std::string item(id.data, id.data + id.count - 1);
    std::memcpy(bytes, old, 8);
    *reinterpret_cast<RoleU64*>(bytes + 8) = 1;
    *reinterpret_cast<RoleU64*>(bytes + 16) = game.itemTokens.at(item);
    std::memcpy(bytes + 0x18, old + 0x18, 0x14);
    bytes[0x2d] = old[0x2c];
    bytes[0x1d8] = old[0x170];
    bytes[0x138] = old[0x148];
    return destination;
}

void* ownedInventory(void*, Scope scope) noexcept {
    return game.active == scope ? &game : nullptr;
}

ItemPresence inspect(void*, void* inventory, std::uint64_t uid, const void* expected) noexcept {
    assert(inventory == &game);
    const auto found = game.inventory.find(uid);
    if (found == game.inventory.end()) return ItemPresence::Absent;
    if (game.outcome == Outcome::Partial && game.adds != game.addsAtRequest) return ItemPresence::Unknown;
    if (!expected) return ItemPresence::Unknown;
    const auto* bytes = static_cast<const unsigned char*>(expected);
    if (found->second.resource.name != *reinterpret_cast<const RoleU64*>(bytes + 16) ||
        found->second.count != *reinterpret_cast<const RoleU32*>(bytes + 0x20)) return ItemPresence::Unknown;
    return found->second.inventory == 2 ? ItemPresence::InBackpack : ItemPresence::InOtherInventory;
}

RoleU64 itemToken(const std::string& itemId) {
    return game.itemTokens.try_emplace(itemId, game.itemTokens.size() + 1).first->second;
}

void store(RoleU64 uid, backpack_stack::Template resource, unsigned inventory, unsigned count, NativeLootState loot = {}) {
    const auto slot = inventory == 2 ? game.nextSlot++ : game.nextEquipmentSlot++;
    const backpack_stack::Item row{uid, resource, inventory, slot, count, {inventory, slot, 0, 0}, loot};
    const auto [_, inserted] = game.inventory.emplace(uid, row);
    assert(inserted);
}

bool capture(void*, void* inventory, backpack_stack::Snapshot& frame) noexcept {
    assert(inventory == &game);
    if ((game.outcome == Outcome::NoBeforeFrame && game.adds == game.addsAtRequest) ||
        (game.outcome == Outcome::NoAfterFrame && game.adds != game.addsAtRequest)) return false;
    if (game.inventory.size() > backpack_stack::Capacity) return false;
    frame.size = 0;
    for (const auto& [_, item] : game.inventory) frame.rows[frame.size++] = item;
    return true;
}

bool addItems(void* inventory, unsigned char id, const RoleArray1020* items) {
    assert(inventory == &game && id == 2 && items->count == 1);
    ++game.adds;
    if (game.outcome == Outcome::Full) return false;

    const auto* bytes = items->data;
    const auto uid = *reinterpret_cast<const RoleU64*>(bytes);
    const backpack_stack::Template resource{*reinterpret_cast<const RoleU64*>(bytes + 8),
                                             *reinterpret_cast<const RoleU64*>(bytes + 16)};
    assert(*reinterpret_cast<const RoleU32*>(bytes + 0x20) == 1);
    if (game.outcome == Outcome::Merge || game.outcome == Outcome::MergeReject || game.outcome == Outcome::BadMerge) {
        for (auto& [storedUid, item] : game.inventory) {
            if (item.inventory != id || !(item.resource == resource) || item.count >= 3) continue;
            item.count += game.outcome == Outcome::BadMerge ? 2 : 1;
            game.notifications.push_back(storedUid);
            return game.outcome != Outcome::MergeReject;
        }
        return false;
    }
    store(uid, resource, game.outcome == Outcome::Partial ? 3u : 2u, 1, NativeLootState::read(bytes));
    game.notifications.push_back(uid);
    return game.outcome != Outcome::Partial;
}

NativeItemsApi1027 NativeItems1031(RoleU64) {
    return {constructMessage, constructStream, parseOne, destroyMessage, PlatformSlots::allocate,
            PlatformSlots::free, constructOld, decodeItem, destroyRows};
}

NativeBackpack bindBackpack3745(LocalBackpackContext3745&) {
    return {NativeItems1031(0), {PlatformSlots::allocate, PlatformSlots::free, constructNew, convertItem, destroyRows},
            nullptr, ownedInventory, inspect, addItems, capture};
}

} // namespace

// The Node driver copies only source ranges independent of engine addresses.
#include "bridge_body.inc"
} // namespace dnd::rglike::save_bridge3745

// Use the real admission, receipt and grade update code with a local layout.
// No game process, player-owned files, or address-specific adapters are used.
namespace dnd_round3701 {
struct TestLayout {
    unsigned char gradeSealDigest[32]{};
    unsigned inCrypt{}, inInferno{};
};
static TestLayout live{};
static TestLayout& LayoutState(RoleU64) { return live; }
}
static bool boundToRun;
static bool RglCarryBound3745(RoleU64) { return boundToRun; }
#include "StageSave3745.hpp"

namespace dnd::rglike::save_bridge3745 {
namespace {

Bytes decodeHex(const std::string& text) {
    if (text == "-") return {};
    assert(text.size() % 2 == 0);
    Bytes result;
    for (std::size_t index = 0; index < text.size(); index += 2) {
        const auto high = gear_mailbox::digit(text[index]);
        const auto low = gear_mailbox::digit(text[index + 1]);
        assert(high >= 0 && low >= 0);
        result.push_back(static_cast<unsigned char>(16 * high + low));
    }
    return result;
}

std::string encodeHex(const Bytes& bytes) {
    if (bytes.empty()) return "-";
    constexpr char hex[] = "0123456789abcdef";
    std::string result;
    for (unsigned char byte : bytes) {
        result += hex[byte >> 4];
        result += hex[byte & 15];
    }
    return result;
}

void resetRuntime() {
    game.inventory.clear();
    game.notifications.clear();
    game.adds = 0;
    game.nextSlot = 0;
    game.nextEquipmentSlot = 1;
    dnd_round3701::live = {};
    boundToRun = false;
}

void runCommand(const std::string& command) {
    if (command == "clear") {
        game.slots.clear();
    } else if (command == "restart") {
        for (auto slot = game.slots.begin(); slot != game.slots.end();) {
            if (slot->first == DeckSlot || slot->first == GearSlot) ++slot;
            else slot = game.slots.erase(slot);
        }
        resetRuntime();
    } else if (command == "run") {
        std::uint64_t generation, pawn;
        std::string deck, gear;
        std::cin >> game.match >> generation >> pawn >> deck >> gear;
        game.active = {gear_mailbox::token(game.match), generation, pawn};
        game.slots[DeckSlot] = decodeHex(deck);
        game.slots[GearSlot] = decodeHex(gear);
        game.itemTokens.clear();
        game.wireItems.clear();
        resetRuntime();
    } else if (command == "wire") {
        std::string wire, itemId;
        WireItem item{};
        unsigned loot, tradable, origin;
        std::cin >> wire >> item.uid >> itemId >> item.inventory >> item.count >> loot >> tradable >> origin;
        item.loot = {static_cast<unsigned char>(loot), static_cast<unsigned char>(tradable),
                     static_cast<unsigned char>(origin)};
        item.itemToken = itemToken(itemId);
        item.itemId.assign(itemId.begin(), itemId.end());
        item.itemId.push_back(0);
        game.wireItems.emplace(decodeHex(wire), std::move(item));
    } else if (command == "slot") {
        std::string match, hex;
        unsigned stage;
        std::cin >> match >> stage >> hex;
        char16_t name[64];
        composeSlot(name, stage ? JournalPrefix : AckPrefix, match.c_str(), stage);
        game.slots[name] = decodeHex(hex);
    } else if (command == "stock") {
        RoleU64 uid;
        std::string itemId;
        unsigned count;
        std::cin >> uid >> itemId >> count;
        store(uid, {1, itemToken(itemId)}, 2, count);
    } else if (command == "equip") {
        RoleU64 uid;
        std::cin >> uid;
        auto& row = game.inventory.at(uid);
        row.fields[0] = row.inventory = 3;
        row.fields[1] = row.slot = game.nextEquipmentSlot++;
    } else if (command == "floor") {
        std::string match, hex;
        std::cin >> match >> boundToRun >> hex;
        const auto bytes = decodeHex(hex);
        const auto count = static_cast<int>(bytes.size());
        const auto adds = game.adds;
        const auto events = game.notifications.size();
        const auto items = game.inventory.size();
        PlatformSlots::writtenAck.clear();
        PlatformSlots::ackWrites = 0;
        const std::string key = "DNDRglFloorReq3745_" + match;
        std::vector<unsigned short> slot(key.begin(), key.end());
        slot.push_back(0);
        const auto length = static_cast<int>(slot.size());
        char checked[33];
        if (count > 0 && count <= 16384 &&
            checkTypedSlot3745({slot.data(), length, length}, checked, u"DNDRglFloorReq3745_")) {
            acceptStage(0, {bytes.data(), count, count}, checked);
        }
        assert(game.allocations == 0 && game.adds == adds && game.notifications.size() == events &&
               game.inventory.size() == items);
        const auto& layout = dnd_round3701::live;
        std::cout << "floor " << encodeHex(PlatformSlots::writtenAck) << ' ' << PlatformSlots::ackWrites << ' '
                  << static_cast<unsigned>(layout.gradeSealDigest[0]) << ' '
                  << static_cast<unsigned>(layout.gradeSealDigest[1]) << ' '
                  << layout.inCrypt << ' ' << layout.inInferno << '\n';
    } else if (command == "save") {
        std::string match, hex;
        unsigned outcome;
        std::cin >> match >> outcome >> hex;
        game.outcome = static_cast<Outcome>(outcome);
        game.addsAtRequest = game.adds;
        const auto bytes = decodeHex(hex);
        const auto count = static_cast<int>(bytes.size());
        const auto adds = game.adds;
        const auto events = game.notifications.size();
        PlatformSlots::writtenAck.clear();
        PlatformSlots::ackWrites = 0;

        std::vector<unsigned short> slot;
        const std::string slotName = "DNDRglGearReq3745_" + match;
        slot.assign(slotName.begin(), slotName.end());
        slot.push_back(0);
        const auto length = static_cast<int>(slot.size());
        char checkedMatch[33];
        if (count > 0 && count <= 16384 && checkSlotName({slot.data(), length, length}, checkedMatch)) {
            completeSavedRequest(0, {bytes.data(), count, count}, checkedMatch);
        }
        assert(!game.allocations && game.notifications.size() - events <= 1 && game.adds - adds <= 1);
        std::cout << "save " << encodeHex(PlatformSlots::writtenAck) << ' ' << PlatformSlots::ackWrites << ' '
                  << game.adds - adds << ' ' << (game.notifications.size() == events ? 0 : game.notifications.back()) << '\n';
    } else if (command == "dump") {
        std::cout << "dump " << game.inventory.size();
        for (const auto& [uid, item] : game.inventory) std::cout << ' ' << uid << ':' << item.inventory << ':' << item.count;
        std::cout << '\n';
    } else if (command == "inventory") {
        std::cout << "inventory " << game.inventory.size();
        for (const auto& [uid, item] : game.inventory) {
            const auto token = item.resource.name;
            const auto name = std::find_if(game.itemTokens.begin(), game.itemTokens.end(),
                [token](const auto& entry) { return entry.second == token; });
            assert(name != game.itemTokens.end());
            std::cout << ' ' << uid << ',' << name->first << ',' << item.count << ',' << item.inventory << ',' << item.slot;
        }
        std::cout << '\n';
    } else if (command == "sync") {
        std::cout << "ready\n";
    } else {
        std::abort();
    }
    assert(!std::cin.fail());
}

} // namespace
} // namespace dnd::rglike::save_bridge3745

int main() {
    std::string command;
    while (std::cin >> command) {
        dnd::rglike::save_bridge3745::runCommand(command);
        std::cout.flush();
    }
    return std::cin.eof() ? 0 : 1;
}

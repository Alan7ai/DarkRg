// Compile separately so the tests exercise the actual constexpr decoder and
// selector without linking either a test executable or a game host.
#include "DungeonRuins3744.cpp"

namespace dnd::ruins3744 {
namespace {

constexpr RoundKey FirstKey{15, 1, 0x0123456789abcdef, 0xfedcba9876543210};
constexpr RoundKey SecondKey{15, 2, 0xaabbccaabbccaabb, 0x1122331122331122};
constexpr unsigned TowerBridge = 20;

struct WireLayout {
    std::uint8_t bytes[LayoutBytes]{};

    constexpr void write(std::size_t offset, std::uint64_t value, unsigned count) {
        for (unsigned i = 0; i < count; ++i) bytes[offset + i] = static_cast<std::uint8_t>(value >> (i * 8));
    }
};

constexpr void appendRoom(WireLayout& wire, unsigned index, unsigned module, unsigned cell, unsigned rotation,
                          PortalColor color) {
    const auto row = RowOffset + RowBytes * index;
    wire.write(row, module, 1);
    wire.write(row + 1, cell % GridWidth, 1);
    wire.write(row + 2, cell / GridWidth, 1);
    wire.write(row + 3, rotation, 1);
    wire.write(row + 5, static_cast<unsigned>(color), 1);
    for (unsigned actor = 1; actor < 65536; ++actor) {
        for (unsigned layer = 0; layer < 2; ++layer) {
            if (!validPortalNumber(module, layer, actor)) continue;
            wire.write(row + 4, layer, 1);
            wire.write(row + 6, actor, 2);
            return;
        }
    }
}

constexpr WireLayout fixture(const RoundKey& key, bool largeRoom, bool redFirst = false) {
    WireLayout wire;
    wire.write(0, LayoutMagic, 8);
    wire.write(8, key.nonce, 8);
    wire.write(16, key.generation, 8);
    wire.write(24, key.matchLow, 8);
    wire.write(32, key.matchHigh, 8);
    wire.write(40, 0xfedcba9876543210, 8);
    wire.write(48, largeRoom ? 24 : 25, 4);
    unsigned index = 0, module = 0;
    if (largeRoom) {
        appendRoom(wire, index++, TowerBridge, 0, 1, redFirst ? PortalColor::Red : PortalColor::Blue);
    }
    for (unsigned cell = largeRoom ? 2 : 0; cell < ModuleLimit; ++cell) {
        if (module == TowerBridge) ++module;
        const auto color = ((index & 1u) != redFirst) ? PortalColor::Red : PortalColor::Blue;
        appendRoom(wire, index++, module++, cell, 0, color);
    }
    return wire;
}

constexpr bool valid(const WireLayout& wire, const RoundKey& key = FirstKey) {
    return validLayout(wire.bytes, LayoutBytes, key);
}

constexpr WireLayout changed(WireLayout wire, std::size_t offset, unsigned value) {
    wire.write(offset, value, 1);
    return wire;
}

constexpr PortalSpawner identity(const Placement& room) {
    return {Catalog[room.module].portalLayers[room.layer], SpawnerClass, GenericPortalPackage,
            GenericPortalObject, room.actorNumber, room.x, room.y, room.rotation};
}

constexpr bool selectsBothColorsAndClearsRetiredRows() {
    Layout layout;
    const auto first = fixture(FirstKey, false);
    if (!readLayout(layout, first.bytes, LayoutBytes, FirstKey) || layout.count != 25 ||
        layout.seed != 0xfedcba9876543210) return false;
    const auto blue = identity(layout.rooms[0]);
    const auto red = identity(layout.rooms[1]);
    if (selectPortal(layout, FirstKey, blue) != &EscapePortal ||
        selectPortal(layout, FirstKey, red) != &DownPortal) return false;
    const auto second = fixture(SecondKey, true, true);
    if (!readLayout(layout, second.bytes, LayoutBytes, SecondKey) || layout.count != 24 ||
        layout.rooms[24].actorNumber || selectPortal(layout, FirstKey, red) ||
        selectPortal(layout, SecondKey, red) || selectPortal(layout, SecondKey, blue)) return false;
    return selectPortal(layout, SecondKey, identity(layout.rooms[0])) == &DownPortal &&
           selectPortal(layout, SecondKey, identity(layout.rooms[1])) == &EscapePortal;
}

constexpr bool matchesSpawnerAndConfiguredResource() {
    Layout layout;
    const auto wire = fixture(FirstKey, true);
    if (!readLayout(layout, wire.bytes, LayoutBytes, FirstKey)) return false;
    const auto& room = layout.rooms[0];
    auto spawner = identity(room);
    spawner.sourcePackage = Catalog[room.module].portalLayers[1 - room.layer];
    if (selectPortal(layout, FirstKey, spawner)) return false;
    spawner = identity(room);
    spawner.actorClass = u"OtherSpawner_C";
    if (selectPortal(layout, FirstKey, spawner)) return false;
    spawner = identity(room);
    spawner.originalPropsPackage = DownPortal.package;
    spawner.originalPropsObject = DownPortal.object;
    if (selectPortal(layout, FirstKey, spawner)) return false;
    spawner = identity(room);
    spawner.rotation = 3;
    if (selectPortal(layout, FirstKey, spawner)) return false;
    spawner = identity(room);
    ++spawner.x;
    if (selectPortal(layout, FirstKey, spawner)) return false;
    spawner = identity(room);
    spawner.actorNumber = 0;
    return !selectPortal(layout, FirstKey, spawner);
}

constexpr bool rejectsInvalidCandidateWithoutReplacingState() {
    Layout layout;
    const auto first = fixture(FirstKey, false);
    const auto invalid = changed(fixture(SecondKey, true), RowOffset + 5, 0);
    return readLayout(layout, first.bytes, LayoutBytes, FirstKey) &&
           !readLayout(layout, invalid.bytes, LayoutBytes, SecondKey) &&
           !readLayout(layout, first.bytes, LayoutBytes - 1, FirstKey) &&
           sameKey(layout.key, FirstKey) && layout.count == 25 &&
           selectPortal(layout, FirstKey, identity(layout.rooms[0])) == &EscapePortal;
}

constexpr auto AllSingleRooms = fixture(FirstKey, false);
constexpr auto RotatedRoom = fixture(FirstKey, true);
static_assert(valid(AllSingleRooms));
static_assert(valid(fixture(FirstKey, false, true)));
static_assert(valid(RotatedRoom));
static_assert(!valid(AllSingleRooms, SecondKey));
static_assert(!valid(changed(RotatedRoom, 7, '1')));
static_assert(!valid(changed(RotatedRoom, 52, 1)));
static_assert(!valid(changed(RotatedRoom, RowOffset + 4, 2)));
static_assert(!valid(changed(RotatedRoom, RowOffset + 5, 0)));
static_assert(!valid(changed(RotatedRoom, RowOffset + 5, 3)));
static_assert(!valid(changed(RotatedRoom, RowOffset + 5, 2))); // 13 red and 11 blue.
static_assert(!valid(changed(RotatedRoom, RowOffset + 3, 3))); // Multi-cell room leaves the grid.
static_assert(!valid(changed(RotatedRoom, RowOffset + RowBytes + 1, 1))); // Overlap.
static_assert(!valid(changed(RotatedRoom, RowOffset + 24 * RowBytes + 5, 1))); // Padding.
static_assert(selectsBothColorsAndClearsRetiredRows());
static_assert(matchesSpawnerAndConfiguredResource());
static_assert(rejectsInvalidCandidateWithoutReplacingState());

}  // namespace
}  // namespace dnd::ruins3744

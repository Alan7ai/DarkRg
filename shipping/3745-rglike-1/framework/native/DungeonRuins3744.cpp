#include "DungeonRuins3744.hpp"

namespace dnd::ruins3744 {
namespace {

constexpr std::size_t RowOffset = 56;
constexpr std::size_t RowBytes = 8;
constexpr int GridWidth = 5;
constexpr std::uint32_t FullGrid = (1u << ModuleLimit) - 1u;
constexpr std::uint64_t LayoutMagic = 0x3254554f59414c44ULL; // DLAYOUT2 in little endian.

struct CatalogModule {
    const char16_t* portalLayers[2];
    int width, height;
};

#include "RuinsCatalog3744.generated.hpp"

constexpr char16_t SpawnerClass[] = u"BP_GameSpawner_C";
constexpr char16_t GenericPortalPackage[] = u"/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_FloorPortal";
constexpr char16_t GenericPortalObject[] = u"Id_Props_FloorPortal";
constexpr PortalProps EscapePortal{
    u"/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollEscape",
    u"Id_Props_PedestalPortalScrollEscape", u"BP_PedestalPortalScrollEscape_C"
};
constexpr PortalProps DownPortal{
    u"/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollDown",
    u"Id_Props_PedestalPortalScrollDown", u"BP_PedestalPortalScrollDown_C"
};

constexpr std::uint64_t littleEndian(const std::uint8_t* bytes, unsigned width) noexcept {
    std::uint64_t value = 0;
    for (unsigned i = 0; i < width; ++i) value |= std::uint64_t{bytes[i]} << (i * 8);
    return value;
}

constexpr bool sameKey(const RoundKey& a, const RoundKey& b) noexcept {
    return a.nonce == b.nonce && a.generation == b.generation &&
           a.matchLow == b.matchLow && a.matchHigh == b.matchHigh;
}

constexpr bool validKey(const RoundKey& key) noexcept {
    return key.nonce && key.generation && key.generation <= 0x7fffffff &&
           (key.matchLow || key.matchHigh);
}

struct Cell { int x, y; };

constexpr Cell rotate(Cell cell, unsigned rotation) noexcept {
    switch (rotation) {
        case 1: return {cell.y, -cell.x};
        case 2: return {-cell.x, -cell.y};
        case 3: return {-cell.y, cell.x};
        default: return cell;
    }
}

constexpr std::uint32_t roomCells(const Placement& room) noexcept {
    const auto& module = Catalog[room.module];
    std::uint32_t cells = 0;
    for (int y = 0; y < module.height; ++y) {
        for (int x = 0; x < module.width; ++x) {
            const auto offset = rotate({x, y}, room.rotation);
            const int col = room.x + offset.x, row = room.y + offset.y;
            if (col < 0 || row < 0 || col >= GridWidth || row >= GridWidth) return 0;
            cells |= 1u << (col + GridWidth * row);
        }
    }
    return cells;
}

constexpr bool validRoom(const Placement& room) noexcept {
    return room.module < sizeof(Catalog) / sizeof(Catalog[0]) &&
           room.x < GridWidth && room.y < GridWidth && room.rotation < 4 && room.layer < 2 &&
           (room.color == PortalColor::Blue || room.color == PortalColor::Red) &&
           validPortalNumber(room.module, room.layer, room.actorNumber);
}

constexpr Placement decodeRoom(const std::uint8_t* row) noexcept {
    return {row[0], row[1], row[2], row[3], row[4], static_cast<PortalColor>(row[5]),
            static_cast<std::uint16_t>(littleEndian(row + 6, 2))};
}

constexpr bool validLayout(const std::uint8_t* bytes, std::size_t size, const RoundKey& expected) noexcept {
    if (!bytes || size != LayoutBytes || littleEndian(bytes, 8) != LayoutMagic || !validKey(expected)) return false;
    const RoundKey key{littleEndian(bytes + 8, 8), littleEndian(bytes + 16, 8),
                       littleEndian(bytes + 24, 8), littleEndian(bytes + 32, 8)};
    const auto count = littleEndian(bytes + 48, 4);
    if (!sameKey(key, expected) || (count != 24 && count != ModuleLimit) || littleEndian(bytes + 52, 4)) return false;

    std::uint32_t occupied = 0, modules = 0;
    int balance = 0;
    for (std::size_t i = 0; i < ModuleLimit; ++i) {
        const auto* row = bytes + RowOffset + RowBytes * i;
        if (i >= count) {
            if (littleEndian(row, RowBytes)) return false;
            continue;
        }
        const auto room = decodeRoom(row);
        if (!validRoom(room)) return false;
        const auto moduleBit = 1u << room.module;
        const auto cells = roomCells(room);
        if ((modules & moduleBit) || !cells || (cells & occupied)) return false;
        modules |= moduleBit;
        occupied |= cells;
        balance += room.color == PortalColor::Red ? 1 : -1;
    }
    return occupied == FullGrid && balance >= -1 && balance <= 1;
}

constexpr bool readLayout(Layout& output, const std::uint8_t* bytes, std::size_t size,
                          const RoundKey& expected) noexcept {
    if (!validLayout(bytes, size, expected)) return false;
    output.key = expected;
    output.seed = littleEndian(bytes + 40, 8);
    output.count = static_cast<std::uint32_t>(littleEndian(bytes + 48, 4));
    for (std::size_t i = 0; i < ModuleLimit; ++i) {
        output.rooms[i] = decodeRoom(bytes + RowOffset + RowBytes * i);
    }
    return true;
}

constexpr bool equals(const char16_t* a, const char16_t* b) noexcept {
    if (!a || !b) return false;
    while (*a && *a == *b) {
        ++a;
        ++b;
    }
    return *a == *b;
}

constexpr const PortalProps* selectPortal(const Layout& layout, const RoundKey& current,
                                           const PortalSpawner& spawner) noexcept {
    if (!validKey(current) || !sameKey(layout.key, current) ||
        (layout.count != 24 && layout.count != ModuleLimit) ||
        !equals(spawner.actorClass, SpawnerClass) ||
        !equals(spawner.originalPropsPackage, GenericPortalPackage) ||
        !equals(spawner.originalPropsObject, GenericPortalObject)) return nullptr;

    for (std::size_t i = 0; i < layout.count; ++i) {
        const auto& room = layout.rooms[i];
        if (room.actorNumber != spawner.actorNumber || room.x != spawner.x || room.y != spawner.y ||
            room.rotation != spawner.rotation || !validRoom(room) ||
            !equals(Catalog[room.module].portalLayers[room.layer], spawner.sourcePackage)) continue;
        return room.color == PortalColor::Red ? &DownPortal : &EscapePortal;
    }
    return nullptr;
}

}  // namespace
}  // namespace dnd::ruins3744

extern "C" bool DndRuins3744ReadLayout(dnd::ruins3744::Layout* output, const std::uint8_t* bytes,
                                       std::size_t size, const dnd::ruins3744::RoundKey* expected) noexcept {
    return output && expected && dnd::ruins3744::readLayout(*output, bytes, size, *expected);
}

extern "C" const dnd::ruins3744::PortalProps* DndRuins3744SelectPortal(
    const dnd::ruins3744::Layout* layout, const dnd::ruins3744::RoundKey* current,
    const dnd::ruins3744::PortalSpawner* spawner) noexcept {
    return layout && current && spawner ? dnd::ruins3744::selectPortal(*layout, *current, *spawner) : nullptr;
}

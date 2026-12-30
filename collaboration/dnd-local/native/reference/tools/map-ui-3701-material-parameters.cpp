#include "two-module-portal-round.hpp"

using portal_round::Address;
using portal_round::Name;
using portal_round::Read;

namespace {

constexpr float MiniMapZoom = 0.5f;  // Stock map material uses the reciprocal scale.

struct SoftPath {
    Name package, asset;
    Address subPath;
    int count, capacity;
};
static_assert(sizeof(SoftPath) == 32);

template<unsigned P, unsigned A>
Address FindCollection(Address image, const char16_t (&package)[P], const char16_t (&asset)[A]) {
    const SoftPath path{portal_round::Intern(image, package), portal_round::Intern(image, asset), 0, 0, 0};
    if (!path.package || !path.asset) return 0;
    using Resolve = Address (*)(const SoftPath*);
    // Both assets are imports of the native map widgets. Avoid a synchronous asset load.
    const auto object = reinterpret_cast<Resolve>(image + 0x18929C0)(&path);
    if (!object || Read<Name>(object, 0x18) != path.asset) return 0;
    const auto type = Read<Address>(object, 0x10);
    if (!type || Read<Name>(type, 0x18) != portal_round::Intern(image, u"MaterialParameterCollection")) return 0;
    return object;
}

void ApplyMapParameters(Address image, Address world) {
    using Instance = Address (*)(Address, Address);
    using Get = bool (*)(Address, Name, float*);
    using Set = bool (*)(Address, Name, float);
    const auto instance = reinterpret_cast<Instance>(image + 0x38BA3D0);
    const auto get = reinterpret_cast<Get>(image + 0x32B4100);
    const auto set = reinterpret_cast<Set>(image + 0x32BBE30);
    const auto mini = FindCollection(image,
        u"/Game/DungeonCrawler/UI/Widgets/Game/Dungeon/MiniMap/MiniMapMaterialParameterCollection",
        u"MiniMapMaterialParameterCollection");
    if (!mini) return;
    const auto miniInstance = instance(world, mini);
    if (!miniInstance) return;
    const auto zoom = portal_round::Intern(image, u"Zoom");
    float previousZoom = 0;
    if (zoom && get(miniInstance, zoom, &previousZoom) && previousZoom != MiniMapZoom) {
        set(miniInstance, zoom, MiniMapZoom);
    }

    const auto dimensions = portal_round::Intern(image, u"Dimensions");
    float miniDimensions = 0;
    if (!dimensions || !get(miniInstance, dimensions, &miniDimensions) ||
        !(miniDimensions > 0.0f && miniDimensions <= 1000000.0f)) return;
    const auto full = FindCollection(image,
        u"/Game/DungeonCrawler/UI/Widgets/Game/Dungeon/MiniMap/FullMapMaterialParameterCollection",
        u"FullMapMaterialParameterCollection");
    if (!full) return;
    const auto fullInstance = instance(world, full);
    float fullDimensions = 0;
    if (fullInstance && get(fullInstance, dimensions, &fullDimensions) && fullDimensions == 0.0f) {
        set(fullInstance, dimensions, miniDimensions);
    }
}

} // namespace

extern "C" __attribute__((noinline)) void DndFixedMapLayoutMaterialParameters(Address widget) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x6B4AB46;
    reinterpret_cast<void (*)(Address)>(image + 0x6334BD0)(widget);
    if (!portal_round::GameThread(image) || !Read<unsigned char>(widget, 0x3F8) ||
        !Read<unsigned char>(widget, 0x53C)) return;
    const auto state = reinterpret_cast<Address (*)(Address)>(image + 0x63D1710)(widget);
    // Reuse the pinned repeat payload's exact World, generation, and slot checks.
    const auto submitted = reinterpret_cast<bool (*)(Address, Address)>(image + 0x159F1360);
    if (!submitted(image, state) || Read<Address>(state, 0x740) ||
        Read<unsigned>(widget, 0x538) != Read<unsigned>(state, 0xB48)) return;
    ApplyMapParameters(image, Read<Address>(image, 0x14562308));
}

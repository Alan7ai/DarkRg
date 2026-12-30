#pragma once
#include <cstdint>

namespace ruins_hr {

using Address = std::uintptr_t;

template<class T>
static T Read(Address object, unsigned offset) {
    return *reinterpret_cast<const T*>(object + offset);
}

// Same resource layout and pure-monster predicate as the tested 3593 path.
static bool MonsterResource(Address resource) {
    if (!resource) return false;
    const auto rows = Read<Address>(resource, 0x68);
    const auto count = Read<int>(resource, 0x70);
    if (!rows || count <= 0 || count > 1024) return false;
    for (int i = 0; i < count; ++i) {
        const auto row = rows + 0xE8ull * i;
        if (!Read<Address>(row, 0x68) || Read<Address>(row, 0x90)) return false;
    }
    return true;
}

static int Grade(Address image, Address spawner, Address resource) {
    const auto round = image + 0x14562300;
    const auto stage = Read<unsigned>(round, 0);
    const auto world = Read<Address>(round, 8);
    if (stage < 2 || stage > 4 || !world || !spawner || !resource ||
        !reinterpret_cast<bool (*)()>(image + 0x1562D30)()) return 0;
    const auto getWorld = reinterpret_cast<Address (*)(Address)>(image + 0x63E1D70);
    return getWorld(spawner) == world && MonsterResource(resource) ? 3021 : 0;
}

static void Direct(Address image, Address resource, Address output) {
    const auto grade = Grade(image, output >= 0x368 ? output - 0x368 : 0, resource);
    using Selector = void (*)(Address, int, Address);
    reinterpret_cast<Selector>(image + 0x69CDB10)(resource, grade, output);
}

} // namespace ruins_hr

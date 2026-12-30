#include <cstdint>

namespace hr_loot {

using Address = std::uintptr_t;

template<class T>
static T Read(Address object, unsigned offset) {
    return *reinterpret_cast<const T*>(object + offset);
}

// Reuse the 3686 local-round scope: stage 2-4, active local world, local mode predicate.
static bool LocalWorld(Address image) {
    const auto round = image + 0x14562300;
    const auto stage = Read<unsigned>(round, 0);
    const auto world = Read<Address>(round, 8);
    if (stage < 2 || stage > 4 || !world) return false;
    return reinterpret_cast<bool (*)()>(image + 0x1562D30)();
}

static void Select(Address image, Address asset, int grade, Address output) {
    using Selector = void (*)(Address, int, Address);
    const int actual = LocalWorld(image) ? 3021 : grade;
    reinterpret_cast<Selector>(image + 0x69C6F00)(asset, actual, output);
}

} // namespace hr_loot

extern "C" __attribute__((noinline)) void DndFixedHrLootScene(hr_loot::Address asset, int grade, hr_loot::Address output) {
    const auto image = reinterpret_cast<hr_loot::Address>(__builtin_return_address(0)) - 0x667133D;
    hr_loot::Select(image, asset, grade, output);
}

extern "C" __attribute__((noinline)) void DndFixedHrLootComponent(hr_loot::Address asset, int grade, hr_loot::Address output) {
    const auto image = reinterpret_cast<hr_loot::Address>(__builtin_return_address(0)) - 0x6724C1B;
    hr_loot::Select(image, asset, grade, output);
}

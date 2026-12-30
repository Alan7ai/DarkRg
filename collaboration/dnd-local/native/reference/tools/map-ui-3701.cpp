#include "two-module-portal-round.hpp"

using portal_round::Address;
using portal_round::Read;

namespace {

constexpr Address RoundOffset = 0x14562300;
constexpr unsigned RemovingStatic = 2, SlotsSubmitted = 3, ReadyForSpawn = 4;

bool Pointer(Address value) {
    return value >= 0x10000 && value < 0x0000800000000000ULL && (value & 7) == 0;
}

bool Live(Address image, Address object) {
    if (!Pointer(object)) return false;
    const auto index = Read<unsigned>(object, 0xC);
    if (index >= Read<unsigned>(image, 0xE230008)) return false;
    const auto chunks = Read<Address>(image, 0xE230000);
    if (!Pointer(chunks)) return false;
    const auto chunk = Read<Address>(chunks, 8 * (index >> 16));
    if (!Pointer(chunk)) return false;
    const auto item = chunk + 24 * (index & 0xFFFF);
    return Read<Address>(item, 8) == object &&
        !(Read<unsigned>(item, 4) & 0x10200000) && !(Read<unsigned>(object, 8) & 0x30);
}

// World and array must come from the existing 5x5 round. The producer can
// broadcast the native slot update synchronously while stage is still 2.
bool SubmittedLocalMap(Address image, Address state) {
    if (!state || !portal_round::GameThread(image)) return false;
    const auto round = image + RoundOffset;
    const auto stage = Read<unsigned>(round, 0);
    if (stage < RemovingStatic || stage > ReadyForSpawn) return false;
    const auto world = Read<Address>(round, 8);
    if (!Live(image, world) || Read<Address>(world, 0x1B0) != state || !Live(image, state)) return false;
    const auto generation = Read<unsigned>(state, 0xB48);
    if (generation != 1 || (stage >= SlotsSubmitted && Read<unsigned>(round, 4) != generation) ||
        Read<unsigned>(state, 0x984) != 5 || Read<unsigned>(state, 0x988) != 5) return false;
    const int count = Read<int>(state, 0xBC0);
    return count > 0 && count <= 25 && Read<int>(state, 0xBC4) >= count &&
        Pointer(Read<Address>(state, 0xBB8));
}

bool MapHasSource(Address image, Address state) {
    // The replaced stock sequence tested this pointer for presence only.
    return Read<Address>(state, 0x740) != 0 || SubmittedLocalMap(image, state);
}

bool MapIsRandom(Address image, Address widget) {
    using Predicate = bool (*)(Address);
    if (reinterpret_cast<Predicate>(image + 0x652F340)(widget)) return true;
    const auto state = reinterpret_cast<Address (*)(Address)>(image + 0x63D1710)(widget);
    return state && !Read<Address>(state, 0x740) && SubmittedLocalMap(image, state);
}

struct Point {
    int x, y;
};

struct Slot {
    Address module;
    Point anchor;
    unsigned char rotation, exitDisabled, padding[6];
};

struct SlotArray {
    Slot* data;
    int count, capacity;
};

static_assert(sizeof(Point) == 8 && sizeof(Slot) == 24 && sizeof(SlotArray) == 16);

template <typename ModuleSize, typename Rotate>
bool ExpandSlots(const SlotArray& source, Slot (&dense)[25], ModuleSize moduleSize, Rotate rotate) {
    unsigned seen = 0;
    for (int i = 0; i < source.count; ++i) {
        const auto& slot = source.data[i];
        const auto size = moduleSize(slot.module);
        const auto anchor = slot.anchor;
        if (size.x < 1 || size.y < 1 || size.x > 5 || size.y > 5 ||
            anchor.x < 0 || anchor.x >= 5 || anchor.y < 0 || anchor.y >= 5 || slot.rotation > 3) {
            return false;
        }
        const auto diagonal = rotate(Point{size.x - 1, size.y - 1}, slot.rotation);
        const int minX = anchor.x + (diagonal.x < 0 ? diagonal.x : 0);
        const int minY = anchor.y + (diagonal.y < 0 ? diagonal.y : 0);
        const int maxX = anchor.x + (diagonal.x > 0 ? diagonal.x : 0);
        const int maxY = anchor.y + (diagonal.y > 0 ? diagonal.y : 0);
        if (minX < 0 || minY < 0 || maxX >= 5 || maxY >= 5) return false;
        for (int y = minY; y <= maxY; ++y) {
            for (int x = minX; x <= maxX; ++x) {
                const int cell = x + 5 * y;
                const unsigned bit = 1u << cell;
                if (seen & bit) return false;
                seen |= bit;
                dense[cell] = slot;
            }
        }
    }
    return seen == (1u << 25) - 1;
}

bool IsA(Address object, Address canonical) {
    if (!Pointer(canonical)) return false;
    const auto actual = Read<Address>(object, 0x10);
    if (!Pointer(actual)) return false;
    const auto depth = Read<unsigned>(canonical, 0x38);
    const auto chain = Read<Address>(actual, 0x30);
    return depth <= 128 && depth <= Read<unsigned>(actual, 0x38) &&
        Pointer(chain) && Read<Address>(chain, depth * 8) == canonical + 0x30;
}

bool PrimeMapImages(Address image, Address state, Address widget, const SlotArray& source) {
    using Resolve = Address (*)(Address);
    using TryLoad = Address (*)(Address, Address, unsigned);
    const auto resolve = reinterpret_cast<Resolve>(image + 0x1871250);
    const auto tryLoad = reinterpret_cast<TryLoad>(image + 0x1894EF0);
    const auto textureClass = reinterpret_cast<Address (*)(unsigned char)>(image + 0x3813530)(0);
    for (int i = 0; i < source.count; ++i) {
        const auto module = source.data[i].module;
        const auto textureRef = module + 0x180;
        if (!Read<Address>(textureRef, 8)) return false;
        auto texture = resolve(textureRef);
        if (!texture) {
            // Same synchronous soft-path load used by native LoadAsset_Blocking.
            tryLoad(textureRef + 8, 0, 0);
            if (!Live(image, widget) || !SubmittedLocalMap(image, state) ||
                Read<Address>(state, 0xBB8) != reinterpret_cast<Address>(source.data)) return false;
            texture = resolve(textureRef);
        }
        if (!Live(image, texture) || !IsA(texture, textureClass)) return false;
    }
    return true;
}
Address CopySlots(Address image, SlotArray* destination, const SlotArray* source, bool initializing) {
    using NativeCopy = Address (*)(SlotArray*, const SlotArray*);
    const auto copy = reinterpret_cast<NativeCopy>(image + 0x616E4B0);
    const auto state = reinterpret_cast<Address>(source) - 0xBB8;
    if (Read<Address>(state, 0x740) || !SubmittedLocalMap(image, state)) {
        return copy(destination, source);
    }

    Slot dense[25];
    const auto moduleSize = [image](Address module) {
        return Live(image, module) && Read<Address>(module, 0x10) == Read<Address>(image, 0xE423D90)
            ? Read<Point>(module, 0x7C) : Point{};
    };
    const auto rotate = [image](Point delta, unsigned char rotation) {
        using NativeRotate = Point* (*)(Point*, Point, unsigned char);
        Point result;
        reinterpret_cast<NativeRotate>(image + 0x6533660)(&result, delta, rotation);
        return result;
    };
    if (!ExpandSlots(*source, dense, moduleSize, rotate)) {
        const SlotArray empty{};
        return copy(destination, &empty);
    }
    const auto widget = reinterpret_cast<Address>(destination) - 0x408;
    if (initializing) {
        const auto snapshot = *source;
        if (!PrimeMapImages(image, state, widget, snapshot)) {
            if (!Live(image, widget) || !SubmittedLocalMap(image, state) ||
                Read<Address>(state, 0xBB8) != reinterpret_cast<Address>(snapshot.data)) {
                return reinterpret_cast<Address>(destination);
            }
            const SlotArray empty{};
            return copy(destination, &empty);
        }
    }
    const SlotArray view{dense, 25, 25};
    return copy(destination, &view);
}
} // namespace

extern "C" __attribute__((noinline)) bool DndFixedMapInitialSource(Address state) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x6B559B9;
    return MapHasSource(image, state);
}

extern "C" __attribute__((noinline)) bool DndFixedMapRetrySource(Address state) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x6B4A36A;
    return MapHasSource(image, state);
}

extern "C" __attribute__((noinline)) bool DndFixedMapWaitForLayout(Address widget) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x6B55ABF;
    return MapIsRandom(image, widget);
}

extern "C" __attribute__((noinline)) bool DndFixedMapUseRandomLayout(Address widget) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x6B4AAD5;
    return MapIsRandom(image, widget);
}


extern "C" __attribute__((noinline)) Address DndFixedMapCopyInit(SlotArray* destination, const SlotArray* source) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x6B4AB13;
    return CopySlots(image, destination, source, true);
}

extern "C" __attribute__((noinline)) Address DndFixedMapCopyUpdated(SlotArray* destination, const SlotArray* source) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x6B4A255;
    return CopySlots(image, destination, source, false);
}


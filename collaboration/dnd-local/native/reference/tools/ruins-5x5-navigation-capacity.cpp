#include <cstdint>

using Address = std::uintptr_t;
template<class T>
static T Read(Address object, unsigned offset) {
    return *reinterpret_cast<const T*>(object + offset);
}

struct NavReceipt {
    Address world, recast;
    unsigned matchingCalls, appliedCalls, status;
    int nativeTiles, requestedTiles, maxPolys, boundCount, hardLimit;
};
static_assert(sizeof(NavReceipt) == 48);
static_assert(__builtin_offsetof(NavReceipt, matchingCalls) == 0x10);
static_assert(__builtin_offsetof(NavReceipt, hardLimit) == 0x2C);

enum Status : unsigned { NotObserved, NativeSizeDifferent, BoundsUnavailable, HardLimitTooLow, Expanded };

static bool Pointer(Address value) {
    return value >= 0x10000 && value < 0x0000800000000000ULL && !(value & 7);
}

static bool Live(Address image, Address object) {
    if (!Pointer(object)) return false;
    const auto index = Read<unsigned>(object, 0xC);
    const auto count = Read<unsigned>(image, 0xE230008);
    if (index >= count) return false;
    const auto chunks = Read<Address>(image, 0xE230000);
    if (!Pointer(chunks)) return false;
    const auto chunk = Read<Address>(chunks, (index >> 16) * 8);
    if (!Pointer(chunk)) return false;
    const auto item = chunk + (index & 65535) * 24;
    return Read<Address>(item, 8) == object &&
        !(Read<unsigned>(item, 4) & 0x10200000) && !(Read<unsigned>(object, 8) & 0x30);
}

static constexpr int RequestedTiles(int nativeTiles, int hardLimit) {
    return nativeTiles == 192 && hardLimit >= 512 ? 512 : nativeTiles;
}
static_assert(RequestedTiles(192, 512) == 512);
static_assert(RequestedTiles(192, 511) == 192);
static_assert(RequestedTiles(512, 512) == 512);
static_assert(RequestedTiles(0, 512) == 0);

// Only FRecastNavMeshGenerator's fresh Detour construction calls this bridge.
// The two original serialization callers continue to use the native function.
extern "C" __attribute__((noinline)) void DndFixedNavTileBudget(
    Address generator, int* maxTiles, int* maxPolys) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x5976DE0;
    using Calculate = void (*)(Address, int*, int*);
    reinterpret_cast<Calculate>(image + 0x5975440)(generator, maxTiles, maxPolys);

    const auto round = image + 0x14562300;
    const auto stage = Read<unsigned>(round, 0);
    const auto world = Read<Address>(round, 8);
    if (stage < 2 || stage > 4 || !world ||
        !reinterpret_cast<bool (*)()>(image + 0x1562D30)()) return;
    const auto recast = Read<Address>(generator, 0x1A0);
    const auto canonical = Read<Address>(image, 0xE403A00);
    if (!canonical || !Live(image, recast) || Read<Address>(recast, 0x10) != canonical ||
        reinterpret_cast<Address (*)(Address)>(image + 0x2B40B50)(recast) != world ||
        Read<Address>(recast, 0x20) != Read<Address>(world, 0x30)) return;
    const auto gm = Read<Address>(world, 0x1A8);
    const auto gs = Read<Address>(world, 0x1B0);
    if (!Live(image, gm) || Read<Address>(gm, 0) != image + 0xBFCE240 || !Live(image, gs) ||
        Read<unsigned>(gs, 0x984) != 5 || Read<unsigned>(gs, 0x988) != 5 ||
        Read<unsigned>(gs, 0xB48) != 1 || Read<int>(gs, 0xBC0) != 24) return;

    auto& receipt = *reinterpret_cast<NavReceipt*>(image + 0x14570000);
    receipt.world = world;
    receipt.recast = recast;
    ++receipt.matchingCalls;
    receipt.nativeTiles = *maxTiles;
    receipt.requestedTiles = *maxTiles;
    receipt.maxPolys = *maxPolys;
    receipt.boundCount = Read<int>(generator, 0x198);
    receipt.hardLimit = Read<int>(recast, 0x5AC);
    if (!Pointer(Read<Address>(generator, 0x190)) || receipt.boundCount <= 0 ||
        receipt.boundCount > 64 || Read<int>(generator, 0x19C) < receipt.boundCount) {
        receipt.status = BoundsUnavailable;
        return;
    }
    if (*maxTiles != 192) {
        receipt.status = NativeSizeDifferent;
        return;
    }
    if (receipt.hardLimit < 512) {
        receipt.status = HardLimitTooLow;
        return;
    }
    *maxTiles = RequestedTiles(*maxTiles, receipt.hardLimit);
    receipt.requestedTiles = *maxTiles;
    ++receipt.appliedCalls;
    receipt.status = Expanded;
}

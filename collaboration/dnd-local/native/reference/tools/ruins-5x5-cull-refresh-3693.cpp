#include "two-module-portal-round.hpp"

using portal_round::Address;
using portal_round::Name;
using portal_round::Read;
using portal_round::StreamingList;

enum class CullStatus : unsigned { Unobserved, VolumeUnavailable, Dispatching, ReturnedFalse, ReturnedTrue };

struct CullReceipt {
    Address world, persistent;
    std::uint64_t persistentKey;
    Address volume;
    unsigned generation;
    CullStatus status;
    unsigned calls, nativeReturn;
};
static_assert(sizeof(CullReceipt) == 48);
static_assert(__builtin_offsetof(CullReceipt, status) == 36);

static bool Pointer(Address value) {
    return value >= 0x10000 && value < 0x0000800000000000ULL && !(value & 7);
}

static Address RegistryItem(Address image, Address object) {
    if (!Pointer(object)) return 0;
    const auto index = Read<unsigned>(object, 0xC);
    if (index >= Read<unsigned>(image, 0xE230008)) return 0;
    const auto chunks = Read<Address>(image, 0xE230000);
    if (!Pointer(chunks)) return 0;
    const auto chunk = Read<Address>(chunks, 8 * (index >> 16));
    if (!Pointer(chunk)) return 0;
    const auto item = chunk + 24 * (index & 65535);
    return Read<Address>(item, 8) == object && !(Read<unsigned>(item, 4) & 0x10200000) &&
        !(Read<unsigned>(object, 8) & 0x30) ? item : 0;
}

static bool StockCurve(Address volume) {
    const auto pairs = Read<Address>(volume, 0x2E0);
    if (!(Read<unsigned char>(volume, 0x2F0) & 1) || !Pointer(pairs) ||
        Read<int>(volume, 0x2E8) != 4 || Read<int>(volume, 0x2EC) < 4) return false;
    // Each native FCullDistanceSizePair is two little-endian floats.
    return Read<std::uint64_t>(pairs, 0) == 0x4548000043160000ULL &&
           Read<std::uint64_t>(pairs, 8) == 0x45C8000043170000ULL &&
           Read<std::uint64_t>(pairs, 16) == 0x45C8000044160000ULL &&
           Read<std::uint64_t>(pairs, 24) == 0x45EA600044164000ULL;
}

static Address Volume(Address image, Address world, Address persistent) {
    const auto cls = Read<Address>(image, 0xE281918);
    if (!RegistryItem(image, cls)) return 0;
    const auto name = Read<Name>(cls, 0x18);
    if (!name || (name >> 32)) return 0;
    const auto& actors = Read<StreamingList>(persistent, 0xA0);
    if (!Pointer(reinterpret_cast<Address>(actors.data)) || actors.count < 1 ||
        actors.count > 4096 || actors.capacity < actors.count) return 0;
    const int count = actors.count < 128 ? actors.count : 128;
    Address found = 0;
    for (int i = 0; i < count; ++i) {
        const auto actor = actors.data[i];
        if (!RegistryItem(image, actor) || Read<Address>(actor, 0x10) != cls ||
            Read<Address>(actor, 0x20) != persistent ||
            Read<Name>(actor, 0x18) != (name | (1ULL << 32))) continue;
        const auto brush = Read<Address>(actor, 0x2C0);
        if (found || !StockCurve(actor) || !RegistryItem(image, brush) ||
            Read<Address>(actor, 0x1B8) != brush || Read<Address>(brush, 0x20) != actor ||
            Read<Address>(brush, 0xA8) != actor || Read<Address>(brush, 0xB0) != world ||
            !(Read<unsigned char>(brush, 0x98) & 1)) return 0;
        found = actor;
    }
    return found;
}

static bool SameGeneration(const volatile CullReceipt& receipt, Address world,
                           Address persistent, std::uint64_t key, unsigned generation) {
    const auto oldKey = receipt.persistentKey;
    return receipt.world == world && receipt.persistent == persistent &&
        (oldKey == key || ((oldKey >> 32) == 0 && oldKey == std::uint32_t(key))) &&
        receipt.generation == generation &&
        receipt.status != CullStatus::Unobserved;
}

extern "C" __attribute__((noinline)) Address DndFixedCullAfterSecondFlush(Address destination, Address source) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x3980ECC;
    // Leave the original flush CALL and its caller-derived image base intact.
    // This original copy is on the successful continuation after that CALL.
    const auto result = reinterpret_cast<Address (*)(Address, Address)>(image + 0x2ABE1A0)(destination, source);
    const auto round = image + 0x14562300;
    const auto generation = Read<unsigned>(round, 4);
    if (Read<unsigned>(round, 0) != 4 || generation != 1 || !portal_round::GameThread(image)) return result;
    // RCX at the copy call is R15+0xC0. The preceding flush takes [R15+0x2C0].
    const auto world = Read<Address>(destination, 0x200);
    if (Read<Address>(round, 8) != world || !RegistryItem(image, world) ||
        !Pointer(Read<Address>(world, 0x250))) return result;
    const auto persistent = Read<Address>(world, 0x30);
    const auto levelItem = RegistryItem(image, persistent);
    if (!levelItem || Read<Address>(persistent, 0xC8) != world) return result;
    const auto levelKey = (std::uint64_t(Read<unsigned>(levelItem, 16)) << 32) |
        Read<unsigned>(persistent, 0xC);
    auto& receipt = *reinterpret_cast<volatile CullReceipt*>(image + 0x14570040);
    if (SameGeneration(receipt, world, persistent, levelKey, generation)) {
        // A native weak pointer can allocate the serial after the first read.
        receipt.persistentKey = levelKey;
        return result;
    }

    const auto volume = Volume(image, world, persistent);
    receipt.world = world;
    receipt.persistent = persistent;
    receipt.persistentKey = levelKey;
    receipt.volume = volume;
    receipt.generation = generation;
    receipt.calls = 0;
    receipt.nativeReturn = 0;
    if (!volume) {
        receipt.status = CullStatus::VolumeUnavailable;
        return result;
    }
    receipt.status = CullStatus::Dispatching;
    receipt.calls = 1;
    const bool native = reinterpret_cast<bool (*)(Address, Address, Address)>(image + 0x38D3D20)(world, 0, 0);
    receipt.nativeReturn = native;
    receipt.status = native ? CullStatus::ReturnedTrue : CullStatus::ReturnedFalse;
    return result;
}

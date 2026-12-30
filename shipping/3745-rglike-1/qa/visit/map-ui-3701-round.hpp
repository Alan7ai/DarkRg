#pragma once

namespace dnd_round3701 {
using Address = portal_round::Address;
using portal_round::Read;
constexpr unsigned GridWidth = 5, GridHeight = 5, MaxModules = 25;
constexpr unsigned MaxLayers = MaxModules * 3, StreamBound = 96;
constexpr Address StateOffset = 0x14571000;

struct ModuleSpec {
    char16_t id[96];
    char16_t package[3][160];
    unsigned char x, y, rotation, width, height, portalLayer;
    unsigned portalActorNumber;
};

#include "round-catalog.generated.inc"

struct Key {
    Address nonce, generation, matchLow, matchHigh;
};
struct NativeSource {
    Address magic, nonce;
    unsigned bytes, version;
    Address generation, characterRevision, equipmentRevision, matchLow, matchHigh;
};
struct Placement {
    unsigned char module, x, y, rotation, portalLayer, reserved;
    unsigned short portalActorNumber;
};
struct LayoutInput {
    Address magic;
    Key key;
    Address seed;
    unsigned count, reserved;
    Placement rows[MaxModules];
};
struct State {
    Key key;
    Address seed, retiredWorld, travelWorld;
    unsigned count, status;
    ModuleSpec plan[MaxModules];
    unsigned char colors[MaxModules];
    unsigned registering, inCrypt;
    Address lastGradeLevel;
    Address inventory, box[2], boxName[2];
    unsigned gradeRevision, gradeCatalog;
    unsigned gradeObservations[2][194];
    unsigned gradeCacheFloor;
    Address gradeNames[192];
};
static_assert(__builtin_offsetof(State,gradeRevision)==29248);
static_assert(sizeof(NativeSource) == 64 && sizeof(Placement) == 8 && sizeof(LayoutInput) == 256);
static_assert(StateOffset + sizeof(State) <= 0x14579000);

inline State& LayoutState(Address image) {
    return *reinterpret_cast<State*>(image + StateOffset);
}
inline const ModuleSpec* PlanFor(Address image) {
    return LayoutState(image).plan;
}

inline bool SameMatch(Key a, Key b) {
    return a.matchLow == b.matchLow && a.matchHigh == b.matchHigh;
}
inline bool SameKey(Key a, Key b) {
    return a.nonce == b.nonce && a.generation == b.generation && SameMatch(a, b);
}
inline bool ValidKey(Key key) {
    return key.nonce && key.generation && key.generation <= 0x7fffffff &&
        (key.matchLow || key.matchHigh);
}
inline bool CanAdopt(Key key, Key previous, bool oldExtracted, Address oldWorld, Address travelWorld) {
    if (!ValidKey(key) || !travelWorld) return false;
    if (!previous.nonce) return !oldWorld;
    return oldExtracted && oldWorld && oldWorld != travelWorld &&
        key.nonce == previous.nonce && key.generation > previous.generation && !SameMatch(key, previous);
}
inline bool AcceptMapGeneration(unsigned stage, unsigned generation, unsigned submitted,
                                Address world, Address submittedWorld) {
    return stage >= 2 && stage <= 4 && generation && generation == submitted && world &&
        world == submittedWorld;
}

struct Offset { int x, y; };
inline Offset RotateFootprint(Offset p, unsigned rotation) {
    switch (rotation) {
        case 1: return {p.y, -p.x};
        case 2: return {-p.x, -p.y};
        case 3: return {-p.y, p.x};
        default: return p;
    }
}
inline bool ValidateInput(const LayoutInput& layout, Key expected) {
    if (layout.magic != 0x3254554f59414c44ULL || !SameKey(layout.key, expected) ||
        !ValidKey(expected) || (layout.count < 24 || layout.count > MaxModules) || layout.reserved) return false;
    unsigned modules = 0, occupied = 0;
    for (unsigned i = 0; i < MaxModules; ++i) {
        const auto& row = layout.rows[i];
        if (i >= layout.count) {
            if (row.module || row.x || row.y || row.rotation || row.portalLayer ||
                row.reserved || row.portalActorNumber) return false;
            continue;
        }
        if (row.module >= CatalogCount || row.x >= 5 || row.y >= 5 || row.rotation > 3 ||
            row.portalLayer >= 2 || (row.reserved!=1 && row.reserved!=2) || !ValidPortal(row.module, row.portalLayer, row.portalActorNumber)) {
            return false;
        }
        const unsigned module = 1u << row.module;
        if (modules & module) return false;
        modules |= module;
        const auto& asset = Catalog[row.module];
        for (int y = 0; y < asset.height; ++y) {
            for (int x = 0; x < asset.width; ++x) {
                const auto delta = RotateFootprint({x, y}, row.rotation);
                const int col = row.x + delta.x, line = row.y + delta.y;
                if (col < 0 || col >= 5 || line < 0 || line >= 5) return false;
                const unsigned bit = 1u << (col + 5 * line);
                if (occupied & bit) return false;
                occupied |= bit;
            }
        }
    }
    unsigned red=0;
    for(unsigned i=0;i<layout.count;++i) red+=layout.rows[i].reserved==2;
    return red*2+1>=layout.count && red*2<=layout.count+1 && occupied == (1u << 25) - 1;
}

inline void StorePlan(State& state, const LayoutInput& layout, Address retired, Address travel) {
    if(!SameMatch(state.key,layout.key) || state.key.nonce!=layout.key.nonce) {
        state.inventory=state.box[0]=state.box[1]=state.boxName[0]=state.boxName[1]=0;
        state.registering=state.inCrypt=0;
        state.lastGradeLevel=0;
        state.gradeRevision=0;
        state.gradeCatalog=0;
        state.gradeCacheFloor=0;
        for(auto& floor : state.gradeObservations)
            for(volatile auto& count : floor) count=0;
    }
    state.key = layout.key;
    state.seed = layout.seed;
    state.retiredWorld = retired;
    state.travelWorld = travel;
    state.count = layout.count;
    for (unsigned i = 0; i < state.count; ++i) {
        const auto& row = layout.rows[i];
        auto& spec = state.plan[i];
        // Explicit byte copy avoids a freestanding external memcpy reference.
        auto dst = reinterpret_cast<volatile unsigned char*>(&spec);
        auto src = reinterpret_cast<const unsigned char*>(&Catalog[row.module]);
        for (unsigned at = 0; at < sizeof(spec); ++at) dst[at] = src[at];
        spec.x = row.x;
        spec.y = row.y;
        spec.rotation = row.rotation;
        spec.portalLayer = row.portalLayer;
        spec.portalActorNumber = row.portalActorNumber;
        state.colors[i]=row.reserved;
    }
}

using OpenFile = void* (*)(const char16_t*, unsigned, unsigned, void*, unsigned, unsigned, void*);
using FileSize = int (*)(void*, long long*);
using ReadFile = int (*)(void*, void*, unsigned, unsigned*, void*);
using CloseFile = int (*)(void*);

inline bool ReadBoundFile(Address image, const char16_t* path, void* destination,
                          unsigned bytes, unsigned expectedSize) {
    const auto open = reinterpret_cast<OpenFile>(Read<Address>(image, 0xf697400));
    const auto size = reinterpret_cast<FileSize>(Read<Address>(image, 0xf697438));
    const auto read = reinterpret_cast<ReadFile>(Read<Address>(image, 0xf6973c0));
    const auto close = reinterpret_cast<CloseFile>(Read<Address>(image, 0xf697488));
    const auto handle = open(path, 0x80000000u, 5, nullptr, 3, 0x80, nullptr);
    if (handle == reinterpret_cast<void*>(~Address(0))) return false;
    long long length = 0;
    unsigned got = 0;
    const bool ok = size(handle, &length) && length == expectedSize &&
        read(handle, destination, bytes, &got, nullptr) && got == bytes;
    close(handle);
    return ok;
}

inline bool ReadVisitMarker(Address image, const char16_t* path, void* destination,
                          unsigned bytes, unsigned expectedSize) {
    const auto open = reinterpret_cast<OpenFile>(Read<Address>(image, 0xf697400));
    const auto size = reinterpret_cast<FileSize>(Read<Address>(image, 0xf697438));
    const auto read = reinterpret_cast<ReadFile>(Read<Address>(image, 0xf6973c0));
    const auto close = reinterpret_cast<CloseFile>(Read<Address>(image, 0xf697488));
    const auto handle = open(path, 0x80000000u, 5, nullptr, 3, 0x80, nullptr);
    if (handle == reinterpret_cast<void*>(~Address(0))) return false;
    long long length = 0;
    unsigned got = 0;
    const bool ok = size(handle, &length) && length >= expectedSize && length <= 1048576 &&
        read(handle, destination, bytes, &got, nullptr) && got == bytes;
    close(handle);
    return ok;
}

inline bool ReadSource(Address image, Key& key, const char16_t*& path, unsigned& units) {
    const auto route = image + 0x1452c500;
    if (Read<Address>(route, 0) != 1) return false;
    const auto nonce = Read<Address>(route, 8);
    units = Read<unsigned>(route, 48);
    path = reinterpret_cast<const char16_t*>(route + 56);
    if (!nonce || units < 2 || units > 260 || path[units-1]) return false;
    NativeSource input;
    constexpr unsigned sourceBytes = 64 + 608 + 0x9000;
    if (!ReadBoundFile(image, path, &input, sizeof(input), sourceBytes) ||
        input.magic != 0x31303533444e444cULL || input.nonce != nonce ||
        input.bytes != sourceBytes || input.version != 3053) return false;
    key = {input.nonce, input.generation, input.matchLow, input.matchHigh};
    return ValidKey(key);
}

inline bool ReadLayout(Address image, LayoutInput& layout) {
    Key key{};
    const char16_t* path = nullptr;
    unsigned units = 0;
    if (!ReadSource(image, key, path, units)) return false;
    constexpr char16_t oldName[] = u"native-current-input.bin";
    constexpr char16_t prefix[] = u"layout-source-";
    constexpr char16_t suffix[] = u".bin";
    if (units <= sizeof(oldName) / 2) return false;
    const auto base = units - sizeof(oldName) / 2;
    if (path[base - 1] != u'\\' && path[base - 1] != u'/') return false;
    for (unsigned i = 0; i < sizeof(oldName) / 2; ++i) {
        if (path[base + i] != oldName[i]) return false;
    }
    char16_t digits[10];
    auto generation = static_cast<unsigned>(key.generation);
    unsigned digitCount = 0;
    do {
        digits[digitCount++] = static_cast<char16_t>(u'0' + generation % 10);
        generation /= 10;
    } while (generation);
    if (base + sizeof(prefix) / 2 - 1 + digitCount + sizeof(suffix) / 2 > 260) return false;
    char16_t selected[260];
    unsigned at = 0;
    while (at < base) {
        selected[at] = path[at];
        ++at;
    }
    for (unsigned i = 0; i < sizeof(prefix) / 2 - 1; ++i) selected[at++] = prefix[i];
    while (digitCount) selected[at++] = digits[--digitCount];
    for (const auto unit : suffix) selected[at++] = unit;
    return ReadBoundFile(image, selected, &layout, sizeof(layout), sizeof(layout)) &&
        ValidateInput(layout, key);
}

inline bool SourceStillCurrent(Address image) {
    Key current{};
    const char16_t* path = nullptr;
    unsigned units = 0;
    const auto admitted = LayoutState(image).key;
    return ReadSource(image, current, path, units) && current.nonce == admitted.nonce &&
        current.generation >= admitted.generation && SameMatch(current, admitted);
}

inline bool OldRoundExtracted(Address image, Key previous, Address oldWorld) {
    constexpr Address Snapshots = 0x1452d000, Final = Snapshots + 0x8068;
    const auto sequence = Read<Address>(image, Final);
    return Read<Address>(image, Snapshots + 8) == previous.nonce && sequence && !(sequence & 1) &&
        Read<Address>(image, Final + 8) == 100 && Read<Address>(image, Final + 40) == oldWorld &&
        Read<Address>(image, Final) == sequence;
}

} // namespace dnd_round3701



#include "DeathRound3744.hpp"

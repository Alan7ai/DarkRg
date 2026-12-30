#include "two-module-fixed-native-commit-3659.hpp"
#include "two-module-fixed-resource-preflight-3658.hpp"
#include "two-module-portal-round.hpp"

using portal_round::Address;
using portal_round::Name;
using portal_round::Read;
using portal_round::StreamingList;
using Flush = void (*)(Address, unsigned char);

#ifndef DND_LAYOUT_NONCE
#define DND_LAYOUT_NONCE 1ULL
#endif
#ifndef DND_BATH_ACTOR
#define DND_BATH_ACTOR 2
#endif
#ifndef DND_STABLES_ACTOR
#define DND_STABLES_ACTOR 11
#endif

enum Stage : unsigned { Untouched, ResourcesPrepared, StaticRemovalRequested,
    SlotsSubmitted, ReadyForNativeSpawn, ResourceRejected, AbortLoad };
struct Round {
    unsigned stage, generation;
    Address world, manager;
    NativeSlotArray595 slots;
    Address removed[3];
    Name expected[6];
    unsigned preflightReason, commitRejectMask, earlyGameType, earlyGameInfoBits;
    unsigned readyRejectMask, streamsBeforeFlush, streamsAfterFlush, visibleMask;
    unsigned nativeReady, localGeneration, startOwnerMask;

};
static_assert(sizeof(Round) <= 0x100);
static_assert(__builtin_offsetof(Round, preflightReason) == 0x70);
static_assert(__builtin_offsetof(Round, commitRejectMask) == 0x74);
static_assert(__builtin_offsetof(Round, readyRejectMask) == 0x80);
static_assert(__builtin_offsetof(Round, startOwnerMask) == 0x98);

static Round& Data(Address image) { return *reinterpret_cast<Round*>(image + 0x14562300); }
static portal_round::State& Portals(Address image) {
    return *reinterpret_cast<portal_round::State*>(image + 0x14562400);
}

static bool Pointer(Address address) {
    return address >= 0x10000 && address < 0x0000800000000000ULL && !(address & 7);
}
static bool Live(Address image, Address object) {
    if (!Pointer(object)) return false;
    auto index = Read<unsigned>(object, 0x0C);
    auto count = Read<unsigned>(image, 0xE230008);
    if (index >= count) return false;
    auto chunks = Read<Address>(image, 0xE230000);
    if (!Pointer(chunks)) return false;
    auto chunk = Read<Address>(chunks, (index >> 16) * 8);
    if (!Pointer(chunk)) return false;
    auto item = chunk + (index & 65535) * 24;
    return Read<Address>(item, 8) == object &&
        !(Read<unsigned>(item, 4) & 0x10200000) && !(Read<unsigned>(object, 8) & 0x30);
}
static bool IsA(Address object, Address canonical) {
    if (!Pointer(canonical)) return false;
    auto cls = Read<Address>(object, 0x10);
    if (!Pointer(cls)) return false;
    auto depth = Read<unsigned>(canonical, 0x38), actual = Read<unsigned>(cls, 0x38);
    auto chain = Read<Address>(cls, 0x30);
    return actual <= 128 && depth <= actual && Pointer(chain) &&
        Read<Address>(chain, depth * 8) == canonical + 0x30 &&
        Read<Address>(chain, actual * 8) == cls + 0x30;
}

enum PreflightReason : unsigned {
    NoPreflight, EngineUnavailable, ManagerUnavailable, ManagerClassMismatch,
    ManagerAccepted, ManagerChanged, CacheIdentityMismatch, BathIdentityMismatch,
    StablesIdentityMismatch, SlotPreparationRejected, PreflightAccepted,
    FirstFlushResourcesChanged, FirstFlushStaticMismatch
};

static Address Manager(Address image, unsigned* reason = nullptr) {
    const auto engine = Read<Address>(image, 0xE2B8F60);
    if (!Pointer(engine)) {
        if (reason) *reason = EngineUnavailable;
        return 0;
    }
    const auto manager = Read<Address>(engine, 0x3A0);
    if (!Live(image, manager)) {
        if (reason) *reason = ManagerUnavailable;
        return 0;
    }
    const auto canonical = Read<Address>(image, 0xE41F0C0);
    if (!Pointer(canonical) ||
        (Read<Address>(manager, 0x10) != canonical && !IsA(manager, canonical))) {
        if (reason) *reason = ManagerClassMismatch;
        return 0;
    }
    if (reason) *reason = ManagerAccepted;
    return manager;
}
static FixedRuinsModuleId3658 ModuleId(Address image, unsigned which) {
    return {portal_round::Intern(image, u"DungeonModuleData"),
        which ? portal_round::Intern(image, u"Id_DungeonModule_Ruins_Stables_02") :
                portal_round::Intern(image, u"Id_DungeonModule_Ruins_Bath")};
}
static Address Cached(Address manager, const FixedRuinsModuleId3658& id) {
    using Cache = Address (*)(Address, const FixedRuinsModuleId3658*);
    auto table = Read<Address>(manager, 0);
    return reinterpret_cast<Cache>(Read<Address>(table, 0x310))(manager, &id);
}
static bool ExactModule(Address image, Address asset, const FixedRuinsModuleId3658& id,
                        const Name* expected) {
    return Live(image, asset) && Read<Address>(asset, 0x10) == Read<Address>(image, 0xE423D90) &&
        Read<Name>(asset, 0x18) == id.name && Read<Name>(asset, 0x38) == id.type &&
        Read<unsigned char>(asset, 0x78) == 5 && Read<unsigned>(asset, 0x7C) == 1 &&
        Read<unsigned>(asset, 0x80) == 1 &&
        Read<Name>(asset, 0x98) == expected[0] &&
        Read<Name>(asset, 0xC0) == expected[1] &&
        Read<Name>(asset, 0x138) == expected[2];
}
static bool RecheckAssets(Address image, Round& round) {
    if (round.manager != Manager(image) || !round.slots.data || round.slots.count != 2) return false;
    for (unsigned i = 0; i != 2; ++i) {
        const auto id = ModuleId(image, i);
        auto asset = Cached(round.manager, id);
        if (asset != round.slots.data[i].module || !ExactModule(image, asset, id, round.expected + 3*i)) {
            return false;
        }
    }
    return true;
}
static void FreeUncommitted(Address image, Round& round) {
    if (round.slots.data) reinterpret_cast<SlotFree595>(image + 0x1559A70)(round.slots.data);
    round.slots = {};
}

extern "C" __attribute__((noinline)) void DndFixedPreTravel(
    Address context, Address map, unsigned char absolute, Address options) {
    const Address image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x63DA5D0;
    auto& round = Data(image);
    if (round.stage == Untouched && portal_round::GameThread(image)) {
        round.stage = ResourceRejected;
        round.manager = Manager(image, &round.preflightReason);
        if (round.manager) {
            round.expected[0] = portal_round::Intern(image, u"/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Bath/Ruins_Bath_A");
            round.expected[1] = portal_round::Intern(image, u"/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Bath/Ruins_Bath_D");
            round.expected[2] = portal_round::Intern(image, u"/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Bath/Ruins_Bath_S");
            round.expected[3] = portal_round::Intern(image, u"/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Stables_02/Ruins_Stables_02_A");
            round.expected[4] = portal_round::Intern(image, u"/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Stables_02/Ruins_Stables_02_D");
            round.expected[5] = portal_round::Intern(image, u"/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Stables_02/Ruins_Stables_02_S");
            using Resolve = Address (*)(Address, const FixedRuinsModuleId3658*);
            auto resolve = reinterpret_cast<Resolve>(image + 0x6963E30);
            auto bathId = ModuleId(image, 0), stablesId = ModuleId(image, 1);
            auto bath = resolve(round.manager, &bathId);
            auto stables = resolve(round.manager, &stablesId);
            if (round.manager != Manager(image)) {
                round.preflightReason = ManagerChanged;
            } else if (Cached(round.manager, bathId) != bath || Cached(round.manager, stablesId) != stables) {
                round.preflightReason = CacheIdentityMismatch;
            } else if (!ExactModule(image, bath, bathId, round.expected)) {
                round.preflightReason = BathIdentityMismatch;
            } else if (!ExactModule(image, stables, stablesId, round.expected + 3)) {
                round.preflightReason = StablesIdentityMismatch;
            } else if (PrepareFixedRuinsSlots(reinterpret_cast<void*>(bath), reinterpret_cast<void*>(stables),
                    0, 1, round.slots, reinterpret_cast<SlotInit595>(image + 0x6163C30),
                    reinterpret_cast<SlotCopy595>(image + 0x6163C60),
                    reinterpret_cast<SlotResize595>(image + 0x14E5A00),
                    reinterpret_cast<SlotFree595>(image + 0x1559A70)) != SlotResult595::Prepared) {
                round.preflightReason = SlotPreparationRejected;
            } else {
                round.preflightReason = PreflightAccepted;
                round.stage = ResourcesPrepared;
            }
        }
    }
    reinterpret_cast<void (*)(Address, Address, unsigned char, Address)>(image + 0x307FFD0)(
        context, map, absolute, options);
}

static bool Bounded(const StreamingList& array, int maximum) {
    return array.count >= 0 && array.count <= maximum && array.capacity >= array.count &&
        (array.count == 0 || Pointer(reinterpret_cast<Address>(array.data)));
}
static Name Source(Address stream) {
    Name package;
    __builtin_memcpy(&package, reinterpret_cast<const void*>(stream + 0x5C), sizeof(package));
    return package ? package : Read<Name>(stream, 0x30);
}
static Address TutorialGM(Address image, Address world) {
    auto gm = Read<Address>(world, 0x1A8);
    return Live(image, gm) && Read<Address>(gm, 0) == image + 0xBFCE240 ? gm : 0;
}
static bool ExactStatic(Address image, Address world, Round& round) {
    const auto& streams = Read<StreamingList>(world, 0x90);
    const auto& levels = Read<StreamingList>(world, 0x1C8);
    if (!Bounded(streams, 3) || streams.count != 3 ||
        !Bounded(levels, 1) || levels.count != 1 || !TutorialGM(image, world) ||
        Read<Address>(world, 0x1B0)) return false;
    unsigned matched = 0;
    for (int i = 0; i < streams.count; ++i) {
        auto stream = streams.data[i];
        if (!Live(image, stream) || Read<Address>(stream, 0) != image + 0xAE34808 ||
            Read<Address>(stream, 0x20) != world || Read<Address>(stream, 0x190) ||
            (Read<unsigned char>(stream, 0xF8) & 1)) return false;
        auto name = Source(stream);
        unsigned layer = 0;
        while (layer < 3 && round.expected[layer] != name) ++layer;
        if (layer == 3 || (matched & (1u << layer))) return false;
        matched |= 1u << layer;
        round.removed[i] = stream;
    }
    return matched == 7;
}

extern "C" __attribute__((noinline)) void DndFixedFirstFlush(Address world, unsigned char type) {
    const Address image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x3980E26;
    auto& round = Data(image);
    if (round.stage == ResourcesPrepared && portal_round::GameThread(image) && TutorialGM(image, world)) {
        const bool assetsReady = RecheckAssets(image, round);
        if (type == 2 && assetsReady && ExactStatic(image, world, round)) {
            round.world = world;
            round.stage = StaticRemovalRequested;
            using Remove = void (*)(Address, unsigned char);
            auto remove = reinterpret_cast<Remove>(image + 0x3218D00);
            for (auto stream : round.removed) remove(stream, 1);
        } else {
            FreeUncommitted(image, round);
            round.preflightReason = assetsReady ? FirstFlushStaticMismatch : FirstFlushResourcesChanged;
            round.stage = ResourceRejected;
        }
    }
    reinterpret_cast<Flush>(image + 0x1500A400)(world, type);
}

static bool OldStreamsGone(Address world, const Round& round) {
    const auto& streams = Read<StreamingList>(world, 0x90);
    const auto& levels = Read<StreamingList>(world, 0x1C8);
    if (!Bounded(streams, 32) || !Bounded(levels, 1) || levels.count != 1) return false;
    for (int i = 0; i < streams.count; ++i) {
        auto item = streams.data[i];
        if (!Pointer(item)) return false;
        for (auto old : round.removed) if (item == old) return false;
        auto source = Source(item);
        for (unsigned n = 0; n != 3; ++n) if (source == round.expected[n]) return false;
    }
    return true;
}
static bool Ready(Address image, Address world, Round& round, Address gm) {
    const auto& streams = Read<StreamingList>(world, 0x90);
    const auto& levels = Read<StreamingList>(world, 0x1C8);
    if (!Bounded(streams, 32) || !Bounded(levels, 32)) {
        round.readyRejectMask |= 1;
        return false;
    }
    if (Read<int>(gm, 0x6B8) != -1) round.readyRejectMask |= 2;
    Address moduleLevels[6]{};
    unsigned matched = 0;
    auto visible = reinterpret_cast<unsigned char (*)(Address)>(image + 0x320CE30);
    for (int i = 0; i < streams.count; ++i) {
        auto stream = streams.data[i];
        if (!Live(image, stream)) {
            round.readyRejectMask |= 4;
            continue;
        }
        auto source = Source(stream);
        unsigned layer = 0;
        while (layer < 6 && round.expected[layer] != source) ++layer;
        if (layer == 6) continue;
        auto level = Read<Address>(stream, 0x190);
        if ((matched & (1u << layer)) || Read<Address>(stream, 0x20) != world ||
            !IsA(stream, Read<Address>(image, 0xE423898))) {
            round.readyRejectMask |= 8;
            continue;
        }
        matched |= 1u << layer;
        if (!Live(image, level) || Read<Address>(level, 0xC8) != world) {
            round.readyRejectMask |= 16;
            continue;
        }
        if (visible(stream)) round.visibleMask |= 1u << layer;
        else round.readyRejectMask |= 32;
        bool member = false;
        for (int j = 0; j < levels.count; ++j) member |= levels.data[j] == level;
        for (auto known : moduleLevels) if (known == level) member = false;
        if (!member) round.readyRejectMask |= 64;
        moduleLevels[layer] = level;
    }
    if (matched != 63) round.readyRejectMask |= 128;
    auto respawn = Read<Address>(gm, 0x6D0);
    if (respawn && (!Live(image, respawn) ||
        (Read<Address>(respawn, 0x20) != moduleLevels[1] &&
         Read<Address>(respawn, 0x20) != moduleLevels[4]))) round.readyRejectMask |= 1024;
    if (round.readyRejectMask) return false;

    // Tutorial's inherited +960 is the native post-load StartArray refill.
    auto table = Read<Address>(gm, 0);
    auto fill = Read<Address>(table, 0x960);
    if (fill != image + 0x666E020) {
        round.readyRejectMask |= 256;
        return false;
    }
    reinterpret_cast<void (*)(Address)>(fill)(gm);
    const auto& starts = Read<StreamingList>(gm, 0x4A0);
    if (!Bounded(starts, 64)) {
        round.readyRejectMask |= 256;
        return false;
    }
    unsigned owners = 0;
    for (int i = 0; i < starts.count; ++i) {
        auto start = starts.data[i];
        if (!Live(image, start)) {
            round.readyRejectMask |= 256;
            return false;
        }
        auto owner = Read<Address>(start, 0x20);
        if (owner == moduleLevels[1]) owners |= 1;
        if (owner == moduleLevels[4]) owners |= 2;
    }
    round.startOwnerMask = owners;
    if (!owners) {
        round.readyRejectMask |= 256;
        return false;
    }
    reinterpret_cast<void (*)(Address)>(image + 0x652BDB0)(gm);
    return true;
}

extern "C" __attribute__((noinline)) void DndFixedSecondFlush(Address world, unsigned char type) {
    const Address image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x3980EBD;
    auto& round = Data(image);
    const auto flush = reinterpret_cast<Flush>(image + 0x1500A447);
    if (round.stage != StaticRemovalRequested || round.world != world) {
        flush(world, type);
        return;
    }
    auto gm = TutorialGM(image, world);
    auto gs = Read<Address>(world, 0x1B0);
    FixedRuinsTicket3659 ticket{reinterpret_cast<void*>(world), reinterpret_cast<void*>(gm),
        reinterpret_cast<void*>(gs), 1, true, false};
    portal_round::Input input{DND_LAYOUT_NONCE, 1, DND_BATH_ACTOR, DND_STABLES_ACTOR};
    if (type == 2 && gm && Live(image, gs) && IsA(gs, Read<Address>(image, 0xE423C58)) &&
        OldStreamsGone(world, round) && RecheckAssets(image, round) &&
        portal_round::Arm(image, Portals(image), world, input)) {
        round.earlyGameType = Read<unsigned char>(gs, 0x724);
        round.earlyGameInfoBits = (Read<Address>(gm, 0x600) ? 1u : 0u) |
            (Read<Address>(gs, 0x740) ? 2u : 0u) |
            (Read<unsigned>(gs, 0x984) || Read<unsigned>(gs, 0x988) ? 4u : 0u) |
            (Read<unsigned>(gs, 0xB4C) || Read<unsigned char>(gs, 0xB50) ? 8u : 0u) |
            (Read<unsigned>(gs, 0xCB8) ? 16u : 0u);
        if (CommitFixedRuins3659(ticket, round.slots,
            reinterpret_cast<FixedRuinsConsume3659>(image + 0x668C780),
            reinterpret_cast<FixedRuinsExcluded3659>(image + 0x63E4610),
            Read<unsigned char>(image, 0xE2330D8) != 0,
            reinterpret_cast<SlotReference595>(image + 0x1957820), round.commitRejectMask) ==
                FixedRuinsCommit3659::Submitted) {
            round.generation = ticket.generation;
            round.stage = SlotsSubmitted;
        }
    }
    const bool submitted = round.stage == SlotsSubmitted;
    round.streamsBeforeFlush = Read<StreamingList>(world, 0x90).count;
    // Engine mode 1 advances stream requests and waits for async packages.
    // Stock tutorial mode 2 only performs visibility work on existing levels.
    flush(world, submitted ? 1 : type);
    round.streamsAfterFlush = Read<StreamingList>(world, 0x90).count;
    if (submitted && Read<Address>(world, 0x1B0) == gs) {
        round.nativeReady = Read<unsigned char>(gs, 0x991);
        round.localGeneration = Read<unsigned>(gs, 0xB4C);
    }
    if (submitted && Read<Address>(world, 0x1B0) == gs && Ready(image, world, round, gm)) {
        round.stage = ReadyForNativeSpawn;
    } else {
        FreeUncommitted(image, round);
        if (Portals(image).world == world) portal_round::Retire(image, Portals(image), world, input);
        round.stage = AbortLoad;
    }
}

extern "C" __attribute__((noinline)) Address DndFixedPortalCopy(Address destination, Address row) {
    const Address image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x666EDA5;
    if (!Portals(image).world) {
        return reinterpret_cast<Address (*)(Address, Address)>(image + 0x1500AB84)(destination, row);
    }
    return portal_round::CopyRow(image, Portals(image), destination, row);
}

using RoleU64 = unsigned long long;
#include "two-block-seams-grade0.hpp"

extern "C" __attribute__((noinline)) void DndFixedGradeSet(void* spawner, void* resource, int grade) {
    const Address image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x666F9D4;
    DndTutorialSpawnerGrade3520(spawner, resource, grade, image);
}
extern "C" __attribute__((noinline)) void DndFixedGradeDirectA(void* resource, int grade, void* output) {
    const Address image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x666DFA2;
    DndTutorialSpawnerGradeDirect(resource, grade, output, image);
}
extern "C" __attribute__((noinline)) void DndFixedGradeDirectB(void* resource, int grade, void* output) {
    const Address image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x6661078;
    DndTutorialSpawnerGradeDirect(resource, grade, output, image);
}




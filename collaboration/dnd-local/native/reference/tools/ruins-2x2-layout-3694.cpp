#include "two-module-fixed-resource-preflight-3658.hpp"
#include "two-module-portal-round.hpp"
#include "ruins-2x2-plan-contract-3694.hpp"

using portal_round::Address;
using portal_round::Name;
using portal_round::Read;
using portal_round::StreamingList;
using Flush = void (*)(Address, unsigned char);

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
    Address environmentStream;
};
static_assert(sizeof(Round) <= 0x100);
static_assert(__builtin_offsetof(Round, environmentStream) == 0xA0);
static_assert(__builtin_offsetof(Round, preflightReason) == 0x70);
static_assert(__builtin_offsetof(Round, commitRejectMask) == 0x74);
static_assert(__builtin_offsetof(Round, readyRejectMask) == 0x80);
static_assert(__builtin_offsetof(Round, startOwnerMask) == 0x98);

static Round& Data(Address image) { return *reinterpret_cast<Round*>(image + 0x14562300); }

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
static bool Bounded(const StreamingList& array, int maximum) {
    return array.count >= 0 && array.count <= maximum && array.capacity >= array.count &&
        (array.count == 0 || Pointer(reinterpret_cast<Address>(array.data)));
}
static Name Source(Address stream) {
    Name package;
    __builtin_memcpy(&package, reinterpret_cast<const void*>(stream + 0x5C), sizeof(package));
    return package ? package : Read<Name>(stream, 0x30);
}
#include "ruins-5x5-runtime-assets.hpp"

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
    ManagerAccepted, ManagerChanged, CacheIdentityMismatch, ModuleIdentityMismatch,
    ReservedPreflightReason, SlotPreparationRejected, PreflightAccepted,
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
static FixedRuinsModuleId3658 ModuleId(Address image, const ModuleSpec& spec) {
    return {portal_round::Intern(image, u"DungeonModuleData"), InternPlanName(image, spec.id)};
}

static Address Cached(Address manager, const FixedRuinsModuleId3658& id) {
    using Cache = Address (*)(Address, const FixedRuinsModuleId3658*);
    const auto table = Read<Address>(manager, 0);
    return reinterpret_cast<Cache>(Read<Address>(table, 0x310))(manager, &id);
}

static bool ExactModule(Address image, Address asset, const FixedRuinsModuleId3658& id,
                        const ModuleSpec& spec, const Name* expected) {
    return Live(image, asset) && Read<Address>(asset, 0x10) == Read<Address>(image, 0xE423D90) &&
        id.name && id.type && Read<Name>(asset, 0x18) == id.name && Read<Name>(asset, 0x38) == id.type &&
        Read<unsigned char>(asset, 0x78) == 5 && Read<unsigned>(asset, 0x7C) == spec.width &&
        Read<unsigned>(asset, 0x80) == spec.height &&
        expected[0] && Read<Name>(asset, 0x98) == expected[0] &&
        expected[1] && Read<Name>(asset, 0xC0) == expected[1] &&
        expected[2] && Read<Name>(asset, 0x138) == expected[2];
}

static bool RecheckAssets(Address image, Round& round) {
    if (round.manager != Manager(image) || !round.slots.data || round.slots.count != ModuleCount ||
        round.slots.capacity < ModuleCount) return false;
    const auto& assets = Assets(image);
    for (unsigned i = 0; i < ModuleCount; ++i) {
        const auto id = ModuleId(image, Plan[i]);
        const auto asset = Cached(round.manager, id);
        const auto& slot = round.slots.data[i];
        if (asset != slot.module || !ExactModule(image, asset, id, Plan[i], assets.packages + 3*i)) {
            return false;
        }
    }
    return true;
}

static void FreeUncommitted(Address image, Round& round) {
    if (round.slots.data) reinterpret_cast<SlotFree595>(image + 0x1559A70)(round.slots.data);
    round.slots = {};
}

static bool PrepareSlots(Address image, Round& round) {
    if (round.slots.data || round.slots.count || round.slots.capacity) return false;
    auto& assets = Assets(image);
    using Resolve = Address (*)(Address, const FixedRuinsModuleId3658*);
    const auto resolve = reinterpret_cast<Resolve>(image + 0x6963E30);
    const auto init = reinterpret_cast<SlotInit595>(image + 0x6163C30);
    NativeLayoutSlot595 slots[ModuleCount];
    for (unsigned i = 0; i < ModuleCount; ++i) {
        const auto& spec = Plan[i];
        const auto id = ModuleId(image, spec);
        if (!id.name || !id.type) return false;
        for (unsigned j = 0; j < 3; ++j) {
            assets.packages[3*i+j] = InternPlanName(image, spec.package[j]);
        }
        const auto asset = resolve(round.manager, &id);
        if (round.manager != Manager(image)) {
            round.preflightReason = ManagerChanged;
            return false;
        }
        if (Cached(round.manager, id) != asset) {
            round.preflightReason = CacheIdentityMismatch;
            return false;
        }
        if (!ExactModule(image, asset, id, spec, assets.packages + 3*i)) {
            round.preflightReason = ModuleIdentityMismatch;
            return false;
        }
        auto& slot = slots[i];
        __builtin_memset(&slot, 0, sizeof(slot));
        init(&slot);
        if (slot.module || slot.x != -1 || slot.y != -1 || slot.rotation || slot.exitDisabled) return false;
        slot.module = asset;
        slot.x = spec.x;
        slot.y = spec.y;
        slot.rotation = spec.rotation;
    }
    const auto resize = reinterpret_cast<SlotResize595>(image + 0x14E5A00);
    resize(24, 8, ModuleCount, 0, &round.slots, ModuleCount, &round.slots.capacity);
    const auto copy = reinterpret_cast<SlotCopy595>(image + 0x6163C60);
    if (!round.slots.data || round.slots.capacity < ModuleCount ||
        !copy(round.slots.data, slots, ModuleCount)) {
        FreeUncommitted(image, round);
        return false;
    }
    for (unsigned i = 0; i < ModuleCount; ++i) {
        const auto& actual = round.slots.data[i];
        const auto& expected = slots[i];
        if (actual.module != expected.module || actual.x != expected.x || actual.y != expected.y ||
            actual.rotation != expected.rotation || actual.exitDisabled) {
            FreeUncommitted(image, round);
            return false;
        }
    }
    round.slots.count = ModuleCount;
    return true;
}

extern "C" __attribute__((noinline)) void DndFixedPreTravel(
    Address context, Address map, unsigned char absolute, Address options) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x63DA5D0;
    auto& round = Data(image);
    if (round.stage == Untouched && portal_round::GameThread(image)) {
        round.stage = ResourceRejected;
        round.manager = Manager(image, &round.preflightReason);
        if (round.manager) {
            // Exact static host layer names, independent of which modules were drawn.
            round.expected[0] = portal_round::Intern(image, u"/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Bath/Ruins_Bath_A");
            round.expected[1] = portal_round::Intern(image, u"/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Bath/Ruins_Bath_D");
            round.expected[2] = portal_round::Intern(image, u"/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Bath/Ruins_Bath_S");
            round.preflightReason = SlotPreparationRejected;
            if (PrepareSlots(image, round)) {
                round.preflightReason = PreflightAccepted;
                round.stage = ResourcesPrepared;
            }
        }
    }
    reinterpret_cast<void (*)(Address, Address, unsigned char, Address)>(image + 0x307FFD0)(
        context, map, absolute, options);
}

static Address TutorialGM(Address image, Address world) {
    auto gm = Read<Address>(world, 0x1A8);
    return Live(image, gm) && Read<Address>(gm, 0) == image + 0xBFCE240 ? gm : 0;
}
#include "ruins-5x5-runtime-sky-streaming.hpp"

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

static bool Ready(Address image, Address world, Round& round, Address gm) {
    const auto& streams = Read<StreamingList>(world, 0x90);
    const auto& levels = Read<StreamingList>(world, 0x1C8);
    if (!Bounded(streams, StreamBound) || !Bounded(levels, StreamBound)) {
        round.readyRejectMask |= 1;
        return false;
    }
    if (Read<int>(gm, 0x6B8) != -1) round.readyRejectMask |= 2;
    // Keep zeroing inline in this freestanding image append.
    volatile Address moduleLevels[LayerCount];
    for (auto& level : moduleLevels) level = 0;
    auto& assets = Assets(image);
    auto visible = reinterpret_cast<unsigned char (*)(Address)>(image + 0x320CE30);
    for (int i = 0; i < streams.count; ++i) {
        auto stream = streams.data[i];
        if (!Live(image, stream)) {
            round.readyRejectMask |= 4;
            continue;
        }
        auto source = Source(stream);
        unsigned layer = 0;
        while (layer < LayerCount && assets.packages[layer] != source) ++layer;
        if (layer == LayerCount) continue;
        auto level = Read<Address>(stream, 0x190);
        const auto word = layer / 32, bit = 1u << (layer % 32);
        if ((assets.matchedWords[word] & bit) || Read<Address>(stream, 0x20) != world ||
            !IsA(stream, Read<Address>(image, 0xE423898))) {
            round.readyRejectMask |= 8;
            continue;
        }
        assets.matchedWords[word] |= bit;
        ++assets.matchedCount;
        if (!Live(image, level) || Read<Address>(level, 0xC8) != world) {
            round.readyRejectMask |= 16;
            continue;
        }
        if (visible(stream)) {
            assets.visibleWords[word] |= bit;
            ++assets.visibleCount;
            // Preserve the original reader's low 32 visibility bits.
            round.visibleMask = assets.visibleWords[0];
        } else {
            round.readyRejectMask |= 32;
        }
        bool member = false;
        for (int j = 0; j < levels.count; ++j) member |= levels.data[j] == level;
        for (auto known : moduleLevels) if (known == level) member = false;
        if (!member) round.readyRejectMask |= 64;
        moduleLevels[layer] = level;
    }
    if (assets.matchedCount != LayerCount) round.readyRejectMask |= 128;
    if (!EnvironmentReady(image, world, round)) round.readyRejectMask |= 2048;
    auto respawn = Read<Address>(gm, 0x6D0);
    if (respawn) {
        bool owned = false;
        if (Live(image, respawn)) {
            const auto owner = Read<Address>(respawn, 0x20);
            for (unsigned i = 0; i < ModuleCount; ++i) {
                owned |= owner == moduleLevels[3*i] || owner == moduleLevels[3*i+1];
            }
        }
        if (!owned) round.readyRejectMask |= 1024;
    }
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
    if (!Bounded(starts, 512)) {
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
        for (unsigned j = 0; j < ModuleCount; ++j) {
            if (owner == moduleLevels[3*j] || owner == moduleLevels[3*j+1]) owners |= 1u << j;
        }
    }
    round.startOwnerMask = owners;
    if (!owners) {
        round.readyRejectMask |= 256;
        return false;
    }
    reinterpret_cast<void (*)(Address)>(image + 0x652BDB0)(gm);
    return true;
}

using FixedRuinsConsume3659 = void (*)(void*, const NativeSlotArray595*);
using FixedRuinsExcluded3659 = SlotU8 (*)(void*);

enum class FixedRuinsCommit3659 { Rejected, Submitted };

struct FixedRuinsTicket3659 {
    void* world;
    void* gameMode;
    void* gameState;
    SlotU32 generation;
    bool removedExactStaticLayers;
    bool committed;
};

template<class T>
inline T& FixedRuinsField3659(void* object, unsigned offset) {
    return *reinterpret_cast<T*>(static_cast<unsigned char*>(object) + offset);
}

inline bool FixedRuinsEmptyArray3659(void* object, unsigned offset) {
    const auto& array = FixedRuinsField3659<NativeSlotArray595>(object, offset);
    return !array.data && !array.count && !array.capacity;
}

// Entry contract: game thread, between InitializeActorsForPlay and second
// LoadMap streaming flush, canonical live World/GM/GS checked by caller.
// Prepared assets must remain retained by their native owners through commit.
// The caller owns a monotonic, nonzero generation and proves absence of
// the removed streaming objects before setting removedExactStaticLayers.
inline FixedRuinsCommit3659 CommitFixedRuins3659(
    FixedRuinsTicket3659& ticket, NativeSlotArray595& prepared,
    FixedRuinsConsume3659 consume, FixedRuinsExcluded3659 excluded,
    bool referenceBarrierActive, SlotReference595 reference, SlotU32& rejectMask) {
    rejectMask = 0;
    void* const state = ticket.gameState;
    if (!ticket.world || !ticket.gameMode || !state || !ticket.generation ||
        !ticket.removedExactStaticLayers || ticket.committed || !consume || !excluded ||
        (referenceBarrierActive && !reference) ||
        !prepared.data || prepared.count != ModuleCount || prepared.capacity < ModuleCount) {
        rejectMask = 1;
        return FixedRuinsCommit3659::Rejected;
    }
    for (unsigned i = 0; i < ModuleCount; ++i) {
        const auto& slot = prepared.data[i];
        const auto& spec = Plan[i];
        if (!slot.module || slot.x != spec.x || slot.y != spec.y ||
            slot.rotation != spec.rotation || slot.exitDisabled) {
            rejectMask = 2;
            return FixedRuinsCommit3659::Rejected;
        }
        for (unsigned j = 0; j < i; ++j) {
            if (slot.module == prepared.data[j].module) {
                rejectMask = 2;
                return FixedRuinsCommit3659::Rejected;
            }
        }
    }
    const auto nativeGameType = FixedRuinsField3659<SlotU8>(state, 0x724);
    const auto dungeonState = FixedRuinsField3659<void*>(ticket.gameMode, 0x600);
    const bool wrongOwner =
        FixedRuinsField3659<void*>(ticket.world, 0x1A8) != ticket.gameMode ||
        FixedRuinsField3659<void*>(ticket.world, 0x1B0) != state ||
        FixedRuinsField3659<void*>(ticket.gameMode, 0x308) != state ||
        (dungeonState && dungeonState != state) ||
        FixedRuinsField3659<void*>(state, 0x2B0) != ticket.gameMode;
    if (wrongOwner) rejectMask |= 4;
    if (nativeGameType > 1) rejectMask |= 8;
    if (FixedRuinsField3659<SlotU8>(state, 0x991)) rejectMask |= 16;
    if (FixedRuinsField3659<SlotU32>(state, 0xB48) ||
        FixedRuinsField3659<SlotU32>(state, 0xB54)) rejectMask |= 32;
    if (FixedRuinsField3659<int>(state, 0xB60) ||
        FixedRuinsField3659<int>(state, 0xB70) ||
        FixedRuinsField3659<int>(state, 0xB80)) rejectMask |= 64;
    if (!FixedRuinsEmptyArray3659(state, 0xBB8)) rejectMask |= 128;
    // Native C90 lookup at 667A795 compares sparse Num to NumFreeIndices.
    if (FixedRuinsField3659<int>(state, 0xC98) !=
        FixedRuinsField3659<int>(state, 0xCC4)) rejectMask |= 256;
    if (excluded(state)) rejectMask |= 512;
    if (rejectMask) return FixedRuinsCommit3659::Rejected;

    if (referenceBarrierActive) {
        for (unsigned i = 0; i < ModuleCount; ++i) {
            reference(reinterpret_cast<void*>(prepared.data[i].module));
        }
    }
    // DCGameInfo native initializer 6326B6F sets ordinary GameType to 1.
    if (!nativeGameType) FixedRuinsField3659<SlotU8>(state, 0x724) = 1;
    FixedRuinsField3659<SlotU32>(state, 0x984) = GridWidth;
    FixedRuinsField3659<SlotU32>(state, 0x988) = GridHeight;
    FixedRuinsField3659<SlotU32>(state, 0xB48) = ticket.generation;
    FixedRuinsField3659<NativeSlotArray595>(state, 0xBB8) = prepared;
    prepared = {};
    ticket.committed = true;
    NativeSlotArray595 oldSlots{};
    consume(state, &oldSlots);
    return FixedRuinsCommit3659::Submitted;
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
    if (type == 2 && gm && Live(image, gs) && IsA(gs, Read<Address>(image, 0xE423C58)) &&
        OldStreamsGone(image, world, round) && RecheckAssets(image, round) &&
        ArmPortals(image, world)) {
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
        if (Assets(image).portalWorld == world && portal_round::GameThread(image)) Assets(image).portalWorld = 0;
        round.stage = AbortLoad;
    }
}

extern "C" __attribute__((noinline)) Address DndFixedPortalCopy(Address destination, Address row) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x666EDA5;
    if (!Assets(image).portalWorld) {
        return reinterpret_cast<Address (*)(Address, Address)>(image + 0x1500AB84)(destination, row);
    }
    return CopyPortalRow(image, destination, row);
}


static_assert(__builtin_offsetof(LayoutAssets, portalWorld) == 0xA8);
static_assert(__builtin_offsetof(LayoutAssets, qualifiedCopies) == 0xB0);
static_assert(__builtin_offsetof(LayoutAssets, portals) == 0xB8);
static_assert(sizeof(portal_round::Block) == 40);

#pragma once
#include <cstdint>

namespace portal_round {

using Address = std::uintptr_t;
using Name = std::uint64_t;

// Controller publishes a fresh nonce for each committed layout generation.
// Actor numbers use the native FName representation: C_29 is number 30.
struct Input {
    std::uint64_t nonce;
    std::uint32_t generation;
    std::uint32_t bathActorNumber;
    std::uint32_t stablesActorNumber;
};

enum class Result : std::uint32_t {
    AwaitingCopy, BoundOriginalRowRejected, PropsPathReplaced
};

struct Block {
    Name sourcePackage;
    Name placementName;
    Address level;
    Address actor;
    Result result;
};

struct State {
    Input input;
    Address world;
    Name placementClass;
    Name floorPackage;
    Name floorObject;
    Name pedestalPackage;
    Name pedestalObject;
    std::uint32_t qualifiedCopies;
    Block blocks[2];
};
static_assert(sizeof(Input) == 24);
static_assert(sizeof(State) == 160);

template<typename T>
static const T& Read(Address pointer, unsigned offset) {
    return *reinterpret_cast<const T*>(pointer + offset);
}

template<unsigned Count>
static Name Intern(Address image, const char16_t (&value)[Count]) {
    using Init = void (*)(Name*, unsigned, const char16_t*, unsigned);
    Name name = 0;
    reinterpret_cast<Init>(image + 0x16bfc70)(&name, Count - 1, value, 1);
    return name;
}

static bool GameThread(Address image) {
    return reinterpret_cast<bool (*)()>(image + 0x1562d30)();
}

static bool ValidBath(std::uint32_t number) {
    return number == 2 || number == 3 || (number >= 8 && number <= 10) ||
           (number >= 13 && number <= 34);
}

// Call from the accepted layout commit on the game thread, before the first
// native preparation of its original placements. Repeating an arm call
// cannot clear an already armed round or any consumed block.
static bool Arm(Address image, State& state, Address world, const Input& input) {
    if (!world || state.world || !input.nonce || input.nonce == state.input.nonce ||
        !input.generation || !ValidBath(input.bathActorNumber) ||
        input.stablesActorNumber < 11 || input.stablesActorNumber > 22 ||
        !GameThread(image)) {
        return false;
    }
    const Name placement = Intern(image, u"BP_GameSpawner_C");
    const Name bath = Intern(image, u"/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Bath/Ruins_Bath_A");
    const Name stables = Intern(image, u"/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Stables_02/Ruins_Stables_02_A");
    const Name floorPackage = Intern(image, u"/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_FloorPortal");
    const Name floorObject = Intern(image, u"Id_Props_FloorPortal");
    const Name pedestalPackage = Intern(image, u"/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollEscape");
    const Name pedestalObject = Intern(image, u"Id_Props_PedestalPortalScrollEscape");
    if (!placement || !bath || !stables || !floorPackage || !floorObject ||
        !pedestalPackage || !pedestalObject) {
        return false;
    }
    state.input = input;
    state.placementClass = placement;
    state.floorPackage = floorPackage;
    state.floorObject = floorObject;
    state.pedestalPackage = pedestalPackage;
    state.pedestalObject = pedestalObject;
    state.qualifiedCopies = 0;
    state.blocks[0] = {bath, placement | (Name(input.bathActorNumber) << 32), 0, 0, Result::AwaitingCopy};
    state.blocks[1] = {stables, placement | (Name(input.stablesActorNumber) << 32), 0, 0, Result::AwaitingCopy};
    state.world = world;
    return true;
}

// Call only on accepted old-layout retirement. Preserve the previous nonce
// and observations until a fresh, explicitly authorized commit.
static bool Retire(Address image, State& state, Address world, const Input& input) {
    if (!state.world || state.world != world || state.input.nonce != input.nonce ||
        state.input.generation != input.generation || !GameThread(image)) {
        return false;
    }
    state.world = 0;
    return true;
}

struct StreamingList {
    const Address* data;
    std::int32_t count;
    std::int32_t capacity;
};

static Name PlacementSource(Address world, Address level) {
    const auto& streams = Read<StreamingList>(world, 0x90);
    if (!streams.data || streams.count <= 0 || streams.count > 32 ||
        streams.capacity < streams.count) {
        return 0;
    }
    Name matched = 0;
    for (int index = 0; index < streams.count; ++index) {
        const Address stream = streams.data[index];
        if (!stream || Read<Address>(stream, 0x190) != level) {
            continue;
        }
        if (matched) {
            return 0;
        }
        const Name packageToLoad = Read<Name>(stream, 0x5c);
        matched = packageToLoad ? packageToLoad : Read<Name>(stream, 0x30);
        if (!matched) {
            return 0;
        }
    }
    return matched;
}

// RCX points to actual DCGameSpawner +390 at original callsite 666EDA0.
// Preserve the original row copy on every call, including all rejected cases.
static Address CopyRow(Address image, State& state, Address destination, Address row) {
    const auto copy = reinterpret_cast<Address (*)(Address, Address)>(image + 0x665c710);
    const Address result = copy(destination, row);
    if (!GameThread(image) || !state.world) {
        return result;
    }
    ++state.qualifiedCopies;
    const Address actor = destination - 0x390;
    const Name name = Read<Name>(actor, 0x18);
    if (name != state.blocks[0].placementName && name != state.blocks[1].placementName) {
        return result;
    }
    const Address actorClass = Read<Address>(actor, 0x10);
    if (!actorClass || Read<Name>(actorClass, 0x18) != state.placementClass) {
        return result;
    }
    const Address level = Read<Address>(actor, 0x20);
    const Address world = reinterpret_cast<Address (*)(Address)>(image + 0x63e1d70)(actor);
    if (!level || world != state.world) {
        return result;
    }
    const Name source = PlacementSource(world, level);
    for (auto& block : state.blocks) {
        if (block.result != Result::AwaitingCopy || name != block.placementName ||
            !source || source != block.sourcePackage) {
            continue;
        }
        block.actor = actor;
        block.level = level;
        block.result = Result::BoundOriginalRowRejected;
        auto* names = reinterpret_cast<Name*>(destination + 0x90);
        // Exact 3657 preconditions: preserve the empty weak sentinel and
        // leave the original engine-owned empty subpath FString alone.
        if (Read<std::int32_t>(destination, 0x8c) == 0 && names[0] == state.floorPackage &&
            names[1] == state.floorObject && Read<std::int32_t>(destination, 0xa8) == 0) {
            names[0] = state.pedestalPackage;
            names[1] = state.pedestalObject;
            block.result = Result::PropsPathReplaced;
        }
        break;
    }
    return result;
}

}

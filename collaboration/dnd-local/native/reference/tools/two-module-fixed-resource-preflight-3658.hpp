#pragma once
#include "two-module-fixed-native-slots.hpp"

struct FixedRuinsModuleId3658 {
    SlotU64 type;
    SlotU64 name;
};
static_assert(sizeof(FixedRuinsModuleId3658) == 16);

using FixedRuinsFindName3658 = void (*)(void*, SlotU32, const char16_t*, SlotU32);
using FixedRuinsResolve3658 = void* (*)(void*, const FixedRuinsModuleId3658*);
using FixedRuinsLive3658 = bool (*)(const void*);

struct FixedRuinsPreflight3658 {
    void* manager;
    const void* moduleClass;
    FixedRuinsFindName3658 makeName;
    FixedRuinsResolve3658 resolve;
    FixedRuinsLive3658 live;
    SlotInit595 initSlot;
    SlotCopy595 copySlots;
    SlotResize595 resizeSlots;
    SlotFree595 freeSlots;
};

template<unsigned long long N>
inline SlotU64 FixedRuinsMakeName3658(
    FixedRuinsFindName3658 makeName, const char16_t (&text)[N]) {
    SlotU64 result = 0;
    makeName(&result, static_cast<SlotU32>(N - 1), text, 1);
    return result;
}

inline bool FixedRuinsVerifyAsset3658(
    const FixedRuinsPreflight3658& api, const FixedRuinsModuleId3658& id,
    const void* object) {
    if (!object || !api.live(object)) return false;
    const auto bytes = static_cast<const unsigned char*>(object);
    return *reinterpret_cast<const void* const*>(bytes + 0x10) == api.moduleClass &&
        *reinterpret_cast<const SlotU64*>(bytes + 0x18) == id.name &&
        *reinterpret_cast<const SlotU64*>(bytes + 0x38) == id.type &&
        bytes[0x78] == 5 &&
        *reinterpret_cast<const SlotU32*>(bytes + 0x7C) == 1 &&
        *reinterpret_cast<const SlotU32*>(bytes + 0x80) == 1;
}

// Game-thread caller must prove the manager and class identities, native calls,
// module lifetime across resolution and commit, and exact normal A/D/S refs.
// This stages owned slots only. Caller frees them if native submission never occurs.
inline SlotResult595 PrepareFixedRuinsResources3658(
    const FixedRuinsPreflight3658& api, NativeSlotArray595& output) {
    if (!api.manager || !api.moduleClass || !api.makeName || !api.resolve ||
        !api.live || !api.initSlot || !api.copySlots || !api.resizeSlots || !api.freeSlots) {
        return SlotResult595::InvalidContract;
    }
    if (output.data || output.count || output.capacity) return SlotResult595::TargetNotEmpty;
    const auto type = FixedRuinsMakeName3658(api.makeName, u"DungeonModuleData");
    const FixedRuinsModuleId3658 bath{type,
        FixedRuinsMakeName3658(api.makeName, u"Id_DungeonModule_Ruins_Bath")};
    const FixedRuinsModuleId3658 stables{type,
        FixedRuinsMakeName3658(api.makeName, u"Id_DungeonModule_Ruins_Stables_02")};
    if (!bath.type || !bath.name || !stables.name || bath.name == stables.name) {
        return SlotResult595::InvalidContract;
    }
    auto* bathAsset = api.resolve(api.manager, &bath);
    auto* stablesAsset = api.resolve(api.manager, &stables);
    if (!FixedRuinsVerifyAsset3658(api, bath, bathAsset) ||
        !FixedRuinsVerifyAsset3658(api, stables, stablesAsset)) {
        return SlotResult595::InvalidContract;
    }
    return PrepareFixedRuinsSlots(
        bathAsset, stablesAsset, 0, 1, output,
        api.initSlot, api.copySlots, api.resizeSlots, api.freeSlots);
}

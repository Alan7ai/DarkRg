#pragma once

// The 3686 grade wrapper and existing fault gate still consume Round at
// 0x14562300. This separate record replaces the older two-portal record.
struct LayoutAssets {
    unsigned matchedWords[3], visibleWords[3];
    unsigned matchedCount, visibleCount;
    Name packages[LayerCount];
    Name placementClass, floorPackage, floorObject, pedestalPackage, pedestalObject;
    Address portalWorld;
    unsigned qualifiedCopies;
    portal_round::Block portals[ModuleCount];
};
static_assert(sizeof(LayoutAssets) <= 0xC00);

static LayoutAssets& Assets(Address image) {
    return *reinterpret_cast<LayoutAssets*>(image + 0x14562400);
}

static Name InternPlanName(Address image, const char16_t* text) {
    unsigned size = 0;
    while (text[size]) ++size;
    Name name = 0;
    using Init = void (*)(Name*, unsigned, const char16_t*, unsigned);
    reinterpret_cast<Init>(image + 0x16BFC70)(&name, size, text, 1);
    return name;
}

static bool ArmPortals(Address image, Address world) {
    auto& assets = Assets(image);
    if (!world || assets.portalWorld || !portal_round::GameThread(image)) return false;
    assets.placementClass = portal_round::Intern(image, u"BP_GameSpawner_C");
    assets.floorPackage = portal_round::Intern(image, u"/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_FloorPortal");
    assets.floorObject = portal_round::Intern(image, u"Id_Props_FloorPortal");
    assets.pedestalPackage = portal_round::Intern(image, u"/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollEscape");
    assets.pedestalObject = portal_round::Intern(image, u"Id_Props_PedestalPortalScrollEscape");
    if (!assets.placementClass || !assets.floorPackage || !assets.floorObject ||
        !assets.pedestalPackage || !assets.pedestalObject) return false;
    for (unsigned i = 0; i < ModuleCount; ++i) {
        const auto placement = assets.placementClass | (Name(Plan[i].portalActorNumber) << 32);
        assets.portals[i] = {assets.packages[3*i + Plan[i].portalLayer], placement, 0, 0, portal_round::Result::AwaitingCopy};
    }
    assets.qualifiedCopies = 0;
    assets.portalWorld = world;
    return true;
}

static Address CopyPortalRow(Address image, Address destination, Address row) {
    const auto result = reinterpret_cast<Address (*)(Address, Address)>(image + 0x665C710)(destination, row);
    auto& assets = Assets(image);
    if (!assets.portalWorld || !portal_round::GameThread(image)) return result;
    ++assets.qualifiedCopies;
    const auto actor = destination - 0x390;
    const auto name = Read<Name>(actor, 0x18);
    bool match = false;
    for (const auto& portal : assets.portals) match |= name == portal.placementName;
    if (!match) return result;
    const auto cls = Read<Address>(actor, 0x10);
    if (!cls || Read<Name>(cls, 0x18) != assets.placementClass) return result;
    const auto level = Read<Address>(actor, 0x20);
    const auto world = reinterpret_cast<Address (*)(Address)>(image + 0x63E1D70)(actor);
    if (!level || world != assets.portalWorld) return result;
    const auto& streams = Read<StreamingList>(world, 0x90);
    if (!Bounded(streams, StreamBound)) return result;
    Name source = 0;
    for (int i = 0; i < streams.count; ++i) {
        const auto stream = streams.data[i];
        if (!Live(image, stream) || Read<Address>(stream, 0x190) != level) continue;
        if (source) return result;
        source = Source(stream);
    }
    if (!source) return result;
    for (auto& portal : assets.portals) {
        if (portal.result != portal_round::Result::AwaitingCopy || name != portal.placementName ||
            !source || source != portal.sourcePackage) continue;
        portal.actor = actor;
        portal.level = level;
        portal.result = portal_round::Result::BoundOriginalRowRejected;
        auto* names = reinterpret_cast<Name*>(destination + 0x90);
        // Preserve the empty weak sentinel and engine-owned empty subpath.
        if (Read<int>(destination, 0x8C) == 0 && names[0] == assets.floorPackage &&
            names[1] == assets.floorObject && Read<int>(destination, 0xA8) == 0) {
            names[0] = assets.pedestalPackage;
            names[1] = assets.pedestalObject;
            portal.result = portal_round::Result::PropsPathReplaced;
        }
        break;
    }
    return result;
}

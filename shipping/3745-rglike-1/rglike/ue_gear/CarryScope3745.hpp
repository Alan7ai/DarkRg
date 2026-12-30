#pragma once

#include "two-module-portal-round.hpp"
#include "map-ui-3701-round.hpp"

// A widened final frame belongs only to the consumed single-room RGL lease.
// A normal game still has the 64-item bound and uses the same native sequence.
static bool RglCarryBound3745(RoleU64 image) {
    using namespace dnd_round3701;
    const auto& layout = LayoutState(image);
    const auto& route = *reinterpret_cast<const TutorialSourceRoute3053*>(image + TutorialRouteRva3053);
    const auto& owner = *reinterpret_cast<const TutorialInputState2997*>(image + TutorialInputStateRva2997);
    return rgl_carry3745::sameLease(HasRglOpening(layout), layout.key, route, owner);
}

extern "C" bool DndFixedRglCarry3745(void* local, const RoleString730* account, void* portal, RoleU64 image) {
    return DndTutorialInventoryEscape3032(local, account, portal, image);
}

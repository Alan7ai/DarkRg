#pragma once

struct ModuleSpec {
    char16_t id[96];
    char16_t package[3][160];
    unsigned char x, y, rotation, width, height, portalLayer;
    unsigned portalActorNumber;
};

// Build-time output of the independent selector, validated against cooked assets.
#include "ruins-5x5-runtime-plan.hpp"

static constexpr unsigned ModuleCount = sizeof(Plan) / sizeof(Plan[0]);
static constexpr unsigned LayerCount = ModuleCount * 3;
static constexpr unsigned StreamBound = 96;
static_assert(GridWidth == 5 && GridHeight == 5);
static_assert(ModuleCount > 0 && ModuleCount <= 25 && LayerCount <= 75);

#pragma once

// One entry per native module instance. The bridge anchor refers to the
// native pivot cell; the separate plan records both occupied grid cells.
struct ModuleSpec {
    char16_t id[96];
    char16_t package[3][160];
    unsigned char x, y, rotation, width, height;
    unsigned portalActorNumber;
};

static constexpr unsigned ModuleCount = 8;
static constexpr unsigned LayerCount = ModuleCount * 3;
static constexpr unsigned GridSide = 3;

// Build-time inputs generated from the reviewed native resource manifest.
#include "ruins-3x3-plan.hpp"

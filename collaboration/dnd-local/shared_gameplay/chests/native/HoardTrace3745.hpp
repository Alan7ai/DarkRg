#pragma once
#include <cstdint>

// Fixed part of the local layout record, cleared with its match key.
struct HoardTrace3745 {
    std::uint64_t counts, last;
};
static_assert(sizeof(HoardTrace3745) == 16);

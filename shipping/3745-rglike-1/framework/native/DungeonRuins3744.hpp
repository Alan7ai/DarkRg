#pragma once

#include <cstddef>
#include <cstdint>

namespace dnd::ruins3744 {

inline constexpr std::size_t LayoutBytes = 256;
inline constexpr std::size_t ModuleLimit = 25;

struct RoundKey {
    std::uint64_t nonce, generation, matchLow, matchHigh;
};

enum class PortalColor : std::uint8_t { Blue = 1, Red = 2 };

struct Placement {
    std::uint8_t module, x, y, rotation, layer;
    PortalColor color;
    std::uint16_t actorNumber;
};

struct Layout {
    RoundKey key{};
    std::uint64_t seed{};
    std::uint32_t count{};
    Placement rooms[ModuleLimit]{};
};

struct PortalSpawner {
    const char16_t* sourcePackage;
    const char16_t* actorClass;
    const char16_t* originalPropsPackage;
    const char16_t* originalPropsObject;
    // Native FName.Number, which is one greater than the rendered suffix.
    std::uint16_t actorNumber;
    std::uint8_t x, y, rotation;
};

struct PortalProps {
    const char16_t* package;
    const char16_t* object;
    const char16_t* actorClass;
};

}  // namespace dnd::ruins3744

// Validate the complete wire layout against the host's current round key before
// committing it. On failure the previous layout is preserved.
extern "C" bool DndRuins3744ReadLayout(dnd::ruins3744::Layout* output, const std::uint8_t* bytes,
                                       std::size_t size, const dnd::ruins3744::RoundKey* expected) noexcept;

// Resolve the configured Props resource before the host initializes the
// original spawner. A null result leaves the host's resource selection alone.
extern "C" const dnd::ruins3744::PortalProps* DndRuins3744SelectPortal(
    const dnd::ruins3744::Layout* layout, const dnd::ruins3744::RoundKey* current,
    const dnd::ruins3744::PortalSpawner* spawner) noexcept;

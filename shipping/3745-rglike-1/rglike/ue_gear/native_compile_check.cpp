// Compile the integration in the same translation unit as the existing
// tutorial ownership and inventory collector. Nothing in this test is launched.
#define DND_ROLE_CLASS_INPUT
#define DND_ROLE_LOADOUT
#define DND_TUTORIAL_REPEAT_ROUNDS
#include "../../../../runtime/TutorialInventoryCurrent3053.cpp"
#include "LocalSaveBridge3745.hpp"
#include "StageGrade3745.hpp"

static_assert(dnd::rglike::stage_grade::DeckLength == 2226);
static_assert(dnd::rglike::stage_grade::DeckLength <= dnd::rglike::MaxSaveEvents);
static_assert(dnd::rglike::gear_mailbox::PlanLength == 1518);

// The existing local COFF linker accepts a self-contained object. Keep the
// compiler-emitted memory operations local, with no new DLL imports.
extern "C" void* memset(void* destination, int value, std::size_t size) {
    auto bytes = static_cast<volatile unsigned char*>(destination);
    for (std::size_t i = 0; i < size; ++i) bytes[i] = static_cast<unsigned char>(value);
    return destination;
}

extern "C" void* memcpy(void* destination, const void* source, std::size_t size) {
    auto out = static_cast<volatile unsigned char*>(destination);
    const auto in = static_cast<const unsigned char*>(source);
    for (std::size_t i = 0; i < size; ++i) out[i] = in[i];
    return destination;
}

extern "C" int memcmp(const void* first, const void* second, std::size_t size) {
    const auto left = static_cast<const unsigned char*>(first);
    const auto right = static_cast<const unsigned char*>(second);
    for (std::size_t i = 0; i < size; ++i) {
        const int difference = left[i] - right[i];
        if (difference) return difference;
    }
    return 0;
}

extern "C" std::size_t strlen(const char* text) {
    const auto bytes = static_cast<const volatile char*>(text);
    std::size_t size = 0;
    while (bytes[size]) ++size;
    return size;
}

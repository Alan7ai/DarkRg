#include <cstdint>

extern "C" __attribute__((noinline)) void* DndFixedCraftConstraintText(
    void* accountSubsystem, void* outputText, int result, const void* fallbackText
) {
    const auto image = reinterpret_cast<std::uintptr_t>(__builtin_return_address(0)) - 0x6D9B4DB;
    if (result == 1201) {
        using GetEnvironmentVariable = unsigned (*)(const char16_t*, char16_t*, unsigned);
        const auto getEnvironmentVariable = *reinterpret_cast<const GetEnvironmentVariable*>(image + 0xF6973D8);
        char16_t enabled[2]{};
        if (getEnvironmentVariable(u"DND_LOCAL_CRAFT_STONES_3712", enabled, 2) == 1 && enabled[0] == u'1') {
            using MakeText = void* (*)(void*, const char16_t*, const char16_t*, const char16_t*);
            const auto makeText = reinterpret_cast<MakeText>(image + 0x158A860);
            return makeText(outputText, u"DndLocalCraftStones3712", u"Constraint1201", u"不允许这样打造");
        }
    }
    using FormatError = void* (*)(void*, void*, int, const void*);
    const auto formatError = reinterpret_cast<FormatError>(image + 0x6D85740);
    return formatError(accountSubsystem, outputText, result, fallbackText);
}

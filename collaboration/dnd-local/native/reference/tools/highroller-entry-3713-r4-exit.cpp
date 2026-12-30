#include "two-module-portal-round.hpp"

using portal_round::Address;
using portal_round::Read;

extern "C" __attribute__((noinline)) unsigned char DndFixedHighRollerExitMode3713R4(Address account) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x66B5DE4;
    const auto original = reinterpret_cast<unsigned char (*)(Address)>(image + 0x6D86B80);
    const auto mode = original(account);
    if (mode != 2) return mode;

    using GetEnvironmentVariable = unsigned (*)(const char16_t*, char16_t*, unsigned);
    const auto getEnvironmentVariable = Read<GetEnvironmentVariable>(image, 0xF6973D8);
    char16_t enabled[2]{};
    const bool localPlay = getEnvironmentVariable(u"DND_LOCAL_HIGHROLLER_ENTRY_3713", enabled, 2) == 1 &&
        enabled[0] == u'1';
    // This value is local to the original completion branch. The account
    // keeps mode 2 until the native completion handler clears it.
    return localPlay ? 3 : mode;
}

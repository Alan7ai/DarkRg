#include "two-module-portal-round.hpp"

using portal_round::Address;
using portal_round::Read;

namespace {

using ContextPredicate = bool (*)(Address);
using ContextObject = Address (*)(Address);

Address LocalLayoutController(Address image, Address context) {
    // A prepared round can register before the native ready/slots broadcasts.
    const auto round = image + 0x14562300;
    const auto stage = Read<unsigned>(round, 0);
    if (stage < 2 || stage > 4 || !Read<unsigned>(round, 4) || !portal_round::GameThread(image)) return 0;
    const auto world = reinterpret_cast<ContextObject>(image + 0x63E1D70)(context);
    if (!world || world != Read<Address>(round, 8)) return 0;
    const auto state = reinterpret_cast<ContextObject>(image + 0x63D1710)(context);
    if (!state || Read<Address>(world, 0x1B0) != state || Read<Address>(state, 0x740)) return 0;
    return reinterpret_cast<ContextObject>(image + 0x63DE630)(context);
}

} // namespace

extern "C" __attribute__((noinline)) bool DndFixedMapConstructTutorial(Address widget) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x6B3F7DD;
    const auto isTutorial = reinterpret_cast<ContextPredicate>(image + 0x63E5080);
    // The normal continuation reads DCPlayerController+0xB20 without a null check.
    return isTutorial(widget) && !LocalLayoutController(image, widget);
}

extern "C" __attribute__((noinline)) bool DndFixedMapActionTutorial(Address controller) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x6829ECE;
    const auto isTutorial = reinterpret_cast<ContextPredicate>(image + 0x63E5080);
    if (!isTutorial(controller)) return false;
    if (LocalLayoutController(image, controller) != controller) return true;
    // The action uses this native manager as an unguarded receiver.
    return !reinterpret_cast<ContextObject>(image + 0x63E0750)(controller);
}

#include "two-module-portal-round.hpp"
#include "map-ui-3701-round.hpp"

using portal_round::Address;
using portal_round::Read;

namespace {

bool Enabled(Address image) {
    using GetEnvironmentVariable = unsigned (*)(const char16_t*, char16_t*, unsigned);
    const auto getEnvironmentVariable = Read<GetEnvironmentVariable>(image, 0xF6973D8);
    char16_t enabled[2]{};
    return getEnvironmentVariable(u"DND_LOCAL_HIGHROLLER_ENTRY_3713", enabled, 2) == 1 &&
        enabled[0] == u'1';
}

bool LiveAccountSubsystem(Address image, Address account) {
    if (!account) return false;
    const auto index = Read<unsigned>(account, 0x0C);
    if (index >= Read<unsigned>(image, 0xE230008)) return false;
    const auto chunks = Read<Address>(image, 0xE230000);
    if (!chunks) return false;
    const auto chunk = Read<Address>(chunks, (index >> 16) * 8);
    if (!chunk) return false;
    const auto entry = chunk + (index & 65535) * 24;
    return Read<Address>(entry, 8) == account && !(Read<unsigned>(entry, 4) & 0x10200000) &&
        !(Read<unsigned>(account, 8) & 0x30);
}

bool HasUnconsumedSource(Address image) {
    dnd_round3701::Key key{};
    const char16_t* path = nullptr;
    unsigned units = 0;
    if (!dnd_round3701::ReadSource(image, key, path, units)) return false;
    const auto consumed = Read<Address>(image, 0x1452C510);
    const auto admitted = dnd_round3701::LayoutState(image).key;
    return key.generation > consumed &&
        (!admitted.nonce || (key.nonce == admitted.nonce && key.generation > admitted.generation &&
                             !dnd_round3701::SameMatch(key, admitted)));
}

}  // namespace

extern "C" __attribute__((noinline)) bool DndFixedStartSoloHighRoller3713(
    Address widget, Address selection) {
    const auto image = reinterpret_cast<Address>(__builtin_return_address(0)) - 0x6D0505B;
    using WidgetAction = void (*)(Address);
    const auto eligible = reinterpret_cast<bool (*)(Address)>(image + 0x6D05440);
    if (!eligible(widget)) {
        reinterpret_cast<WidgetAction>(image + 0x6D291F0)(widget);
        return true;
    }

    const auto mode = Read<unsigned char>(selection, 4);
    if (mode != 1) return false;
    using GetGameType = unsigned char (*)(unsigned char, unsigned char, unsigned char);
    const auto gameType = reinterpret_cast<GetGameType>(image + 0x63DE800)(
        mode, Read<unsigned char>(selection, 6), Read<unsigned char>(selection, 5));
    if (gameType != 5 || !Enabled(image)) return false;

    using MakeContentId = portal_round::Name* (*)(portal_round::Name*, unsigned char,
                                                  unsigned char, const portal_round::Name*);
    const auto makeContentId = reinterpret_cast<MakeContentId>(image + 0x63DDDF0);
    portal_round::Name contentId = 0;
    makeContentId(&contentId, mode, Read<unsigned char>(selection, 5),
                  reinterpret_cast<const portal_round::Name*>(selection + 8));
    if (!contentId || contentId != portal_round::Intern(image, u"Id.Dungeon.Ruins.HighRoller")) return false;

    // The accepted layout pre-travel hook still owns layout, resources and
    // previous-round extraction checks. A pending source leaves the lobby idle.
    if (Read<unsigned>(selection, 0) != 8 || Read<unsigned>(selection, 0x10) != 0 ||
        !portal_round::GameThread(image) || !HasUnconsumedSource(image)) return true;
    const auto getAccount = reinterpret_cast<Address (*)(Address)>(image + 0x63DCB60);
    const auto account = getAccount(widget);
    if (LiveAccountSubsystem(image, account)) {
        reinterpret_cast<WidgetAction>(image + 0x6D82DB0)(account);
    }
    return true;
}

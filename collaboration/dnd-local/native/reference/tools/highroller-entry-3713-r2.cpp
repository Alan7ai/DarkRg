#include "two-module-portal-round.hpp"
#include "map-ui-3701-round.hpp"

using portal_round::Address;
using portal_round::Read;

namespace {

Address ModuleBase() {
    Address peb;
    asm("movq %%gs:0x60,%0" : "=r"(peb));
    return Read<Address>(peb, 0x10);
}

bool Enabled(Address image) {
    using GetEnvironmentVariable = unsigned (*)(const char16_t*, char16_t*, unsigned);
    const auto getEnvironmentVariable = Read<GetEnvironmentVariable>(image, 0xF6973D8);
    char16_t enabled[2]{};
    return getEnvironmentVariable(u"DND_LOCAL_HIGHROLLER_ENTRY_3713", enabled, 2) == 1 &&
        enabled[0] == u'1';
}

bool Live(Address image, Address object) {
    if (!object) return false;
    const auto index = Read<unsigned>(object, 0x0C);
    if (index >= Read<unsigned>(image, 0xE230008)) return false;
    const auto chunks = Read<Address>(image, 0xE230000);
    if (!chunks) return false;
    const auto chunk = Read<Address>(chunks, (index >> 16) * 8);
    if (!chunk) return false;
    const auto entry = chunk + (index & 65535) * 24;
    return Read<Address>(entry, 8) == object && !(Read<unsigned>(entry, 4) & 0x10200000) &&
        !(Read<unsigned>(object, 8) & 0x30);
}

Address CurrentLobbySelection(Address image) {
    const auto engine = Read<Address>(image, 0xE2B8F60);
    if (!engine) return 0;
    const auto instance = reinterpret_cast<Address (*)(Address)>(image + 0x3976AE0)(engine);
    if (!Live(image, instance)) return 0;
    const auto gameInstanceClass = reinterpret_cast<Address (*)(unsigned char)>(image + 0x619F4D0)(0);
    if (!reinterpret_cast<bool (*)(const Address*, Address)>(image + 0x18237D0)(&instance, gameInstanceClass)) {
        return 0;
    }
    return reinterpret_cast<Address (*)(Address)>(image + 0x63FE640)(instance);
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

bool IsLocalHighRollerSelection(Address image) {
    const auto selection = CurrentLobbySelection(image);
    if (!selection || Read<unsigned>(selection, 0) != 8 ||
        Read<unsigned char>(selection, 4) != 1) return false;
    const auto difficulty = Read<unsigned char>(selection, 5);
    using GetGameType = unsigned char (*)(unsigned char, unsigned char, unsigned char);
    const auto gameType = reinterpret_cast<GetGameType>(image + 0x63DE800)(
        1, Read<unsigned char>(selection, 6), difficulty);
    if (gameType != 2 && gameType != 5 && gameType != 6) return false;

    using MakeContentId = portal_round::Name* (*)(portal_round::Name*, unsigned char,
                                                  unsigned char, const portal_round::Name*);
    portal_round::Name contentId = 0;
    reinterpret_cast<MakeContentId>(image + 0x63DDDF0)(
        &contentId, 1, difficulty, reinterpret_cast<const portal_round::Name*>(selection + 8));
    return contentId &&
        (contentId == portal_round::Intern(image, u"Id.Dungeon.Random.HighRoller") ||
         contentId == portal_round::Intern(image, u"Id.Dungeon.Ruins.HighRoller"));
}

}  // namespace

extern "C" __attribute__((noinline)) void DndFixedStartHighRoller3713R2(Address widget) {
    const auto image = ModuleBase();
    using WidgetAction = void (*)(Address);
    if (!Enabled(image) || !portal_round::GameThread(image) || !IsLocalHighRollerSelection(image)) {
        const auto original = reinterpret_cast<WidgetAction>(image + 0x6D24C10);
        [[clang::musttail]] return original(widget);
    }

    // The accepted pre-travel handler still owns generation, layout, resource
    // and previous-round extraction checks. A pending source keeps the lobby idle.
    if (!HasUnconsumedSource(image)) return;
    const auto account = reinterpret_cast<Address (*)(Address)>(image + 0x63DCB60)(widget);
    if (Live(image, account)) {
        reinterpret_cast<WidgetAction>(image + 0x6D82DB0)(account);
    }
}

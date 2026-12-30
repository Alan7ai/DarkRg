// Native tutorial host now has one additional, cooked AlwaysLoaded object.
static Name RuinsEnvironmentName(Address image) {
    return portal_round::Intern(image,
        u"/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Cursed_Env");
}

static bool OwnedAlwaysLoaded(Address image, Address world, Address stream) {
    return Live(image, stream) && Read<Address>(stream, 0) == image + 0xAE34808 &&
        Read<Address>(stream, 0x20) == world && !(Read<unsigned char>(stream, 0xF8) & 1);
}

static bool ExactStatic(Address image, Address world, Round& round) {
    const auto& streams = Read<StreamingList>(world, 0x90);
    const auto& levels = Read<StreamingList>(world, 0x1C8);
    if (!Bounded(streams, 4) || streams.count != 4 ||
        !Bounded(levels, 1) || levels.count != 1 || !TutorialGM(image, world) ||
        Read<Address>(world, 0x1B0)) return false;
    const auto environmentName = RuinsEnvironmentName(image);
    Address environment = 0;
    unsigned matched = 0;
    for (int i = 0; i < streams.count; ++i) {
        const auto stream = streams.data[i];
        if (!OwnedAlwaysLoaded(image, world, stream) || Read<Address>(stream, 0x190)) return false;
        const auto name = Source(stream);
        if (name == environmentName) {
            if (environment) return false;
            environment = stream;
            continue;
        }
        unsigned layer = 0;
        while (layer < 3 && round.expected[layer] != name) ++layer;
        if (layer == 3 || (matched & (1u << layer))) return false;
        matched |= 1u << layer;
        round.removed[layer] = stream;
    }
    if (matched != 7 || !environment) return false;
    round.environmentStream = environment;
    return true;
}

static bool HasEnvironmentStream(Address image, Address world, const Round& round) {
    const auto& streams = Read<StreamingList>(world, 0x90);
    const auto environment = round.environmentStream;
    if (!Bounded(streams, StreamBound) || !OwnedAlwaysLoaded(image, world, environment)) return false;
    int entries = 0;
    for (int i = 0; i < streams.count; ++i) entries += streams.data[i] == environment;
    return entries == 1;
}

static bool HasVisibleEnvironmentLevel(Address image, Address world, const Round& round) {
    const auto& levels = Read<StreamingList>(world, 0x1C8);
    if (!Bounded(levels, StreamBound)) return false;
    const auto level = Read<Address>(round.environmentStream, 0x190);
    if (!Live(image, level) || Read<Address>(level, 0xC8) != world) return false;
    auto visible = reinterpret_cast<unsigned char (*)(Address)>(image + 0x320CE30);
    if (!visible(round.environmentStream)) return false;
    for (int i = 0; i < levels.count; ++i) {
        if (levels.data[i] == level) return true;
    }
    return false;
}

static bool OldStreamsGone(Address image, Address world, const Round& round) {
    if (!HasEnvironmentStream(image, world, round)) return false;
    const auto& streams = Read<StreamingList>(world, 0x90);
    const auto& levels = Read<StreamingList>(world, 0x1C8);
    if (levels.count != 1 && (levels.count != 2 ||
        Read<Address>(round.environmentStream, 0x190) == Read<Address>(world, 0x30) ||
        !HasVisibleEnvironmentLevel(image, world, round))) return false;
    for (int i = 0; i < streams.count; ++i) {
        const auto item = streams.data[i];
        if (!Pointer(item)) return false;
        for (auto old : round.removed) if (item == old) return false;
        const auto source = Source(item);
        for (unsigned n = 0; n != 3; ++n) if (source == round.expected[n]) return false;
    }
    return true;
}

static bool EnvironmentReady(Address image, Address world, const Round& round) {
    return HasEnvironmentStream(image, world, round) && HasVisibleEnvironmentLevel(image, world, round);
}

"""Reuse the local three-floor action for Ruins and the one-room action for Arena."""
from pathlib import Path


def replace_once(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f'Unexpected staged 3745 start action near {before!r}')
    return source.replace(before, after, 1)


def patch(source):
    source = replace_once(source, 'bool HasUnconsumedSource(Address image) {',
                          'bool HasUnconsumedSource(Address image, bool roguelike, bool normalDungeon) {')
    source = replace_once(source, 'Read<Address>(image,0xf697488)));',
                          'Read<Address>(image,0xf697488)),normalDungeon);')
    source = replace_once(source, '    return key.nonce==nonce && key.generation==issued && key.generation > consumed &&',
                          '''    if (key.nonce != nonce || key.generation != issued) return false;

    dnd_round3701::LayoutInput layout;
    if (!dnd_round3701::ReadLayout(image, layout) ||
        !dnd_round3701::SameKey(layout.key, key) ||
        (layout.magic == dnd_round3701::RglOpeningMagic) != roguelike ||
        layout.reserved != (normalDungeon ? 2021u : 0u)) return false;

    return key.generation > consumed &&''')
    source = replace_once(source, '''bool IsLocalHighRollerSelection(Address image) {
    const auto selection = CurrentLobbySelection(image);''',
                          'bool IsLocalDungeonSelection(Address image, Address selection, bool& normalDungeon) {')
    # Only the supported Ruins and Random aliases participate. The native
    # type, content tag and published plan must all agree on difficulty.
    source = replace_once(source,
                          '    if (gameType != 2 && gameType != 5 && gameType != 6) return false;',
                          '''    normalDungeon = gameType == 1 || gameType == 3 || gameType == 4;
    if (!normalDungeon && gameType != 2 && gameType != 5 && gameType != 6) return false;''')
    source = replace_once(source, '    return contentId &&', '''    if (normalDungeon) return contentId &&
        (contentId == portal_round::Intern(image, u"Id.Dungeon.Random.Normal") ||
         contentId == portal_round::Intern(image, u"Id.Dungeon.Ruins.Normal"));
    return contentId &&''')
    source = replace_once(source, '}  // namespace', '''bool IsLocalRoguelikeSelection(Address image, Address selection) {
    if (!selection || Read<unsigned>(selection, 0) != 8 ||
        Read<unsigned>(selection, 0x10) != 0) return false;

    const auto mode = Read<unsigned char>(selection, 4);
    if (mode != 2) return false;
    const auto difficulty = Read<unsigned char>(selection, 5);
    using GetGameType = unsigned char (*)(unsigned char, unsigned char, unsigned char);
    const auto gameType = reinterpret_cast<GetGameType>(image + 0x63DE800)(
        mode, Read<unsigned char>(selection, 6), difficulty);
    if (gameType != 8) return false;

    using MakeContentId = portal_round::Name* (*)(portal_round::Name*, unsigned char,
                                                  unsigned char, const portal_round::Name*);
    portal_round::Name contentId = 0;
    reinterpret_cast<MakeContentId>(image + 0x63DDDF0)(
        &contentId, mode, difficulty, reinterpret_cast<const portal_round::Name*>(selection + 8));
    return contentId && contentId == portal_round::Intern(image, u"Id.Arena");
}

}  // namespace''')
    source = replace_once(source,
                          '    if (!Enabled(image) || !portal_round::GameThread(image) || !IsLocalHighRollerSelection(image)) {',
                          '''    const auto selection = Enabled(image) && portal_round::GameThread(image)
        ? CurrentLobbySelection(image) : 0;
    const bool roguelike = IsLocalRoguelikeSelection(image, selection);
    bool normalDungeon = false;
    if (!roguelike && !IsLocalDungeonSelection(image, selection, normalDungeon)) {''')
    return replace_once(source, '    if (!HasUnconsumedSource(image)) return;',
                        '    if (!HasUnconsumedSource(image, roguelike, normalDungeon)) return;')


def prepare(staged_tools: Path):
    source = staged_tools / 'highroller-entry-3713-r2.cpp'
    source.write_bytes(patch(source.read_text(encoding='utf-8')).encode('utf-8'))

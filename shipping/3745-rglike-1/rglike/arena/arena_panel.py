"""Name and illustrate the private solo mode in its native selector and lobby."""
import base64
import json
from pathlib import Path
import struct
import subprocess

import stash_icons as ui
from arena import art, tier_mount

READER = Path(__file__).with_name("read-lobby-ui.ps1")
PLAY = "../../../DungeonCrawler/Content/DungeonCrawler/UI/Widgets/Meta/Lobby/Play/"
DETAIL = "6ed3834d07e786f500000001"
CARD = "32fca572211f528600000001"
SLOT = "08ec37857f9b5cdf00000001"
BUTTON = "9272aafd8be898eb00000001"
TITLE = "肉鸽Rogue-Like"
SOURCES = {
    DETAIL: ("WB_DungeonSelectV2Arena", "50ed16459be3fa31f03e0935726f468dfcc166187fa0dd8091aa83e2f1d7bdbb"),
    CARD: ("WB_DungeonSelectV2SlotArena", "31c7f68c7a7ab730e5de4451041e496279a00bf10e09d4cacd9155a60f792ffe"),
    SLOT: ("WB_DungeonSlot_TheArena", "692ef22d3ef51a8decc1a320f2dc37caea86170ef6610547d50f853c41e256e1"),
    BUTTON: ("WB_BtnDungeonList", "84dedf71b6130055ed351f33885391d7a74ba3ed0b81c87c482d3efa36fa2d67"),
}

# Only Arena-owned FText fields. The other dungeon entries on WB_BtnDungeonList
# and the protocol / matchmaking identity Id.Arena must remain untouched.
COPY = {
    DETAIL: (
        (195, "Text_DungeonTypeName", "WB_DungeonSelect_Arena", TITLE),
        (194, "Text_DungeonTypeDesc", "WB_DungeonSelect_Desc", "单人挑战 · 十五关"),
        (244, "WB_SelectedDungeonCharacteristics_Arena", "WB_DungeonSelect_Arena_Characteristics_1",
         "选择路线，逐关强化。你可以在过关后带着战利品撤离，也可以挑战第 15 关的首领。阵亡将失去本局所得。"),
        (188, "Bind_MatchTypeStatisticsText", "WB_DungeonSelect_ArenaStatistics", "对局统计"),
    ),
    CARD: ((84, "TextBlock", "WB_DungeonSelectV2SlotArena_Arena", TITLE),),
    SLOT: (
        (48, "TextBlock", "WB_DungeonSlot_TheArena_DungeonTitle", TITLE),
        (47, "TextBlock", "WB_DungeonSlot_TheArena_SubDesc", "选择地牢与强化，带着战利品活着回来。"),
        (49, "TextBlock", "WB_DungeonSlot_TheArena_RankedBattle", "单人挑战"),
        (50, "TextBlock", "WB_DungeonSlot_TheArena_RankedBattle", "单人挑战"),
    ),
    BUTTON: ((489, "Text_DungeonSubTitle_Arena", "WB_BtnDungeonList_Arena", TITLE),),
}


def read_ui(*options):
    return subprocess.check_output(
        ["pwsh", "-NoProfile", "-NonInteractive", "-File", READER, *options],
        cwd=ui.PROJECT, timeout=120,
    ).splitlines()


def replace_export(original, index, payload):
    """Keep order, object identity, import IDs, bindings and all sibling exports."""
    header = original.h[1]
    result = bytearray(original.data[:header])
    end = 0
    for i, row in enumerate(original.rows):
        start, size = struct.unpack_from("<QQ", row)
        assert start == end
        end += size
        data = payload if i == index else original.payload(i)
        struct.pack_into("<QQ", result, original.h[8] + i * 72, len(result) - header, len(data))
        result.extend(data)
    tail = original.data[header + end:]
    assert tail == bytes.fromhex("c1832a9e")
    after = ui.host.Package(bytes(result) + tail)
    assert after.h == original.h and after.packages == original.packages
    assert after.data[:original.h[8]] == original.data[:original.h[8]]
    assert after.data[original.h[9]:header] == original.data[original.h[9]:header]
    for i, row in enumerate(original.rows):
        assert after.rows[i][16:] == row[16:]
        assert after.payload(i) == (payload if i == index else original.payload(i))
    return after


def collapse_schedule(detail):
    # Independent UE 5.8 UOverlay fixtures in qa/arena-ui distinguish the
    # Visibility property (19) from bIsVariable (11). Keep all children bound.
    assert detail.name(160) == "Overlay" and struct.unpack_from("<I", detail.rows[160], 20)[0] == 0
    assert detail.name(216) == "VerticalBox" and detail.name(237) == "VerticalBoxSlot"
    assert detail.payload(237)[-12:] == struct.pack("<III", 217, 161, 0)
    assert b"_Schedule\x00" in detail.payload(212)
    assert b"Open: ...." in detail.payload(200) and b"Close: ...." in detail.payload(213)
    body = detail.payload(160)
    assert body == b"\x00\x05" + struct.pack("<8I", 5, 167, 164, 166, 168, 165, 238, 0)
    # Fields 0 and 1 are the slots array and owning slot. Skip 17 fields to
    # store ESlateVisibility::Collapsed, before the existing UObject trailer.
    layout = struct.pack("<HH", 2 << 9, (1 << 9) | (1 << 8) | (19 - 2))
    return replace_export(detail, 160, layout + body[2:-4] + b"\x01" + body[-4:])


def collapse_countdown(card):
    # Only ArenaCloseTime.Visibility uses this getter. Keep the CanJoin invocation
    # and the native closed state for unavailable modes. Both branches of the
    # *countdown's visibility* getter now return ESlateVisibility::Collapsed.
    assert card.name(19) == "Get Open Visibility" and card.name(79) == "ArenaCloseTime"
    assert card.name(97) == "WB_DungeonSelectV2SlotArena_C"
    assert card.names[115][0] == "Visibility" and card.names[63][0] == card.name(19)
    key = b"ArenaCloseTime\x00" + struct.pack("<IIII", 115, 0, 63, 0)
    assert card.payload(97).count(key) == 1
    body = card.payload(19)
    visible = b"\x24\x04\x06\x4f\x00\x00\x00"
    assert body.count(visible) == 1 and body.count(b"\x24\x01\x04\x48") == 1
    return replace_export(card, 19, body.replace(visible, b"\x24\x01" + visible[2:]))


def set_mode_copy(package, index, label, key, text):
    """Replace one Base FText with a culture-invariant UE string, never a global localization key."""
    assert package.name(index) == label
    body = package.payload(index)
    key_bytes = ("Text_UI_" + key).encode("ascii") + b"\0"
    signature = bytes(5) + struct.pack("<i", 3) + b"DC\0" + struct.pack("<i", len(key_bytes)) + key_bytes
    assert body.count(signature) == 1, (label, key)
    start = body.index(signature)
    cursor = start + len(signature)
    length, = struct.unpack_from("<i", body, cursor)
    end = cursor + 4 + length
    assert length > 1 and end <= len(body) and body[end-1] == 0
    assert body[cursor+4:end-1].decode("ascii").startswith("Text_")
    # FText flags = CultureInvariant, history = None, hasSourceString = true.
    # A negative FString length counts UTF-16 code units including the terminator.
    value = (text + "\0").encode("utf-16-le")
    field = struct.pack("<IbIi", 2, -1, 1, -(len(value) // 2)) + value
    return replace_export(package, index, body[:start] + field + body[end:])


def prepare(tier_assets):
    if not __debug__:
        raise RuntimeError("Arena UI verification requires assertions")
    raw = read_ui()
    assert len(raw) == len(SOURCES)
    original = {}
    for chunk, encoded in zip(SOURCES, raw):
        data = base64.b64decode(encoded, validate=True)
        if ui.sha(data) != SOURCES[chunk][1]:
            raise ValueError("Recheck the local Arena widgets for this client revision")
        original[chunk] = ui.host.Package(data)
    # Verify the brush consumers in this revision before replacing either image.
    assert "/Game/DungeonCrawler/UI/Widgets/Meta/Lobby/Play/WB_DungeonSlot_TheArena" in dict(original[CARD].packages)
    for owner, (_, folder, name, *_) in zip((SLOT, BUTTON), art.ART, strict=True):
        assert f"/Game/DungeonCrawler/UI/Resources/{folder}/{name}" in dict(original[owner].packages)
    original[DETAIL] = collapse_schedule(original[DETAIL])
    original[CARD] = collapse_countdown(original[CARD])
    widgets = {}
    for chunk, package in original.items():
        for entry in COPY[chunk]:
            package = set_mode_copy(package, *entry)
        if chunk == DETAIL:
            package = tier_mount.mount(package, *tier_assets)
        widgets[chunk] = PLAY + SOURCES[chunk][0] + ".uasset", package
    return widgets


def install(ue, toc, paths):
    for _, folder, name, _, _, chunk in art.ART:
        expected = f"../../../DungeonCrawler/Content/DungeonCrawler/UI/Resources/{folder}/{name}.uasset"
        assert paths[chunk] == expected
    widgets = prepare(tier_mount.inputs(toc, paths))
    record = ui.merge_widgets(ue, toc, paths, widgets, "arena")
    # Resolve the mounted assets through a second reader and decode the real
    # return statements, so verification does not just compare our own buffers.
    mounted = [json.loads(line) for line in read_ui("-VerifyContainer", str(toc))]
    controls = [row for row in mounted if row["type"] == "widget"]
    images = [row for row in mounted if row["type"] == "texture"]
    assert [(row["name"], row["sha256"]) for row in controls] == [
        (SOURCES[key][0], ui.sha(pkg.data)) for key, (_, pkg) in widgets.items()
    ]
    assert all(row["title"] == TITLE for row in controls)
    assert [(row["name"], row["width"], row["height"], row["sha256"]) for row in images] == [
        (name, w, h, ui.sha((toc.parent / "readback" / "chunks" / key).read_bytes()))
        for _, _, name, w, h, key in art.ART
    ]
    record.update(widgets=controls, textures=images, tierWidget=tier_mount.PACKAGE,
                  tierInstance=tier_mount.INSTANCE, userTested=False)
    (ue.WORK / "arena-panel.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print("Verified solo selector titles, both backgrounds and hidden schedule", *widgets)

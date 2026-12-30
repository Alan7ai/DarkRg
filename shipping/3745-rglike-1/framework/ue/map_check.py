"""Exercise both map modes against the candidate Blueprint in the editor world."""
import base64
from collections import defaultdict
from math import isclose
from pathlib import Path

import unreal as u

from map_adapter import ASSET_PATH

TEST_TEXTURE = "/Engine/EngineResources/DefaultTexture"
MISSING_TEXTURE = "/Engine/EngineResources/MissingCryptRoomTexture3744"


def check_exit_slot(probe, plans):
    project = Path(__file__).resolve().parents[2] / "research/lower-floor-3744"
    saved = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())).resolve()
    assert project.resolve() in saved.parents
    slot = saved / "SaveGames/DNDRoundPlan3744.sav"
    exits = slot.with_name("DNDExitMap3745.sav")
    assert not slot.exists() and not exits.exists()
    try:
        for current, other in (plans, plans[::-1]):
            slot.write_bytes(base64.b64decode(current["crypt"], validate=True))
            for test in (current, other, None):
                if test:
                    exits.write_bytes(base64.b64decode(test["exitBase64"], validate=True))
                else:
                    exits.unlink()
                probe.call_method("ReadRoundPlan3744", ())
                assert probe.get_editor_property("PlanReady")
                expected = current["exitEvents"] if test is current else []
                assert list(probe.get_editor_property("ExitRows3745")) == expected
    finally:
        for path in (exits, slot):
            path.unlink(missing_ok=True)
    u.log("3745 UE verified GVAS exit identity, foreign rounds and missing slot")


def verify_maps(manager, world_context, fixtures, inferno_fixtures=None):
    if inferno_fixtures:
        check_exit_slot(world_context, inferno_fixtures)
    library = u.BlueprintEditorLibrary
    mount = library.generated_class(manager)
    assert mount
    map_class = u.EditorAssetLibrary.load_blueprint_class(ASSET_PATH)
    assert map_class, ASSET_PATH
    full_mount = u.BlueprintGraphEditor.get_graph_editor_by_name(manager, "MountCryptMap")
    mini_mount = u.BlueprintGraphEditor.get_graph_editor_by_name(manager, "MountCryptMiniMap")
    for graph in (full_mount, mini_mount):
        assert graph and not graph.list_nodes_with_errors()
        connected = {str(pin.get_pin_name()) for node in graph.list_all_nodes()
                     for pin in library.list_input_pins(node) if pin.list_connected_pins()}
        assert {"PlanFields", "Ruins", "ExitRows"} <= connected
    for name in ("ReadExitMap3745", "UpdateRuinsMap3745"):
        graph = u.BlueprintGraphEditor.get_graph_editor_by_name(manager, name)
        assert graph and not graph.list_nodes_with_errors()

    widgets = u.get_default_object(u.load_class(None, "/Script/UMG.WidgetBlueprintLibrary"))

    def check_xy(actual, expected):
        assert isclose(actual.x, expected[0], abs_tol=.001), (actual, expected)
        assert isclose(actual.y, expected[1], abs_tol=.001), (actual, expected)

    def transform(widget, child):
        return widget.get_editor_property(child).get_editor_property("RenderTransform")

    observed_large_room_yaws = set()
    observed_inferno_yaws = set()
    exits = ["DNDEXITS3745.1", "fixture", "1", "digest", "ruins|blue|-3200|8000",
             "ruins|down|500|2400", "ruins|blue|-3200|8000", "ruins|escape|17|-80",
             "crypt|blue|-700|300", "crypt|red|3150|210", "crypt|down|-8000|-8000",
             "crypt|escape|2019|1023", "inferno|blue|0|50", "crypt|red|bad|10",
             "crypt|red|8001|3", "ruins|unknown|33|44", "ruins|red|12", "inferno|blue|0|50"]

    def check_icons(widget, floor):
        assert widget.get_editor_property("ExitFloor") == floor
        indices = {"ruins": (4, 5, 7), "crypt": (8, 9, 10, 11), "inferno": (12,)}[floor]
        expected = [exits[index] for index in indices]
        assert widget.get_editor_property("ExitCount") == len(expected)
        assert list(widget.get_editor_property("ExitKeys")) == expected
        icons = widget.get_editor_property("ExitIcons")
        assert len(icons) == 50
        for index, icon in enumerate(icons):
            if index >= len(expected):
                assert icon.get_visibility() == u.SlateVisibility.COLLAPSED
                continue
            assert icon.get_visibility() == u.SlateVisibility.HIT_TEST_INVISIBLE
            x, y = map(int, expected[index].split("|")[2:])
            slot = icon.get_editor_property("Slot")
            check_xy(slot.get_position(), (750 + y * .0835, 750 - x * .0835))
            check_xy(slot.get_size(), (40.08, 40.08))

    def check_ruins(widget, mini, extent):
        widget.call_method("ConfigureCryptMap", (mini, [], True, exits))
        widget.call_method("SetCryptMapLocation", (u.Vector(500, 2400, 0), extent))
        check_icons(widget, "ruins")
        assert widget.get_editor_property("Atlas").get_visibility() == u.SlateVisibility.HIT_TEST_INVISIBLE
        for field in ("OverviewParchment", "MapBacking", "TileLayer", "PlayerPointer"):
            assert widget.get_editor_property(field).get_visibility() == u.SlateVisibility.COLLAPSED
        if mini:
            atlas = transform(widget, "Atlas")
            icon = widget.get_editor_property("ExitIcons")[1].get_editor_property("Slot").get_position()
            check_xy(atlas.translation, (-icon.x * atlas.scale.x, -icon.y * atlas.scale.y))

    def projection(fixture, missing_first):
        events = list(fixture["events"])
        cells = defaultdict(list)
        owners = []
        missing_owner = int(events[29].split("|")[17]) if missing_first else None
        floor = events[29].split("|")[0].split(":")[0]
        assert floor in ("crypt", "inferno")
        sizes = set()
        for cell, row in enumerate(events[29:54]):
            fields = row.split("|")
            assert len(fields) in (21, 22)
            assert fields[0].split(":")[0] == floor
            if floor == "inferno":
                assert fields[8].startswith("/Game/DungeonCrawler/Data/Art/DungeonModuleMapImage/Inferno/")
            owner = int(fields[17])
            owners.append(owner)
            cells[owner].append(((cell % 5 - 2) * 3200, (cell // 5 - 2) * 3200, int(fields[7])))
            # The isolated editor project has engine content but no shipped room textures.
            fields[8] = MISSING_TEXTURE if owner == missing_owner else TEST_TEXTURE
            events[cell + 29] = "|".join(fields)
        sizes.update(len(occupied) for occupied in cells.values())
        if floor == "inferno":
            assert len(cells) == 25 and sizes == {1}
        return events, cells, owners, missing_owner, floor

    def check_projection(widget, data, mini, extent):
        events, cells, owners, missing_owner, floor = data
        floor_label = "Inferno" if floor == "inferno" else "Crypt"
        widget.call_method("ConfigureCryptMap", (mini, events, False, exits))
        check_icons(widget, floor)
        assert widget.get_editor_property("AtlasReady")
        assert str(widget.get_editor_property("MapFloorLabel")) == floor_label
        assert str(widget.get_editor_property("CryptModuleLabel")) == floor_label
        assert widget.get_editor_property("PlayerPointer").get_visibility() == u.SlateVisibility.COLLAPSED
        assert widget.get_editor_property("ExpectedRoomTextures") == len(cells)
        assert widget.get_editor_property("LoadedRoomTextures") == len(cells) - int(missing_owner is not None)
        assert list(widget.get_editor_property("CellOwners")) == owners
        fallbacks = widget.get_editor_property("FallbackTiles")
        for owner, image in enumerate(widget.get_editor_property("Tiles")):
            occupied = cells.get(owner)
            fallback_visible = owner == missing_owner
            expected = u.SlateVisibility.HIT_TEST_INVISIBLE if fallback_visible else u.SlateVisibility.COLLAPSED
            assert fallbacks[owner].get_visibility() == expected
            if not occupied:
                assert image.get_visibility() == u.SlateVisibility.COLLAPSED
                continue
            xs, ys, yaws = zip(*occupied)
            length = len(occupied)
            tile_side = 267.2 * (2 if length == 4 else 1)
            assert length in (1, 4) and len(set(yaws)) == 1
            expected = u.SlateVisibility.COLLAPSED if fallback_visible else u.SlateVisibility.HIT_TEST_INVISIBLE
            assert image.get_visibility() == expected
            slot = image.get_editor_property("Slot")
            center = (750 + sum(ys) * .0835 / length, 750 - sum(xs) * .0835 / length)
            check_xy(slot.get_position(), center)
            check_xy(slot.get_size(), (tile_side, tile_side))
            assert image.get_render_transform_angle() == yaws[0]
            if fallback_visible:
                fallback_slot = fallbacks[owner].get_editor_property("Slot")
                check_xy(fallback_slot.get_position(), center)
                check_xy(fallback_slot.get_size(), (tile_side - 3, tile_side - 3))
            if length == 4:
                observed_large_room_yaws.add(yaws[0])
            if floor == "inferno":
                observed_inferno_yaws.add(yaws[0])
        location = u.Vector(1500, -3750, 0)
        widget.call_method("SetCryptMapLocation", (location, extent))
        widget.call_method("SetCryptMapHeading", (90.0,))
        atlas = transform(widget, "Atlas")
        pointer = transform(widget, "PlayerPointer")
        scales = 446 * 2 / 1336 if mini else 1
        check_xy(atlas.scale, (scales, scales))
        px, py = location.y * .0835, location.x * -.0835
        if mini:
            check_xy(atlas.translation, (-(750 + px) * scales, -(750 + py) * scales))
            check_xy(pointer.translation, (0, 0))
        else:
            check_xy(atlas.translation, (-750, -750))
            check_xy(pointer.translation, (px, py))
        assert pointer.angle == 90
        assert str(widget.get_editor_property("CryptModuleLabel")) not in ("Crypt", "Inferno")
        widget.call_method("SetCryptMapLocation", (u.Vector(9000,0,0), extent))
        assert str(widget.get_editor_property("CryptModuleLabel")) == floor_label
        assert widget.get_editor_property("PlayerPointer").get_visibility() == u.SlateVisibility.COLLAPSED

    for fixture_index, fixture in enumerate(fixtures):
        data = projection(fixture, fixture_index == 0)
        for mini, extent in ((False, u.Vector2D(1500, 1700)), (True, u.Vector2D(446, 446))):
            widget = widgets.call_method("Create", (world_context, map_class, None))
            assert widget
            check_ruins(widget, mini, extent)
            check_projection(widget,data,mini,extent)
            for inferno_index, inferno_fixture in enumerate(inferno_fixtures or []):
                inferno = projection(inferno_fixture,inferno_index == 0)
                check_projection(widget,inferno,mini,extent)
            if inferno_fixtures:
                # The same widget can be reused by the manager without the prior
                # floor's label, brush visibility or owner transforms remaining.
                check_projection(widget,data,mini,extent)
            check_ruins(widget, mini, extent)
            widget.call_method("ConfigureCryptMap", (mini, [], True, []))
            assert widget.get_editor_property("ExitCount") == 0
            assert all(icon.get_visibility() == u.SlateVisibility.COLLAPSED
                       for icon in widget.get_editor_property("ExitIcons"))
            widget.remove_from_parent()
    u.log("3745 UE verified both exit overlays, all three floors, invalid rows and stale marker clearing")
    assert len(observed_large_room_yaws) >= 2, observed_large_room_yaws
    if inferno_fixtures:
        assert len(observed_inferno_yaws) == 4, observed_inferno_yaws
        u.log("3745 UE verified reconfiguration of both map modes from Crypt to Inferno and back")
    u.log("3744 UE verified both map projections, markers and rotated 2x2 rooms in two round plans")
    u.log("3744 UE verified Crypt room outlines when a map texture is unavailable")

"""Wire the round-plan map into the existing local HUD mount lifecycle."""
from pathlib import Path

ASSET_NAME = "WBP_DNDCryptMap3744"
ASSET_PATH = f"/Game/DNDLocal/LowerFloor/{ASSET_NAME}"


def build(root: Path):
    from map_widgets import build_widget

    return build_widget(root, ASSET_PATH)


def patch_manager_source(source):
    from exit_map_manager import attach_exit_maps

    def replace_once(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise RuntimeError(f"Cannot locate map manager integration: {old}")
        source = source.replace(old, new)

    replace_once(
        'call(map_api, "ConfigureCryptMap", self=mounted_map, Mini=str(mini).lower())',
        'call(map_api, "ConfigureCryptMap", self=mounted_map, Mini=str(mini).lower(),\n'
        '                                PlanFields=get("PlanFields"), Ruins=phase(0), ExitRows=get("ExitRows3745"))',
    )
    replace_once(
        '    placed, unplaced = branch(source, valid(get("Traveler")))\n'
        '    placed = after(placed, call(map_api, "SetCryptMapLocation"',
        '    atlas_ready = crypt_other_map_property(mounted_map, "AtlasReady", map_api)\n'
        '    placed, unplaced = branch(source, value("KismetMathLibrary", "BooleanAND",\n'
        '                        A=atlas_ready, B=valid(get("Traveler"))))\n'
        '    placed = after(placed, call(map_api, "SetCryptMapLocation"',
    )
    replace_once(
        'g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "OpenCryptMaps")\n'
        'source, _ = branch(entry(), valid(get("OriginalController")))',
        'g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "OpenCryptMaps")\n'
        'source, _ = branch(entry(), value("KismetMathLibrary", "BooleanOR", A=phase(0), B=get("PlanStreaming")))\n'
        'source, _ = branch(source, valid(get("OriginalController")))',
    )
    replace_once(
        '    attached, failed = branch(after(bind, mount), valid(get(map_field)))',
        '    attached, failed = branch(after(bind, mount), valid(get(map_field)))\n'
        '    native, attached = branch(attached, phase(0))',
    )
    replace_once(
        '    source = join(absent, unchanged, failed, no_label, text)',
        '    source = join(absent, unchanged, failed, native, no_label, text)',
    )
    return attach_exit_maps(source)

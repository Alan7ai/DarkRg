"""Author the south Hallways stair link in a layer streamed with Hallways."""

import json
from pathlib import Path
import runpy

import unreal as u


HERE = Path(__file__).resolve().parent
site = runpy.run_path(str(HERE / "crypt_hallway_site.py"))
LEVEL = site["NAV_LAYER"]
LABEL = "Hallways South Stair Navigation"


def local_landings():
    layout = json.loads((HERE / "crypt-floor.json").read_text(encoding="utf-8"))
    module, = [module for module in layout["modules"] if module["name"] == site["MODULE"]]
    assert module["yaw"] == 0, module
    origin = u.Vector(*module["loadLocation"])
    return tuple(u.Vector(*site[key]) - origin for key in ("LOWER_LANDING", "UPPER_LANDING"))


def build():
    editor = u.get_editor_subsystem(u.LevelEditorSubsystem)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    if u.EditorAssetLibrary.does_asset_exist(LEVEL):
        assert editor.load_level(LEVEL), LEVEL
    else:
        assert editor.new_level(LEVEL, False), LEVEL

    lower, upper = local_landings()
    center = (lower + upper) * 0.5
    links = [actor for actor in actors.get_all_level_actors() if isinstance(actor, u.NavLinkProxy)]
    if not links:
        links = [actors.spawn_actor_from_class(u.NavLinkProxy, center)]
    proxy, = links
    assert proxy.set_actor_location(center, False, False)
    proxy.set_actor_label(LABEL)
    link = u.NavigationLink()
    link.set_editor_property("left", lower - center)
    link.set_editor_property("right", upper - center)
    link.set_editor_property("direction", u.NavLinkDirection.BOTH_WAYS)
    link.set_editor_property("snap_radius", 55.0)
    link.set_editor_property("use_snap_height", True)
    link.set_editor_property("snap_height", 40.0)
    proxy.set_editor_property("point_links", [link])
    proxy.set_editor_property("smart_link_is_relevant", False)

    assert editor.save_current_level()
    assert editor.load_level(LEVEL)
    level_actors = actors.get_all_level_actors()
    proxy, = [actor for actor in level_actors if isinstance(actor, u.NavLinkProxy)]
    assert not any(isinstance(actor, (u.NavMeshBoundsVolume, u.RecastNavMesh)) for actor in level_actors)
    assert not proxy.get_editor_property("smart_link_is_relevant")
    saved, = proxy.get_editor_property("point_links")
    assert saved.direction == u.NavLinkDirection.BOTH_WAYS
    assert saved.get_editor_property("use_snap_height") and saved.get_editor_property("snap_height") == 40.0
    assert saved.get_editor_property("snap_radius") == 55.0
    position = proxy.get_actor_location()
    assert (position + saved.left - lower).length() < 0.01
    assert (position + saved.right - upper).length() < 0.01
    u.log(f"CRYPT3742_HALLWAYS_NAV_LINK_REOPENED lower={lower} upper={upper}")


if __name__ == "__main__":
    build()

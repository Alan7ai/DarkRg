import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "framework/ue"))
import dev_widget
from dev_widget_check import verify_widget

dev_widget.ASSET_PATH = "/Game/TempDevProbe/WBP_DevProbe"
generated = dev_widget.build_widget(save=False)
asset = u.find_object(None, "/Game/TempDevProbe/WBP_DevProbe.WBP_DevProbe")
assert asset and generated
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
context = actors.spawn_actor_from_class(u.Actor, u.Vector(), transient=True)
assert context
try:
    verify_widget(context, asset)
finally:
    actors.destroy_actor(context)

u.log("DEV_WIDGET_TEMP_TEST_PASS")

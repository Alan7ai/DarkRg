"""UE 5.8 editor fixture. No game or installed resources are used."""
import unreal as u

lib = u.BlueprintEditorLibrary
tool = u.get_default_object(u.load_class(None, "/Script/UMGToolSet.UMGToolSet"))
bp = tool.call_method("CreateWidgetBlueprint", ("/Game/LocalChecks", "WBP_ArenaFixture", u.UserWidget))
assert bp
root = next((item.widget for item in tool.call_method("GetWidgets", (bp,)).widgets if not item.parent), None)
if not root:
    root = tool.call_method("AddWidget", (bp, u.CanvasPanel, "Root", None, -1)).widget
for label, mode in [
    ("FixtureNormal", None),
    ("FixtureVariable", None),
    ("FixtureHidden", u.SlateVisibility.HIDDEN),
    ("FixtureCollapsed", u.SlateVisibility.COLLAPSED),
    ("FixtureHitTest", u.SlateVisibility.HIT_TEST_INVISIBLE),
    ("FixtureBoth", u.SlateVisibility.COLLAPSED),
]:
    panel = tool.call_method("AddWidget", (bp, u.Overlay, label, root, -1)).widget
    tool.call_method("ToggleWidgetAsVariable", (bp, panel, label in ("FixtureVariable", "FixtureBoth")))
    if mode is not None:
        panel.set_visibility(mode)
    tool.call_method("AddWidget", (bp, u.Spacer, label+"Spacer", panel, -1))
assert lib.compile_blueprint(bp)
assert u.EditorAssetLibrary.save_loaded_asset(bp)
u.log("Fixture overlays saved")

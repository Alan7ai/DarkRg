"""Validate the authored developer widget in the isolated editor project."""

import unreal as u

from dev_widget import ASSET_PATH, RGL_WIDGET_PATH


def verify_widget(world_context, asset=None, rgl=False):
    asset = asset or u.load_asset(RGL_WIDGET_PATH if rgl else ASSET_PATH)
    assert asset and u.BlueprintEditorLibrary.compile_blueprint(asset)
    graph = u.BlueprintGraphEditor.get_graph_editor_by_name(asset, "RefreshTools")
    assert graph and not graph.list_nodes_with_errors()
    library = u.get_default_object(u.load_class(None, "/Script/UMG.WidgetBlueprintLibrary"))
    overlay = library.call_method("Create", (world_context, asset.generated_class(), None))
    assert overlay
    shown = u.SlateVisibility.HIT_TEST_INVISIBLE
    hidden = u.SlateVisibility.COLLAPSED

    def visibility(name):
        control = overlay.get_editor_property(name)
        assert control, name
        return control.get_visibility()

    for name, expected in (("GodShortcut", "F1"), ("PanelHelp", "F1 切换无敌状态")):
        actual = str(overlay.get_editor_property(name).get_text())
        assert actual == expected, (name, actual)
        assert visibility(name) == shown, name

    assert visibility("ExpandedPanel") == hidden
    assert visibility("CollapsedHint") == hidden
    for expanded, protected in ((True, False), (True, True), (False, True),
                                (False, False), (True, True), (False, True)):
        args = (expanded, protected, False, False) if rgl else (expanded, protected)
        overlay.call_method("RefreshTools", args)
        assert visibility("ExpandedPanel") == (shown if expanded else hidden)
        assert visibility("CollapsedHint") == (shown if not expanded and protected else hidden)
        if expanded:
            assert visibility("GodEnabled") == (shown if protected else hidden)
            assert visibility("GodDisabled") == (hidden if protected else shown)
    if rgl:
        for name, expected in (("FatalShortcut", "F2"), ("FatalUnavailable", "暂不可用")):
            assert str(overlay.get_editor_property(name).get_text()) == expected
        for available, fatal, status in (
            (False, False, "FatalUnavailable"),
            (True, False, "FatalDisabled"),
            (True, True, "FatalEnabled"),
        ):
            overlay.call_method("RefreshTools", (True, False, available, fatal))
            assert visibility("FatalShortcut") == (shown if available else hidden)
            for name in ("FatalUnavailable", "FatalDisabled", "FatalEnabled"):
                assert visibility(name) == (shown if name == status else hidden), name
        for protected, fatal, expected in (
            (False, False, ""), (True, False, "HintText"),
            (False, True, "FatalHint"), (True, True, "CombinedHint"),
        ):
            overlay.call_method("RefreshTools", (False, protected, True, fatal))
            assert visibility("CollapsedHint") == (shown if expected else hidden)
            for name in ("HintText", "FatalHint", "CombinedHint"):
                assert visibility(name) == (shown if name == expected else hidden), name
    overlay.remove_from_parent()
    u.log("3745 developer overlay captions and all expanded and collapsed states verified")

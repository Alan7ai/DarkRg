"""Author and check the Roguelike administrator assets in their own commandlet."""

ASSET_NAMES = ("IA_DNDRglDevF23745", "IMC_DNDRglDevF23745", "WBP_DNDRglDevTools3745")


def author():
    from pathlib import Path
    import sys
    import unreal as u

    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "framework/ue"))

    from dev_key_check import verify_input_assets
    from dev_widget import RGL_INPUT_ACTION, RGL_INPUT_CONTEXT, RGL_WIDGET_NAME, build_input, build_widget
    from dev_widget_check import verify_widget

    assert ASSET_NAMES == (RGL_INPUT_ACTION, RGL_INPUT_CONTEXT, RGL_WIDGET_NAME)
    build_input(rgl=True)
    assert build_widget(rgl=True)
    verify_input_assets()
    verify_input_assets(rgl=True)

    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    context = actors.spawn_actor_from_class(u.Actor, u.Vector(0, 0, 0), transient=True)
    assert context
    try:
        verify_widget(context, rgl=True)
    finally:
        actors.destroy_actor(context)


if __name__ == "__main__":
    author()

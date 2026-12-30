"""Author the manager-side roster for the independent Roguelike hit watcher."""

from pathlib import Path


def declare_source():
    return '''
_fatal_watch_type = L.get_object_reference_type(rgl_hit_watch_class)
_fatal_actor_type = L.get_object_reference_type(u.Actor)
for _fatal_name, _fatal_type in {
    "RglFatalWatchers3745": L.get_array_type(_fatal_watch_type),
    "RglFatalKept3745": L.get_array_type(_fatal_watch_type),
    "RglFatalCovered3745": L.get_array_type(_fatal_actor_type),
    "RglFatalFailed3745": L.get_array_type(_fatal_actor_type),
    "RglFatalCandidate3745": _fatal_watch_type,
    "RglFatalHero3745": _fatal_actor_type,
    "RglFatalHeroASC3745": L.get_object_reference_type(u.AbilitySystemComponent),
    "RglFatalToken3745": L.get_basic_type_by_name("string"),
    "RglFatalRetryAt3745": L.get_basic_type_by_name("real"),
}.items():
    assert L.add_member_variable(bp, _fatal_name, _fatal_type), _fatal_name
for _fatal_name in ("RglSyncFatal3745", "RglClearFatal3745", "RglFatalEligible3745"):
    L.add_function_graph(bp, _fatal_name)
_fatal_editor = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RglFatalEligible3745")
_fatal_editor.add_graph_input_parameter("Enemy", _fatal_actor_type)
_fatal_editor.add_graph_output_parameter("Accepted", L.get_basic_type_by_name("bool"))
'''


def graph_source():
    return Path(__file__).with_name("manager_body.py").read_text(encoding="utf-8")

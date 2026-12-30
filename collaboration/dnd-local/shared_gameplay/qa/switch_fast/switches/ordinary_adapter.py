"""Attach only registered, occupied map modules to the common receiver graph."""
from . import rgl_secret_adapter as rules


def _insert(source, anchor, code):
    if source.count(anchor) != 1:
        raise ValueError("Ordinary switch graph anchor changed: " + anchor)
    return source.replace(anchor, "\n" + code + "\n" + anchor)


def declarations_source():
    common = rules.declarations_source().split('L.add_function_graph(bp, "RglPollNativeRoomLinks")')[0]
    return common + '''
assert L.add_member_variable(bp, "MapSwitchTypes3745", L.get_basic_type_by_name("string"))
assert L.add_member_variable(bp, "MapSwitchClass3745", L.get_class_reference_type(u.Actor))
assert L.add_member_variable(bp, "MapSwitchActors3745", L.get_array_type(L.get_object_reference_type(u.Actor)))
L.add_function_graph(bp, "ObserveMapSwitches3745")
L.add_function_graph(bp, "ObserveMapSwitchLayer3745")
_switch_editor = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ObserveMapSwitchLayer3745")
_switch_editor.add_graph_input_parameter("Stream", L.get_object_reference_type(u.LevelStreaming))
_switch_editor.add_graph_input_parameter("Layer", L.get_basic_type_by_name("string"))
_switch_editor.add_graph_input_parameter("Path", L.get_basic_type_by_name("string"))
'''


def body_source():
    common = (rules.DIRECTORY / "rgl_secret_graph.py").read_text(encoding="utf8").split("def rgl_secret_setup(")[0]
    common = common.replace("DND RGL native-object-link ", "DND ordinary native-object-link ")
    watch = (rules.DIRECTORY / "rgl_secret_watch.py").read_text(encoding="utf8")
    receivers = watch[:watch.index('g = rr_graph("RglPollNativeRoomLinks")')]
    rule = watch[watch.index('g = rr_graph("RglPollSecretRule")'):]
    bridge = (rules.DIRECTORY / "ordinary_graph.py").read_text(encoding="utf8")
    return "\n".join(("_SWITCH_WHOLE_MAP = True", "_RGL_SECRET_WATCH = " + repr(rules.watcher_rules()),
                      common, receivers, bridge, rule))


def install(source):
    source = _insert(source, "assert L.compile_blueprint(bp)\n", declarations_source())
    source = _insert(source, 'after(begin_ready, call("KismetSystemLibrary", "K2_SetTimer",\n'
                     '                        FunctionName="RepairRuinsKeepSeam"', '''
begin_ready = after(begin_ready, call("KismetSystemLibrary", "K2_SetTimer",
    FunctionName="ObserveMapSwitches3745", Time="0.20", bLooping="true", bMaxOncePerFrame="true"))
''')
    return _insert(source, "assert L.compile_blueprint(bp), [str(L.get_node_title(n))", body_source())

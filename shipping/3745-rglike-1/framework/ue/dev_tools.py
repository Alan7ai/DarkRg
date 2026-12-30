"""Install the isolated local tools on the persistent player's manager."""
from pathlib import Path


def install(source):
    def before(anchor, code):
        nonlocal source
        assert source.count(anchor) == 1, anchor
        source = source.replace(anchor, code + '\n' + anchor)

    before('row_api="/Script/UMG.VerticalBoxSlot"', '''
# Subsystems are available through UE's typed getter, not the generic
# object-variable picker. Reuse that pin's exact type for the release handle.
L.add_function_graph(bp,"CaptureDevF13745")
dev_capture = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"CaptureDevF13745")
dev_menu = [str(n) for n in dev_capture.list_available_nodes([])
            if "EnhancedInputLocalPlayerSubsystem" in str(n)]
dev_getter = next(n for n in dev_menu if "PlayerController|" in n)
dev_lookup_node = dev_capture.create_node_from_name(dev_getter,u.Vector2D(),[])
dev_input_type = next(p.get_pin_type() for p in L.list_output_pins(dev_lookup_node)
                      if str(p.get_pin_name()) == "ReturnValue")
''')
    before('    "RoundPawn3744": L.get_object_reference_type(u.Pawn),', '''
    "DevPanel3745": L.get_object_reference_type(dev_widget_class),
    "DevInput3745": dev_input_type,
    "DevOwner3745": L.get_object_reference_type(u.Pawn),
    "DevReleaseTarget3745": L.get_object_reference_type(u.Actor),
    "DevAbility3745": L.get_object_reference_type(u.AbilitySystemComponent),
    "DevCountBefore3745": L.get_basic_type_by_name("int"),
    **{k:L.get_basic_type_by_name("bool") for k in ("DevExpanded3745", "DevProtected3745",
        "DevHomeHeld3745", "DevF1Held3745", "DevF1Queued3745")},''')
    before('health_event=eg.add_custom_event_node("AttachRoundHealth3744")', '''
for proc in ("ReleaseDevF13745", "PollDevTools3745",
             "ProcessDevKeys3745", "RefreshDevTools3745",
             "SetDevImmunity3745", "StopDevTools3745"):
    L.add_function_graph(bp,proc)
dev_graph=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"SetDevImmunity3745")
dev_graph.add_graph_input_parameter("Subject",L.get_object_reference_type(u.Pawn))
dev_graph.add_graph_input_parameter("Enabled",L.get_basic_type_by_name("bool"))
dev_keys=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ProcessDevKeys3745")
for k in ("HomeDown","F1Down"):
    dev_keys.add_graph_input_parameter(k,L.get_basic_type_by_name("bool"))
''')
    # Attach only after the local, living player and their health listener
    # are confirmed. Actor tick itself is disabled between floor transfers.
    before('    after(bound,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="AttachRoundHealth3744"))', '''
    bound=after(bound,call("KismetSystemLibrary","K2_SetTimer",
        FunctionName="PollDevTools3745",Time="0.02",bLooping="true",bMaxOncePerFrame="true"))''')
    before('    dead=store(dead,"FallStart3744",now())', '''
    dead=after(dead,call(L.generated_class(bp).get_path_name(),"StopDevTools3745"))''')
    before('end_retirement=after(end_retirement,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="AttachRoundHealth3744"))', '''
end_retirement=after(end_retirement,call(L.generated_class(bp).get_path_name(),"StopDevTools3745"))''')
    before('g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"StopCourierListener")',
           Path(__file__).with_name("dev_graph.py").read_text(encoding="utf-8"))
    before('assert u.EditorAssetLibrary.save_loaded_asset(bp)', '''
# EnableInput copies these settings when it creates the component. Only
# bound keys are consumed, all other input keeps traversing the stack.
dev_defaults = u.get_default_object(L.generated_class(bp))
dev_defaults.set_editor_property("input_priority", 2147483647)
dev_defaults.set_editor_property("block_input", False)
''')
    return source


def install_rgl(source, fatal_available=False):
    """Adapt the ordinary manager's tool graph for the separate RGL actor."""
    def replace_once(text, anchor, replacement):
        assert text.count(anchor) == 1, anchor
        return text.replace(anchor, replacement)

    fields = '    "DevPanel3745": L.get_object_reference_type(dev_widget_class),'
    source = replace_once(source, fields, '''
    "DevPanel3745": L.get_object_reference_type(rgl_dev_widget_class),
    **{k:L.get_basic_type_by_name("bool") for k in (
        "RglDevFatal3745", "RglDevF2Queued3745", "RglDevModalSuppressed3745")},''')
    declaration = 'dev_keys=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ProcessDevKeys3745")'
    source = replace_once(source, declaration, '''
for proc in ("CaptureRglDevF23745", "ReleaseRglDevF23745",
             "ResetRglDevFatal3745", "SuppressRglDevKeys3745", "ResumeRglDevKeys3745",
             "SyncRglDevKeys3745"):
    L.add_function_graph(bp,proc)
''' + declaration)

    original = Path(__file__).with_name("dev_graph.py").read_text(encoding="utf-8")
    extension = Path(__file__).with_name("dev_rgl_graph.py").read_text(encoding="utf-8")
    graph = original.replace("dev_widget_class", "rgl_dev_widget_class")
    immunity = 'g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"SetDevImmunity3745")'
    graph = replace_once(graph, immunity,
        f'dev_fatal_available = {fatal_available is True!r}\n' + extension + '\n' + immunity)
    graph = replace_once(graph, 'dev_pressed,_ = branch((dev_action,"Started"),get("DevExpanded3745"))',
        '''dev_pressed, _ = dev_unblocked((dev_action,"Started"))
dev_pressed,_ = branch(dev_pressed,get("DevExpanded3745"))''')
    graph = replace_once(graph, 'dev_arm,_ = branch(entry(),get("DevExpanded3745"))', '''
dev_arm,dev_blocked = dev_unblocked(entry())
dev_run(dev_blocked,"SuppressRglDevKeys3745")
dev_arm,_ = branch(dev_arm,get("DevExpanded3745"))''')
    graph = replace_once(graph, '_,dev_bind = branch(join(dev_ready,dev_found),',
        'dev_bound,dev_bind = branch(join(dev_ready,dev_found),')
    graph = replace_once(graph, 'dev_log(dev_bind,"f1=captured")',
        'dev_run(join(dev_bound,dev_log(dev_bind,"f1=captured")),"CaptureRglDevF23745")')
    graph = replace_once(graph, 'dev_release = store(entry(),"DevF1Queued3745","false")', '''
dev_release = dev_run(entry(),"ReleaseRglDevF23745")
dev_release = store(dev_release,"DevF1Queued3745","false")''')
    graph = replace_once(graph, 'Protected=get("DevProtected3745")))',
        '''Protected=get("DevProtected3745"),
    FatalAvailable=dev_fatal_available_pin,Fatal=get("RglDevFatal3745")))''')
    graph = replace_once(graph, '_,dev_scan = branch(entry(),get("EndingRound3744"))', '''
dev_scan,_ = dev_unblocked(entry())
_,dev_scan = branch(dev_scan,get("EndingRound3744"))''')
    graph = replace_once(graph, 'dev_refresh = dev_run(join(dev_open,dev_toggle),"RefreshDevTools3745")',
        '''dev_fatal,dev_idle = branch(dev_idle,get("RglDevF2Queued3745"))
dev_fatal,dev_fatal_hidden = branch(dev_fatal,get("DevExpanded3745"))
dev_fatal,dev_fatal_absent = branch(dev_fatal,valid(get("DevPanel3745")))
dev_fatal,dev_fatal_invalid = dev_fatal_run(dev_fatal)
dev_fatal = store(dev_fatal,"RglDevFatal3745",dev_not(get("RglDevFatal3745")))
dev_fatal_on,dev_fatal_off = branch(dev_fatal,get("RglDevFatal3745"))
dev_fatal_on = dev_run(dev_fatal_on,"RglSyncFatal3745")
dev_fatal_off = dev_run(dev_fatal_off,"RglClearFatal3745")
dev_fatal = join(dev_log(dev_fatal_on,"fatal=enabled"),dev_log(dev_fatal_off,"fatal=disabled"))
dev_idle = join(dev_idle,dev_fatal_hidden,dev_fatal_absent,dev_fatal_invalid)
dev_refresh = dev_run(join(dev_open,dev_toggle,dev_fatal),"RefreshDevTools3745")''')
    graph = replace_once(graph, 'dev_showing,dev_background = branch(dev_input,get("DevExpanded3745"))',
        '''dev_input,dev_blocked = dev_unblocked(dev_input)
dev_run(dev_blocked,"SuppressRglDevKeys3745")
dev_input = dev_run(dev_input,"ResumeRglDevKeys3745")
dev_showing,dev_background = branch(dev_input,get("DevExpanded3745"))''')
    graph = replace_once(graph, 'store(dev_processed,"DevF1Queued3745","false")',
        '''dev_processed = store(dev_processed,"DevF1Queued3745","false")
store(dev_processed,"RglDevF2Queued3745","false")''')
    graph = replace_once(graph, 'dev_stop = dev_run(dev_stop,"ReleaseDevF13745")',
        '''dev_stop = dev_run(dev_stop,"ResetRglDevFatal3745")
dev_stop = dev_run(dev_stop,"ReleaseDevF13745")
dev_stop = store(dev_stop,"RglDevModalSuppressed3745","false")''')
    # Relinquish the compact reward shortcut context before capturing
    # developer keys, even between ticks of the local prompt timer.
    if 'rgl_input.build_manager(bp,rgl_input_class)' in source:
        toggle = 'dev_open = store(dev_open,"DevExpanded3745",dev_not(get("DevExpanded3745")))'
        graph = replace_once(graph, toggle, toggle + '\ndev_open = dev_run(dev_open,"RglSyncShortcutOwner3745")')
    source = replace_once(source, original, graph)
    input_build = 'rgl_input.build_manager(bp,rgl_input_class)'
    if input_build in source:
        source = replace_once(source, input_build, input_build + '''
from dev_tools import wire_rgl_pointer
wire_rgl_pointer(bp)''')
    return source


def wire_rgl_pointer(bp):
    """Connect the admin modal transition to the already authored pointer graphs."""
    from ue_input.author_input import Graph

    sync = Graph(bp, "RglPointerSync")
    api = sync.library.generated_class(bp).get_path_name()
    entry = sync.entry()
    out = sync.pin(*entry, output=True)
    next_pin, = out.list_connected_pins()
    out.break_pin_links()
    checked = sync.run(entry, api, "SyncRglDevKeys3745")
    assert sync.pin(*checked, output=True).try_create_connection(next_pin)

    release = Graph(bp, "RglPointerRelease")
    cleared, = [
        node for node in release.editor.list_all_nodes()
        if any(str(pin.get_pin_name()) == "RglPointerController"
               for pin in release.library.list_input_pins(node))
    ]
    assert not release.pin(cleared, "then", output=True).list_connected_pins()
    release.run((cleared, "then"), api, "SyncRglDevKeys3745")

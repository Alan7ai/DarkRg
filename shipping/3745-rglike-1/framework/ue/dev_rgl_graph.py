# Added to the Roguelike manager only, beside the existing F1 graph.
from dev_widget import RGL_INPUT_ACTION, RGL_INPUT_CONTEXT

dev_fatal_available_pin = "true" if dev_fatal_available else "false"


def dev_unblocked(flow):
    owned, check_view = branch(flow,get("RglPointerOwned"))
    view = get("RglView3745")
    check_view, absent = branch(check_view,valid(view))
    check_view, offscreen = branch(check_view,value("/Script/UMG.Widget","IsInViewport",self=view))
    modal = g.add_get_member_variable_node("RglModalOpen",rgl_view_class.get_path_name())
    wire(modal,"self",view)
    shown,hidden = branch(check_view,(modal,"RglModalOpen"))
    return join(absent,offscreen,hidden),join(owned,shown)


def dev_fatal_run(flow):
    blocked = []
    # The key is live only on the local Roguelike manager during a bound run.
    # Phase 8 starts the native exit. Phase 9 is the terminal fault screen.
    conditions = (dev_fatal_available_pin,get("RglActive3745"),get("PlanReady"),
        dev_not(get("EndingRound3744")),dev_not(get("RglFaulted3745")),
        dev_not(get("AbandonStairAccepted3745")),
        value("KismetMathLibrary","GreaterEqual_IntInt",A=get("RglPhase3745"),B="1"),
        value("KismetMathLibrary","LessEqual_IntInt",A=get("RglPhase3745"),B="11"),
        dev_not(value("KismetMathLibrary","EqualEqual_IntInt",A=get("RglPhase3745"),B="8")),
        dev_not(value("KismetMathLibrary","EqualEqual_IntInt",A=get("RglPhase3745"),B="9")))
    for test in conditions:
        flow,denied = branch(flow,test)
        blocked.append(denied)
    return flow,join(*blocked)


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"CaptureRglDevF23745")
if dev_fatal_available:
    dev_fatal_context = u.load_asset(INPUT_FOLDER + "/" + RGL_INPUT_CONTEXT).get_path_name()
    dev_capture,dev_denied = dev_fatal_run(entry())
    dev_run(dev_denied,"ReleaseRglDevF23745")
    _,dev_bind_fatal = branch(dev_capture,value(dev_interface,"HasMappingContext",
        self=get("DevInput3745"),MappingContext=dev_fatal_context))
    after(dev_bind_fatal,call(dev_interface,"AddMappingContext",self=get("DevInput3745"),
        MappingContext=dev_fatal_context,Priority="2147483647",Options=dev_options))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ReleaseRglDevF23745")
dev_release_fatal = store(entry(),"RglDevF2Queued3745","false")
if dev_fatal_available:
    dev_release_fatal,_ = branch(dev_release_fatal,valid(get("DevInput3745")))
    dev_release_fatal,_ = branch(dev_release_fatal,value(dev_interface,"HasMappingContext",
        self=get("DevInput3745"),MappingContext=dev_fatal_context))
    after(dev_release_fatal,call(dev_interface,"RemoveMappingContext",self=get("DevInput3745"),
        MappingContext=dev_fatal_context,Options=dev_options))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ResetRglDevFatal3745")
dev_had_fatal,dev_was_off = branch(entry(),get("RglDevFatal3745"))
dev_reset_fatal = store(dev_log(dev_had_fatal,"fatal=reset"),"RglDevFatal3745","false")
dev_release_fatal = dev_run(join(dev_reset_fatal,dev_was_off),"RglClearFatal3745")
dev_run(dev_release_fatal,"ReleaseRglDevF23745")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"SuppressRglDevKeys3745")
# The modal may flush pressed keys when it takes the viewport. Latch Home
# until a fresh release is visible again, and discard queued action edges.
_,dev_suppress = branch(entry(),get("RglDevModalSuppressed3745"))
dev_suppress = store(dev_suppress,"DevHomeHeld3745","true")
dev_suppress = store(dev_suppress,"RglDevModalSuppressed3745","true")
dev_suppress = store(dev_suppress,"DevF1Held3745","false")
dev_suppress = dev_run(dev_suppress,"ReleaseDevF13745")
dev_suppress,_ = branch(dev_suppress,valid(get("DevPanel3745")))
after(dev_suppress,call("/Script/UMG.Widget","SetVisibility",
    self=get("DevPanel3745"),InVisibility="Collapsed"))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ResumeRglDevKeys3745")
dev_resume,_ = branch(entry(),get("RglDevModalSuppressed3745"))
dev_resume = store(dev_resume,"RglDevModalSuppressed3745","false")
dev_resume,_ = branch(dev_resume,valid(get("DevPanel3745")))
after(dev_resume,call("/Script/UMG.Widget","SetVisibility",
    self=get("DevPanel3745"),InVisibility="HitTestInvisible"))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"SyncRglDevKeys3745")
dev_visible,dev_covered = dev_unblocked(entry())
dev_release_modal,_ = branch(dev_visible,get("RglDevModalSuppressed3745"))
_,dev_enter_modal = branch(dev_covered,get("RglDevModalSuppressed3745"))
dev_run(dev_release_modal,"ResumeRglDevKeys3745")
dev_run(dev_enter_modal,"SuppressRglDevKeys3745")

if dev_fatal_available:
    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"EventGraph")
    dev_fatal_actions = [str(name) for name in g.list_available_nodes([])
                         if str(name).endswith("EnhancedActionEvents|" + RGL_INPUT_ACTION)]
    assert len(dev_fatal_actions) == 1, dev_fatal_actions
    dev_fatal_action = g.create_node_from_name(dev_fatal_actions[0],u.Vector2D(),[])
    dev_press_fatal,_ = dev_unblocked((dev_fatal_action,"Started"))
    dev_press_fatal,_ = dev_fatal_run(dev_press_fatal)
    dev_press_fatal,_ = branch(dev_press_fatal,get("DevExpanded3745"))
    for dev_field in ("DevInput3745","DevPanel3745","RoundController3744","RoundPawn3744"):
        dev_press_fatal,_ = branch(dev_press_fatal,valid(get(dev_field)))
    dev_press_fatal,_ = branch(dev_press_fatal,value("/Script/UMG.Widget","IsInViewport",self=get("DevPanel3745")))
    dev_press_fatal,_ = branch(dev_press_fatal,equal(get("RoundPawn3744"),
        value("Controller","K2_GetPawn",self=get("RoundController3744"))))
    store(dev_press_fatal,"RglDevF2Queued3745","true")

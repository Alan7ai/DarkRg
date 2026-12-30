"""Poll an old receiver silently and activate the player's stock page once per F.

The receiver belongs to the page, its Inventory belongs to the visit.  Reusing
one must never grant access to the other visit's inventory.
"""


def adapt(edits, span):
    def put(a, b, code):
        assert not any(max(a, left) <= min(b, right) for left, right in edits), (a, b)
        edits[a, b] = code

    assert 'terminal_probe, first_room_view' in span(2369, 2369)
    assert '"ActivateWidget"' in span(2390, 2390)
    assert 'candidate_pane, "Visible"' in span(2393, 2393)
    # The F hit is an attempt, not evidence that the stock page exposed a
    # visit inventory. A rejected stale receiver must stay on the unopened
    # branch. A real open still requires a complete pair at expiration.
    assert 'Stage="room-open"' in span(1974,1974)
    put(1974,1976,'# Pending interaction. The verified receiver owns the durable open event.\n')
    put(516, 516, '''    "VisitReceiverProbe3744": L.get_object_reference_type(raw_class),
    "VisitPanelStage3744": L.get_basic_type_by_name("string"),
    "VisitPanelPending3744": L.get_basic_type_by_name("bool"),
''')
    put(2308, 2308, '''
def visit_panel_log(flow, stage):
    msg = "DND_VISIT_PANEL3744"
    permit = call("GameplayStatics","DoesSaveGameExist",SlotName=get("PlanVisitOpen"),UserIndex="0")
    flow = after(flow,permit)
    for k,v in (("visit",get("PlanVisit")), ("match",get("PlanMatch")), ("stage",stage),
                ("permit",value("KismetStringLibrary","Conv_BoolToString",InBool=(permit,"ReturnValue"))),
                ("verified",value("KismetStringLibrary","Conv_BoolToString",InBool=get("CourierJournalOpeningVerified")))):
        msg = value("KismetStringLibrary","Concat_StrStr",A=msg,B=" "+k+"=")
        msg = value("KismetStringLibrary","Concat_StrStr",A=msg,B=v)
    if stage == "interaction":
        target_class=value("GameplayStatics","GetObjectClass",Object=get("CourierTarget"))
        for k,label in (("target",value("KismetSystemLibrary","GetPathName",Object=get("CourierTarget"))),
                        ("class",value("KismetSystemLibrary","GetClassDisplayName",Class=target_class))):
            msg=value("KismetStringLibrary","Concat_StrStr",A=msg,B=" "+k+"=")
            msg=value("KismetStringLibrary","Concat_StrStr",A=msg,B=label)
    return after(flow,call("KismetSystemLibrary","PrintString",InString=msg,bPrintToScreen="false",bPrintToLog="true"))

''' + span(2308, 2308))
    put(2311, 2312, '''request = store(entry(),"VisitPanelPending3744","true")
request = store(request,"VisitPanelStage3744","awaiting-page")
request = visit_panel_log(request,"interaction")
''' + span(2311, 2312).replace('store(entry(),', 'store(request,'))
    put(2334, 2335, span(2334, 2335).replace('pending, _ =','pending, elapsed =') + '''
failed,_ = branch(elapsed,get("VisitPanelPending3744"))
failed = store(failed,"VisitPanelPending3744","false")
failed = visit_panel_log(failed,get("VisitPanelStage3744"))
# Only on failure, log active inventory types for this player. Never dump item values.
failed,_ = branch(failed,valid(get("FirstCourierBox")))
outer = value("KismetSystemLibrary","GetOuterObject",Object=get("FirstCourierBox"))
failed,_ = branch(failed,valid(outer))
path = value("KismetSystemLibrary","GetPathName",Object=outer)
for excluded in ("|", '"', chr(10), chr(13)):
    _,failed = branch(failed,value("KismetStringLibrary","Contains",SearchIn=path,Substring=excluded))
cmd = value("KismetStringLibrary","Concat_StrStr",A='GETALL DCBoxInventory InventoryId OUTER="',B=path)
cmd = value("KismetStringLibrary","Concat_StrStr",A=cmd,B='"')
after(failed,call("KismetSystemLibrary","ExecuteConsoleCommand",Command=cmd,SpecificPlayer=get("OriginalController")))
''')
    put(517, 517, '''    "VisitPageWasActive3744": L.get_basic_type_by_name("bool"),
    "VisitPageWasVisible3744": L.get_basic_type_by_name("bool"),
''' + span(517, 517))
    # FindNativeCourierPanel runs for up to one second and may enumerate
    # several widgets per tick. Keep stale candidates off the CommonUI path.
    # An uninitialized first page can still populate on its first activation.
    put(2367, 2384, '''candidate,_=branch(candidate,get("VisitPanelPending3744"))
candidate,_=branch(candidate,value("KismetMathLibrary","Greater_DoubleDouble",
    A=get("NativeCourierOpenUntil"),B=native_panel_time()))
candidate,_=branch(candidate,valid(get("CourierTarget")))
candidate,_=branch(candidate,valid(get("CourierJournal")))
candidate,_=branch(candidate,value("KismetMathLibrary","Less_DoubleDouble",A=now(),B=get("Deadline")))
_,candidate=branch(candidate,get("CourierJournalPairChanged"))
candidate = reset_ref(candidate,"VisitReceiverProbe3744")
candidate = after(candidate,call("KismetSystemLibrary","SetObjectPropertyByName",
    Object=current_manager(),PropertyName="VisitReceiverProbe3744",Value=candidate_receiver))
candidate,no_widget = branch(candidate,valid(get("VisitReceiverProbe3744")))
store(no_widget,"VisitPanelStage3744","receiver-unavailable")
mount = g.add_get_member_variable_node("Inventory",raw_class.get_path_name())
wire(mount,"self",get("VisitReceiverProbe3744"))
mounted = mount,"Inventory"

def check_visit_box(flow):
    live,empty = branch(flow,valid(mounted))
    second,first = branch(live,phase(14))
    stale,second = branch(second,equal(mounted,get("FirstCourierBox")))
    reopening,initial = branch(join(first,second),get("CourierJournalOpeningVerified"))
    same,changed = branch(reopening,equal(mounted,get("CourierJournalStoredBox")))
    refused=join(store(stale,"VisitPanelStage3744","prior-visit-inventory"),
                 store(changed,"VisitPanelStage3744","reopen-inventory-changed"))
    return join(initial,same),empty,refused

ready,empty,waiting=check_visit_box(candidate)
needs_binding,bootstrap=branch(empty,value("KismetMathLibrary","BooleanOR",
    A=get("CourierJournalOpeningVerified"),B=valid(get("FirstCourierBox"))))
waiting=join(waiting,store(needs_binding,"VisitPanelStage3744","inventory-not-mounted"))
reset_ref(waiting,"VisitReceiverProbe3744")
# Consume before calling CommonUI. A rejected activation cannot run again
# on another loop iteration or the next tick, even if the page was rebuilt.
candidate=store(join(ready,bootstrap),"NativeCourierOpenUntil","0")
candidate=store(candidate,"VisitPanelStage3744","activating-page")
candidate=store(candidate,"VisitPageWasActive3744",native_page_active(candidate_page))
candidate=store(candidate,"VisitPageWasVisible3744",value(widget_api,"IsVisible",self=candidate_page))
''')
    put(2391, 2396, '''source,inactive_page=branch(source,native_page_active(candidate_page))
source,hidden_page=branch(source,value(widget_api,"IsVisible",self=candidate_page))
source=after(source,call(widget_api,"ForceLayoutPrepass",self=candidate_page))
# CommonUI activation can refresh the page. Read its receiver again before
# recording the open, and keep the original Tab state on any failed attempt.
source,lost_receiver=branch(source,valid(get("VisitReceiverProbe3744")))
source,no_box,refused=check_visit_box(source)
source,cancelled=branch(source,get("VisitPanelPending3744"))
source,lost_target=branch(source,valid(get("CourierTarget")))
source,lost_journal=branch(source,valid(get("CourierJournal")))
rejected=join(inactive_page,hidden_page,refused,cancelled,lost_target,lost_journal,
              store(lost_receiver,"VisitPanelStage3744","receiver-unavailable"),
              store(no_box,"VisitPanelStage3744","inventory-not-mounted"))
source,late=branch(source,value("KismetMathLibrary","Less_DoubleDouble",A=now(),B=get("Deadline")))
source=store(source,"CourierRoomSeconds",now())
source=store(source,"VisitPanelStage3744","recording-open")
source=after(source,call(native_panel_owner,"RecordCourierJournal",Stage="room-open",OpenedCourier=get("CourierTarget")))
source,wrong_actor=branch(source,equal(get("CourierJournalNativeActor"),get("CourierTarget")))
conflict,source=branch(source,get("CourierJournalPairChanged"))
# The journal restores its prior length if SaveGameToSlot fails. No input
# may be accepted until this exact interaction has a durable open record.
opening_events=g.add_get_member_variable_node("Events",record_class.get_path_name())
wire(opening_events,"self",get("CourierJournal"))
source,not_saved=branch(source,value("KismetMathLibrary","Greater_IntInt",
    A=value("KismetArrayLibrary","Array_Length",TargetArray=(opening_events,"Events")),
    B=get("CourierJournalPreviousLength")))
source=store(source,"VisitPanelStage3744","rendering")
''' + span(2393, 2394) + '''source,page_not_drawn=branch(source,value(widget_api,"IsRendered",self=candidate_page))
source,pane_not_drawn=branch(source,value(widget_api,"IsRendered",self=candidate_pane))
rejected=join(rejected,late,wrong_actor,conflict,not_saved,page_not_drawn,pane_not_drawn)
rejected=reset_ref(rejected,"VisitReceiverProbe3744")
rejected=panel_show(rejected,candidate_pane,"Collapsed")
keep_open,undo=branch(rejected,get("VisitPageWasActive3744"))
undo,already_inactive=branch(undo,native_page_active(candidate_page))
restored=join(keep_open,already_inactive,after(undo,call(activatable,"DeactivateWidget",self=candidate_page)))
_,hide=branch(restored,get("VisitPageWasVisible3744"))
panel_show(hide,candidate_page,"Collapsed")
source=reset_ref(source,"VisitReceiverProbe3744")
''')
    put(2403, 2403, '''source=store(source,"VisitPanelPending3744","false")
source=after(source,call(native_panel_owner,"CaptureCourierJournalInventories"))
visit_panel_log(source,"mounted")
''')
    put(2755, 2755, span(2755, 2755) + '''later,earlier=branch(remember,phase(14))
_,later=branch(later,equal(remember_box,get("FirstCourierBox")))
remember=join(earlier,later)
''')
    put(2643,2643,'''reset_journal=store(reset_journal,"VisitPanelPending3744","false")
''' + span(2643,2643))

# Inlined into the local manager after the shared graph helpers are defined.
# The installed damage immunity design asset grants this exact tag. We only
# own one non-replicated contribution on the active round's local ASC.
dev_gas = "/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"
dev_asc = "/Script/GameplayAbilities.AbilitySystemComponent"
dev_tag = '(TagName="State.Immune.Damage")'
dev_manager = L.generated_class(bp).get_path_name()
from dev_widget import ACTION_NAME, CONTEXT_NAME, INPUT_FOLDER
dev_context = u.load_asset(INPUT_FOLDER + "/" + CONTEXT_NAME).get_path_name()
dev_interface = "/Script/EnhancedInput.EnhancedInputSubsystemInterface"
dev_options = "(bIgnoreAllPressedKeysUntilRelease=True,bForceImmediately=True,bNotifyUserSettings=False)"


def dev_tags():
    return value("/Script/GameplayTags.BlueprintGameplayTagLibrary",
                 "MakeGameplayTagContainerFromTag", SingleTag=dev_tag)


def dev_count(component):
    return value(dev_asc, "GetGameplayTagCount", self=component, GameplayTag=dev_tag)


def dev_log(flow, message):
    return after(flow,call("KismetSystemLibrary","PrintString",
        InString="DND_DEV3745 "+message,bPrintToScreen="false",bPrintToLog="true"))


def dev_not(flag):
    return value("KismetMathLibrary","Not_PreBool",A=flag)


def dev_run(flow, procedure, **inputs):
    return after(flow,call(dev_manager,procedure,**inputs))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"SetDevImmunity3745")
dev_subject = entry()[0],"Subject"
dev_enable, dev_disable = branch(entry(),(entry()[0],"Enabled"))
_,dev_enable = branch(dev_enable,get("EndingRound3744"))
_,dev_enable = branch(dev_enable,get("DevProtected3745"))
dev_enable,_ = branch(dev_enable,valid(dev_subject))
dev_enable,_ = branch(dev_enable,equal(dev_subject,get("RoundPawn3744")))
dev_target = value(dev_gas,"GetAbilitySystemComponent",Actor=dev_subject)
dev_enable,dev_no_asc = branch(dev_enable,valid(dev_target))
dev_enable = store(dev_enable,"DevCountBefore3745",dev_count(dev_target))
dev_add = call(dev_gas,"AddLooseGameplayTags",Actor=dev_subject,
               GameplayTags=dev_tags(),bShouldReplicate="false")
dev_added,dev_failed = branch(after(dev_enable,dev_add),(dev_add,"ReturnValue"))
dev_proven,dev_missing = branch(dev_added,value("KismetMathLibrary","Greater_IntInt",
    A=dev_count(dev_target),B=get("DevCountBefore3745")))
dev_log(join(dev_no_asc,dev_failed,dev_missing),"immunity=unconfirmed")
dev_proven = store(dev_proven,"DevOwner3745",dev_subject)
dev_proven = store(dev_proven,"DevAbility3745",dev_target)
dev_proven = store(dev_proven,"DevProtected3745","true")
dev_log(dev_proven,"immunity=enabled")

# A late shutdown may find possession already surrendered. Never use the
# replacement pawn as a release target, and never strip other stacked buffs.
dev_disable,_ = branch(dev_disable,get("DevProtected3745"))
dev_disable,_ = branch(dev_disable,equal(dev_subject,get("DevOwner3745")))
dev_remove,dev_lost = branch(dev_disable,valid(get("DevAbility3745")))
dev_remove,dev_empty = branch(dev_remove,value("KismetMathLibrary","Greater_IntInt",
    A=dev_count(get("DevAbility3745")),B="0"))
dev_remove,dev_stale = branch(dev_remove,valid(get("DevOwner3745")))
dev_remove,dev_replaced = branch(dev_remove,equal(get("DevAbility3745"),
    value(dev_gas,"GetAbilitySystemComponent",Actor=get("DevOwner3745"))))
dev_remove = store(dev_remove,"DevReleaseTarget3745",get("DevOwner3745"))
# The ASC can live on the PlayerState after the old pawn is detached.
# Only use its actor owner if that actor resolves to the same ASC.
dev_fallback = store(join(dev_stale,dev_replaced),"DevReleaseTarget3745",
    value("ActorComponent","GetOwner",self=get("DevAbility3745")))
dev_fallback,dev_no_actor = branch(dev_fallback,valid(get("DevReleaseTarget3745")))
dev_fallback,dev_wrong = branch(dev_fallback,equal(get("DevAbility3745"),
    value(dev_gas,"GetAbilitySystemComponent",Actor=get("DevReleaseTarget3745"))))
dev_drop = call(dev_gas,"RemoveLooseGameplayTags",Actor=get("DevReleaseTarget3745"),
                GameplayTags=dev_tags(),bShouldReplicate="false")
dev_removed,dev_failure = branch(after(join(dev_remove,dev_fallback),dev_drop),(dev_drop,"ReturnValue"))
dev_log(reset_ref(join(dev_no_actor,dev_wrong,dev_failure),"DevReleaseTarget3745"),"immunity=release-pending")
dev_removed = dev_log(dev_removed,"immunity=disabled")
dev_late = dev_log(join(dev_lost,dev_empty),"immunity=detached")
dev_released = store(join(dev_removed,dev_late),"DevProtected3745","false")
dev_released = reset_ref(dev_released,"DevReleaseTarget3745")
dev_released = reset_ref(dev_released,"DevAbility3745")
reset_ref(dev_released,"DevOwner3745")

# The action event registers a real Enhanced Input delegate. UE uses this
# binding to consume legacy F1 presses, repeats and releases before gameplay.
# Never rebuild input mappings in the middle of input stack dispatch.
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"EventGraph")
dev_actions = [str(name) for name in g.list_available_nodes([])
               if str(name).endswith("EnhancedActionEvents|" + ACTION_NAME)]
assert len(dev_actions) == 1, dev_actions
dev_action = g.create_node_from_name(dev_actions[0],u.Vector2D(),[])
dev_pressed,_ = branch((dev_action,"Started"),get("DevExpanded3745"))
_,dev_pressed = branch(dev_pressed,get("EndingRound3744"))
for dev_field in ("DevInput3745","DevPanel3745","RoundController3744","RoundPawn3744"):
    dev_pressed,_ = branch(dev_pressed,valid(get(dev_field)))
dev_pressed,_ = branch(dev_pressed,value("/Script/UMG.Widget","IsInViewport",self=get("DevPanel3745")))
dev_pressed,_ = branch(dev_pressed,equal(get("RoundPawn3744"),
    value("Controller","K2_GetPawn",self=get("RoundController3744"))))
# A new Started proves a fresh edge even when the release fell between polls.
dev_pressed = store(dev_pressed,"DevF1Held3745","false")
store(dev_pressed,"DevF1Queued3745","true")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"CaptureDevF13745")
dev_arm,_ = branch(entry(),get("DevExpanded3745"))
for dev_field in ("DevPanel3745","RoundController3744","RoundPawn3744"):
    dev_arm,_ = branch(dev_arm,valid(get(dev_field)))
dev_arm,_ = branch(dev_arm,value("/Script/UMG.Widget","IsInViewport",self=get("DevPanel3745")))
dev_arm,_ = branch(dev_arm,equal(get("RoundPawn3744"),
    value("Controller","K2_GetPawn",self=get("RoundController3744"))))
dev_ready,dev_find = branch(dev_arm,valid(get("DevInput3745")))
wire(dev_lookup_node,"PlayerController",get("RoundController3744"))
dev_find = store(dev_find,"DevInput3745",(dev_lookup_node,"ReturnValue"))
dev_found,_ = branch(dev_find,valid(get("DevInput3745")))
# Reacquire only our own mapping if travel cleared the local input contexts.
_,dev_bind = branch(join(dev_ready,dev_found),value(dev_interface,"HasMappingContext",
    self=get("DevInput3745"),MappingContext=dev_context))
dev_bind = after(dev_bind,call("Actor","EnableInput",PlayerController=get("RoundController3744")))
dev_bind = after(dev_bind,call(dev_interface,"AddMappingContext",self=get("DevInput3745"),
    MappingContext=dev_context,Priority="2147483647",Options=dev_options))
dev_log(dev_bind,"f1=captured")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ReleaseDevF13745")
dev_release = store(entry(),"DevF1Queued3745","false")
dev_release,_ = branch(dev_release,valid(get("DevInput3745")))
dev_release = after(dev_release,call(dev_interface,"RemoveMappingContext",self=get("DevInput3745"),
    MappingContext=dev_context,Options=dev_options))
dev_release = after(dev_release,call("Actor","DisableInput",PlayerController=get("RoundController3744")))
dev_log(reset_ref(dev_release,"DevInput3745"),"f1=released")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"RefreshDevTools3745")
dev_draw,dev_create = branch(entry(),valid(get("DevPanel3745")))
dev_create,_ = branch(dev_create,get("DevExpanded3745"))
dev_create,_ = branch(dev_create,valid(get("RoundController3744")))
dev_widget = call("/Script/UMG.WidgetBlueprintLibrary","Create",
    WidgetType=dev_widget_class.get_path_name(), OwningPlayer=get("RoundController3744"))
dev_create = after(after(dev_create,dev_widget),call("KismetSystemLibrary","SetObjectPropertyByName",
    Object=current_manager(),PropertyName="DevPanel3745",Value=(dev_widget,"ReturnValue")))
dev_create,dev_error = branch(dev_create,valid(get("DevPanel3745")))
dev_error = dev_run(store(dev_error,"DevExpanded3745","false"),"ReleaseDevF13745")
dev_log(dev_error,"overlay=failed")
dev_draw,dev_unmounted = branch(dev_draw,value("/Script/UMG.Widget","IsInViewport",self=get("DevPanel3745")))
dev_unmounted,dev_no_viewport = branch(dev_unmounted,valid(get("RoundController3744")))
dev_create = after(join(dev_create,dev_unmounted),call("/Script/UMG.Widget","SetVisibility",
    self=get("DevPanel3745"),InVisibility="HitTestInvisible"))
dev_create = after(dev_create,call("/Script/UMG.UserWidget","AddToViewport",
    self=get("DevPanel3745"),ZOrder="80"))
dev_refreshed = after(join(dev_create,dev_draw,dev_no_viewport),call(dev_widget_class.get_path_name(),"RefreshTools",
    self=get("DevPanel3745"),Expanded=get("DevExpanded3745"),Protected=get("DevProtected3745")))
dev_expanded,dev_collapsed = branch(dev_refreshed,get("DevExpanded3745"))
dev_run(dev_expanded,"CaptureDevF13745")
dev_run(dev_collapsed,"ReleaseDevF13745")

# Both keys need a release between actions. A second key held while the
# overlay opens is latched, so it cannot turn immunity on unexpectedly.
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ProcessDevKeys3745")
dev_home = entry()[0],"HomeDown"
dev_f1 = entry()[0],"F1Down"
_,dev_scan = branch(entry(),get("EndingRound3744"))
dev_open,dev_other = branch(dev_scan,value("KismetMathLibrary","BooleanAND",
    A=dev_home,B=dev_not(get("DevHomeHeld3745"))))
dev_open = store(dev_open,"DevExpanded3745",dev_not(get("DevExpanded3745")))
dev_toggle,dev_idle = branch(dev_other,value("KismetMathLibrary","BooleanAND",
    A=dev_f1,B=dev_not(get("DevF1Held3745"))))
dev_toggle,dev_hidden = branch(dev_toggle,get("DevExpanded3745"))
dev_toggle,dev_absent = branch(dev_toggle,valid(get("DevPanel3745")))
dev_toggle = dev_run(dev_toggle,"SetDevImmunity3745",
    Subject=get("RoundPawn3744"),Enabled=dev_not(get("DevProtected3745")))
dev_refresh = dev_run(join(dev_open,dev_toggle),"RefreshDevTools3745")
dev_latch = store(join(dev_refresh,dev_idle,dev_hidden,dev_absent),"DevHomeHeld3745",dev_home)
store(dev_latch,"DevF1Held3745",dev_f1)

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"PollDevTools3745")
dev_closed,dev_input = branch(entry(),get("EndingRound3744"))
dev_controller = get("RoundController3744")
dev_player = get("RoundPawn3744")
dev_input,dev_missing_pc = branch(dev_input,valid(dev_controller))
dev_input,dev_missing_pawn = branch(dev_input,valid(dev_player))
dev_run(join(dev_closed,dev_missing_pc,dev_missing_pawn),"StopDevTools3745")
# The stock controller may briefly detach on travel. Keep the sampler but
# take no input until it controls the original round pawn again.
dev_input,dev_detached = branch(dev_input,equal(dev_player,value("Controller","K2_GetPawn",self=dev_controller)))
dev_run(dev_detached,"ReleaseDevF13745")
dev_showing,dev_background = branch(dev_input,get("DevExpanded3745"))
dev_showing,dev_rebuild = branch(dev_showing,valid(get("DevPanel3745")))
dev_showing,dev_offscreen = branch(dev_showing,value("/Script/UMG.Widget","IsInViewport",self=get("DevPanel3745")))
dev_rebuild = dev_run(join(dev_rebuild,dev_offscreen),"ReleaseDevF13745")
dev_run(dev_rebuild,"RefreshDevTools3745")
dev_showing = dev_run(dev_showing,"CaptureDevF13745")
dev_input = join(dev_showing,dev_background)
dev_processed = dev_run(dev_input,"ProcessDevKeys3745",
    HomeDown=value("PlayerController","IsInputKeyDown",self=dev_controller,Key="Home"),
    F1Down=get("DevF1Queued3745"))
store(dev_processed,"DevF1Queued3745","false")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"StopDevTools3745")
dev_stop = after(entry(),call("KismetSystemLibrary","K2_ClearTimer",FunctionName="PollDevTools3745"))
dev_stop = dev_run(dev_stop,"ReleaseDevF13745")
dev_stop = dev_run(dev_stop,"SetDevImmunity3745",Subject=get("DevOwner3745"),Enabled="false")
for dev_field in ("DevHomeHeld3745","DevF1Held3745","DevExpanded3745"):
    dev_stop = store(dev_stop,dev_field,"false")
dev_stop,_ = branch(dev_stop,valid(get("DevPanel3745")))
dev_stop = after(dev_stop,call("/Script/UMG.Widget","RemoveFromParent",self=get("DevPanel3745")))
reset_ref(dev_stop,"DevPanel3745")

# Inlined after the gear fields and their identity helpers have been authored.


def _rgl_author_shop_observer():
    global g
    outer = g
    widget_api = '/Script/UMG.Widget'
    library = '/Script/UMG.WidgetBlueprintLibrary'
    system = 'KismetSystemLibrary'
    strings = 'KismetStringLibrary'
    math = 'KismetMathLibrary'
    gas = '/Script/GameplayAbilities.AbilitySystemBlueprintLibrary'
    ability_component = '/Script/GameplayAbilities.AbilitySystemComponent'
    panel_class = 'WB_GoblinSmuggler_C'
    item_class = 'WB_GoblinSmugglerItem_C'
    opened = 'RglShopPanelOpen3745'

    def key(field):
        return 'RglVisit' + field + '3745'

    def obs(field):
        return get(key(field))

    def put(flow, field, data):
        return store(flow, key(field), data)

    def graph(name):
        return u.BlueprintGraphEditor.get_graph_editor_by_name(bp, name)

    def invoke(flow, name, **arguments):
        return after(flow, call(manager_class, name, **arguments))

    def text_number(number):
        return value(strings, 'Conv_IntToString', InInt=number)

    def flag(condition):
        return value(math, 'SelectString', A='1', B='0', bPickA=condition)

    def cat(a, b):
        return value(strings, 'Concat_StrStr', A=a, B=b)

    def count(flow, field):
        return put(flow, field, rgl_gear_int('Add', obs(field), '1'))

    def reached(field):
        return value(math, 'GreaterEqual_DoubleDouble', A=now(), B=obs(field))

    def deadline(seconds):
        return value(math, 'Add_DoubleDouble', A=now(), B=seconds)

    def class_name(subject):
        cls = value('GameplayStatics', 'GetObjectClass', Object=subject)
        return value(system, 'GetClassDisplayName', Class=cls)

    def cursor():
        node = g.add_get_member_variable_node('bShowMouseCursor', '/Script/Engine.PlayerController')
        wire(node, 'self', get('RoundController3744'))
        return node, 'bShowMouseCursor'

    g = graph('RglResetShopObservation3745')
    reset = store(invoke(entry(), 'RglStopShopEvents3745'), opened, 'false')
    for field in ('FDown', 'CursorSeen', 'PanelSeen', 'PanelClosed', 'TraceAttached', 'TraceOwnedPanel',
                  'InteractTargetSeen', 'PlayerMerchantSeen', 'NpcInteractTagSeen', 'NpcCollisionSeen',
                  'PlayerPrimary', 'MerchantPrimary', 'NpcEvent', 'MerchantTarget', 'MerchantHit',
                  'ConfirmedNpc', 'PageFound', 'BoothSent', 'BoothBound'):
        reset = put(reset, field, 'false')
    for field in ('Attempts', 'Scans', 'Saves', 'Panels', 'Items', 'PanelCandidates', 'ItemCandidates',
                  'PeakItems', 'Examined', 'FUntil', 'NextScan', 'NextSave'):
        reset = put(reset, field, '0')
    reset = put(reset, 'Signature', '')
    reset_ref(reset, key('TraceWidget'))

    def scan_component(flow, actor, expected, field):
        components = value('Actor', 'K2_GetComponentsByClass', self=actor,
                           ComponentClass='/Script/Engine.ActorComponent')
        loop = foreach(flow, components)
        component = loop, 'Array Element'
        present, _ = branch((loop, 'LoopBody'), valid(component))
        matching, _ = branch(present, rgl_gear_equal(class_name(component), expected))
        put(matching, field, 'true')
        return loop, 'Completed'

    # DCPlayerController owns GetInGameMerchantComponent. Keep the pawn
    # fallback for an alternate class layout, without losing the controller.
    g = graph('RglScanShopComponents3745')
    npc = get('RglSmuggler3745')
    pawn = get('RoundPawn3744')
    components, _ = branch(entry(), valid(npc))
    components, _ = branch(components, valid(pawn))
    collides, disabled = branch(components, value('Actor', 'GetActorEnableCollision', self=npc))
    collides = put(collides, 'NpcCollisionSeen', 'true')
    components = scan_component(join(collides, disabled), npc, 'InteractableTargetComponent', 'InteractTargetSeen')
    controller = get('RoundController3744')
    found, absent = branch(components, valid(controller))
    found = scan_component(found, controller, 'DCInGameMerchantComponent', 'PlayerMerchantSeen')
    _, fallback = branch(join(absent, found), obs('PlayerMerchantSeen'))
    scan_component(fallback, pawn, 'DCInGameMerchantComponent', 'PlayerMerchantSeen')

    # Sample the ability's original tag during the short interval after F.
    g = graph('RglSampleShopAbility3745')
    _, ability = branch(entry(), obs('NpcInteractTagSeen'))
    pawn = get('RoundPawn3744')
    ability, _ = branch(ability, valid(pawn))
    asc = value(gas, 'GetAbilitySystemComponent', Actor=pawn)
    ability, _ = branch(ability, valid(asc))
    tag = value(ability_component, 'GetGameplayTagCount', self=asc,
                GameplayTag='(TagName="Ability.NPC.Interact")')
    ability, _ = branch(ability, rgl_gear_int('Greater', tag, '0'))
    put(ability, 'NpcInteractTagSeen', 'true')

    # Visibility of a pooled UserWidget is not attachment to the live screen.
    # Follow only its actual panel slot or the owner of its immediate WidgetTree.
    g = graph('RglTraceShopWidget3745')
    traced = put(entry(), 'TraceAttached', 'false')
    traced = put(traced, 'TraceOwnedPanel', 'false')
    traced = put(traced, 'TraceWidget', (entry()[0], 'Widget'))
    walk = g.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForLoopWithBreak')
    wire(walk, 'FirstIndex', '0')
    wire(walk, 'LastIndex', '15')
    loop_input, = [str(p.get_pin_name()) for p in L.list_input_pins(walk)
                   if str(p.get_pin_name()).lower() in ('exec', 'execute')]
    after(traced, walk, loop_input)
    candidate = obs('TraceWidget')
    live, missing = branch((walk, 'LoopBody'), valid(candidate))
    live, hidden = branch(live, value(widget_api, 'IsVisible', self=candidate))
    panel, other = branch(live, rgl_gear_equal(class_name(candidate), panel_class))
    panel, foreign = branch(panel, equal(value(widget_api, 'GetOwningPlayer', self=candidate),
                                         get('RoundController3744')))
    panel = put(panel, 'TraceOwnedPanel', 'true')
    attached, child = branch(join(panel, other), value(widget_api, 'IsInViewport', self=candidate))
    attached = put(attached, 'TraceAttached', obs('TraceOwnedPanel'))
    parent = value(widget_api, 'GetParent', self=candidate)
    in_panel, in_tree = branch(child, valid(parent))
    put(in_panel, 'TraceWidget', parent)
    tree = value(system, 'GetOuterObject', Object=candidate)
    in_tree, detached = branch(in_tree, rgl_gear_equal(class_name(tree), 'WidgetTree'))
    owner = value(system, 'GetOuterObject', Object=tree)
    in_tree, host = crypt_cast_widget(in_tree, owner, u.Widget.static_class())
    put(in_tree, 'TraceWidget', host)
    after(join(missing, hidden, foreign, attached, detached, (host[0], 'CastFailed')), walk, 'Break')
    reset_ref((walk, 'Completed'), key('TraceWidget'))

    # One UE traversal per sample. Ignore everything except exact native classes,
    # and bound ancestry work even if the UI has a large pooled item list.
    g = graph('RglScanShopWidgets3745')
    scan = entry()
    for field in ('Panels', 'Items', 'PanelCandidates', 'ItemCandidates', 'Examined'):
        scan = put(scan, field, '0')
    found = call(library, 'GetAllWidgetsOfClass', WidgetClass='/Script/UMG.UserWidget', TopLevelOnly='false')
    widgets = foreach(after(scan, found), (found, 'FoundWidgets'))
    widget = widgets, 'Array Element'
    sample, _ = branch((widgets, 'LoopBody'), valid(widget))
    sample, _ = branch(sample, rgl_gear_int('Less', obs('Examined'), '64'))
    panel, item = branch(sample, rgl_gear_equal(class_name(widget), panel_class))
    item, _ = branch(item, rgl_gear_equal(class_name(widget), item_class))
    for section, stem in ((panel, 'Panel'), (item, 'Item')):
        section = count(section, 'Examined')
        section, _ = branch(section, value(widget_api, 'IsVisible', self=widget))
        section = count(section, stem + 'Candidates')
        section = invoke(section, 'RglTraceShopWidget3745', Widget=widget)
        section, _ = branch(section, obs('TraceAttached'))
        count(section, stem + 's')
    done = (widgets, 'Completed')
    new_peak, same_peak = branch(done, rgl_gear_int('Greater', obs('Items'), obs('PeakItems')))
    new_peak = put(new_peak, 'PeakItems', obs('Items'))
    at_least_one, none = branch(join(new_peak, same_peak), rgl_gear_int('Greater', obs('Panels'), '0'))
    at_least_one = put(at_least_one, 'PanelSeen', 'true')
    store(at_least_one, opened, cursor())
    closed, never_opened = branch(none, obs('PanelSeen'))
    closed = put(closed, 'PanelClosed', 'true')
    store(join(closed, never_opened), opened, 'false')

    g = graph('RglSaveShopObservation3745')
    save, _ = branch(entry(), rgl_gear_int('Less', obs('Saves'), '8'))
    save, _ = branch(save, reached('NextSave'))
    # Never publish a generic or mis-bound slot, even when a prior station used
    # the same manager. The identity is the just-accepted gear receipt's scope.
    save, _ = branch(save, rgl_gear_int('EqualEqual', get('RglGearStage3745'), get('RglStage3745')))
    save, _ = branch(save, rgl_gear_equal(get('RglGearNonce3745'), get('RglNonce3745')))
    for live, saved in rgl_gear_identity:
        save, _ = branch(save, rgl_gear_equal(get(live), get(saved)))
    save, _ = branch(save, rgl_gear_int('EqualEqual', value(strings, 'Len', S=get('RglGearMatch3745')), '32'))
    metrics = (
        ('fAttempts', text_number(obs('Attempts'))), ('cursorSeen', flag(obs('CursorSeen'))),
        ('shelfBound', flag(get('RglShopBound3745'))), ('offers', text_number(get('RglShopOffers3745'))),
        ('merchantReady', flag(get('RglSmugglerReady3745'))),
        ('merchantValid', flag(valid(get('RglSmuggler3745')))),
        ('panelSeen', flag(obs('PanelSeen'))), ('panelClosed', flag(obs('PanelClosed'))),
        ('panelCandidates', text_number(obs('PanelCandidates'))),
        ('itemCandidates', text_number(obs('ItemCandidates'))), ('peakItems', text_number(obs('PeakItems'))),
        ('interactTargetSeen', flag(obs('InteractTargetSeen'))), ('playerMerchantSeen', flag(obs('PlayerMerchantSeen'))),
        ('npcInteractTagSeen', flag(obs('NpcInteractTagSeen'))), ('npcCollisionSeen', flag(obs('NpcCollisionSeen'))),
        ('playerPrimary', flag(obs('PlayerPrimary'))), ('merchantPrimary', flag(obs('MerchantPrimary'))),
        ('npcEvent', flag(obs('NpcEvent'))), ('merchantTarget', flag(obs('MerchantTarget'))),
        ('merchantHit', flag(obs('MerchantHit'))), ('confirmedNpc', flag(obs('ConfirmedNpc'))),
        ('pageFound', flag(obs('PageFound'))), ('boothSent', flag(obs('BoothSent'))),
        ('boothBound', flag(obs('BoothBound'))),
    )
    signature = ''
    for label, data in metrics:
        signature = cat(cat(signature, label + '='), cat(data, ';'))
    _, save = branch(save, rgl_gear_equal(signature, obs('Signature')))
    save = put(save, 'NextSave', deadline('0.60'))
    save = put(save, 'Signature', signature)
    save = count(save, 'Saves')
    create = call('GameplayStatics', 'CreateSaveGameObject', SaveGameClass=record_class.get_path_name())
    record = create, 'ReturnValue'
    save, _ = branch(after(save, create), valid(record))
    events = g.add_get_member_variable_node('Events', record_class.get_path_name())
    wire(events, 'self', record)
    rows = [*rgl_gear_rows('DND3745.RglVisit.1'), signature,
            cat('cursor=', flag(cursor())), cat('panelOpen=', flag(get(opened))),
            cat('panels=', text_number(obs('Panels'))), cat('items=', text_number(obs('Items'))),
            cat('scans=', text_number(obs('Scans')))]
    for row in rows:
        save = after(save, call('KismetArrayLibrary', 'Array_Add', TargetArray=(events, 'Events'), NewItem=row))
    slot = cat(cat(rgl_gear_slot('DNDRglVisit3745_'), '_'), text_number(get('RglGearStage3745')))
    after(save, call('GameplayStatics', 'SaveGameToSlot', SaveGameObject=record, SlotName=slot, UserIndex='0'))

    g = graph('RglObserveShop3745')
    observe, wrong = rgl_gear_guard(entry())
    observe, wrong_phase = branch(observe, rgl_gear_int('EqualEqual', get('RglPhase3745'), '10'))
    store(join(wrong, wrong_phase), opened, 'false')
    observe = invoke(observe, 'RglArmShopEvents3745')
    observe = invoke(observe, 'RglPollShopPage3745')
    requested, idle = branch(observe, get('RglBoothPending3745'))
    requested = store(requested, 'RglBoothPending3745', 'false')
    observe = join(idle, invoke(requested, 'RglOpenShopPage3745'))
    pc = get('RoundController3744')
    down = value('PlayerController', 'IsInputKeyDown', self=pc, Key='F')
    pressed = value('PlayerController', 'WasInputKeyJustPressed', self=pc, Key='F')
    active, up = branch(observe, value(math, 'BooleanOR', A=down, B=pressed))
    held, tap = branch(active, obs('FDown'))
    tap = count(tap, 'Attempts')
    tap = invoke(tap, 'RglScanShopComponents3745')
    active = put(join(held, tap), 'FUntil', deadline('1.25'))
    observe = put(join(active, up), 'FDown', down)
    outside_ability, within_ability = branch(observe, reached('FUntil'))
    within_ability = invoke(within_ability, 'RglSampleShopAbility3745')
    observe = join(outside_ability, within_ability)
    shown, hidden = branch(observe, cursor())
    shown = put(shown, 'CursorSeen', 'true')
    was_open, was_closed = branch(hidden, get(opened))
    was_open = put(was_open, 'PanelClosed', 'true')
    hidden = join(was_open, was_closed)
    hidden = store(hidden, opened, 'false')
    expired, recent = branch(hidden, reached('FUntil'))
    scan, early = branch(join(shown, recent), reached('NextScan'))
    scan, budget = branch(scan, rgl_gear_int('Less', obs('Scans'), '24'))
    budget = store(budget, opened, 'false')
    scan = put(scan, 'NextScan', deadline('0.50'))
    scan = count(scan, 'Scans')
    scan = invoke(scan, 'RglScanShopWidgets3745')
    invoke(join(expired, early, budget, scan), 'RglSaveShopObservation3745')
    g = outer


_rgl_author_shop_observer()

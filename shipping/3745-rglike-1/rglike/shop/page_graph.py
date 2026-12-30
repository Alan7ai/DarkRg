"""Inline the merchant's owner-scoped CommonUI page lifecycle."""


def _rgl_author_shop_page():
    global g
    previous = g
    widget = '/Script/UMG.Widget'
    library = '/Script/UMG.WidgetBlueprintLibrary'
    common = '/Script/CommonUI.CommonActivatableWidget'
    system = 'KismetSystemLibrary'
    math = 'KismetMathLibrary'

    def key(field):
        return 'RglShopPage' + field + '3745'

    def field(name):
        return get(key(name))

    def put(flow, name, data):
        return store(flow, key(name), data)

    def graph(name):
        return u.BlueprintGraphEditor.get_graph_editor_by_name(bp, 'Rgl' + name + 'ShopPage3745')

    def invoke(flow, name):
        return after(flow, call(manager_class, name))

    def outer(obj):
        return value(system, 'GetOuterObject', Object=obj)

    def owner(obj):
        return value(widget, 'GetOwningPlayer', self=obj)

    def is_class(obj, name):
        cls = value('GameplayStatics', 'GetObjectClass', Object=obj)
        return rgl_gear_equal(value(system, 'GetClassDisplayName', Class=cls), name)

    def active(obj):
        return value(common, 'IsActivated', self=obj)

    def visible(obj):
        return value(widget, 'IsVisible', self=obj)

    def visibility(flow, obj, state):
        return after(flow, call(widget, 'SetVisibility', self=obj, InVisibility=state))

    def require(flow, conditions, rejected):
        for condition in conditions:
            flow, refused = branch(flow, condition)
            rejected.append(refused)
        return flow

    def current_actors():
        return (get('RoundController3744'), get('RoundPawn3744'), get('RglSmuggler3745'))

    def at_booth(flow, rejected):
        controller, pawn, merchant = current_actors()
        floor, spawner = get('RglHoldFloor3745'), get('RglSmugglerSpawner3745')
        ending, flow = branch(flow, get('EndingRound3744'))
        rejected.append(ending)
        return require(flow, (
            get('PlanReady'), get('RglActive3745'), get('RglOnHold3745'), get('RglSmugglerReady3745'),
            value(math, 'EqualEqual_IntInt', A=get('RglPhase3745'), B='10'),
            valid(controller), valid(pawn), valid(merchant), valid(floor), valid(spawner),
            value('Controller', 'IsLocalController', self=controller),
            equal(controller, value('GameplayStatics', 'GetPlayerController', PlayerIndex='0')),
            equal(controller, get('RglSmugglerOwner3745')),
            equal(pawn, value('Controller', 'K2_GetPawn', self=controller)),
            equal(value('Actor', 'GetLevel', self=merchant), value('Actor', 'GetLevel', self=floor)),
            equal(value('Actor', 'GetLevel', self=spawner), value('Actor', 'GetLevel', self=floor))), rejected)

    def same_booth(flow, rejected):
        flow = at_booth(flow, rejected)
        controller, pawn, merchant = current_actors()
        return require(flow, (
            equal(field('Controller'), controller), equal(field('Pawn'), pawn), equal(field('Merchant'), merchant),
            value(math, 'EqualEqual_IntInt', A=field('Stage'), B=get('RglStage3745'))), rejected)

    def same_page(flow, rejected):
        page, panel = field('Widget'), field('Panel')
        return require(flow, (valid(page), valid(panel), equal(owner(page), field('Controller')),
                              equal(owner(panel), field('Controller')), equal(outer(outer(panel)), page),
                              valid(value(widget, 'GetParent', self=panel))), rejected)

    g = graph('Reset')
    reset = invoke(entry(), 'RglDetachMarket3745')
    reset = store(reset, 'RglMarketPanelGrace3745', '0')
    for name in ('Widget', 'Panel', 'Controller', 'Pawn', 'Merchant'):
        reset = reset_ref(reset, key(name))
    for name in ('Matches', 'Stage'):
        reset = put(reset, name, '0')
    for name in ('Activated', 'ChangedVisibility', 'Transition'):
        reset = put(reset, name, 'false')

    g = graph('Find')
    # The native pane already belongs to the inventory page's WidgetTree.
    # Search only on a confirmed open attempt. Uniqueness excludes pooled
    # instances that cannot be distinguished by their owning player and tree.
    found = call(library, 'GetAllWidgetsOfClass', WidgetClass='/Script/UMG.UserWidget', TopLevelOnly='false')
    each = foreach(after(entry(), found), (found, 'FoundWidgets'))
    panel = each, 'Array Element'
    controller = get('RoundController3744')
    page_object = outer(outer(panel))
    found_panel = require((each, 'LoopBody'), (
        valid(panel), is_class(panel, 'WB_GoblinSmuggler_C'), equal(owner(panel), controller),
        valid(value(widget, 'GetParent', self=panel)), valid(page_object),
        is_class(page_object, 'WB_IngameInventoryPage_C')), [])
    found_page, page = native_panel_cast(found_panel, page_object)
    found_page = require(found_page, (valid(page), equal(owner(page), controller)), [])
    found_page = put(found_page, 'Widget', page)
    found_page = put(found_page, 'Panel', panel)
    put(found_page, 'Matches', value(math, 'Add_IntInt', A=field('Matches'), B='1'))

    g = graph('Open')
    controller, pawn, merchant = current_actors()
    _, start = branch(entry(), field('Transition'))
    _, start = branch(start, get('RglBoothBound3745'))
    _, start = branch(start, valid(field('Widget')))
    start = at_booth(start, [])
    start = invoke(start, 'RglResetShopPage3745')
    start = put(start, 'Transition', 'true')
    start = put(start, 'Controller', controller)
    start = put(start, 'Pawn', pawn)
    start = put(start, 'Merchant', merchant)
    start = put(start, 'Stage', get('RglStage3745'))
    found = invoke(start, 'RglFindShopPage3745')
    found, ambiguous = branch(found, value(math, 'EqualEqual_IntInt', A=field('Matches'), B='1'))
    rejected = [ambiguous]
    found = same_booth(found, rejected)
    found = same_page(found, rejected)
    invoke(join(*rejected), 'RglResetShopPage3745')

    page, panel = field('Widget'), field('Panel')
    found = store(found, 'RglVisitPageFound3745', 'true')
    found = put(found, 'PreviousVisibility', value(widget, 'GetVisibility', self=page))
    shown, hidden = branch(found, visible(page))
    hidden = put(hidden, 'ChangedVisibility', 'true')
    shown = join(shown, visibility(hidden, page, 'SelfHitTestInvisible'))
    activated, inactive = branch(shown, active(page))
    inactive = put(inactive, 'Activated', 'true')
    activated = join(activated, after(inactive, call(common, 'ActivateWidget', self=page)))

    rejected = []
    activated = same_booth(activated, rejected)
    activated = same_page(activated, rejected)
    activated = require(activated, (active(page), visible(page)), rejected)
    measured = after(activated, call(widget, 'ForceLayoutPrepass', self=page))
    bound = invoke(measured, 'RglBindBooth3745')
    bound = same_booth(bound, rejected)
    bound = same_page(bound, rejected)
    bound = require(bound, (get('RglBoothBound3745'), active(page), visible(page)), rejected)
    # The native component can reveal its merchant child after the bind returns.
    # Wait for a subsequent poll rather than reading last session's geometry.
    bound = store(bound, 'RglMarketPanelGrace3745', value(math, 'Add_DoubleDouble', A=now(), B='1'))
    put(bound, 'Transition', 'false')
    invoke(put(join(*rejected), 'Transition', 'false'), 'RglCloseShopPage3745')

    g = graph('Poll')
    page, panel = field('Widget'), field('Panel')
    _, poll = branch(entry(), field('Transition'))
    poll, idle = branch(poll, get('RglBoothBound3745'))
    stale, idle = branch(idle, valid(field('Widget')))
    orphan, _ = branch(idle, valid(get('RglMarketWidget3745')))
    closed = [stale, orphan]
    poll = same_booth(poll, closed)
    poll = same_page(poll, closed)
    poll = require(poll, (active(page), visible(page)), closed)
    shown, hidden = branch(poll, visible(panel))
    expired, _ = branch(hidden, value(math, 'GreaterEqual_DoubleDouble', A=now(), B=get('RglMarketPanelGrace3745')))
    closed.append(expired)
    shown = store(shown, 'RglMarketPanelGrace3745', '0')
    invoke(shown, 'RglSyncMarket3745')
    invoke(join(*closed), 'RglCloseShopPage3745')

    g = graph('Close')
    page = field('Widget')
    _, close = branch(entry(), field('Transition'))
    close, no_page = branch(close, valid(page))
    binding_only, cached = branch(no_page, get('RglBoothBound3745'))
    invoke(cached, 'RglResetShopPage3745')
    close = put(join(close, binding_only), 'Transition', 'true')
    close = invoke(close, 'RglDetachMarket3745')
    close = invoke(close, 'RglUnbindBooth3745')

    # Tab normally closes CommonUI first. Only undo our own changes, and
    # keep the previous player's UI or an inventory that was already active.
    done = []
    owned = require(close, (valid(page), valid(field('Controller')), equal(owner(page), field('Controller'))), done)
    changed, keep = branch(owned, field('ChangedVisibility'))
    still_ours, already_changed = branch(changed, value(math, 'EqualEqual_ByteByte',
        A=value(widget, 'GetVisibility', self=page), B=str(u.SlateVisibility.SELF_HIT_TEST_INVISIBLE.value)))
    restored = visibility(still_ours, page, field('PreviousVisibility'))
    ours, shared = branch(join(keep, already_changed, restored), field('Activated'))
    still_active, already_closed = branch(ours, active(page))
    deactivated = after(still_active, call(common, 'DeactivateWidget', self=page))
    invoke(join(*done, shared, already_closed, deactivated), 'RglResetShopPage3745')
    g = previous


_rgl_author_shop_page()

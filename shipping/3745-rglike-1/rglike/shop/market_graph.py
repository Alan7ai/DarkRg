"""Attach only to the owner's bound native merchant, retaining CommonUI input."""


def _rgl_author_market():
    global g
    previous = g
    api = rgl_market_class.get_path_name()
    widget = '/Script/UMG.Widget'
    user = '/Script/UMG.UserWidget'
    slate = '/Script/UMG.SlateBlueprintLibrary'
    math = 'KismetMathLibrary'
    ref = 'RglMarketWidget3745'
    action = 'RglMarketAction3745'

    def visibility(flow, state):
        return after(flow, call(widget, 'SetVisibility', self=get(ref), InVisibility=state))

    def dispatch(flow, command):
        flow = store(flow, action, command)
        return after(flow, call(manager_class, 'RglMarketHandle3745'))

    def clear(flow):
        # OnDrop owns its operation until the handler has consumed it.
        for name in ('RglMarketDrag', 'RglMarketOrigin', 'RglMarketAction'):
            node = g.add_set_member_variable_node(name, api)
            wire(node, 'self', get(ref))
            if name == 'RglMarketAction':
                wire(node, name, '0')
            flow = after(flow, node)
        return store(flow, action, '0')

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, 'RglDetachMarket3745')
    close, missing = branch(entry(), valid(get(ref)))
    close = dispatch(visibility(close, 'Collapsed'), '0')
    close = after(clear(close), call(widget, 'RemoveFromParent', self=get(ref)))
    reset_ref(store(join(close, missing), action, '0'), ref)

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, 'RglSyncMarket3745')
    panel = get('RglShopPagePanel3745')
    page = get('RglShopPageWidget3745')
    pc = get('RglShopPageController3745')
    flow, _ = branch(entry(), get('RglBoothBound3745'))
    flow, _ = branch(flow, valid(panel))
    flow, _ = branch(flow, valid(page))
    flow, _ = branch(flow, valid(pc))

    # LocalToViewport's ViewportPosition is in Slate layout units, including
    # the viewport DPI transform. Both corners include any native ScaleBox.
    geometry = value(widget, 'GetCachedGeometry', self=panel)
    size = value(slate, 'GetLocalSize', Geometry=geometry)

    def corner(point):
        return call(slate, 'LocalToViewport', Geometry=geometry, LocalCoordinate=point), 'ViewportPosition'

    origin, end = corner('(X=0,Y=0)'), corner(size)
    first = call(math, 'BreakVector2D', InVec=origin)
    last = call(math, 'BreakVector2D', InVec=end)
    width, height = (value(math, 'Subtract_DoubleDouble', A=(last, axis), B=(first, axis))
                     for axis in ('X', 'Y'))
    extent = value(math, 'MakeVector2D', X=width, Y=height)
    waiting = []
    for ready in (value(widget, 'IsRendered', self=page), value(widget, 'IsRendered', self=panel),
                  value(math, 'Greater_DoubleDouble', A=width, B='1'),
                  value(math, 'Greater_DoubleDouble', A=height, B='1')):
        flow, defer = branch(flow, ready)
        waiting.append(defer)
    # A prepass, fade or resize may temporarily yield an empty rectangle.
    # Suppress hits at the old position, without closing or rebinding the shop.
    hide, _ = branch(join(*waiting), valid(get(ref)))
    visibility(hide, 'Collapsed')

    present, create = branch(flow, valid(get(ref)))
    attached, detached = branch(present, value(widget, 'IsInViewport', self=get(ref)))
    create = join(create, after(detached, call(manager_class, 'RglDetachMarket3745')))
    obj = call('/Script/UMG.WidgetBlueprintLibrary', 'Create', WidgetType=api, OwningPlayer=pc)
    create = after(after(create, obj), call('KismetSystemLibrary', 'SetObjectPropertyByName',
                                          Object=current_manager(), PropertyName=ref, Value=(obj, 'ReturnValue')))
    create, _ = branch(create, valid(get(ref)))
    create = visibility(create, 'Collapsed')
    create = after(create, call(user, 'AddToViewport', self=get(ref), ZOrder='46'))
    create, _ = branch(create, value(widget, 'IsInViewport', self=get(ref)))
    create = clear(dispatch(create, '1'))
    mount = join(attached, create)
    mount = after(mount, call(user, 'SetPositionInViewport', self=get(ref), Position=origin, bRemoveDPIScale='false'))
    mount = after(mount, call(user, 'SetDesiredSizeInViewport', self=get(ref), Size=extent))
    mount = visibility(mount, 'SelfHitTestInvisible')

    pending = g.add_get_member_variable_node('RglMarketAction', api)
    wire(pending, 'self', get(ref))
    command = pending, 'RglMarketAction'
    handle, _ = branch(mount, value(math, 'Greater_IntInt', A=command, B='0'))
    clear(dispatch(handle, command))
    g = previous


_rgl_author_market()

"""Inlined in the alternate manager after its room and director graphs."""


def author_rgl_map_manager():
    global g
    api = L.generated_class(bp).get_path_name()
    sys = 'KismetSystemLibrary'
    math = 'KismetMathLibrary'
    text = '/Script/UMG.TextBlock'

    def ns(name):
        return 'RglMap' + name + '3745'

    def field(name):
        return get(ns(name))

    def put(flow, name, data):
        return store(flow, ns(name), data)

    def graph(name):
        global g
        g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, ns(name))
        return entry()

    def invoke(flow, procedure, **args):
        return after(flow, call(api, procedure, **args))

    def stamp(flow, field_name):
        return put(flow, field_name, value(math, 'Add_DoubleDouble', A=now(), B='.35'))

    def due(field_name):
        return value(math, 'GreaterEqual_DoubleDouble', A=now(), B=field(field_name))

    def same(a, b):
        return value('KismetStringLibrary', 'EqualEqual_StrStr', A=a, B=b)

    def both(a, b):
        return value(math, 'BooleanAND', A=a, B=b)

    def either(a, b):
        return value(math, 'BooleanOR', A=a, B=b)

    def candidates(flow, checks, rejected):
        for check in checks:
            flow, missing = branch(flow, check)
            rejected.append(missing)
        return flow

    flow = graph('Release')
    flow = invoke(flow, 'CloseCryptMaps')
    flow = invoke(flow, 'RestoreRoomMaps')
    for name in ('Owner', 'Input', 'Texture'):
        flow = reset_ref(flow, ns(name))
    for name, default in (('Nonce', ''), ('Room', ''), ('Path', ''), ('Displayed', 'false'),
                          ('NextMask', '0'), ('NextBind', '0')):
        flow = put(flow, name, default)

    flow = graph('SuppressMini')
    hud_class = crypt_dungeon_hud_type.get_path_name()
    windows = call('/Script/UMG.WidgetBlueprintLibrary', 'GetAllWidgetsOfClass',
                   WidgetClass=hud_class, TopLevelOnly='false')
    views = foreach(after(flow, windows), (windows, 'FoundWidgets'))
    view = views, 'Array Element'
    flow, _ = branch((views, 'LoopBody'), valid(view))
    flow, _ = branch(flow, equal(value(widget_api, 'GetOwningPlayer', self=view), field('Owner')))
    flow, hud = crypt_cast_widget(flow, view, crypt_dungeon_hud_type)
    mini = crypt_other_map_property(hud, 'WB_DungeonMiniMap', hud_class)
    flow, _ = branch(flow, valid(mini))
    mini_class = crypt_hud_types[0].get_path_name()
    # Only the known map children are affected. Do not collapse the whole
    # minimap widget or touch any compass or heading HUD outside this list.
    for name in ('MiniMapBG', 'MiniMapIcons', 'MiniMapFOW', 'MiniMapDeathSwarm', 'PlayerIcon'):
        element = crypt_other_map_property(mini, name, mini_class)
        present, missing = branch(flow, valid(element))
        present = invoke(present, 'SuppressCryptMapElement', Element=element)
        present = after(present, call(widget_api, 'SetRenderOpacity', self=element, InOpacity='0'))
        flow = join(present, missing)
    label = crypt_other_map_property(mini, 'DungeonModuleNameText', mini_class)
    flow, _ = branch(flow, valid(label))
    old, fresh = branch(flow, value('KismetArrayLibrary', 'Array_Contains',
                                    TargetArray=get('RoomMapViews'), ItemToFind=label))
    fresh = append(append(fresh, 'RoomMapViews', label), 'RoomMapPreviousVisibility',
                   value(widget_api, 'GetVisibility', self=label))
    after(join(old, fresh), call(widget_api, 'SetVisibility', self=label, InVisibility='Collapsed'))

    flow = graph('Suspend')
    flow, lost = branch(flow, valid(field('Owner')))
    flow, throttled = branch(flow, either(field('Displayed'), due('NextMask')))
    quiet = join(lost, throttled)
    # A bind can mount one surface before it discovers the other is missing.
    # Detach those surfaces even while the HUD scan is throttled or its owner
    # has gone away. Keep the native opacity journal until the normal restore.
    for name in ('CryptModuleMap', 'CryptMaps'):
        surface = get(name)
        attached, absent = branch(quiet, valid(surface))
        detached = after(attached, call(widget_api, 'RemoveFromParent', self=surface))
        quiet = join(reset_ref(detached, name), absent)
    put(quiet, 'Displayed', 'false')

    flow = invoke(flow, 'HideRoomMaps')
    close, masked = branch(flow, either(valid(get('CryptModuleMap')), valid(get('CryptMaps'))))
    flow = join(invoke(close, 'CloseCryptMaps'), masked)
    flow = invoke(flow, ns('SuppressMini'))
    flow = put(flow, 'Displayed', 'false')
    stamp(flow, 'NextMask')

    flow = graph('Lookup')
    flow = reset_ref(flow, ns('Texture'))
    flow = put(flow, 'Path', '')
    matches = []
    for identifier, object_path in rgl_map_textures.items():
        known, flow = branch(flow, same(field('Room'), identifier))
        matches.append(put(known, 'Path', object_path))
    # Store exactly one local catalog asset for this nonce. Unknown or
    # unavailable textures leave both original maps masked.
    unknown, known = branch(join(flow, *matches), same(field('Path'), ''))
    soft = value(sys, 'MakeSoftObjectPath', PathString=field('Path'))
    loaded = call(sys, 'LoadAsset_Blocking', Asset=value(sys, 'Conv_SoftObjPathToSoftObjRef', SoftObjectPath=soft))
    asset = loaded, 'ReturnValue'
    texture = value('GameplayStatics', 'ObjectIsA', Object=asset, ObjectClass='/Script/Engine.Texture2D')
    paint, missing = branch(after(known, loaded), texture)
    after(paint, call(sys, 'SetObjectPropertyByName', Object=current_manager(),
                      PropertyName=ns('Texture'), Value=asset))
    notice = value('KismetStringLibrary', 'Concat_StrStr', A='DND RGL map unavailable: ', B=field('Room'))
    after(join(unknown, missing), call(sys, 'PrintString', InString=notice, bPrintToScreen='false', bPrintToLog='true'))

    flow = graph('Pose')
    pawn = get('RoundPawn3744')
    flow, _ = branch(flow, valid(pawn))
    flow = invoke(flow, 'FitCryptMiniMap')
    yaw = call(math, 'BreakRotator', InRot=rotation(pawn))
    for name, label, fallback in (('CryptModuleMap', 'CryptMiniLabel', '446'),
                                  ('CryptMaps', 'CryptFullLabel', '1500')):
        surface = get(name)
        use, absent = branch(flow, valid(surface))
        # FitCryptMiniMap has just assigned the native image bounds to the
        # mini slot. Cached geometry can still be from the previous layout.
        if name == 'CryptModuleMap':
            slot = value(layout_api, 'SlotAsCanvasSlot', Widget=surface)
            size = value(canvas_slot_api, 'GetSize', self=slot)
        else:
            size = crypt_map_size(surface)
        measured = crypt_map_has_area(size)
        dims = call(math, 'BreakVector2D', InVec=size)
        width, height = (value(math, 'SelectFloat', A=(dims, axis), B=fallback, bPickA=measured)
                         for axis in ('X', 'Y'))
        extent = value(math, 'MakeVector2D', X=width, Y=height)
        use = after(use, call(map_api, 'SetCryptMapLocation', self=surface,
                              Location=position(pawn), Extent=extent))
        use = after(use, call(map_api, 'SetCryptMapHeading', self=surface, Yaw=(yaw, 'Yaw')))
        label_widget = get(label)
        change, unlabeled = branch(use, valid(label_widget))
        title = crypt_other_map_property(surface, 'CryptModuleLabel', map_api)
        existing = value(text, 'GetText', self=label_widget)
        unchanged, change = branch(change, value('KismetTextLibrary', 'EqualEqual_TextText', A=existing, B=title))
        changed = after(change, call(text, 'SetText', self=label_widget, InText=title))
        flow = join(absent, unlabeled, unchanged, changed)
    icons = foreach(flow, get('CryptNativeMapElements'))
    native = icons, 'Array Element'
    still, _ = branch((icons, 'LoopBody'), valid(native))
    live, _ = branch(still, value(math, 'Greater_DoubleDouble',
                                  A=value(widget_api, 'GetRenderOpacity', self=native), B='.001'))
    after(live, call(widget_api, 'SetRenderOpacity', self=native, InOpacity='0'))

    flow = graph('Pulse')
    controller = value('GameplayStatics', 'GetPlayerController', PlayerIndex='0')
    lost = []
    flow = candidates(flow, (valid(controller), value('Controller', 'IsLocalController', self=controller)), lost)
    invoke(join(*lost), ns('Suspend'))
    same_owner, replaced = branch(flow, equal(controller, field('Owner')))
    replaced = put(invoke(replaced, ns('Release')), 'Owner', controller)
    flow = join(same_owner, replaced)
    closed = []
    phase = value(math, 'InRange_IntInt', Value=get('RglPhase3745'), Min='4', Max='6',
                  InclusiveMin='true', InclusiveMax='true')
    nonce = get('RglNonce3745')
    room = get('RglRoomId3745')
    pawn = get('RoundPawn3744')
    flow = candidates(flow, (phase, equal(controller, get('RoundController3744')), valid(pawn),
                      equal(pawn, value('Controller', 'K2_GetPawn', self=controller)), get('RglRoomReady'),
                      same(nonce, get('RglRoomToken')), same(nonce, get('RglCombatToken'))), closed)
    flow = invoke(flow, 'RglInspectReadyRoom')
    flow = candidates(flow, (get('RglRoomStillLive'),), closed)
    current, changed = branch(flow, both(same(nonce, field('Nonce')), same(room, field('Room'))))
    changed = invoke(changed, ns('Suspend'))
    changed = put(put(changed, 'Nonce', nonce), 'Room', room)
    changed = put(invoke(changed, ns('Lookup')), 'NextBind', '0')
    flow = candidates(join(current, changed), (valid(field('Texture')),), closed)
    bind, painted = branch(flow, due('NextBind'))
    bind = stamp(bind, 'NextBind')
    bind = put(put(bind, 'MiniFound', 'false'), 'FullFound', 'false')
    bind = invoke(bind, 'OpenCryptMaps')
    bind = candidates(bind, tuple(field(name) for name in ('MiniFound', 'FullFound')), closed)
    for name in ('CryptModuleMap', 'CryptMaps'):
        surface = get(name)
        bind = candidates(bind, (valid(surface), crypt_other_map_property(surface, 'AtlasReady', map_api)), closed)
    bind = put(invoke(bind, 'RestoreRoomMaps'), 'Displayed', 'true')
    painted, _ = branch(painted, field('Displayed'))
    invoke(join(bind, painted), ns('Pose'))
    invoke(join(*closed), ns('Suspend'))


author_rgl_map_manager()

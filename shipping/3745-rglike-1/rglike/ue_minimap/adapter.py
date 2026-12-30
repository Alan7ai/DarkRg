"""Connect the single-room surface to the alternate manager only."""

from pathlib import Path

from ue.presentation import thumbnail_index

from .asset import ASSET_PATH, WIDGET_NAME

HERE = Path(__file__).resolve().parent


def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f'Expected one RGL map author anchor for {old[:96]}')
    return source.replace(old, new)


def span(source, start, end, edit):
    if source.count(start) != 1 or source.count(end) != 1:
        raise ValueError(f'Missing RGL map source span {start[:72]}')
    a, b = source.index(start), source.index(end)
    assert a < b
    return source[:a] + edit(source[a:b]) + source[b:]


def adapt_room_mask(source):
    source = source.replace('get("OriginalController")', 'get("RglMapOwner3745")')
    source = replace(source, 'map_folder + "WB_DungeonMapGroup", map_folder + "WB_DungeonMiniMap",',
                     'map_folder + "WB_DungeonMapGroup",')
    source = replace(source,
        '    read = visibility_node if i == 0 else call(widget_api, "GetVisibility")',
        '    remembered, owned = branch(owned, value("KismetArrayLibrary", "Array_Contains",\n'
        '                           TargetArray=get("RoomMapViews"), ItemToFind=view))\n'
        '    read = visibility_node if i == 0 else call(widget_api, "GetVisibility")')
    source = replace(source, '    after(added, call(widget_api, "SetVisibility", self=view, InVisibility="Collapsed"))',
                     '    after(join(added, remembered), call(widget_api, "SetVisibility", self=view, InVisibility="Collapsed"))')
    source = replace(source,
        'source, _ = branch(source, valid(subsystem))\nsource = after(source, call("KismetArrayLibrary", "Array_Clear", TargetArray=get("CourierKeys")))',
        'source, _ = branch(source, valid(subsystem))\n'
        'source = store(source, "RglMapInput3745", subsystem)\n'
        'applied = value(input_api, "HasMappingContext", self=subsystem, MappingContext=context)\n'
        '_, source = branch(source, applied)')
    begin = 'interact_path = value("KismetSystemLibrary", "MakeSoftObjectPath", PathString='
    stop = 'path = value("KismetSystemLibrary", "MakeSoftObjectPath", PathString=\n             "/Game/DungeonCrawler/Core/Input/Action/Controller/IA_DungeonMap.IA_DungeonMap")'
    source = span(source, begin, stop, lambda _: '')
    options = '(bIgnoreAllPressedKeysUntilRelease=True,bForceImmediately=True,bNotifyUserSettings=False)'
    source = replace(source, 'self=subsystem, MappingContext=context, Priority="1000000"))',
                     f'self=subsystem, MappingContext=context, Priority="1000000", Options="{options}"))')
    source = replace(source, 'subsystem = local_input_subsystem()\nsource, gone = branch(source, valid(subsystem))',
                     'subsystem = get("RglMapInput3745")\nsource, gone = branch(source, valid(subsystem))')
    source = replace(source, 'call(input_api, "RemoveMappingContext", self=subsystem, MappingContext=context))',
                     f'call(input_api, "RemoveMappingContext", self=subsystem, MappingContext=context, Options="{options}"))')
    return source


def adapt_open(source):
    source = replace(source,
        'source, _ = branch(entry(), value("KismetMathLibrary", "BooleanOR", A=phase(0), B=get("PlanStreaming")))',
        'source, _ = branch(entry(), valid(get("RglMapTexture3745")))')
    source = replace(source, '    native, attached = branch(attached, phase(0))',
                     '    found_flag = "RglMapMiniFound3745" if mini else "RglMapFullFound3745"\n'
                     '    attached = store(attached, found_flag, "true")\n'
                     '    unchanged = store(unchanged, found_flag, "true")')
    source = replace(source, '    source = join(absent, unchanged, failed, native, no_label, text)',
                     '    source = join(absent, unchanged, failed, no_label, text)')
    return source


def install(source):
    """Apply to the alternate manager after its complete author source is assembled."""
    assert 'BP_DNDRglRun3745' in source and 'RglBoot3745' in source
    # In this manager the existing visibility journal also tracks the native
    # room-name TextBlock. It is a Widget, not a nested UserWidget.
    source = replace(source,
        '"RoomMapViews": L.get_array_type(L.get_object_reference_type(u.UserWidget))',
        '"RoomMapViews": L.get_array_type(L.get_object_reference_type(u.Widget))')
    source = replace(source, '\ncrypt_hud_types = []',
        f'\nmap_class = L.generated_class(u.EditorAssetLibrary.load_asset("{ASSET_PATH}"))\n'
        'assert map_class\ncrypt_hud_types = []')
    source = span(source,
        'g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "HideRoomMaps")\n# Save each widget',
        'def reset_ref(source, field):', adapt_room_mask)
    source = span(source, 'def crypt_start_surface(source, surface, canvas, field, mini, extent):',
        'source = store(source, "CryptFullBackground", background)', lambda _: '''def crypt_start_surface(source, surface, canvas, field, mini, extent):
    source = after(source, call("KismetSystemLibrary", "SetObjectPropertyByName", Object=current_manager(),
                                PropertyName=field, Value=surface))
    mounted_map = get(field)
    label = value("KismetTextLibrary", "Conv_StringToText", InString=get("RglSelectedRoom3745"))
    source = after(source, call(map_api, "ConfigureRglRoomMap", self=mounted_map, Mini=str(mini).lower(),
                                Texture=get("RglMapTexture3745"), Origin=get("RglRoomOrigin"), Label=label))
    pawn = get("RoundPawn3744")
    source, _ = branch(source, valid(pawn))
    source = after(source, call(map_api, "SetCryptMapLocation", self=mounted_map,
                                Location=position(pawn), Extent=extent))
    yaw = call("KismetMathLibrary", "BreakRotator", InRot=rotation(pawn))
    source = after(source, call(map_api, "SetCryptMapHeading", self=mounted_map, Yaw=(yaw, "Yaw")))
    return after(source, call(widget_api, "InvalidateLayoutAndVolatility", self=canvas))


''')
    source = span(source, 'g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "OpenCryptMaps")',
                  'g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"UpdateRuinsMap3745")', adapt_open)

    for filename, anchor in (('fields.py', '\nassert L.compile_blueprint(bp)\n'),
                             ('manager.py', 'assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]')):
        code = (HERE / filename).read_text(encoding='utf8')
        if filename == 'manager.py':
            code = f'\nrgl_map_textures = {thumbnail_index()!r}\n' + code
        source = replace(source, anchor, '\n' + code + '\n' + anchor)

    source = replace(source, "    flow=graph('Dispatch')\n    flow,_=branch(flow,field('Active'))",
        "    flow=graph('Dispatch')\n    flow,_=branch(flow,field('Active'))\n"
        "    flow=invoke(flow,'RglMapPulse3745')")
    source = replace(source, "    invoke(flow,'RglCloseRoom',Token=field('Nonce'))",
        "    flow=invoke(flow,'RglMapSuspend3745')\n    invoke(flow,'RglCloseRoom',Token=field('Nonce'))")
    source = replace(source, "    flow=stage_phase(flow,EXTRACT,field('WinType'))",
        "    flow=stage_phase(flow,EXTRACT,field('WinType'))\n    flow=invoke(flow,'RglMapSuspend3745')")
    source = replace(source, "    flow=stage_phase(flow,FAULT,concat('fault:',field('Fault')))",
        "    flow=stage_phase(flow,FAULT,concat('fault:',field('Fault')))\n    flow=invoke(flow,'RglMapSuspend3745')")
    source = replace(source, "    flow=graph('Stop')\n    flow=after(flow,call(sysapi,'K2_ClearTimer',FunctionName=key('Boot')))",
        "    flow=graph('Stop')\n    flow=invoke(flow,'RglMapSuspend3745')\n"
        "    flow=after(flow,call(sysapi,'K2_ClearTimer',FunctionName=key('Boot')))")
    compile(source, 'rgl_map_graph.py', 'exec')
    return source

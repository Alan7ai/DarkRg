"""Inline a single market request on an already bound local booth."""


def _rgl_author_market_send():
    global g
    previous = g
    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, 'RglMarketSend3745')
    system = 'KismetSystemLibrary'
    arrays = 'KismetArrayLibrary'
    strings = 'KismetStringLibrary'
    save = 'GameplayStatics'
    widget = '/Script/UMG.Widget'
    serial = 'RglBoothSerial3745'
    receipt = 'RglBoothReceipt3745'
    command = 'RglMarketCommand3745'
    reply = 'RglMarketReply3745'

    def rows(magic):
        return [magic, *(get(saved) for _, saved in rgl_gear_identity),
                value(strings, 'Conv_IntToString', InInt=get('RglShopPageStage3745')),
                get('RglGearNonce3745'), get(command),
                value(system, 'GetPathName', Object=get('RglShopPageMerchant3745')),
                value(strings, 'Conv_IntToString', InInt=get(serial))]

    def events_of(record):
        events = g.add_get_member_variable_node('Events', record_class.get_path_name())
        wire(events, 'self', record)
        return events, 'Events'

    # Same local player, holding room and inventory tree as the open page.
    edge, _ = rgl_gear_guard(reset_ref(store(entry(), reply, ''), receipt))
    controller, pawn = get('RoundController3744'), get('RoundPawn3744')
    merchant, spawner = get('RglSmuggler3745'), get('RglSmugglerSpawner3745')
    floor = get('RglHoldFloor3745')
    page, panel = get('RglShopPageWidget3745'), get('RglShopPagePanel3745')
    tree = value(system, 'GetOuterObject', Object=panel)
    for check in (
        get('RglBoothBound3745'), get('RglShopBound3745'), get('RglOnHold3745'),
        get('RglSmugglerReady3745'), rgl_gear_int('EqualEqual', get('RglPhase3745'), '10'),
        valid(merchant), valid(floor), valid(spawner),
        equal(controller, get('RglSmugglerOwner3745')),
        equal(pawn, value('Controller', 'K2_GetPawn', self=controller)),
        equal(value('Actor', 'GetLevel', self=merchant), value('Actor', 'GetLevel', self=floor)),
        equal(value('Actor', 'GetLevel', self=spawner), value('Actor', 'GetLevel', self=floor)),
        equal(get('RglShopPageMerchant3745'), merchant), equal(get('RglShopPageController3745'), controller),
        equal(get('RglShopPagePawn3745'), pawn), valid(page), valid(panel),
        equal(value(widget, 'GetOwningPlayer', self=page), controller),
        equal(value(widget, 'GetOwningPlayer', self=panel), controller),
        equal(value(system, 'GetOuterObject', Object=tree), page),
        valid(value(widget, 'GetParent', self=panel)),
        value('/Script/CommonUI.CommonActivatableWidget', 'IsActivated', self=page),
        rgl_gear_int('EqualEqual', get('RglShopPageStage3745'), get('RglStage3745')),
        rgl_gear_int('EqualEqual', get('RglGearStage3745'), get('RglStage3745')),
        rgl_gear_equal(get('RglGearNonce3745'), get('RglNonce3745')),
        rgl_gear_int('Less', get(serial), '2147483647'),
    ):
        edge, _ = branch(edge, check)
    _, edge = branch(edge, rgl_gear_equal(get('RglNonce3745'), ''))
    for live, saved in rgl_gear_identity:
        edge, _ = branch(edge, rgl_gear_equal(get(live), get(saved)))

    # Never send open/close through the command path. Payload grammar is
    # owned by the receiver and the original command string is echoed intact.
    accepted = []
    for prefix in ('pick|', 'quote|', 'deal|'):
        match, edge = branch(edge, value(strings, 'StartsWith', SourceString=get(command),
                                         InPrefix=prefix, SearchCase='CaseSensitive'))
        match, _ = branch(match, rgl_gear_int('Greater', value(strings, 'Len', S=get(command)), str(len(prefix))))
        accepted.append(match)
    edge = store(join(*accepted), serial, rgl_gear_int('Add', get(serial), '1'))
    create = call(save, 'CreateSaveGameObject', SaveGameClass=record_class.get_path_name())
    record = create, 'ReturnValue'
    edge, _ = branch(after(edge, create), valid(record))
    events = events_of(record)
    for row in rows('DND3745.RglBooth.Request.1'):
        edge = after(edge, call(arrays, 'Array_Add', TargetArray=events, NewItem=row))
    send = call(save, 'SaveGameToSlot', SaveGameObject=record,
                SlotName=rgl_gear_slot('DNDRglBoothReq3745_'), UserIndex='0')
    edge, _ = branch(after(edge, send), (send, 'ReturnValue'))
    slot = rgl_gear_slot('DNDRglBoothAck3745_')
    exists = call(save, 'DoesSaveGameExist', SlotName=slot, UserIndex='0')
    edge, _ = branch(after(edge, exists), (exists, 'ReturnValue'))
    read = call(save, 'LoadGameFromSlot', SlotName=slot, UserIndex='0')
    edge, _ = branch(after(edge, read), valid((read, 'ReturnValue')))
    edge = after(edge, call(system, 'SetObjectPropertyByName', Object=current_manager(),
                            PropertyName=receipt, Value=(read, 'ReturnValue')))
    edge, invalid = branch(edge, valid(get(receipt)))
    fields = events_of(get(receipt))
    edge, malformed = branch(edge, rgl_gear_int('EqualEqual', value(arrays, 'Array_Length', TargetArray=fields), '10'))
    rejected = [invalid, malformed]
    for i, expected in enumerate(rows('DND3745.RglBooth.Receipt.1')):
        edge, mismatch = branch(edge, rgl_gear_equal(rgl_gear_event(fields, i), expected))
        rejected.append(mismatch)
    copied = store(edge, reply, rgl_gear_event(fields, 9))
    reset_ref(join(copied, *rejected), receipt)
    g = previous


_rgl_author_market_send()

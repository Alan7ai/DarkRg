"""One synchronous hand-off to the existing inventory page. No trade RPC here."""


def _rgl_author_booth():
    global g
    previous = g
    system = 'KismetSystemLibrary'
    save = 'GameplayStatics'
    arrays = 'KismetArrayLibrary'
    strings = 'KismetStringLibrary'
    serial = 'RglBoothSerial3745'
    receipt = 'RglBoothReceipt3745'
    bound = 'RglBoothBound3745'
    sent = 'RglBoothSent3745'

    def text(n):
        return value(strings, 'Conv_IntToString', InInt=n)

    def rows(magic, mode):
        return [magic, *(get(field) for _, field in rgl_gear_identity), text(get('RglShopPageStage3745')),
                get('RglGearNonce3745'), mode, value(system, 'GetPathName', Object=get('RglShopPageMerchant3745')),
                text(get(serial))]

    def publish(edge, mode):
        edge, _ = branch(edge, valid(get('RglShopPageMerchant3745')))
        edge, _ = branch(edge, rgl_gear_int('Less', get(serial), '2147483647'))
        edge = store(edge, serial, rgl_gear_int('Add', get(serial), '1'))
        create = call(save, 'CreateSaveGameObject', SaveGameClass=record_class.get_path_name())
        record = create, 'ReturnValue'
        edge, _ = branch(after(edge, create), valid(record))
        events = g.add_get_member_variable_node('Events', record_class.get_path_name())
        wire(events, 'self', record)
        for row in rows('DND3745.RglBooth.Request.1', mode):
            edge = after(edge, call(arrays, 'Array_Add', TargetArray=(events, 'Events'), NewItem=row))
        send = call(save, 'SaveGameToSlot', SaveGameObject=record, SlotName=rgl_gear_slot('DNDRglBoothReq3745_'),
                    UserIndex='0')
        return branch(after(edge, send), (send, 'ReturnValue'))[0]

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, 'RglBindBooth3745')
    begin, _ = rgl_gear_guard(entry())
    begin, _ = branch(begin, get('RglShopBound3745'))
    begin, _ = branch(begin, rgl_gear_int('EqualEqual', get('RglGearStage3745'), get('RglStage3745')))
    begin, _ = branch(begin, rgl_gear_equal(get('RglGearNonce3745'), get('RglNonce3745')))
    for live, saved in rgl_gear_identity:
        begin, _ = branch(begin, rgl_gear_equal(get(live), get(saved)))
    begin = reset_ref(begin, receipt)
    begin = store(begin, sent, 'true')
    begin = publish(begin, 'open')
    begin = store(begin, 'RglVisitBoothSent3745', 'true')
    slot = rgl_gear_slot('DNDRglBoothAck3745_')
    exists = call(save, 'DoesSaveGameExist', SlotName=slot, UserIndex='0')
    begin, _ = branch(after(begin, exists), (exists, 'ReturnValue'))
    read = call(save, 'LoadGameFromSlot', SlotName=slot, UserIndex='0')
    begin, _ = branch(after(begin, read), valid((read, 'ReturnValue')))
    begin = after(begin, call(system, 'SetObjectPropertyByName', Object=current_manager(),
                              PropertyName=receipt, Value=(read, 'ReturnValue')))
    begin, _ = branch(begin, valid(get(receipt)))
    events = g.add_get_member_variable_node('Events', record_class.get_path_name())
    wire(events, 'self', get(receipt))
    fields = events, 'Events'
    begin, _ = branch(begin, rgl_gear_int('EqualEqual', value(arrays, 'Array_Length', TargetArray=fields), '10'))
    for i, expected in enumerate(rows('DND3745.RglBooth.Receipt.1', 'open')):
        begin, _ = branch(begin, rgl_gear_equal(rgl_gear_event(fields, i), expected))
    success, _ = branch(begin, rgl_gear_equal(rgl_gear_event(fields, 9), 'bound'))
    success = store(reset_ref(success, receipt), bound, 'true')
    store(success, 'RglVisitBoothBound3745', 'true')

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, 'RglUnbindBooth3745')
    close = reset_ref(store(store(entry(), bound, 'false'), 'RglBoothPending3745', 'false'), receipt)
    close, _ = branch(close, get(sent))
    # A lost acknowledgement must not leave an invisible shop bound to this pawn.
    publish(store(close, sent, 'false'), 'close')
    g = previous


_rgl_author_booth()

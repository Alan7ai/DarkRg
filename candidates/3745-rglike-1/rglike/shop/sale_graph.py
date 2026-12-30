"""Inlined after the shelf and gear helpers in the alternate manager."""


def _rgl_author_sale():
    global g
    previous = g
    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, 'RglMarketHandle3745')
    api = rgl_market_class.get_path_name()
    arrays = 'KismetArrayLibrary'
    strings = 'KismetStringLibrary'
    system = 'KismetSystemLibrary'
    texts = 'KismetTextLibrary'
    eq = rgl_gear_equal
    integer = rgl_gear_int
    basket = ('Uids', 'Deals', 'Prices', 'Tiles', 'Left', 'Top', 'Right', 'Bottom')
    widget = get('RglMarketWidget3745')
    action = get('RglMarketAction3745')
    reply = get('RglMarketReply3745')

    def field(name):
        return 'RglSale' + name + '3745'

    def read(name):
        return get(field(name))

    def write(edge, name, data):
        return store(edge, field(name), data)

    def show(edge, suffix, data):
        key = 'RglMarket' + suffix
        node = g.add_set_member_variable_node(key, api)
        wire(node, 'self', widget)
        wire(node, key, data)
        return after(edge, node)

    def member(suffix):
        key = 'RglMarket' + suffix
        node = g.add_get_member_variable_node(key, api)
        wire(node, 'self', widget)
        return node, key

    def send(edge, command):
        edge = store(edge, 'RglMarketCommand3745', command)
        edge = store(edge, 'RglMarketReply3745', '')
        return after(edge, call(manager_class, 'RglMarketSend3745'))

    def cat(first, *rest):
        for part in rest:
            first = value(strings, 'Concat_StrStr', A=first, B=part)
        return first

    def digits(number):
        return value(strings, 'Conv_IntToString', InInt=number)

    def split(data):
        return value(strings, 'ParseIntoArray', SourceString=data, Delimiter='|', CullEmptyStrings='false')

    def size(data):
        return value(arrays, 'Array_Length', TargetArray=data)

    def item(data, index):
        return call(arrays, 'Array_Get', TargetArray=data, Index=index), 'Item'

    def clear(edge):
        for name in basket:
            edge = after(edge, call(arrays, 'Array_Clear', TargetArray=read(name)))
        return edge

    def receipt():
        return cat('已售 ', digits(read('Sold')), ' 组，获得 ', digits(read('Gold')), ' 金币')

    def each(edge, data):
        loop = g.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoopWithBreak')
        wire(loop, 'Array', data)
        after(edge, loop, 'Exec')
        return loop

    def xy(cell):
        return integer('Percent', cell, '10'), integer('Divide', cell, '10')

    def fit(edge):
        # Search once, wrapping at cell 59. Existing quotes keep their
        # rectangles even after removing another item from the middle.
        edge = write(write(edge, 'Start', member('DropCell')), 'Cell', '-1')
        negative, edge = branch(edge, integer('Less', read('Start'), '0'))
        outside, edge = branch(edge, integer('GreaterEqual', read('Start'), '60'))
        edge = join(edge, write(join(negative, outside), 'Start', '0'))
        scan = each(edge, split('|'.join(map(str, range(60)))))
        cell = integer('Percent', integer('Add', read('Start'), (scan, 'Array Index')), '60')
        x, y = xy(cell)
        right = integer('Add', x, read('Width'))
        bottom = integer('Add', y, read('Height'))
        check, _ = branch((scan, 'LoopBody'), integer('LessEqual', right, '10'))
        check, _ = branch(check, integer('LessEqual', bottom, '6'))
        prior = each(write(check, 'Blocked', 'false'), read('Left'))
        hit = prior, 'LoopBody'
        i = prior, 'Array Index'
        for low, high in (((prior, 'Array Element'), right), (x, item(read('Right'), i)),
                          (item(read('Top'), i), bottom), (y, item(read('Bottom'), i))):
            hit, _ = branch(hit, integer('Less', low, high))
        wire(prior, 'Break', write(hit, 'Blocked', 'true'))
        _, free = branch((prior, 'Completed'), read('Blocked'))
        wire(scan, 'Break', write(free, 'Cell', cell))
        return branch((scan, 'Completed'), integer('GreaterEqual', read('Cell'), '0'))

    edge, _ = branch(entry(), valid(widget))
    edge = write(edge, 'Prefix', '')
    close, edge = branch(edge, integer('LessEqual', action, '1'))
    opening, edge = branch(edge, integer('EqualEqual', action, '2'))
    close = show(close, 'Selling', 'false')
    opening = show(opening, 'Selling', 'true')
    edge, _ = branch(edge, member('Selling'))
    drop, edge = branch(edge, integer('EqualEqual', action, '3'))
    submit, edge = branch(edge, integer('EqualEqual', action, '4'))
    reset, remove = branch(edge, integer('EqualEqual', action, '5'))
    count = size(read('Uids'))
    refresh = [write(clear(join(close, opening, reset)), 'Hint', '从背包拖入物品，达成交易后整组出售')]
    index = integer('Subtract', action, '11')
    remove, _ = branch(remove, integer('GreaterEqual', index, '0'))
    remove, _ = branch(remove, integer('Less', index, count))
    for name in basket:
        remove = after(remove, call(arrays, 'Array_Remove', TargetArray=read(name), IndexToRemove=index))
    refresh.append(write(remove, 'Hint', '已移出清单'))

    # Freeze the two pick fields before quote replaces the reply. Never
    # convert either inventory or offer identifiers to Blueprint numbers.
    drop, full = branch(drop, integer('Less', count, '60'))
    origin = member('Origin')
    empty, drop = branch(drop, eq(origin, ''))
    refresh.append(write(empty, 'Hint', '没识别到物品，请从背包重新拖入'))
    pick = send(drop, cat('pick|', origin))
    parts = split(reply)
    pick, bad_pick = branch(pick, integer('EqualEqual', size(parts), '3'))
    pick, bad_tag = branch(pick, eq(item(parts, '0'), 'item'))
    pick = write(pick, 'Uid', item(parts, '1'))
    pick = write(pick, 'Item', item(parts, '2'))
    uid, name = read('Uid'), read('Item')
    invalid_uid, pick = branch(pick, eq(uid, ''))
    duplicate, pick = branch(pick, value(arrays, 'Array_Contains', TargetArray=read('Uids'), ItemToFind=uid))
    refresh.append(write(duplicate, 'Hint', '这件物品已在清单中'))
    invalid = [invalid_uid]
    for condition in (value(strings, 'StartsWith', SourceString=name, InPrefix='Id_Item_', SearchCase='CaseSensitive'),
                      integer('Greater', value(strings, 'Len', S=name), '8'),
                      integer('Less', value(strings, 'Len', S=name), '128')):
        pick, bad = branch(pick, condition)
        invalid.append(bad)
    for separator in ('.', '/', chr(92), ':', ' '):
        bad, pick = branch(pick, value(strings, 'Contains', SearchIn=name, Substring=separator))
        invalid.append(bad)
    suffix = value(strings, 'RightChop', SourceString=name, Count='8')
    leaf = cat('DA_RglTrade_', suffix)
    path = cat(_RGL_SHELF_TRADE_ROOT, leaf, '.', leaf)
    soft = value(system, 'Conv_SoftObjPathToSoftObjRef', SoftObjectPath=value(system, 'MakeSoftObjectPath', PathString=path))
    load = call(system, 'LoadAsset_Blocking', Asset=soft)
    loaded = load, 'ReturnValue'
    pick, unavailable = branch(after(pick, load), valid(loaded))
    refresh.append(write(join(*invalid, unavailable), 'Hint', '这件物品无法出售'))
    pick = after(pick, call(arrays, 'Array_AddUnique', TargetArray=get('RglShopLoadedOffers3745'), NewItem=loaded))

    quote = send(pick, cat('quote|', uid, '|', name))
    quote, bad_quote = branch(quote, integer('EqualEqual', size(parts), '4'))
    quote, bad_label = branch(quote, eq(item(parts, '0'), 'quote'))
    required, price, offer = (item(parts, k) for k in ('1', '2', '3'))
    amount = value(strings, 'Conv_StringToInt', InString=price)
    errors = [bad_pick, bad_tag, bad_quote, bad_label]
    for condition in (integer('Greater', amount, '0'), eq(digits(amount), price),
                      integer('Greater', value(strings, 'Conv_StringToInt', InString=required), '0'),
                      eq(digits(value(strings, 'Conv_StringToInt', InString=required)), required),
                      integer('Greater', value(strings, 'Len', S=offer), '0')):
        quote, bad = branch(quote, condition)
        errors.append(bad)

    # UE's promotable subtraction pin needs a typed first operand.
    max_total = value(strings, 'Conv_StringToInt', InString='2147483647')
    quote, overflow = branch(quote, integer('LessEqual', amount, integer('Subtract', max_total, read('Total'))))
    refresh.append(write(overflow, 'Hint', '金币总额超出上限，请分批出售'))
    matches = []
    for ids, keys, widths, heights, rarities, icons in _RGL_SALE_PAGES:
        quote = write(quote, 'Row', value(arrays, 'Array_Find', TargetArray=split(ids), ItemToFind=name))
        row = read('Row')
        match, quote = branch(quote, integer('GreaterEqual', row, '0'))
        match = write(match, 'Key', item(split(keys), row))
        for key, column in (('Width', widths), ('Height', heights)):
            match = write(match, key, value(strings, 'Conv_StringToInt', InString=item(split(column), row)))
        matches.append(write(match, 'Art', cat(item(split(rarities), row), '|', item(split(icons), row))))
    refresh.append(write(quote, 'Hint', '未识别到物品尺寸，未加入清单'))
    quote, crowded = fit(join(*matches))
    refresh.append(write(join(full, crowded), 'Hint', '出售栏没有足够的连续空间'))
    local = call(texts, 'FindTextInLocalizationTable', Namespace='DC', Key=read('Key'), SourceString=read('Key'))
    found, fallback = branch(quote, (local, 'ReturnValue'))
    translated = value(texts, 'Conv_TextToString', InText=(local, 'OutText'))
    raw, found = branch(found, eq(translated, read('Key')))
    quote = join(write(found, 'Name', translated), write(join(raw, fallback), 'Name', suffix))
    line = cat(price, ' 金币    ', read('Name'), ' ×', required)
    frozen = cat('deal|', uid, '|', name, '|', required, '|', price, '|', offer)
    cell, w, h = read('Cell'), read('Width'), read('Height')
    left, top = xy(cell)
    tile = cat(digits(cell), '|', digits(w), '|', digits(h), '|', read('Art'), '|', required, '|', line)
    for key, data in zip(basket, (uid, frozen, amount, tile, left, top,
                                  integer('Add', left, w), integer('Add', top, h))):
        quote = after(quote, call(arrays, 'Array_Add', TargetArray=read(key), NewItem=data))
    refresh.append(write(quote, 'Hint', '点击物品可移出清单，达成交易后整组出售'))

    # Each invocation represents one explicit confirmation. A failed or
    # uncertain reply ends the batch and discards unsubmitted quotes too.
    submit, empty = branch(submit, integer('Greater', count, '0'))
    refresh.append(write(empty, 'Hint', '请先从背包中拖入物品'))
    submit = write(write(submit, 'Sold', '0'), 'Gold', '0')
    loop = each(submit, read('Deals'))
    confirmed, failed = branch(send((loop, 'LoopBody'), (loop, 'Array Element')), eq(reply, 'sold'))
    wire(loop, 'Break', failed)
    confirmed = write(confirmed, 'Sold', integer('Add', read('Sold'), '1'))
    write(confirmed, 'Gold', integer('Add', read('Gold'), item(read('Prices'), (loop, 'Array Index'))))
    complete, stopped = branch((loop, 'Completed'), integer('EqualEqual', read('Sold'), count))
    refresh.append(write(clear(complete), 'Hint', receipt()))
    errors.append(write(clear(stopped), 'Prefix', cat(receipt(), '。已停止，')))

    error = join(*errors)
    for code, reason in (('missing', '物品已移动或不在背包中'), ('ineligible', '物品不可出售'),
                         ('space', '背包空间不足'), ('changed', '数量或报价已变化，请重新拖入'),
                         ('short', '数量不足或无法整组出售'), ('declined', '未成交，请检查背包空间'),
                         ('pick-player', '未找到当前角色，请重新打开商人页面'),
                         ('pick-bag', '未找到当前背包，请重新打开商人页面'),
                         ('pick-name', '无法识别拖入的背包格，请重新拖入'),
                         ('pick-map', '背包格列表尚未就绪，请稍后再试'),
                         ('pick-bits', '背包格状态尚未就绪，请稍后再试'),
                         ('pick-row', '背包格中的物品信息不完整，请重新拖入'),
                         ('pick-duplicate', '匹配到多件物品，请重新打开商人页面'),
                         ('pick-miss', '未找到拖入的物品，请从背包重新拖入'),
                         ('origin', '未识别到拖入来源，请从背包重新拖入'), ('busy', '背包正在更新，请稍后再试'),
                         ('closed', '请重新打开商人页面')):
        match, error = branch(error, eq(reply, code))
        refresh.append(write(match, 'Hint', cat(read('Prefix'), reason)))
    preview, uncertain = branch(error, eq(read('Prefix'), ''))
    refresh.append(write(preview, 'Hint', '报价未确认，未加入清单'))
    refresh.append(write(uncertain, 'Hint', cat(read('Prefix'), '结果未确认，可能部分成交，请核对背包和金币')))

    draw = write(join(*refresh), 'Total', '0')
    prices = each(draw, read('Prices'))
    write((prices, 'LoopBody'), 'Total', integer('Add', read('Total'), (prices, 'Array Element')))
    draw = show((prices, 'Completed'), 'Tiles', read('Tiles'))
    draw = show(draw, 'Total', cat(digits(read('Total')), ' 金币'))
    draw = show(draw, 'Hint', read('Hint'))
    after(draw, call(api, 'RglMarketRender', self=widget))
    g = previous


_rgl_author_sale()

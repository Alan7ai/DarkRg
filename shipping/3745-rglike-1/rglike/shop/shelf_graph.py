# Inlined in the alternate manager with its existing graph authoring helpers.


def _rgl_author_shelf_graphs():
    global g
    outer_graph = g
    system = 'KismetSystemLibrary'
    arrays = 'KismetArrayLibrary'
    strings = 'KismetStringLibrary'
    math = 'KismetMathLibrary'
    references = 'RglShopShelfRefs3745'
    retained = 'RglShopLoadedOffers3745'
    schedule_field = 'RglShopSchedule3745'
    profile_field = 'RglShopMerchantData3745'
    bound = 'RglShopBound3745'
    offer_count = 'RglShopOffers3745'

    def soft_ref(path):
        return value(system, 'Conv_SoftObjPathToSoftObjRef', SoftObjectPath=value(
            system, 'MakeSoftObjectPath', PathString=path))

    def load(source, ref):
        node = call(system, 'LoadAsset_Blocking', Asset=ref)
        return after(source, node), (node, 'ReturnValue')

    def clear(source, *fields):
        for field in fields:
            source = after(source, call(arrays, 'Array_Clear', TargetArray=get(field)))
        return source

    def add(source, field, item, *, unique=False):
        operation = 'Array_AddUnique' if unique else 'Array_Add'
        return after(source, call(arrays, operation, TargetArray=get(field), NewItem=item))

    def write_stock(source, schedule):
        # The source uses soft object elements, matching the destination's
        # representation. The native setter copies the entire array at once.
        return after(source, call(arrays, 'SetArrayPropertyByName', Object=schedule,
                                  PropertyName='StockBuy', Value=get(references)))

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, 'RglBindShelf3745')
    _, source = branch(entry(), get(bound))
    for permitted in (value('Actor', 'HasAuthority'), get('RglActive3745'), get('PlanReady'),
                      rgl_gear_int('EqualEqual', get('RglPhase3745'), '10'),
                      get('RglOnHold3745'), value(math, 'EqualEqual_IntInt', A=get('RglRoomState'), B='0')):
        source, _ = branch(source, permitted)
    _, source = branch(source, get('EndingRound3744'))
    accepted = []
    for stage in ('3', '6', '9', '12'):
        match, source = branch(source, value(math, 'EqualEqual_IntInt', A=get('RglStage3745'), B=stage))
        accepted.append(match)
    source = clear(join(*accepted), references, retained)
    source = store(source, offer_count, '0')
    source, schedule = load(source, soft_ref(_RGL_SHELF_SCHEDULE))
    source, invalid = branch(source, valid(schedule))
    # Keep the original shop profile resident alongside its schedule. The
    # schedule contains a soft reference, which by itself does not load it.
    source, profile = load(source, soft_ref(_RGL_SHELF_PROFILE))
    source, missing_profile = branch(source, valid(profile))
    supply_names = value(strings, 'ParseIntoArray', SourceString=_RGL_SHELF_SUPPLIES, Delimiter='|')
    supplies = foreach(source, supply_names)
    supply_name = supplies, 'Array Element'
    supply_package = value(strings, 'Concat_StrStr', A=_RGL_SHELF_TRADE_ROOT, B=supply_name)
    supply_object = value(strings, 'Concat_StrStr',
                          A=value(strings, 'Concat_StrStr', A=supply_package, B='.'), B=supply_name)
    supply = soft_ref(supply_object)
    item, loaded = load((supplies, 'LoopBody'), supply)
    item, _ = branch(item, valid(loaded))
    item = add(item, retained, loaded)
    add(item, references, supply)

    # Do not mutate the original schedule when any required offer is absent.
    supply_count = value(arrays, 'Array_Length', TargetArray=get(references))
    source, missing_supply = branch((supplies, 'Completed'),
                                    rgl_gear_int('EqualEqual', supply_count, str(_RGL_SHELF_SUPPLY_COUNT)))
    clear(join(invalid, missing_profile, missing_supply), references, retained)

    # The buy page never contains a gold-for-gear row. The sales page
    # resolves its own recipe on an actual drag from the current backpack.
    source = store(source, schedule_field, schedule)
    source = store(source, profile_field, profile)
    source = write_stock(source, get(schedule_field))
    source = store(source, offer_count, value(arrays, 'Array_Length', TargetArray=get(references)))
    source = clear(source, references)
    store(source, bound, 'true')

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, 'RglRestoreShelf3745')
    restore, untouched = branch(entry(), get(bound))
    schedule = get(schedule_field)
    restore, unloaded = branch(restore, valid(schedule))
    restore = clear(restore, references)
    for path in _RGL_SHELF_ORIGINAL:
        restore = add(restore, references, soft_ref(path))
    restore = write_stock(restore, schedule)
    cleanup = clear(join(restore, untouched, unloaded), references, retained)
    cleanup = reset_ref(cleanup, schedule_field)
    cleanup = reset_ref(cleanup, profile_field)
    cleanup = store(cleanup, offer_count, '0')
    store(cleanup, bound, 'false')
    g = outer_graph


_rgl_author_shelf_graphs()

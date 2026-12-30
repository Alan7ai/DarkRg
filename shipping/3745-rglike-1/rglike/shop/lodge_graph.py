"""Inlined Blueprint bindings for the holding actor's dormant refuge."""


def _rgl_author_lodge_graphs():
    global g
    outer_graph = g
    system = 'KismetSystemLibrary'
    math = 'KismetMathLibrary'
    strings = 'KismetStringLibrary'
    mesh_count = 'RglLodgeMeshCount3745'
    material_count = 'RglLodgeMaterialCount3745'

    def kind_loop(source, actor, kind):
        components = value('Actor', 'K2_GetComponentsByClass', self=actor,
                           ComponentClass='/Script/Engine.' + kind)
        return foreach(source, components)

    def tagged(component, tag):
        return value('ActorComponent', 'ComponentHasTag', self=component, Tag=tag)

    def load_as(source, path, asset_class):
        soft = value(system, 'MakeSoftObjectPath', PathString=path)
        load = call(system, 'LoadAsset_Blocking', Asset=value(
            system, 'Conv_SoftObjPathToSoftObjRef', SoftObjectPath=soft))
        flow, asset = crypt_cast_widget(after(source, load), (load, 'ReturnValue'), asset_class)
        return flow, asset, (asset[0], 'CastFailed')

    def bind(source, floor, paths, asset_class, count, owner, operation, asset_pin, **pins):
        for path, tags in paths.items():
            loaded, asset, absent = load_as(source, path, asset_class)
            loop = kind_loop(loaded, floor, 'StaticMeshComponent')
            part = loop, 'Array Element'
            inspect = loop, 'LoopBody'
            for tag in tags:
                match, inspect = branch(inspect, tagged(part, tag))
                applied = after(match, call(owner, operation, self=part,
                                            **{asset_pin: asset}, **pins))
                store(applied, count, value(math, 'Add_IntInt', A=get(count), B='1'))
            source = join((loop, 'Completed'), absent)
        return source

    def log(source):
        message = 'DND RGL lodge'
        for label, field in (('stage', 'RglStage3745'), ('meshes', mesh_count),
                             ('surfaces', material_count)):
            message = value(strings, 'BuildString_Int', AppendTo=message,
                            Prefix=f' {label}=', InInt=get(field))
        after(source, call(system, 'PrintString', InString=message, bPrintToScreen='false', bPrintToLog='true'))

    for show, name in ((True, 'RglShowLodge3745'), (False, 'RglHideLodge3745')):
        g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, name)
        floor = get('RglHoldFloor3745')
        ready, _ = branch(entry(), valid(floor))
        roots = kind_loop(ready, floor, 'SceneComponent')
        layer = roots, 'Array Element'
        match, _ = branch((roots, 'LoopBody'), tagged(layer, _RGL_LODGE_ROOT_TAG))
        shown, hidden = branch(match, value('SceneComponent', 'IsVisible', self=layer))
        change = shown
        if show:
            change = store(hidden, mesh_count, str(_RGL_LODGE_SHELL_SIZE))
            change = store(change, material_count, '0')
            change = bind(change, floor, _RGL_LODGE_MESHES, u.StaticMesh.static_class(), mesh_count,
                          'StaticMeshComponent', 'SetStaticMesh', 'NewMesh')
            change = bind(change, floor, _RGL_LODGE_SURFACES, u.MaterialInterface.static_class(), material_count,
                          'PrimitiveComponent', 'SetMaterial', 'Material', ElementIndex='0')
        changed = after(change, call('SceneComponent', 'SetVisibility', self=layer,
                                    bNewVisibility=str(show).lower(), bPropagateToChildren='true'))
        if show:
            log(changed)
    g = outer_graph


_rgl_author_lodge_graphs()

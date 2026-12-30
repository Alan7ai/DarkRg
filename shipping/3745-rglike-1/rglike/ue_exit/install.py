"""Insert the Roguelike exit graphs in the 3745 persistent manager author source."""

from pathlib import Path


DECLARE_ANCHOR = 'L.add_function_graph(bp,"RecordAbandon3745")'
COMPILE_ANCHOR = 'assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]'
SPAWN_START = 'class_path = spawner_class.get_path_name()\nstair_transform = value("Actor", "GetTransform", self=stair_actor)'
SPAWN_END = 'spawning = store(spawning, "CryptStairHelper", gate)'


def replace_once(source, anchor, body):
    if source.count(anchor) != 1:
        raise RuntimeError(f"Expected one 3745 exit author anchor: {anchor}")
    return source.replace(anchor, body, 1)


def install(source):
    """Keep the normal exit graph and reuse its stock portal spawn steps."""
    if source.count(SPAWN_START) != 1 or source.count(SPAWN_END) != 1:
        raise RuntimeError("The 3745 stock portal helper changed. Recheck the author source.")
    start = source.index(SPAWN_START)
    end = source.index(SPAWN_END, start)
    spawn = source[start:end]
    spawn = replace_once(spawn, 'stair_transform = value("Actor", "GetTransform", self=stair_actor)',
                         'stair_transform = rgl_exit_transform(get("RoundPawn3744"))')
    spawn = replace_once(spawn, 'stair_gate(entry(), value("KismetSystemLibrary", "IsValidPrimaryAssetId", PrimaryAssetId=props_id))',
                         'stair_gate(spawning, value("KismetSystemLibrary", "IsValidPrimaryAssetId", PrimaryAssetId=props_id))')
    spawn = replace_once(spawn, 'NewTransform=value("SceneComponent", "K2_GetComponentToWorld", self=stair_box)',
                         'NewTransform=stair_transform')
    spawn = replace_once(spawn, 'InBoxExtent=value("BoxComponent", "GetUnscaledBoxExtent", self=stair_box)',
                         'InBoxExtent="(X=95.0,Y=95.0,Z=110.0)"')
    spawn = replace_once(spawn, '# Hide just this helper. Its stock Pedestal Box uses the exact orientation, scale\n'
                         '# and extent of the placed stair Box. PortalOpen enables the native overlap\n'
                         '# consumer that already handles eligibility, fade, inventory and lobby travel.',
                         '# Keep the stock portal hidden and its Box closed until the result slot is saved.')
    declaration = Path(__file__).with_name('members.py').read_text(encoding='utf-8')
    graph = Path(__file__).with_name('graphs.py').read_text(encoding='utf-8')
    graph = replace_once(graph, '# STOCK_PORTAL_SPAWN', spawn.rstrip())
    source = replace_once(source, DECLARE_ANCHOR, DECLARE_ANCHOR + '\n\n' + declaration.rstrip())
    return replace_once(source, COMPILE_ANCHOR, graph.rstrip() + '\n\n' + COMPILE_ANCHOR)

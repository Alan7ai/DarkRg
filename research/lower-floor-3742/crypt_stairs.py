"""Wire the placed Crypt stair to the verified offline pedestal exit."""

from pathlib import Path


def patch_stairs_source(source):
    def insert(anchor, replacement):
        nonlocal source
        if source.count(anchor) != 1:
            raise ValueError(f"Unexpected Crypt stairs graph anchor {anchor!r}")
        source = source.replace(anchor, replacement)

    insert('reveal_graph = u.BlueprintGraphEditor', '''for procedure in ("UpdateCryptStairs", "CheckCryptStairContact", "CreateCryptStairExit"):
    L.add_function_graph(bp, procedure)
reveal_graph = u.BlueprintGraphEditor''')
    insert('    "CourierPanel":', '''    "CryptStairDeadline": L.get_basic_type_by_name("real"),
    "CryptStairClass": L.get_class_reference_type(u.Actor),
    "CryptStair": L.get_object_reference_type(u.Actor),
    "CryptStairBox": L.get_object_reference_type(u.BoxComponent),
    "CryptStairOpeningRequested": L.get_basic_type_by_name("bool"),
    "CryptStairActivationPending": L.get_basic_type_by_name("bool"),
    "CourierPanel":''')
    anchor = 'after(crypt_tick, call(L.generated_class(bp).get_path_name(), "UpdateCryptMaps"))'
    insert(anchor, '''crypt_tick = after(crypt_tick, call(L.generated_class(bp).get_path_name(), "UpdateCryptMaps"))
after(crypt_tick, call(L.generated_class(bp).get_path_name(), "CheckCryptStairContact"))''')
    anchor = 'assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]'
    graph = Path(__file__).with_name("crypt_stairs_graph.py").read_text(encoding="utf-8")
    insert(anchor, graph + "\n" + anchor)
    return source

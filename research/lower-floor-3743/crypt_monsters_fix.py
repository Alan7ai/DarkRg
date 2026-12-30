"""Sample nearby streamed actors by owning level rather than class name."""

import json
from pathlib import Path


def patch_crypt_monsters_source(source):
    def replace(anchor, replacement):
        nonlocal source
        if source.count(anchor) != 1:
            raise ValueError(f"Unexpected Crypt actor graph anchor {anchor!r}")
        source = source.replace(anchor, replacement, 1)

    declaration = 'L.add_function_graph(bp, "ObserveCryptMonster")'
    replace(declaration, declaration + '''
L.add_function_graph(bp, "RestoreStreamedActorAnimation")
restore_actor = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RestoreStreamedActorAnimation")
restore_actor.add_graph_input_parameter("Character", L.get_object_reference_type(u.Character))
''')
    replace(
        '    "SeenMonsterAnimations": L.get_array_type(L.get_basic_type_by_name("string")),',
        '''    "SeenMonsterAnimations": L.get_array_type(L.get_basic_type_by_name("string")),
    "CryptActorAnimationAttempts": L.get_array_type(L.get_basic_type_by_name("string")),
    "CryptNativeAnimations": L.get_array_type(L.get_basic_type_by_name("string")),
    "CryptNativeMeshPairs": L.get_array_type(L.get_basic_type_by_name("string")),
    "CryptNativeRoleMesh": L.get_array_type(L.get_basic_type_by_name("string")),
    "CryptNativeRoleAnimation": L.get_array_type(L.get_basic_type_by_name("string")),
    "CryptActorProbeTime": L.get_basic_type_by_name("real"),
    "CryptActorProbeCount": L.get_basic_type_by_name("int"),
    "CryptTransitActorProbeCount": L.get_basic_type_by_name("int"),
    "CryptActorSamplesChanged": L.get_basic_type_by_name("bool"),''',
    )

    here = Path(__file__).resolve().parent
    defaults = json.loads((here / "streamed-actor-defaults.json").read_text(encoding="utf-8-sig"))
    graph = (here / "crypt_actor_init_graph.py").read_text(encoding="utf-8")
    start = 'g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ObserveCryptMonster")'
    end = 'floor1_save(floor1_record(fresh, "CryptMonsterAppearance", signature))'
    if source.count(start) != 1 or source.count(end) != 1:
        raise ValueError("Unexpected Crypt actor graph boundaries")
    replace(source[source.index(start):source.index(end) + len(end)],
            f"crypt_actor_defaults = {defaults!r}\n\n{graph.rstrip()}")
    return source




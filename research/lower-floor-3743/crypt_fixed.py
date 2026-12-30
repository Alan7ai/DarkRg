"""Add the placed Crypt down stairs alongside the accepted fixed escape stair."""

import json
from pathlib import Path


def fixed_down_layers(baseline):
    layout = json.loads((baseline / "crypt-floor.json").read_text(encoding="utf-8"))
    exports = json.loads((baseline / "crypt-stair-exports.json").read_text(encoding="utf-8-sig"))
    layers = {path for module in layout["modules"] for path in module["layers"]}
    if layers != exports.keys():
        raise ValueError("Crypt fixed-stair exports do not cover the current layout")
    return tuple(path for path, data in exports.items() for actor in data["actors"]
                 if actor["name"] == "BP_FixedStairDown_C" and actor["class"] == "BP_DownStair_C")


def patch_crypt_fixed_source(source):
    def replace(anchor, replacement):
        nonlocal source
        if source.count(anchor) != 1:
            raise ValueError(f"Unexpected fixed Crypt stair graph anchor {anchor!r}")
        source = source.replace(anchor, replacement)

    replace('"CheckCryptStairContact", "CreateCryptStairExit"):',
            '''"CheckCryptStairContact", "CreateCryptStairExit",
                  "UpdateCryptStairExitAttempt",
                  "UpdateCryptDownStairs", "CheckCryptDownStairContact"):''')
    replace('    "CryptStairClass":', '''    "CryptDownStairClass": L.get_class_reference_type(u.Actor),
    "CryptDownStairs": L.get_array_type(L.get_object_reference_type(u.Actor)),
    "CryptDownStairProbeSeen": L.get_array_type(L.get_object_reference_type(u.Actor)),
    "CryptDownStairLastContact": L.get_object_reference_type(u.Actor),
    "CryptEscapeStairTouchLatched": L.get_basic_type_by_name("bool"),
    "CryptStairHelper": L.get_object_reference_type(u.Actor),
    "CryptStairHelperSpawner": L.get_object_reference_type(u.Actor),
    "CryptStairHelperArmAfter": L.get_basic_type_by_name("real"),
    "CryptStairAttemptUntil": L.get_basic_type_by_name("real"),
    "CryptStairHelperArmed": L.get_basic_type_by_name("bool"),
    "CryptStairClass":''')
    replace('registered, initial = branch(join(clock_set, first_landing), valid(get("CryptStair")))', '''
update_stairs = after(join(clock_set, first_landing),
                      call(L.generated_class(bp).get_path_name(), "UpdateCryptDownStairs"))
registered, initial = branch(update_stairs, valid(get("CryptStair")))''')
    replace('active = stair_gate(entry(), get("CryptStarted"))',
            'active = stair_gate(stair_gate(entry(), get("CryptStarted")), phase(6))')

    # The same pawn/possessor checks cover both stock stair contact and the
    # local down stair contact. Keep the accepted escape path and telemetry.
    eligibility_start = 'player = value("GameplayStatics", "GetPlayerCharacter", PlayerIndex="0")\nlocal_controller ='
    escape_graph_start = source.index('g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CheckCryptStairContact")')
    begin = source.index(eligibility_start, escape_graph_start)
    end = source.index('contact = stair_gate(contact, value("PrimitiveComponent", "IsOverlappingActor"', begin)
    original_eligibility = source[begin:end]
    shared_eligibility = ('def crypt_stair_player(contact):\n' +
                          ''.join('    ' + line for line in original_eligibility.splitlines(keepends=True)) +
                          '    return contact, player\n\n\n')
    replace(original_eligibility, 'contact, player = crypt_stair_player(contact)\n')
    replace('contact = stair_gate(entry(), get("CryptStairOpeningRequested"))', '''
contact = after(entry(), call(L.generated_class(bp).get_path_name(), "UpdateCryptStairExitAttempt"))
contact = stair_gate(contact, get("CryptStairOpeningRequested"))''')
    replace('''contact = stair_gate(contact, value("PrimitiveComponent", "IsOverlappingActor", self=stair_box, Other=player))
after(contact, call(L.generated_class(bp).get_path_name(), "CreateCryptStairExit"))''', '''touching, outside = branch(contact, value("PrimitiveComponent", "IsOverlappingActor", self=stair_box, Other=player))
latched, _ = branch(outside, get("CryptEscapeStairTouchLatched"))
store(latched, "CryptEscapeStairTouchLatched", "false")
_, first_touch = branch(touching, get("CryptEscapeStairTouchLatched"))
_, first_touch = branch(first_touch, valid(get("CryptStairHelper")))
first_touch = store(first_touch, "CryptEscapeStairTouchLatched", "true")
after(first_touch, call(L.generated_class(bp).get_path_name(), "CreateCryptStairExit"))''')
    replace('''spawning, no_box = branch(spawning, valid(gate_box))''', '''helper_asc = value("/Script/GameplayAbilities.AbilitySystemBlueprintLibrary", "GetAbilitySystemComponent", Actor=gate)
spawning, no_asc = branch(spawning, valid(helper_asc))
spawning, no_box = branch(spawning, valid(gate_box))''')
    replace('join(bad_gate_level, wrong_gate, no_box, wrong_box)',
            'join(bad_gate_level, wrong_gate, no_asc, no_box, wrong_box)')
    replace('''spawning = after(spawning, call("PrimitiveComponent", "SetCollisionEnabled", self=gate_box, NewType="NoCollision"))''',
            '''spawning = after(spawning, call("PrimitiveComponent", "SetCollisionProfileName", self=gate_box,
                                InCollisionProfileName="NoCollision", bUpdateOverlaps="true"))''')
    replace('spawning = store(spawning, "CryptStairActivationPending", "true")', '''
spawning = store(spawning, "CryptStairHelper", gate)
spawning = store(spawning, "CryptStairHelperSpawner", spawner)
spawning = store(spawning, "CryptStairHelperArmed", "false")
spawning = store(spawning, "CryptStairHelperArmAfter",
                 value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="0.05"))
spawning = store(spawning, "CryptStairAttemptUntil",
                 value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="2.0"))
spawning = store(spawning, "CryptStairActivationPending", "true")''')

    project = Path(__file__).resolve().parent
    layers = fixed_down_layers(project.parent / "lower-floor-3742")
    graph = (project / "crypt_fixed_graph.py").read_text(encoding="utf-8")
    contact_graph = 'g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CheckCryptDownStairContact")'
    fixed_graph, down_contact = graph.split(contact_graph)
    anchor = 'g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CheckCryptStairContact")'
    replace(anchor, shared_eligibility + f"crypt_fixed_down_layers = {layers!r}\n\n" + fixed_graph + anchor)
    compile_graph = 'assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]'
    replace(compile_graph, contact_graph + down_contact + "\n\n" + compile_graph)
    previous_contact = "CheckCryptRedPortals" if '"CheckCryptRedPortals"' in source else "CheckCryptStairContact"
    tick = f'after(crypt_tick, call(L.generated_class(bp).get_path_name(), "{previous_contact}"))'
    replace(tick, f'crypt_tick = {tick}\n'
            'after(crypt_tick, call(L.generated_class(bp).get_path_name(), "CheckCryptDownStairContact"))')
    replace('for name in (*stream_fields, "NearbyCryptModules"):',
            'for name in (*stream_fields, "NearbyCryptModules", "CryptDownStairs", "CryptDownStairProbeSeen"):')
    replace('store(source, "CryptStarted", "false")',
            'source = reset_ref(source, "CryptDownStairLastContact")\nstore(source, "CryptStarted", "false")')
    return source

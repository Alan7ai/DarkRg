"""Run the inherited guard shield check on the current RGL combat roster."""
from pathlib import Path

from guard_spawn_check import insert_before, install_spawn_check


def install(source):
    source = install_spawn_check(source)
    source = insert_before(source, '\nassert L.compile_blueprint(bp)\n', '''
assert L.add_member_variable(bp, "RglShieldNextSample3745", L.get_basic_type_by_name("real"))
assert L.add_member_variable(bp, "RglShieldPending3745", L.get_array_type(L.get_object_reference_type(u.Pawn)))
assert L.add_member_variable(bp, "RglShieldRetryAt3745", L.get_array_type(L.get_basic_type_by_name("real")))
assert L.add_member_variable(bp, "RglShieldAttempts3745", L.get_array_type(L.get_basic_type_by_name("int")))
L.add_function_graph(bp, "RglRefreshGuardShields3745")
L.add_function_graph(bp, "RglRetrySpawnGuardShields3745")
L.add_function_graph(bp, "RglRegisterGuardShield3745")
rgl_register_guard_shield = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RglRegisterGuardShield3745")
rgl_register_guard_shield.add_graph_input_parameter("Subject", L.get_object_reference_type(u.Actor))
rgl_discover_shield = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RglCombatDiscover")
rgl_discover_shield.add_graph_input_parameter("CheckSpawnGuard", L.get_basic_type_by_name("bool"))
''')
    body = Path(__file__).with_name("body.py.inc").read_text(encoding="utf-8")
    source = insert_before(source, '    g = graph("PollRGLCombat")\n', body + "\n")
    source = insert_before(source, '    ready, first_ready = branch(poll, combat("ReadySeen"))\n',
                           '    poll = invoke(poll, "RglRefreshGuardShields3745")\n')
    source = insert_before(source, '    sealed, poll = branch(poll, combat("Sealed"))\n',
                           '    poll = invoke(poll, "RglRetrySpawnGuardShields3745")\n')
    for flow, check in (("poll", "true"), ("remove", "false")):
        discover_call = f'    {flow} = invoke({flow}, "RglCombatDiscover")\n'
        if source.count(discover_call) != 1:
            raise ValueError(f"Expected one combat discovery call on {flow}")
        source = source.replace(discover_call, f'    {flow} = invoke({flow}, "RglCombatDiscover", CheckSpawnGuard="{check}")\n')
    source = insert_before(source, '        flow = stop_timer(flow)\n', '''
        for field in ("RglShieldPending3745", "RglShieldRetryAt3745", "RglShieldAttempts3745"):
            flow = after(flow, call(array, "Array_Clear", TargetArray=get(field)))
''')
    discover = '    push(join(exact, persistent), "Owned", subject)\n'
    if source.count(discover) != 1:
        raise ValueError("Expected one guard registry site in RglCombatDiscover")
    source = source.replace(discover, '''    registered = push(join(exact, persistent), "Owned", subject)
    check, _ = branch(registered, arg("CheckSpawnGuard"))
    invoke(check, "RglRegisterGuardShield3745", Subject=subject)
''')
    reveal = 'after(reveal,call("Actor","SetActorHiddenInGame",self=item,bNewHidden="false"))\n'
    if source.count(reveal) != 1:
        raise ValueError("Expected one inherited guard shield reveal")
    return source.replace(reveal, '''revealed = ''' + reveal + '''
_, revealed = branch(revealed, external_hidden(item))
shield_note = "DND RGL guard shield revealed"
for detail in (get("RglCombatToken"), hallway_text("object", subject), hallway_text("object", item)):
    shield_note = value("KismetStringLibrary", "Concat_StrStr", A=shield_note, B=" ")
    shield_note = value("KismetStringLibrary", "Concat_StrStr", A=shield_note, B=detail)
after(revealed, call("KismetSystemLibrary", "PrintString", InString=shield_note,
                     bPrintToScreen="false", bPrintToLog="true"))
''')

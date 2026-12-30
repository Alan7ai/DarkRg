"""Author the local player's one round-wide health subscription in the manager."""
from pathlib import Path


def install(source):
    def before(anchor, code):
        nonlocal source
        assert source.count(anchor) == 1, anchor
        source = source.replace(anchor, code + '\n' + anchor)

    before('    "PlanRecord": L.get_object_reference_type(record_class),', '''
    "RoundPawn3744": L.get_object_reference_type(u.Pawn),
    "RoundController3744": L.get_object_reference_type(u.PlayerController),
    "HealthTask3744": L.get_object_reference_type(u.AbilityAsync),
    "DeathRecord3744": L.get_object_reference_type(record_class),
    "DeathViewRecord3744": L.get_object_reference_type(record_class),
    "RoundCharacter3744": L.get_object_reference_type(u.Character),
    "FallStage3744": L.get_basic_type_by_name("int"),
    "FallStart3744": L.get_basic_type_by_name("real"),
    "FallLastMove3744": L.get_basic_type_by_name("real"),
    "FallFadeStart3744": L.get_basic_type_by_name("real"),
    "FallPoint3744": L.get_struct_type(u.Vector.static_struct()),
    "FallPointSource3744": L.get_basic_type_by_name("string"),
    "FallMotion3744": L.get_basic_type_by_name("bool"),
    "FallMontage3744": L.get_basic_type_by_name("string"),
    "FallPlaying3744": L.get_basic_type_by_name("bool"),
    "FallReason3744": L.get_basic_type_by_name("string"),
    "EndingRound3744": L.get_basic_type_by_name("bool"),''')
    before('listen_event=eg.add_custom_event_node("StartCourierListener")', '''
health_event=eg.add_custom_event_node("AttachRoundHealth3744")
L.add_function_graph(bp,"RecordPlayerDeath3744")
death_writer = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"RecordPlayerDeath3744")
for fld in ("HealthBefore","HealthAfter"):
    death_writer.add_graph_input_parameter(fld,L.get_basic_type_by_name("real"))
for proc in ("WatchDeathFall3744","RecordDeathView3744","SelectDeathExit3744"):
    L.add_function_graph(bp,proc)
decision=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"SelectDeathExit3744")
for fld in ("Seconds","QuietSeconds","Playing","HasMoved","Replaced"):
    decision.add_graph_input_parameter(fld,L.get_basic_type_by_name("real" if fld.endswith("Seconds") else "bool"))
''')
    before('start, _ = branch(start, valid(pawn))', '''
_,start=branch(start,get("EndingRound3744"))''')
    before('after(begin_ready, call("KismetSystemLibrary", "K2_SetTimer",', '''
begin_ready=after(begin_ready,call("KismetSystemLibrary","K2_SetTimer",
    FunctionName="AttachRoundHealth3744",Time="0.25",bLooping="true",bMaxOncePerFrame="true"))''')
    before('end_restored_gc = after(end_retirement,', '''
end_retirement=store(end_retirement,"EndingRound3744","true")
end_retirement=after(end_retirement,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="AttachRoundHealth3744"))
end_retirement=after(end_retirement,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="WatchDeathFall3744"))
task,absent=branch(end_retirement,valid(get("HealthTask3744")))
stopped=after(task,call("/Script/GameplayAbilities.AbilityAsync","EndAction",self=get("HealthTask3744")))
end_retirement=join(stopped,absent)''')
    before('\nbuild_listener()\n', Path(__file__).with_name('health_listener.py').read_text(encoding='utf-8'))
    before('\nbuild_listener()\n', Path(__file__).with_name('death_view.py').read_text(encoding='utf-8'))
    before('g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"StopCourierListener")', '''
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"RecordPlayerDeath3744")
write_player_death()
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"SelectDeathExit3744")
select_death_exit()
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"RecordDeathView3744")
record_death_view()
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"WatchDeathFall3744")
watch_death_fall()
''')
    return source

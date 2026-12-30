"""Record a native world transition for an active local round."""

HEADER = "DND3745.Abandon.1"
SLOT = "DNDAbandon3745"
REASON = "level-transition"
PLAN_FIELDS = ("PlanMatch", "PlanGeneration", "PlanDigest")
BINDINGS = tuple((field, f"Abandon{field}3745") for field in PLAN_FIELDS)


def install(source):
    def before(anchor, block):
        nonlocal source
        if source.count(anchor) != 1:
            raise RuntimeError(f"Expected one abandonment graph anchor: {anchor}")
        source = source.replace(anchor, block + "\n" + anchor)

    before('    "RoundPawn3744": L.get_object_reference_type(u.Pawn),', f'''
    **{{key: L.get_basic_type_by_name("string") for key in {tuple(bound for _, bound in BINDINGS)!r}}},
    "AbandonStairAccepted3745": L.get_basic_type_by_name("bool"),''')
    before('L.add_function_graph(bp,"RecordPlayerDeath3744")', '''
L.add_function_graph(bp,"BindAbandonRound3745")
L.add_function_graph(bp,"RecordAbandon3745")''')
    before('    after(bound,call("KismetSystemLibrary","K2_ClearTimer",FunctionName="AttachRoundHealth3744"))', '''
    bound=after(bound,call(L.generated_class(bp).get_path_name(),"BindAbandonRound3745"))''')
    before('accepted = stair_path(accepted, "CryptStairHelperAccepted", helper)', '''
accepted=store(accepted,"AbandonStairAccepted3745","true")''')

    end = 'end_retirement = after((end, "then"), call("KismetSystemLibrary", "K2_ClearTimer", FunctionName="CheckFirstFloor"))'
    before(end, '''
# EEndPlayReason::LevelTransition is the stock byte value 1. The K2 schema
# permits an enum output to connect to a plain byte input.
abandon_transition,other_end=branch((end,"then"),value("KismetMathLibrary","EqualEqual_ByteByte",
    A=(end,"EndPlayReason"),B="1"))
abandon_checked=after(abandon_transition,call(L.generated_class(bp).get_path_name(),"RecordAbandon3745"))
end_cleanup=join(other_end,abandon_checked)''')
    source = source.replace(end, end.replace('(end, "then")', 'end_cleanup'))
    before('assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]', f'''
g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"BindAbandonRound3745")
abandon_bind,_=branch(entry(),value("Actor","HasAuthority"))
abandon_bind,_=branch(abandon_bind,value("Controller","IsLocalController",self=get("RoundController3744")))
# The health listener has already observed a possessed, living pawn. Save the
# plan identity now because the world may have retired the pawn by EndPlay.
for field,bound_field in {BINDINGS!r}:
    abandon_bind=store(abandon_bind,bound_field,get(field))

g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"RecordAbandon3745")
abandon_write,_=branch(entry(),get("PlanReady"))
for terminal in ("EndingRound3744","AbandonStairAccepted3745","CryptStairActivationPending","TreasureExitAccepted3745"):
    _,abandon_write=branch(abandon_write,get(terminal))
for field,bound_field in {BINDINGS!r}:
    _,abandon_write=branch(abandon_write,plan_eq(field,""))
    abandon_write,_=branch(abandon_write,plan_eq(field,get(bound_field)))

abandon_make=call("GameplayStatics","CreateSaveGameObject",SaveGameClass=record_class.get_path_name())
abandon_record=(abandon_make,"ReturnValue")
abandon_write,_=branch(after(abandon_write,abandon_make),valid(abandon_record))
abandon_events=g.add_get_member_variable_node("Events",record_class.get_path_name())
wire(abandon_events,"self",abandon_record)
for item in ({HEADER!r},*(get(field) for field in {PLAN_FIELDS!r}),{REASON!r}):
    abandon_write=after(abandon_write,call("KismetArrayLibrary","Array_Add",
        TargetArray=(abandon_events,"Events"),NewItem=item))
after(abandon_write,call("GameplayStatics","SaveGameToSlot",SaveGameObject=abandon_record,
    SlotName={SLOT!r},UserIndex="0"))
''')
    return source

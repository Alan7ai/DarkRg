"""Optional diagnostics for the pinned 3743 graph source used by 3744.

Call speed_probe.adapt(edits, span) after floor_adapter.adapt in room_adapter.
The existing Crypt observation trigger and SaveGame slot own the sample cadence
and persistence. No additional actor search or world timer is added.
"""


def adapt(edits, span):
    def insert_after(line, marker, source):
        original = span(line, line)
        assert marker in original, (line, original)
        assert not any(start <= line <= end for start, end in edits), line
        edits[line, line] = original + source + "\n"

    insert_after(506, '"CryptActorProbeCount":', '''    "PlayerMontageProbeCount": L.get_basic_type_by_name("int"),
    "MonsterMontageProbeCount": L.get_basic_type_by_name("int"),
    "MonsterMontageSampleWritten": L.get_basic_type_by_name("bool"),''')

    insert_after(4892, '"CryptActorSamplesChanged", "false"', '''
def observe_montage_speed(source, subject, character, mesh, animation, montage):
    counter = "PlayerMontageProbeCount" if subject == "player" else "MonsterMontageProbeCount"
    sampled, over_budget = branch(source, value("KismetMathLibrary", "Less_IntInt", A=get(counter), B="96"))
    sampled, no_montage = branch(sampled, valid(montage))
    sampled, no_animation = branch(sampled, valid(animation))
    row = subject
    for label, text in (
        ("actor", hallway_text("object", character)),
        ("montage", hallway_text("object", montage)),
        ("worldSeconds", hallway_text("real", now())),
        ("realSeconds", hallway_text("real", native_panel_time())),
        ("worldDilation", hallway_text("real", value("GameplayStatics", "GetGlobalTimeDilation"))),
        ("actorDilation", hallway_text("real", value("Actor", "GetActorTimeDilation", self=character))),
        ("meshRate", hallway_text("real", crypt_mesh_property(mesh, "GlobalAnimRateScale"))),
        ("montageRate", hallway_text("real", value("AnimInstance", "Montage_GetPlayRate", self=animation, Montage=montage))),
        ("effectiveRate", hallway_text("real", value("AnimInstance", "Montage_GetEffectivePlayRate", self=animation, Montage=montage))),
        ("position", hallway_text("real", value("AnimInstance", "Montage_GetPosition", self=animation, Montage=montage))),
    ):
        row = crypt_actor_field(row, label, text)
    sampled = floor1_record(sampled, "ActionMontage3744", row)
    sampled = store(sampled, counter, value("KismetMathLibrary", "Add_IntInt", A=get(counter), B="1"))
    sampled = store(sampled, "CryptActorSamplesChanged", "true")
    if subject == "monster":
        sampled = store(sampled, "MonsterMontageSampleWritten", "true")
    return join(sampled, over_budget, no_montage, no_animation)


probe = store(probe, "MonsterMontageSampleWritten", "false")
speed_player = value("GameplayStatics", "GetPlayerCharacter", PlayerIndex="0")
speed_local, speed_skip = branch(probe, equal(speed_player, get("Traveler")))
speed_mesh_node = g.add_get_member_variable_node("Mesh", "/Script/Engine.Character")
wire(speed_mesh_node, "self", speed_player)
speed_mesh = speed_mesh_node, "Mesh"
speed_local, speed_no_mesh = branch(speed_local, valid(speed_mesh))
speed_local = observe_montage_speed(
    speed_local, "player", speed_player, speed_mesh,
    value("SkeletalMeshComponent", "GetAnimInstance", self=speed_mesh),
    value("Character", "GetCurrentMontage", self=speed_player),
)
probe = join(speed_local, speed_skip, speed_no_mesh)
''')

    insert_after(4922, 'mesh_tick =', '''
speed_monster_skip, speed_monster = branch(body, get("MonsterMontageSampleWritten"))
speed_monster = observe_montage_speed(speed_monster, "monster", character, mesh, anim, montage)
body = join(speed_monster_skip, speed_monster)
''')

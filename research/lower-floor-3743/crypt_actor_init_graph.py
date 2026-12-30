g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ObserveCryptMonster")


def crypt_actor_field(line, label, text):
    prefix = value("KismetStringLibrary", "Concat_StrStr", A=line, B=" | " + label + "=")
    return value("KismetStringLibrary", "Concat_StrStr", A=prefix, B=text)


def crypt_class_name(cls):
    return value("KismetSystemLibrary", "GetClassDisplayName", Class=cls)


def crypt_actor_class(obj):
    return value("GameplayStatics", "GetObjectClass", Object=obj)


def crypt_actor_contains(field, key):
    return value("KismetArrayLibrary", "Array_Contains", TargetArray=get(field), ItemToFind=key)


def crypt_mesh_property(mesh, name):
    node = g.add_get_member_variable_node(name, "/Script/Engine.SkeletalMeshComponent")
    assert node, name
    wire(node, "self", mesh)
    return node, name


probe, _ = branch(entry(), valid(get("Record")))
probe, _ = branch(probe, valid(get("Traveler")))

def crypt_actor_probe_budget(source):
    room, crypt = branch(source, phase(14))
    room, _ = branch(room, value("KismetMathLibrary", "Less_IntInt",
                               A=get("CryptTransitActorProbeCount"), B="48"))
    crypt, _ = branch(crypt, value("KismetMathLibrary", "Less_IntInt",
                                  A=get("CryptActorProbeCount"), B="160"))
    return join(room, crypt)



probe, _ = branch(probe, value("KismetMathLibrary", "GreaterEqual_DoubleDouble",
                              A=now(), B=get("CryptActorProbeTime")))
probe = store(probe, "CryptActorProbeTime",
              value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="0.5"))
probe = store(probe, "CryptActorSamplesChanged", "false")
characters = call("GameplayStatics", "GetAllActorsOfClass", ActorClass="/Script/Engine.Character")
loop, body, actor = floor1_loop(after(probe, characters), (characters, "OutActors"))
body, _ = branch(body, valid(actor))
_, body = branch(body, equal(actor, get("Traveler")))
distance = value("Actor", "GetDistanceTo", self=actor, OtherActor=get("Traveler"))
body, _ = branch(body, value("KismetMathLibrary", "Less_DoubleDouble", A=distance, B="1650"))
level = value("Actor", "GetLevel", self=actor)
crypt_scope, room_scope = branch(body, phase(6))
native_level = value("KismetStringLibrary", "StartsWith",
    SourceString=hallway_text("object", level),
    InPrefix="/Game/DungeonCrawler/Maps/Dungeon/Modules/Crypt/")
persistent_level = equal(level, value("Actor", "GetLevel", self=get("Traveler")))
crypt_scope, _ = branch(crypt_scope, crypt_bool("BooleanOR", A=native_level, B=persistent_level))
room_scope, _ = branch(room_scope, phase(14))
room_scope, _ = branch(room_scope, valid(get("CryptTransitRoom")))
room_scope, _ = branch(room_scope, value("LevelStreaming", "IsLevelVisible", self=get("CryptTransitRoom")))
body = join(crypt_scope, room_scope)
character = actor
body = after(body, call(manager_class, "RestoreStreamedActorAnimation", Character=character))
mesh_node = g.add_get_member_variable_node("Mesh", "/Script/Engine.Character")
wire(mesh_node, "self", character)
mesh = mesh_node, "Mesh"
body, _ = branch(body, valid(mesh))
actor_path = hallway_text("object", actor)
anim = value("SkeletalMeshComponent", "GetAnimInstance", self=mesh)
montage = value("Character", "GetCurrentMontage", self=character)
asset = value("SkeletalMeshComponent", "GetSkeletalMeshAsset", self=mesh)
controller = value("Pawn", "GetController", self=character)
configured = crypt_mesh_property(mesh, "AnimClass")
mesh_tick = value("ActorComponent", "IsComponentTickEnabled", self=mesh)

signature = actor_path
for label, text in (
    ("class", crypt_class_name(crypt_actor_class(actor))),
    ("level", hallway_text("object", level)),
    ("owner", hallway_text("object", value("Actor", "GetOwner", self=actor))),
    ("mesh", hallway_text("object", asset)),
    ("configuredAnimClass", crypt_class_name(configured)),
    ("animClass", crypt_class_name(crypt_actor_class(anim))),
    ("montage", hallway_text("object", montage)),
    ("controllerClass", crypt_class_name(crypt_actor_class(controller))),
    ("actorTick", hallway_text("bool", value("Actor", "IsActorTickEnabled", self=actor))),
    ("meshTick", hallway_text("bool", mesh_tick)),
):
    signature = crypt_actor_field(signature, label, text)

within_budget = crypt_actor_probe_budget(body)
_, fresh = branch(within_budget, crypt_actor_contains("SeenMonsterAnimations", signature))
fresh = append(fresh, "SeenMonsterAnimations", signature)
sample = crypt_actor_field(signature, "time", hallway_text("real", now()))
sample = crypt_actor_field(sample, "location", hallway_text("vector", position(actor)))
fresh = store(floor1_record(fresh, "CryptMonsterAppearance", sample), "CryptActorSamplesChanged", "true")
room, crypt = branch(fresh, phase(14))
for source, field in ((room, "CryptTransitActorProbeCount"), (crypt, "CryptActorProbeCount")):
    store(source, field, value("KismetMathLibrary", "Add_IntInt", A=get(field), B="1"))

changed, _ = branch((loop, "Completed"), get("CryptActorSamplesChanged"))
floor1_save(changed)







def crypt_soft_class_name(cls):
    path = value("KismetSystemLibrary", "GetSoftClassPath", Class=cls)
    return call("KismetSystemLibrary", "BreakSoftClassPath", InSoftClassPath=path), "PathString"


def crypt_animation_data(items):
    return value("KismetStringLibrary", "ParseIntoArray", SourceString=";".join(items), Delimiter=";")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RestoreStreamedActorAnimation")
character = entry()[0], "Character"
actor_path = hallway_text("object", character)
source, _ = branch(entry(), value("Actor", "HasAuthority", self=character))
_, source = branch(source, crypt_actor_contains("CryptActorAnimationAttempts", actor_path))
# Only modify actors belonging to the proper native layer. Nearby actors with
# another outer remain visible in the observation above.
room, crypt = branch(source, phase(14))
crypt, _ = branch(crypt, value("KismetStringLibrary", "StartsWith",
    SourceString=hallway_text("object", value("Actor", "GetLevel", self=character)),
    InPrefix="/Game/DungeonCrawler/Maps/Dungeon/Modules/Crypt/"))
room, _ = branch(room, equal(value("Actor", "GetLevel", self=character),
                      value("LevelStreaming", "GetLoadedLevel", self=get("CryptTransitRoom"))))
source = join(room, crypt)
mesh_node = g.add_get_member_variable_node("Mesh", "/Script/Engine.Character")
wire(mesh_node, "self", character)
mesh = mesh_node, "Mesh"
source, _ = branch(source, valid(mesh))
source, _ = branch(source, value("ActorComponent", "IsComponentTickEnabled", self=mesh))
source, _ = branch(source, crypt_mesh_property(mesh, "bEnableAnimation"))
mode = value("SkeletalMeshComponent", "GetAnimationMode", self=mesh)
source, _ = branch(source, value("KismetMathLibrary", "EqualEqual_ByteByte", A=mode, B="0"))
anim = value("SkeletalMeshComponent", "GetAnimInstance", self=mesh)
source, _ = branch(source, valid(anim))
_, source = branch(source, valid(value("Character", "GetCurrentMontage", self=character)))

live = crypt_soft_class_name(crypt_actor_class(anim))
configured = crypt_soft_class_name(crypt_mesh_property(mesh, "AnimClass"))
source, _ = branch(source, value("KismetStringLibrary", "EqualEqual_StrStr", A=live, B=configured))
cached, prepare = branch(source, crypt_bool("Greater_IntInt", A=floor1_count("CryptNativeRoleMesh"), B="0"))
for field, strings in (
    ("CryptNativeAnimations", sorted({row["anim"] for row in crypt_actor_defaults.values()})),
    ("CryptNativeMeshPairs", sorted({row["anim"] + " | mesh=" + row["mesh"] for row in crypt_actor_defaults.values()})),
    ("CryptNativeRoleMesh", [cls + " | mesh=" + row["mesh"] for cls, row in crypt_actor_defaults.items()]),
    ("CryptNativeRoleAnimation", [row["anim"] for row in crypt_actor_defaults.values()]),
):
    prepare = store(prepare, field, crypt_animation_data(strings))
source = join(cached, prepare)
source, _ = branch(source, value("KismetArrayLibrary", "Array_Contains",
                                TargetArray=get("CryptNativeAnimations"), ItemToFind=live))

asset = value("SkeletalMeshComponent", "GetSkeletalMeshAsset", self=mesh)
mesh_path = hallway_text("object", asset)
# A shared mesh can legitimately use several animation blueprints, including
# wake-up or grade variants. Leave the known pair alone.
pair = crypt_actor_field(live, "mesh", mesh_path)
_, source = branch(source, value("KismetArrayLibrary", "Array_Contains",
                                TargetArray=get("CryptNativeMeshPairs"), ItemToFind=pair))
actor_class = crypt_soft_class_name(crypt_actor_class(character))
key = crypt_actor_field(actor_class, "mesh", mesh_path)
index = value("KismetArrayLibrary", "Array_Find", TargetArray=get("CryptNativeRoleMesh"), ItemToFind=key)
source, _ = branch(source, value("KismetMathLibrary", "GreaterEqual_IntInt", A=index, B="0"))
expected = call("KismetArrayLibrary", "Array_Get", TargetArray=get("CryptNativeRoleAnimation"), Index=index), "Item"
_, source = branch(source, value("KismetStringLibrary", "EqualEqual_StrStr", A=live, B=expected))

source = append(source, "CryptActorAnimationAttempts", actor_path)
change = call("KismetSystemLibrary", "LoadClassAsset_Blocking",
              AssetClass=value("KismetSystemLibrary", "Conv_SoftClassPathToSoftClassRef",
                               SoftClassPath=value("KismetSystemLibrary", "MakeSoftClassPath", PathString=expected)))
loaded, _ = branch(after(source, change), value("KismetSystemLibrary", "IsValidClass", Class=(change, "ReturnValue")))
# Snapshot before mutating the mesh, as pure animation lookups would otherwise
# report the new class on both sides of the event.
detail = crypt_actor_field(actor_path, "previousAnimClass", live)
detail = crypt_actor_field(detail, "expectedAnimClass", expected)
loaded = floor1_record(loaded, "CryptActorAnimationRepairRequested", detail)
changed = after(loaded, call("SkeletalMeshComponent", "SetAnimInstanceClass", self=mesh,
                            NewClass=(change, "ReturnValue")))
actual = crypt_soft_class_name(crypt_actor_class(anim))
detail = crypt_actor_field(actor_path, "actualAnimClass", actual)
changed = floor1_record(changed, "CryptActorAnimationAfterRepair", detail)
store(changed, "CryptActorSamplesChanged", "true")


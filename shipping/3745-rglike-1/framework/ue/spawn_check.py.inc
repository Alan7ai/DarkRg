def spawn_guard_shield_attack(character):
    montage = value("Character", "GetCurrentMontage", self=character)
    return value("KismetStringLibrary", "StartsWith",
        SourceString=value("KismetSystemLibrary", "GetPathName", Object=montage),
        InPrefix="/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonGuardman/Animations/AM_Shield_Attack")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CheckSpawnGuardShield3745")
guard = entry()[0], "Subject"
check = store(entry(), "SpawnGuardShieldReady3745", "false")
check, _ = branch(check, get("PlanReady"))
_, check = branch(check, get("EndingRound3744"))
check, _ = branch(check, valid(guard))
check, _ = branch(check, value("Actor", "HasAuthority", self=guard))
check, _ = branch(check, value("KismetStringLibrary", "StartsWith",
    SourceString=crypt_soft_class_name(crypt_actor_class(guard)),
    InPrefix="/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonGuardman/"))
ability_component = value("/Script/GameplayAbilities.AbilitySystemBlueprintLibrary",
    "GetAbilitySystemComponent", Actor=guard)
with_ability, no_ability = branch(check, valid(ability_component))
death_tag = value("/Script/GameplayAbilities.AbilitySystemComponent", "GetGameplayTagCount",
    self=ability_component, GameplayTag='(TagName="Mode.Death")')
_, live = branch(with_ability, value("KismetMathLibrary", "Greater_IntInt", A=death_tag, B="0"))
check = join(live, no_ability)
_, check = branch(check, value("KismetStringLibrary", "IsEmpty", InString=get("PlanMatch")))
matching, new_match = branch(check, value("KismetStringLibrary", "EqualEqual_StrStr",
    A=get("IdentityMatch3744"), B=get("PlanMatch")))
ready, missing = branch(matching, valid(get("IdentityRecord3744")))
record = call("GameplayStatics", "CreateSaveGameObject", SaveGameClass=record_class.get_path_name())
created = store(after(join(new_match, missing), record), "IdentityRecord3744", (record, "ReturnValue"))
created, _ = branch(created, valid(get("IdentityRecord3744")))
created = store(created, "IdentityMatch3744", get("PlanMatch"))
for history in ("IdentitySeen3744", "GearSeen3744", "GearDisplaySeen3744", "GearAttempted3744", "RuinsContacts3745"):
    created = after(created, call("KismetArrayLibrary", "Array_Clear", TargetArray=get(history)))
created = store(created, "IdentityScanKey3744", "")

check = reset_ref(join(ready, created), "SpawnGuardShieldItem3745")
check = store(check, "SpawnGuardShieldCount3745", "0")
# A controller handoff can precede the movement component's ownership update.
# Cast the registered pawn itself so an already mounted shield is visible now.
check, character = crypt_cast_widget(check, guard, u.Character.static_class())
mesh_node = g.add_get_member_variable_node("Mesh", "/Script/Engine.Character")
wire(mesh_node, "self", character)
guard_mesh = mesh_node, "Mesh"
check, _ = branch(check, valid(guard_mesh))
check, _ = branch(check, value("SceneComponent", "DoesSocketExist", self=guard_mesh, InSocketName="shield_l"))

def spawn_guard_attached(flow):
    attached = call("Actor", "GetAttachedActors", self=guard, bRecursivelyIncludeAttachedActors="false")
    pieces = foreach(flow, (attached, "OutActors"))
    piece = pieces, "Array Element"
    on_socket, _ = branch((pieces, "LoopBody"), valid(piece))
    on_socket, _ = branch(on_socket, value("KismetStringLibrary", "EqualEqual_StrStr", A=gear_socket(piece), B="shield_l"))
    on_socket = store(on_socket, "SpawnGuardShieldCount3745", value("KismetMathLibrary", "Add_IntInt",
        A=get("SpawnGuardShieldCount3745"), B="1"))
    store(on_socket, "SpawnGuardShieldItem3745", piece)
    return pieces, "Completed"


empty, occupied = branch(spawn_guard_attached(check), value("KismetMathLibrary", "EqualEqual_IntInt",
    A=get("SpawnGuardShieldCount3745"), B="0"))
# A live idle guard need not take a step or perform a shield attack first.
# Leave dormant bodies and unrelated animation montages to the native game.
def spawn_guard_renderable(flow):
    _, flow = branch(flow, external_hidden(guard))
    flow, _ = branch(flow, value("SceneComponent", "IsVisible", self=guard_mesh))
    hidden = g.add_get_member_variable_node("bHiddenInGame", "/Script/Engine.SceneComponent")
    wire(hidden, "self", guard_mesh)
    _, flow = branch(flow, (hidden, "bHiddenInGame"))
    animation, idle = branch(flow, valid(value("Character", "GetCurrentMontage", self=character)))
    attacking, _ = branch(animation, spawn_guard_shield_attack(character))
    return join(attacking, idle)

empty = spawn_guard_renderable(empty)
restored = after(empty, call(manager_class, "CheckOwnedGear3744", Subject=character, SpawnWindow="true"))
# The original attachment operation runs synchronously. Re-read the actual
# socket instead of waiting for the first retry or assuming it succeeded.
occupied = join(occupied, spawn_guard_attached(restored))
mounted, _ = branch(occupied, value("KismetMathLibrary", "EqualEqual_IntInt", A=get("SpawnGuardShieldCount3745"), B="1"))
item = get("SpawnGuardShieldItem3745")
mounted, _ = branch(mounted, valid(item))
mounted, _ = branch(mounted, equal(value("Actor", "GetOwner", self=item), character))
mounted, _ = branch(mounted, equal(value("Actor", "GetAttachParentActor", self=item), character))
mounted, _ = branch(mounted, value("KismetStringLibrary", "EqualEqual_StrStr",
    A=crypt_soft_class_name(crypt_actor_class(item)), B=gear_path))
root = value("Actor", "K2_GetRootComponent", self=item)
mounted, _ = branch(mounted, valid(root))
mounted, _ = branch(mounted, equal(value("SceneComponent", "GetAttachParent", self=root), guard_mesh))
shield_mesh = value("Actor", "GetComponentByClass", self=item, ComponentClass="/Script/Engine.SkeletalMeshComponent")
mounted, _ = branch(mounted, valid(shield_mesh))
mounted, _ = branch(mounted, valid(value("SkeletalMeshComponent", "GetSkeletalMeshAsset", self=shield_mesh)))
mounted = after(mounted, call(manager_class, "InspectEquippedGear3744", Subject=character, Item=item))
mounted = spawn_guard_renderable(mounted)
mounted, _ = branch(mounted, value("Actor", "HasAuthority", self=item))
mounted, _ = branch(mounted, gear_flag(shield_mesh, "bRenderInMainPass"))
_, mounted = branch(mounted, gear_flag(shield_mesh, "bOnlyOwnerSee"))
_, mounted = branch(mounted, value("SceneComponent", "IsSimulatingPhysics", self=shield_mesh))
actor_off, mounted = branch(mounted, external_hidden(item))
actor_off = after(actor_off, call(manager_class, "RevealEquippedGear3744",
    Subject=character, Item=item, ActiveUse="true", VisibleBody="true", VisibleMesh="true"))
_, mounted = branch(join(actor_off, mounted), external_hidden(item))
mesh_hidden = g.add_get_member_variable_node("bHiddenInGame", "/Script/Engine.SceneComponent")
wire(mesh_hidden, "self", shield_mesh)
hidden, shown = branch(mounted, (mesh_hidden, "bHiddenInGame"))
shown = join(shown, after(hidden, call("SceneComponent", "SetHiddenInGame", self=shield_mesh,
    NewHidden="false", bPropagateToChildren="false")))
visible, invisible = branch(shown, value("SceneComponent", "IsVisible", self=shield_mesh))
invisible = after(invisible, call("SceneComponent", "SetVisibility", self=shield_mesh,
    bNewVisibility="true", bPropagateToChildren="false"))
ready, _ = branch(join(visible, invisible), value("SceneComponent", "IsVisible", self=shield_mesh))
_, ready = branch(ready, (mesh_hidden, "bHiddenInGame"))
store(ready, "SpawnGuardShieldReady3745", "true")

# Appended to the local observer by actor_observer.py. Keep actor registration
# independent of the item being inspected. No equipment actor is manufactured.
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ObserveNearbyGear3744")


def gear_hidden(component):
    prop = g.add_get_member_variable_node("bHiddenInGame","/Script/Engine.SceneComponent")
    wire(prop,"self",component)
    return hallway_text("bool",(prop,"bHiddenInGame"))


def gear_snapshot(flow, subject, kind, fields, extra=()):
    # One row per change, bounded independently from the dummy-actor audit.
    history = "GearDisplaySeen3744" if kind == "display" else "GearSeen3744"
    subject_path = hallway_text("object",subject)
    key = crypt_actor_field(subject_path,"state",kind)
    for name,data in fields:
        key = crypt_actor_field(key,name,data)
    length = value("KismetArrayLibrary","Array_Length",TargetArray=get(history))
    cap = "128" if kind == "display" else "320"
    flow,over_limit = branch(flow,value("KismetMathLibrary","Less_IntInt",A=length,B=cap))
    duplicate,flow = branch(flow,value("KismetArrayLibrary","Array_Contains",
        TargetArray=get(history),ItemToFind=key))
    flow = append(flow,history,key)
    written = identity_record(flow,"ActorEquipment3744",identity_common() + (
        ("actor",subject_path),("class",identity_class_name(subject)),("state",kind),
        ("location",hallway_text("vector",position(subject))),
        ("controllerClass",identity_class_name(value("Pawn","GetController",self=subject))),
        ("montage",hallway_text("object",value("Character","GetCurrentMontage",self=subject))),
    ) + fields + extra)
    return join(over_limit,duplicate,written)


def gear_socket(actor):
    return value("KismetStringLibrary","Conv_NameToString",
                 InName=value("Actor","GetAttachParentSocketName",self=actor))


nearby,_ = branch(entry(),value("KismetMathLibrary","BooleanOR",A=phase(0),B=phase(6)))
nearby,_ = branch(nearby,valid(get("IdentityRecord3744")))
player = value("GameplayStatics","GetPlayerPawn",PlayerIndex="0")
nearby,_ = branch(nearby,valid(player))
characters = call("GameplayStatics","GetAllActorsOfClass",ActorClass="/Script/Engine.Character")
people = foreach(after(nearby,characters),(characters,"OutActors"))
subject = people,"Array Element"
body,_ = branch((people,"LoopBody"),valid(subject))
_,body = branch(body,equal(subject,player))
body,_ = branch(body,value("KismetMathLibrary","LessEqual_DoubleDouble",
    A=value("Actor","GetDistanceTo",self=subject,OtherActor=player),B="1600"))
body,_ = branch(body,value("Actor","HasAuthority",self=subject))
mesh_node = g.add_get_member_variable_node("Mesh","/Script/Engine.Character")
wire(mesh_node,"self",subject)
mesh = mesh_node,"Mesh"
body,_ = branch(body,valid(mesh))
left = value("SceneComponent","DoesSocketExist",self=mesh,InSocketName="shield_l")
body = store(body,"GearHasShield3744","false")
children = call("Actor","GetAttachedActors",self=subject,bRecursivelyIncludeAttachedActors="false")
attached = children,"OutActors"
items = foreach(body,attached)
item = items,"Array Element"
child,_ = branch((items,"LoopBody"),valid(item))
sock = gear_socket(item)
shield,other = branch(child,value("KismetStringLibrary","EqualEqual_StrStr",A=sock,B="shield_l"))
shield = store(shield,"GearHasShield3744","true")
shield = after(shield,call(manager_class,"InspectEquippedGear3744",Subject=subject,Item=item))
child = join(shield,other)
cm = value("Actor","GetComponentByClass",self=item,ComponentClass="/Script/Engine.MeshComponent")
child,_ = branch(child,valid(cm))
gear_snapshot(child,subject,"attached",(
    ("item",hallway_text("object",item)),("socket",sock),
    ("ownerMatches",hallway_text("bool",equal(value("Actor","GetOwner",self=item),subject))),
    ("hidden",gear_hidden(cm)),
    ("rendered",hallway_text("bool",value("Actor","WasRecentlyRendered",self=item,Tolerance="0.5"))),
    ("visible",hallway_text("bool",value("SceneComponent","IsVisible",self=cm))),
))
summarized = gear_snapshot((items,"Completed"),subject,"summary",(
    ("attachedCount",identity_int(value("KismetArrayLibrary","Array_Length",TargetArray=attached))),
    ("hasSocket",hallway_text("bool",left)),("occupied",hallway_text("bool",get("GearHasShield3744"))),
    ("hidden",gear_hidden(mesh)),
))
# The per-subject check uses the already running character sample in Crypt as
# well. It is cheap on other actors and cannot bind by nearest distance.
inspect,_ = branch(summarized,left)
_,inspect = branch(inspect,get("GearHasShield3744"))
after(inspect,call(manager_class,"CheckOwnedGear3744",Subject=subject))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"CheckOwnedGear3744")
subject = entry()[0],"Subject"
inspect,_ = branch(entry(),valid(subject))
inspect,_ = branch(inspect,valid(get("IdentityRecord3744")))
inspect,_ = branch(inspect,value("Actor","HasAuthority",self=subject))
inspect,_ = branch(inspect,value("KismetMathLibrary","BooleanOR",A=phase(0),B=phase(6)))
mesh_node = g.add_get_member_variable_node("Mesh","/Script/Engine.Character")
wire(mesh_node,"self",subject)
mesh = mesh_node,"Mesh"
inspect,_ = branch(inspect,valid(mesh))
inspect,_ = branch(inspect,value("SceneComponent","DoesSocketExist",self=mesh,InSocketName="shield_l"))
inspect,_ = branch(inspect,value("KismetStringLibrary","StartsWith",
    SourceString=crypt_soft_class_name(crypt_actor_class(subject)),
    InPrefix="/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonGuardman/"))
# Resolve this equipment family only upon observing a compatible pawn.
known,resolve = branch(inspect,value("KismetSystemLibrary","IsValidClass",Class=get("GearShieldClass3744")))
gear_path = "/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonGuardman/BP_SkeletonGuardmanShield.BP_SkeletonGuardmanShield_C"
soft = value("KismetSystemLibrary","Conv_SoftClassPathToSoftClassRef",SoftClassPath=value(
    "KismetSystemLibrary","MakeSoftClassPath",PathString=gear_path))
load = call("KismetSystemLibrary","LoadClassAsset_Blocking",AssetClass=soft)
loaded,missing = branch(after(resolve,load),value("KismetSystemLibrary","IsValidClass",Class=(load,"ReturnValue")))
gear_snapshot(missing,subject,"class-unavailable",())
loaded = after(loaded,call("KismetSystemLibrary","SetClassPropertyByName",
    Object=current_manager(),PropertyName="GearShieldClass3744",Value=(load,"ReturnValue")))
inspect = store(join(loaded,known),"GearShieldCount3744","0")
inspect = reset_ref(inspect,"GearDetached3744")
all_shields = call("GameplayStatics","GetAllActorsOfClass",ActorClass=get("GearShieldClass3744"))
checking = foreach(after(inspect,all_shields),(all_shields,"OutActors"))
item = checking,"Array Element"
owned,_ = branch((checking,"LoopBody"),valid(item))
owned,_ = branch(owned,equal(value("Actor","GetOwner",self=item),subject))
owned = store(owned,"GearShieldCount3744",value("KismetMathLibrary","Add_IntInt",A=get("GearShieldCount3744"),B="1"))
parent = value("Actor","GetAttachParentActor",self=item)
mounted,detached = branch(owned,valid(parent))
after(mounted,call(manager_class,"InspectEquippedGear3744",Subject=subject,Item=item))
store(detached,"GearDetached3744",item)
checked = checking,"Completed"
item = get("GearDetached3744")
checked = gear_snapshot(checked,subject,"ownership",(
    ("ownedCount",identity_int(get("GearShieldCount3744"))),
    ("detached",hallway_text("object",item)),
))
# Reproduce only the final, original attachment operation (3393). No new
# shield, forced visibility, inventory change or actor reinitialization.
# A positive shield attack excludes dormant, dying and ordinary sword users.
one,ambiguous = branch(checked,value("KismetMathLibrary","EqualEqual_IntInt",A=get("GearShieldCount3744"),B="1"))
one,missing = branch(one,valid(item))
one = after(one,call(manager_class,"TryRestoreOwnedGear3744",Subject=subject,Item=item))
reset_ref(join(one,missing,ambiguous),"GearDetached3744")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"TryRestoreOwnedGear3744")
item = entry()[0],"Item"
subject = entry()[0],"Subject"
repair,_ = branch(entry(),valid(item))
repair,_ = branch(repair,valid(subject))
mesh_node = g.add_get_member_variable_node("Mesh","/Script/Engine.Character")
wire(mesh_node,"self",subject)
mesh = mesh_node,"Mesh"
repair,_ = branch(repair,valid(mesh))
repair,_ = branch(repair,value("SceneComponent","DoesSocketExist",self=mesh,InSocketName="shield_l"))
repair = store(repair,"GearHasShield3744","false")
others = call("Actor","GetAttachedActors",self=subject,bRecursivelyIncludeAttachedActors="false")
other_items = foreach(repair,(others,"OutActors"))
other = other_items,"Array Element"
on_socket,_ = branch((other_items,"LoopBody"),valid(other))
on_socket,_ = branch(on_socket,value("KismetStringLibrary","EqualEqual_StrStr",A=gear_socket(other),B="shield_l"))
store(on_socket,"GearHasShield3744","true")
_,repair = branch((other_items,"Completed"),get("GearHasShield3744"))
repair,_ = branch(repair,equal(value("Actor","GetOwner",self=item),subject))
_,repair = branch(repair,valid(value("Actor","GetAttachParentActor",self=item)))
repair,_ = branch(repair,value("Actor","HasAuthority",self=item))
montage = value("Character","GetCurrentMontage",self=subject)
repair,_ = branch(repair,valid(montage))
repair,_ = branch(repair,value("KismetStringLibrary","StartsWith",
    SourceString=value("KismetSystemLibrary","GetPathName",Object=montage),
    InPrefix="/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonGuardman/Animations/AM_Shield_Attack"))
root_item = value("Actor","K2_GetRootComponent",self=item)
repair,_ = branch(repair,valid(root_item))
_,repair = branch(repair,value("SceneComponent","IsSimulatingPhysics",self=root_item))
attempt = hallway_text("object",item)
_,repair = branch(repair,value("KismetArrayLibrary","Array_Contains",TargetArray=get("GearAttempted3744"),ItemToFind=attempt))
repair = append(repair,"GearAttempted3744",attempt)
attach = call("Actor","K2_AttachToComponent",self=item,Parent=mesh,SocketName="shield_l",
    LocationRule="SnapToTarget",RotationRule="SnapToTarget",ScaleRule="SnapToTarget",bWeldSimulatedBodies="true")
gear_snapshot(after(repair,attach),subject,"attach-result",(
    ("item",attempt),("success",hallway_text("bool",(attach,"ReturnValue"))),("socket",gear_socket(item)),
))


def external_hidden(actor):
    # Spawning a variable node without the context pin reads the manager's
    # inherited flag. Autowire it from the actual actor and check the target.
    context=pin(*actor,output=True)
    node=g.create_node_from_name("Variables|Rendering|GetActorHiddenInGame",u.Vector2D(),[context])
    assert node and len(pin(node,"self").list_connected_pins())==1
    return node,"bHidden"


def gear_flag(component,field):
    prop=g.add_get_member_variable_node(field,"/Script/Engine.PrimitiveComponent")
    wire(prop,"self",component)
    return prop,field


def recently_drawn(component):
    return value("PrimitiveComponent","WasRecentlyRendered",self=component,Tolerance="0.5")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"InspectEquippedGear3744")
subject,item=(entry()[0],"Subject"),(entry()[0],"Item")
inspect,_=branch(entry(),valid(subject))
inspect,_=branch(inspect,valid(item))
inspect,_=branch(inspect,valid(get("IdentityRecord3744")))
inspect,_=branch(inspect,equal(value("Actor","GetAttachParentActor",self=item),subject))
inspect,_=branch(inspect,equal(value("Actor","GetOwner",self=item),subject))
inspect,_=branch(inspect,value("KismetStringLibrary","EqualEqual_StrStr",A=gear_socket(item),B="shield_l"))
mesh_node=g.add_get_member_variable_node("Mesh","/Script/Engine.Character")
wire(mesh_node,"self",subject)
body_mesh=mesh_node,"Mesh"
gear_mesh=value("Actor","GetComponentByClass",self=item,ComponentClass="/Script/Engine.SkeletalMeshComponent")
root=value("Actor","K2_GetRootComponent",self=item)
for component in (body_mesh,gear_mesh,root):
    inspect,_=branch(inspect,valid(component))
on_mesh=equal(value("SceneComponent","GetAttachParent",self=root),body_mesh)
actor_hidden=external_hidden(item)
body_hidden=external_hidden(subject)
visible=value("SceneComponent","IsVisible",self=gear_mesh)
body_visible=value("SceneComponent","IsVisible",self=body_mesh)
asset=value("SkeletalMeshComponent","GetSkeletalMeshAsset",self=gear_mesh)
use_montage=value("Character","GetCurrentMontage",self=subject)
shield_attack=value("KismetStringLibrary","StartsWith",SourceString=hallway_text("object",use_montage),
    InPrefix="/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonGuardman/Animations/AM_Shield_Attack")
moving=value("KismetMathLibrary","Greater_DoubleDouble",
    A=value("KismetMathLibrary","VSizeXY",A=value("Actor","GetVelocity",self=subject)),B="25")
locomotion=value("KismetMathLibrary","BooleanAND",A=moving,B=value("KismetMathLibrary","Not_PreBool",A=valid(use_montage)))
active_use=value("KismetMathLibrary","BooleanOR",A=shield_attack,B=locomotion)
visible_body=value("KismetMathLibrary","BooleanAND",A=body_visible,B=recently_drawn(body_mesh))
in_main_pass=gear_flag(gear_mesh,"bRenderInMainPass")
only_owner=gear_flag(gear_mesh,"bOnlyOwnerSee")
owner_no_see=gear_flag(gear_mesh,"bOwnerNoSee")


def record_display(flow):
    # Differentiate the actor's visibility switch from the mesh's switch.
    # Keep positions out of the deduplication key to avoid recording every step.
    return gear_snapshot(flow,subject,"display",(
        ("item",hallway_text("object",item)),("asset",hallway_text("object",asset)),
        ("actorHidden",hallway_text("bool",actor_hidden)),("bodyHidden",hallway_text("bool",body_hidden)),
        ("bodyDrawn",hallway_text("bool",recently_drawn(body_mesh))),
        ("meshDrawn",hallway_text("bool",recently_drawn(gear_mesh))),
        ("meshVisible",hallway_text("bool",visible)),("onBodyMesh",hallway_text("bool",on_mesh)),
        ("mainPass",hallway_text("bool",in_main_pass)),("onlyOwner",hallway_text("bool",only_owner)),
        ("ownerNoSee",hallway_text("bool",owner_no_see)),("activeUse",hallway_text("bool",active_use)),
    ),(
        ("scale",hallway_text("vector",value("SceneComponent","K2_GetComponentScale",self=gear_mesh))),
        ("socketPos",hallway_text("vector",value("SceneComponent","GetSocketLocation",self=body_mesh,InSocketName="shield_l"))),
        ("itemPos",hallway_text("vector",position(item))),
        ("meshPos",hallway_text("vector",value("SceneComponent","K2_GetComponentLocation",self=gear_mesh))),
    ))


inspect=record_display(inspect)
# Keep a comparison with other shield bearers without changing their gear.
inspect,_=branch(inspect,actor_hidden)
inspect,_=branch(inspect,on_mesh)
inspect,_=branch(inspect,valid(asset))
inspect,_=branch(inspect,in_main_pass)
_,inspect=branch(inspect,only_owner)
inspect,_=branch(inspect,value("KismetStringLibrary","EqualEqual_StrStr",
    A=crypt_soft_class_name(crypt_actor_class(item)),B=gear_path))
inspect=after(inspect,call(manager_class,"RevealEquippedGear3744",Subject=subject,Item=item,
    ActiveUse=active_use,VisibleBody=visible_body,VisibleMesh=visible))
_,revealed=branch(inspect,actor_hidden)
record_display(revealed)

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"RevealEquippedGear3744")
subject,item=(entry()[0],"Subject"),(entry()[0],"Item")
reveal=entry()
for condition in ("ActiveUse","VisibleBody","VisibleMesh"):
    reveal,_=branch(reveal,(entry()[0],condition))
for actor in (subject,item):
    reveal,_=branch(reveal,valid(actor))
    reveal,_=branch(reveal,value("Actor","HasAuthority",self=actor))
reveal,_=branch(reveal,equal(value("Actor","GetOwner",self=item),subject))
reveal,_=branch(reveal,equal(value("Actor","GetAttachParentActor",self=item),subject))
reveal,_=branch(reveal,value("KismetStringLibrary","EqualEqual_StrStr",A=gear_socket(item),B="shield_l"))
_,reveal=branch(reveal,external_hidden(subject))
reveal,_=branch(reveal,external_hidden(item))
after(reveal,call("Actor","SetActorHiddenInGame",self=item,bNewHidden="false"))

# Trigger the same guarded visibility correction from the one-second active
# controller pass. The five-second identity audit must not be the first time
# a newly moving, visible guard gets a chance to display its existing shield.
# No world scan, class load, reattachment or spawning in this path.
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"RefreshActiveGear3745")
pawn = entry()[0],"Subject"
refresh,_ = branch(entry(),valid(pawn))
refresh,_ = branch(refresh,valid(get("IdentityRecord3744")))
refresh,_ = branch(refresh,value("KismetStringLibrary","StartsWith",
    SourceString=crypt_soft_class_name(crypt_actor_class(pawn)),
    InPrefix="/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonGuardman/"))
movement = value("Actor","GetComponentByClass",self=pawn,ComponentClass="/Script/Engine.CharacterMovementComponent")
refresh,_ = branch(refresh,valid(movement))
owner = value("CharacterMovementComponent","GetCharacterOwner",self=movement)
refresh,_ = branch(refresh,valid(owner))
refresh,_ = branch(refresh,equal(pawn,owner))
attached = call("Actor","GetAttachedActors",self=owner,bRecursivelyIncludeAttachedActors="false")
pieces = foreach(refresh,(attached,"OutActors"))
piece = pieces,"Array Element"
inspect,_ = branch((pieces,"LoopBody"),valid(piece))
inspect,_ = branch(inspect,external_hidden(piece))
inspect,_ = branch(inspect,value("KismetStringLibrary","EqualEqual_StrStr",A=gear_socket(piece),B="shield_l"))
after(inspect,call(manager_class,"InspectEquippedGear3744",Subject=owner,Item=piece))

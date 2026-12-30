# Inserted in OpenCryptDoorway after both streamed A levels are visible.
def crypt_note_seam(edge, label, number):
    active, _ = branch(edge, valid(get("Record")))
    number_text = value("KismetStringLibrary", "Conv_IntToString", InInt=number)
    label_text = value("KismetStringLibrary", "Concat_StrStr", A=number_text,
                       B=value("KismetStringLibrary", "Concat_StrStr", A=" ",
                               B=value("KismetStringLibrary", "Conv_VectorToString", InVec=where)))
    return floor1_record(active, label, label_text)


seen, pending_first = branch(pending, read_item("CryptOpenDoorways", idx))
first_package = value("KismetSystemLibrary", "GetPathName", Object=first_level)
second_package = value("KismetSystemLibrary", "GetPathName", Object=second_level)
same_levels = crypt_bool("BooleanAND",
    A=value("KismetStringLibrary", "EqualEqual_StrStr", A=first_package, B=read_item("CryptDoorLevels", idx)),
    B=value("KismetStringLibrary", "EqualEqual_StrStr", A=second_package, B=read_item("CryptDoorPeers", idx)))
stable, reloaded = branch(seen, same_levels)
keeper = read_item("CryptDoorKeepers", idx)
# The interactable native door is a different actor from its connector. A
# replaced A level or missing connector must go through pairing again.
stable, missing_keeper = branch(stable, valid(keeper))
pending = join(pending_first, reloaded, missing_keeper)
stable, _ = branch(stable, crypt_near(position(get("Traveler")), where, 1250))
neighbors_at_seam = foreach(stable, get("CryptConnectors"))
neighbor = neighbors_at_seam, "Array Element"
extra, _ = branch((neighbors_at_seam, "LoopBody"), valid(neighbor))
_, extra = branch(extra, equal(keeper, neighbor))
extra, _ = branch(extra, crypt_near(position(neighbor), where, 70))
extra, _ = branch(extra, crypt_bool("BooleanOR", A=equal(crypt_current_level(neighbor), first_level),
                                    B=equal(crypt_current_level(neighbor), second_level)))
extra = after(extra, call("Actor", "K2_DestroyActor", self=neighbor))
crypt_note_seam(extra, "CryptDoorLateDuplicate", idx)

# The stock connector can apply its initial closed-wall presentation after the
# streaming pair pass. Only reapply when that very connector has a visible,
# colliding wall mesh. An ordinary closed wooden door remains interactive.
keeper_meshes = value("Actor", "K2_GetComponentsByClass", self=keeper,
                      ComponentClass="/Script/Engine.StaticMeshComponent")
mesh_loop = g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoopWithBreak")
wire(mesh_loop, "Array", keeper_meshes)
after((neighbors_at_seam, "Completed"), mesh_loop, "Exec")
wall = mesh_loop, "Array Element"
inspect_mesh = mesh_loop, "LoopBody"
wall_name = value("KismetSystemLibrary", "GetObjectName", Object=wall)
wall_frame = value("KismetStringLibrary", "StartsWith", SourceString=wall_name, InPrefix="WallFrame")
repair, _ = branch(inspect_mesh, wall_frame)
repair, _ = branch(repair, value("SceneComponent", "IsVisible", self=wall))
repair, _ = branch(repair, value("PrimitiveComponent", "K2_IsQueryCollisionEnabled", self=wall))
repair, typed_keeper = cargo_chest_cast(repair, keeper, crypt_connector_class)
for field, flag in (("bWallHidden","true"), ("bDoorHidden","false")):
    repair = after(repair, call("KismetSystemLibrary", "SetBoolPropertyByName",
                                Object=keeper, PropertyName=field, Value=flag))
repair = after(repair, call(crypt_connector_class.get_path_name(), "OnUpdate", self=typed_keeper))
# Explicitly refresh this wall component as well so stale component state
# cannot obstruct the existing interaction on the retained door.
repair = after(repair, call("SceneComponent", "SetVisibility", self=wall, bNewVisibility="false"))
repair = after(repair, call("PrimitiveComponent", "SetCollisionEnabled", self=wall, NewType="NoCollision"))
after(crypt_note_seam(repair, "CryptDoorWallRestored", idx), mesh_loop, "Break")

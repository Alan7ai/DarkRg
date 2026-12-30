"""Correct an empty exact possessable binding on a placed native sequence."""

g = rr_graph("RglRepairNativeSequenceBindings")
source, _ = branch(entry(), get("RglActive3745"))
source, _ = branch(source, rr_state(_RR_READY))
source, _ = branch(source, rr_field("StillLive"))
_, source = branch(source, rr_field("Closing"))
_, source = branch(source, rr_field("BossStage"))
sequence_actor = rr_arg("SequenceActor")
source, _ = branch(source, valid(sequence_actor))
sequence_owner = "/Script/LevelSequence.LevelSequenceActor"
_secret_player_type = "/Script/MovieScene.MovieSceneSequencePlayer"
asset = value(sequence_owner, "GetSequence", self=sequence_actor)
source, _ = branch(source, valid(asset))
level_player = value(sequence_owner, "GetSequencePlayer", self=sequence_actor)
source, _ = branch(source, valid(level_player))
for (path_d, scene_layer, scene_name, sequence), members in _RGL_SECRET_BINDING_REPAIRS.items():
    picked, source = branch(source, rr_same_string(rr_field("PathD"), path_d))
    picked, _ = branch(picked, rr_same_string(value(_SECRET_SYSTEM, "GetPathName", Object=asset), sequence))
    picked, _ = branch(picked, rr_same_string(value(_SECRET_SYSTEM, "GetObjectName", Object=sequence_actor), scene_name))
    picked, _ = branch(picked, equal(value("Actor", "GetLevel", self=sequence_actor),
                                     rr_field("ReadyLevel" + scene_layer)))
    for layer, name, cls, guid in members:
        # FGuid serialization uses 32 hexadecimal digits. The binding ID
        # addresses the root movie scene's original possessable.
        binding = "(Guid=" + guid + ",SequenceID=0,ResolveParentIndex=-1)"
        objects = call(_secret_player_type, "GetBoundObjects", self=level_player, ObjectBinding=binding)
        none, exists = branch(after(picked, objects), rr_math("EqualEqual_IntInt",
            A=value("KismetArrayLibrary", "Array_Length", TargetArray=(objects, "ReturnValue")), B="0"))
        rejected = []
        none, layer_level = rr_live_stream(none, rr_field(layer), reject=rejected)
        none, replaced = branch(none, equal(layer_level, rr_field("ReadyLevel" + layer)))
        rejected.append(replaced)
        none, bound_actor = rgl_secret_actor(none, layer_level, name, cls, reject=rejected)
        added = after(none, call(sequence_owner, "AddBinding", self=sequence_actor, Binding=binding,
                                 Actor=bound_actor, bAllowBindingsFromAsset="true"))
        confirmed = call(_secret_player_type, "GetBoundObjects", self=level_player, ObjectBinding=binding)
        repaired, pending = branch(after(added, confirmed), value("KismetArrayLibrary", "Array_Contains",
            TargetArray=(confirmed, "ReturnValue"), ItemToFind=bound_actor))
        repaired = rgl_secret_note(repaired, layer_level, name, "empty-sequence-binding-restored")
        pending = rgl_secret_note(pending, layer_level, name, "empty-sequence-binding-pending")
        picked = join(repaired, pending, exists, *rejected)

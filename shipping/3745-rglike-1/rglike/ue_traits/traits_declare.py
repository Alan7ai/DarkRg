# Declare before the first manager Blueprint compilation.
_trait_handle = L.get_struct_type(u.load_object(None, "/Script/GameplayAbilities.ActiveGameplayEffectHandle"))
_trait_tag = L.get_struct_type(u.load_object(None, "/Script/GameplayTags.GameplayTag"))
_trait_attribute = L.get_struct_type(u.GameplayAttribute.static_struct())
_trait_component = L.get_object_reference_type(u.AbilitySystemComponent)
_trait_text = L.get_basic_type_by_name("string")
_trait_bool = L.get_basic_type_by_name("bool")
_trait_real = L.get_basic_type_by_name("real")
for _trait_member, _trait_type in {
    "RglTraitApplied3745": _trait_bool,
    "RglTraitDraft3745": L.get_struct_type(u.load_object(None, "/Script/GameplayAbilities.GameplayEffectSpecHandle")),
    "RglTraitApplying3745": _trait_bool,
    "RglTraitClearing3745": _trait_bool,
    "RglTraitOwnerReady3745": _trait_bool,
    "RglTraitTransferBusy3745": _trait_bool,
    "RglTraitTransferBlocked3745": _trait_bool,
    "RglTraitRestorePending3745": _trait_bool,
    "RglTraitLiving3745": _trait_bool,
    "RglTraitAttributeFound3745": _trait_bool,
    "RglTraitRemovalPending3745": _trait_bool,
    "RglTraitCount3745": L.get_basic_type_by_name("int"),
    "RglTraitReplay3745": _trait_bool,
    "RglTraitHandleIndex3745": L.get_basic_type_by_name("int"),
    "RglTraitPriorMagnitude3745": _trait_real,
    "RglTraitTargetMagnitude3745": _trait_real,
    "RglTraitAuditPassed3745": _trait_bool,
    "RglTraitAuditBusy3745": _trait_bool,
    "RglTraitOwnedIds3745": L.get_array_type(_trait_text),
    "RglTraitNativeCount3745": L.get_basic_type_by_name("int"),
    "RglTraitActiveCount3745": L.get_basic_type_by_name("int"),
    "RglTraitValueBefore3745": _trait_real,
    "RglTraitTargetAttribute3745": _trait_attribute,
    "RglTraitRollbackHandle3745": _trait_handle,
    "RglTraitRollbackPending3745": _trait_bool,
    "RglTraitLayerReleased3745": _trait_bool,
    "RglTraitMatch3745": _trait_text,
    "RglTraitGeneration3745": _trait_text,
    "RglTraitPlanDigest3745": _trait_text,
    "RglTraitPawn3745": L.get_object_reference_type(u.Pawn),
    "RglTraitController3745": L.get_object_reference_type(u.Controller),
    "RglTraitClaims3745": L.get_array_type(_trait_text),
    "RglTraitIds3745": L.get_array_type(_trait_text),
    "RglTraitHandles3745": L.get_array_type(_trait_handle),
    "RglTraitRetryHandles3745": L.get_array_type(_trait_handle),
    "RglTraitASC3745": _trait_component,
    "RglTraitEffectClass3745": L.get_class_reference_type(u.GameplayEffect),
    "RglTraitAttributes3745": L.get_array_type(_trait_attribute),
}.items():
    assert L.add_member_variable(bp, _trait_member, _trait_type)

for _trait_proc in ("ApplyRglTrait3745", "ApplyRglTraitClaim3745", "AddRglTraitEffect3745",
                    "AuditRglTraits3745", "RestoreRglTraitClaims3745", "EnsureRglTraitOwner3745",
                    "CheckRglTraitAttributes3745", "ClearRglTraits3745", "RetryRglTraitRollback3745",
                    "RemoveRglTraitLayer3745"):
    L.add_function_graph(bp, _trait_proc)

_trait_apply = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ApplyRglTrait3745")
for _trait_param in ("TraitId", "ClaimId"):
    _trait_apply.add_graph_input_parameter(_trait_param, _trait_text)

for _trait_proc, _trait_params in (
    ("ApplyRglTraitClaim3745", ("TraitId", "ClaimId")),
    ("RestoreRglTraitClaims3745", ()),
    ("EnsureRglTraitOwner3745", ()),
    ("CheckRglTraitAttributes3745", ("AttributeName",)),
):
    _trait_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, _trait_proc)
    _trait_graph.add_graph_input_parameter("Component", _trait_component)
    for _trait_param in _trait_params:
        _trait_graph.add_graph_input_parameter(_trait_param, _trait_text)

_trait_apply = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "AddRglTraitEffect3745")
for _trait_param, _trait_type in (
    ("TraitId", _trait_text), ("ClaimId", _trait_text), ("AttributeName", _trait_text),
    ("ClassPath", _trait_text), ("MagnitudeTag", _trait_tag), ("Magnitude", _trait_real),
    ("Component", _trait_component),
):
    _trait_apply.add_graph_input_parameter(_trait_param, _trait_type)

_trait_remove = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RemoveRglTraitLayer3745")
_trait_remove.add_graph_input_parameter("Component", _trait_component)
_trait_remove.add_graph_input_parameter("Handle", _trait_handle)

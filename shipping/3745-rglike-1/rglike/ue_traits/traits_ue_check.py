"""Optional readback in the parent-owned isolated UE commandlet."""

import unreal as u
from ue_traits.traits_adapter import MAX_TRAIT_CLAIMS, load_recipes


def verify_traits(manager):
    library = u.BlueprintEditorLibrary

    def read(name):
        graph = u.BlueprintGraphEditor.get_graph_editor_by_name(manager, name)
        assert graph and not graph.list_nodes_with_errors(), name
        return [{str(pin.get_pin_name()): pin for pin in library.list_input_pins(node)}
                for node in graph.list_all_nodes()]

    def literals(nodes, key):
        return [str(node[key].get_pin_value()) for node in nodes if key in node]

    def connected(nodes, key):
        return any(node[key].list_connected_pins() for node in nodes if key in node)

    apply = read("ApplyRglTraitClaim3745")
    public = read("ApplyRglTrait3745")
    ensure = read("EnsureRglTraitOwner3745")
    restore = read("RestoreRglTraitClaims3745")
    spec = read("AddRglTraitEffect3745")
    clear = read("ClearRglTraits3745")
    remove = read("RemoveRglTraitLayer3745")
    rollback = read("RetryRglTraitRollback3745")
    recipes = load_recipes()
    assert str(MAX_TRAIT_CLAIMS) in literals(apply, "B")
    assert set(literals(apply, "ClassPath")) == {row[2] for row in recipes}
    assert set(literals(apply, "AttributeName")) == {"DCAttributeSet." + row[1] for row in recipes}
    tags = literals(apply, "MagnitudeTag")
    for _, _, _, tag, _, _ in recipes:
        assert any(tag in item for item in tags), tag
    for key in ("ClaimId", "TraitId", "Component"):
        assert connected(apply, key), key
    assert connected(public, "Component")
    assert connected(ensure, "Handle")
    assert connected(restore, "ClaimId")
    for key in ("GameplayEffectClass", "Context", "SpecHandle", "DataTag", "ActiveHandle", "Magnitude"):
        assert connected(spec, key), key
    assert "RglTraitEffectClass3745" in literals(spec, "PropertyName")
    activity_checks = {item.lower() for item in literals(spec, "bEnforceOnGoingCheck")}
    assert activity_checks == {"true", "false"}, activity_checks
    assert literals(remove, "StacksToRemove") == ["1"]
    assert connected(remove, "Handle")
    assert connected(rollback, "Handle")
    assert connected(clear, "Handle")
    u.log("RGL trait graph readback passed for 10 modifiers, activity checks and ownership transfer")

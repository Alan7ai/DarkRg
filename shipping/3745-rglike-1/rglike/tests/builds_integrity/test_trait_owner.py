"""Check trait ownership changes with disposable GAS fixtures."""

from types import SimpleNamespace
import unittest

from test_traits import RECIPES, TraitGraph


ROOM_ONE = "stage-1-alpha|map"
ROOM_TWO = "stage-2-alpha|map"
ROOM_THREE = "stage-3-alpha|map"


class OwnerGraph(TraitGraph):
    def __init__(self):
        super().__init__()
        self.components = [self.asc]
        self.remove_callback = None

    def return_value(self, name, args):
        if name in ("GetActiveGameplayEffectStackCount", "GetAbilitySystemComponentFromActiveGameplayEffectHandle"):
            # Native GAS resolves the handle's owning ASC even after the pawn
            # starts returning a different component.
            handle = args.get("ActiveHandle", args.get("Handle"))
            owner = next((asc for asc in self.components if handle in asc.effects), None)
            if name == "GetActiveGameplayEffectStackCount":
                return handle.stacks if owner else 0
            return owner
        result = super().return_value(name, args)
        if name == "RemoveActiveGameplayEffect" and result and self.remove_callback:
            self.remove_callback()
        return result


def replace_component(graph):
    old = graph.asc
    current = SimpleNamespace(effects=[], base=dict(old.base))
    graph.player.asc = current
    graph.asc = current
    graph.components.append(current)
    return old, current


def native_armor(graph, component, magnitude):
    _, attribute, class_path, _, _, _ = RECIPES["armor-rating"]
    return graph.apply(class_path, "DCAttributeSet." + attribute, magnitude, component)


class TraitOwnerTest(unittest.TestCase):
    def test_temporary_component_loss_then_same_owner_recovers(self):
        graph = OwnerGraph()
        graph.stack_same = False
        original = graph.asc
        external = native_armor(graph, original, 19)
        self.assertTrue(graph.claim("armor-rating", ROOM_ONE))

        graph.player.asc = None
        graph.run("AuditRglTraits3745")
        self.assertFalse(graph.state["RglTraitAuditPassed3745"])
        self.assertFalse(graph.claim("strength", ROOM_TWO))
        self.assertEqual(graph.state["RglTraitClaims3745"], [ROOM_ONE])

        graph.player.asc = original
        graph.run("AuditRglTraits3745")
        self.assertTrue(graph.state["RglTraitAuditPassed3745"])
        self.assertTrue(graph.claim("armor-rating", ROOM_ONE))
        self.assertTrue(graph.claim("strength", ROOM_TWO))
        self.assertEqual(graph.state["RglTraitClaims3745"], [ROOM_ONE, ROOM_TWO])
        self.assertEqual(graph.attribute("DCAttributeSet.ArmorRating"), 31)
        self.assertEqual(graph.attribute("DCAttributeSet.StrengthBase"), 3)
        self.assertIn(external, original.effects)

    def test_unavailable_room_selection_allows_another_card_after_rollback(self):
        graph = OwnerGraph()
        self.assertTrue(graph.claim("strength", ROOM_ONE))
        graph.native_multiplier = 0
        graph.removal_blocked = True
        self.assertFalse(graph.claim("armor-rating", ROOM_TWO))
        self.assertTrue(graph.state["RglTraitRollbackPending3745"])
        self.assertFalse(graph.claim("physical-power", ROOM_TWO))
        self.assertFalse(graph.claim("move-speed", ROOM_TWO))
        self.assertEqual(graph.state["RglTraitClaims3745"], [ROOM_ONE])

        graph.native_multiplier = 1
        graph.removal_blocked = False
        self.assertTrue(graph.claim("move-speed", ROOM_TWO))
        self.assertTrue(graph.claim("move-speed", ROOM_TWO))
        self.assertFalse(graph.claim("armor-rating", ROOM_TWO))
        self.assertTrue(graph.claim("armor-rating", ROOM_THREE))
        self.assertEqual(graph.state["RglTraitClaims3745"], [ROOM_ONE, ROOM_TWO, ROOM_THREE])
        self.assertEqual(graph.attribute("DCAttributeSet.StrengthBase"), 3)
        self.assertEqual(graph.attribute("DCAttributeSet.MoveSpeedAdd"), 4)
        self.assertEqual(graph.attribute("DCAttributeSet.ArmorRating"), 12)

    def test_same_living_pawn_can_handoff_to_a_new_authoritative_component_once(self):
        graph = OwnerGraph()
        graph.stack_same = False
        pawn = graph.player
        previous_external = native_armor(graph, graph.asc, 19)
        self.assertTrue(graph.claim("armor-rating", ROOM_ONE))
        old, current = replace_component(graph)
        current_external = native_armor(graph, current, 25)
        self.assertIs(graph.controller.pawn, pawn)
        self.assertIs(graph.player.asc, current)
        self.assertIn(previous_external, old.effects)

        graph.run("AuditRglTraits3745")
        self.assertTrue(graph.state["RglTraitAuditPassed3745"],
                        "Old valid ASC must not strand the still-controlled pawn")
        for _ in range(2):
            graph.run("AuditRglTraits3745")
            self.assertTrue(graph.claim("armor-rating", ROOM_ONE))
            self.assertEqual(graph.attribute("DCAttributeSet.ArmorRating"), 37)
            self.assertEqual(graph.state["RglTraitClaims3745"], [ROOM_ONE])

        self.assertTrue(graph.claim("action-speed", ROOM_TWO))
        self.assertFalse(graph.claim("strength", ROOM_TWO))
        self.assertEqual(graph.state["RglTraitClaims3745"], [ROOM_ONE, ROOM_TWO])
        self.assertEqual(old.effects, [previous_external])
        graph.run("ClearRglTraits3745")
        self.assertEqual(current.effects, [current_external])
        self.assertEqual(graph.attribute("DCAttributeSet.ArmorRating"), 25)

    def test_plan_change_does_not_replay_previous_run_on_new_component(self):
        graph = OwnerGraph()
        graph.stack_same = False
        previous_external = native_armor(graph, graph.asc, 19)
        self.assertTrue(graph.claim("armor-rating", ROOM_ONE))
        old, current = replace_component(graph)
        current_external = native_armor(graph, current, 25)
        graph.activate("beta")

        graph.run("AuditRglTraits3745")
        self.assertFalse(graph.state["RglTraitAuditPassed3745"])
        self.assertFalse(graph.claim("armor-rating", ROOM_ONE))
        self.assertEqual(current.effects, [current_external])
        graph.run("ClearRglTraits3745")
        self.assertEqual(old.effects, [previous_external])
        self.assertTrue(graph.claim("strength", "stage-1-beta|map"))
        self.assertEqual(graph.state["RglTraitClaims3745"], ["stage-1-beta|map"])
        self.assertEqual(graph.attribute("DCAttributeSet.ArmorRating"), 25)
        self.assertEqual(graph.attribute("DCAttributeSet.StrengthBase"), 3)

    def test_apply_can_transfer_before_an_audit_and_restore_two_claims_once(self):
        graph = OwnerGraph()
        self.assertTrue(graph.claim("strength", ROOM_ONE))
        self.assertTrue(graph.claim("strength", ROOM_TWO))
        old, current = replace_component(graph)

        self.assertTrue(graph.claim("move-speed", ROOM_THREE))
        graph.run("AuditRglTraits3745")
        self.assertTrue(graph.state["RglTraitAuditPassed3745"])
        self.assertTrue(graph.claim("strength", ROOM_TWO))
        self.assertEqual(graph.state["RglTraitClaims3745"], [ROOM_ONE, ROOM_TWO, ROOM_THREE])
        self.assertFalse(old.effects)
        self.assertEqual(len(current.effects), 2)
        self.assertEqual(graph.attribute("DCAttributeSet.StrengthBase"), 6)
        self.assertEqual(graph.attribute("DCAttributeSet.MoveSpeedAdd"), 4)

    def test_old_pending_rollback_prevents_transfer_until_the_owner_can_remove_it(self):
        graph = OwnerGraph()
        self.assertTrue(graph.claim("strength", ROOM_ONE))
        graph.inhibit = True
        graph.removal_blocked = True
        self.assertFalse(graph.claim("armor-rating", ROOM_TWO))
        self.assertTrue(graph.state["RglTraitRollbackPending3745"])
        old, current = replace_component(graph)

        self.assertFalse(graph.claim("move-speed", ROOM_TWO))
        self.assertIs(graph.state["RglTraitASC3745"], old)
        self.assertFalse(current.effects)
        self.assertEqual(len(old.effects), 2)
        graph.inhibit = False
        graph.removal_blocked = False
        self.assertTrue(graph.claim("move-speed", ROOM_TWO))
        self.assertEqual(graph.state["RglTraitClaims3745"], [ROOM_ONE, ROOM_TWO])
        self.assertFalse(old.effects)
        self.assertEqual(graph.attribute("DCAttributeSet.StrengthBase"), 3)
        self.assertEqual(graph.attribute("DCAttributeSet.ArmorRating"), 0)

    def test_transfer_waits_for_positive_health_and_does_not_remove_a_shared_handle(self):
        graph = OwnerGraph()
        self.assertTrue(graph.claim("strength", ROOM_ONE))
        old, current = replace_component(graph)
        current.base["DCAttributeSet.Health"] = 0
        self.assertFalse(graph.claim("move-speed", ROOM_TWO))
        self.assertEqual(len(old.effects), 1)

        current.base["DCAttributeSet.Health"] = 100
        old.effects[0].stacks = 2
        self.assertFalse(graph.claim("move-speed", ROOM_TWO))
        self.assertEqual(old.effects[0].stacks, 2)
        self.assertFalse(current.effects)

        old.effects[0].stacks = 1
        self.assertTrue(graph.claim("move-speed", ROOM_TWO))
        self.assertFalse(old.effects)
        self.assertEqual(graph.state["RglTraitClaims3745"], [ROOM_ONE, ROOM_TWO])

    def test_same_pawn_recovers_when_the_old_component_returns_after_partial_retirement(self):
        graph = OwnerGraph()
        self.assertTrue(graph.claim("strength", ROOM_ONE))
        self.assertTrue(graph.claim("move-speed", ROOM_TWO))
        old, current = replace_component(graph)

        def disable_removal():
            graph.removal_blocked = True

        graph.remove_callback = disable_removal
        self.assertFalse(graph.claim("armor-rating", ROOM_THREE))
        self.assertEqual([effect.attribute for effect in old.effects], ["DCAttributeSet.MoveSpeedAdd"])
        self.assertFalse(current.effects)
        graph.asc = old
        graph.player.asc = old

        self.assertTrue(graph.claim("armor-rating", ROOM_THREE))
        self.assertEqual(graph.state["RglTraitClaims3745"], [ROOM_ONE, ROOM_TWO, ROOM_THREE])
        self.assertEqual(graph.attribute("DCAttributeSet.StrengthBase"), 3)
        self.assertEqual(graph.attribute("DCAttributeSet.MoveSpeedAdd"), 4)
        self.assertEqual(graph.attribute("DCAttributeSet.ArmorRating"), 12)

    def test_identity_mismatch_cannot_use_even_an_expired_old_component(self):
        for field in ("PlanMatch", "PlanGeneration", "PlanDigest", "RoundPawn3744", "RoundController3744"):
            with self.subTest(field=field):
                graph = OwnerGraph()
                self.assertTrue(graph.claim("strength", ROOM_ONE))
                old, current = replace_component(graph)
                old.effects.clear()
                graph.set("RglTraitASC3745", None)
                if field == "RoundPawn3744":
                    graph.player = SimpleNamespace(asc=current)
                    graph.controller.pawn = graph.player
                    graph.set(field, graph.player)
                elif field == "RoundController3744":
                    graph.controller = SimpleNamespace(pawn=graph.player)
                    graph.set(field, graph.controller)
                else:
                    graph.set(field, "different")

                graph.run("AuditRglTraits3745")
                self.assertFalse(graph.state["RglTraitAuditPassed3745"])
                self.assertFalse(graph.claim("move-speed", ROOM_TWO))
                self.assertFalse(current.effects)
                self.assertEqual(graph.state["RglTraitClaims3745"], [ROOM_ONE])

    def test_missing_old_component_waits_for_confirmed_expiration_of_its_handle(self):
        graph = OwnerGraph()
        self.assertTrue(graph.claim("strength", ROOM_ONE))
        old, current = replace_component(graph)
        graph.set("RglTraitASC3745", None)
        self.assertFalse(graph.claim("move-speed", ROOM_TWO))
        self.assertEqual(len(old.effects), 1)
        self.assertFalse(current.effects)

        old.effects.clear()
        self.assertTrue(graph.claim("move-speed", ROOM_TWO))
        self.assertEqual(graph.state["RglTraitClaims3745"], [ROOM_ONE, ROOM_TWO])
        self.assertEqual(graph.attribute("DCAttributeSet.StrengthBase"), 3)
        self.assertEqual(graph.attribute("DCAttributeSet.MoveSpeedAdd"), 4)

    def test_termination_during_retirement_takes_precedence_over_transfer(self):
        graph = OwnerGraph()
        graph.stack_same = False
        external = native_armor(graph, graph.asc, 19)
        self.assertTrue(graph.claim("armor-rating", ROOM_ONE))
        old, current = replace_component(graph)

        def on_death():
            graph.set("EndingRound3744", True)
            graph.run("ClearRglTraits3745")

        graph.remove_callback = on_death
        self.assertFalse(graph.claim("move-speed", ROOM_TWO))
        self.assertEqual(old.effects, [external])
        self.assertFalse(current.effects)
        self.assertFalse(graph.state["RglTraitClaims3745"])
        self.assertFalse(graph.state["RglTraitRemovalPending3745"])

    def test_reentrant_apply_during_audit_transfer_cannot_return_stale_success(self):
        graph = OwnerGraph()
        self.assertTrue(graph.claim("strength", ROOM_ONE))
        old, current = replace_component(graph)
        results = []
        graph.remove_callback = lambda: results.append(graph.claim("move-speed", ROOM_TWO))

        graph.run("AuditRglTraits3745")
        self.assertEqual(results, [False])
        self.assertTrue(graph.state["RglTraitAuditPassed3745"])
        self.assertFalse(old.effects)
        self.assertEqual(len(current.effects), 1)
        self.assertEqual(graph.state["RglTraitClaims3745"], [ROOM_ONE])


if __name__ == "__main__":
    unittest.main()

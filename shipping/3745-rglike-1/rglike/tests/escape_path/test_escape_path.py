"""Exercise the authored exit and director graphs with controlled native observations."""

from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace as Object
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "director"))
from graph_runtime import as_bool
from test_director import Director, EXTRACT, FAULT, FIGHT, REST, RETIRE, REWARD, SELECT, VICTORY
from assemble import compose


@lru_cache(maxsize=1)
def exit_graphs():
    source = compose()
    begin = source.index("# Inlined after the 3745 manager")
    end = source.index('store(failure, "RglExitStatus3745", "4")', begin)
    return compile(source[begin:source.index("\n", end)], "<assembled exit graphs>", "exec")


class EscapePath(Director):
    def __init__(self, collision="no-overlap"):
        super().__init__()
        self.collision = collision
        self.level = object()
        self.mesh = object()
        self.movement = object()
        self.move_locked = False
        self.pending_locks = []
        self.pending_opens = []
        self.portals = []
        self.spawners = []
        self.events = []
        self.fail_spawn = 0
        self.fail_save = 0
        self.position = (10, 20, 30)
        self.declare(self.manager, "CryptStairActivationPending", "bool")
        del self.fields["RglExitStatus3745"]
        del self.state["RglExitStatus3745"]
        declarations = ROOT / "ue_exit" / "members.py"
        self.env["u"].Actor = object()
        self.env.update(
            spawner_class=Object(get_path_name=lambda: "PortalSpawner"),
            stair_gate=lambda source, check: self.branch(source, check)[0],
            position=lambda actor: self.value("Actor", "K2_GetActorLocation", self=actor),
            rotation=lambda actor: self.value("Actor", "K2_GetActorRotation", self=actor),
            component_is_box=lambda box: self.value(
                "KismetStringLibrary", "EqualEqual_StrStr", A=self.value(
                    "KismetSystemLibrary", "GetObjectName", Object=box), B="Box"),
            cargo_chest_cast=self.cast_spawner,
        )
        self.load(declarations)
        exec(exit_graphs(), self.env)

    def cast_spawner(self, source, actor, _actor_class):
        cast = self.call("PortalSpawner", "CastSpawner", Actor=actor)
        return self.after(source, cast), (cast, "ReturnValue")

    @property
    def status(self):
        return self.state["RglExitStatus3745"]

    @property
    def result_writes(self):
        return [rows for name, rows in self.slots.items() if name.startswith("DNDRglResult3745_")]

    def receipt(self):
        return ["DND3745.RglExit.Accept.1", *self.result_writes[0][1:]]

    def request_withdrawal(self):
        self.boot()
        self.fight()
        self.defeat()
        self.press("F2")
        self.tick()
        assert self.phase == REWARD and not self.exit_requests
        self.command(4)
        self.tick()
        assert self.phase == EXTRACT

    def request_clear(self, boss_stages=(5, 10)):
        self.boot()
        budget = 1
        for stage in range(1, 15):
            assert (self.stage, self.phase) == (stage, SELECT)
            assert self.get_field("RefreshBudget") == budget
            choice = 1
            if stage in (5, 10):
                rooms = self.stage_plan["rooms"]
                assert len(rooms) == 3 and all(room["boon"] for room in rooms)
                cards = self.calls("ShowChoices")[-1]
                assert [cards[f"Title{i}"] for i in (1, 2, 3)] == [
                    rooms[0]["label"], rooms[1]["label"], "首领 · " + rooms[2]["label"],
                ]
                assert [cards[f"Subtitle{i}"] for i in (1, 2, 3)] == [room["boonLabel"] for room in rooms]
                choice = 3 if stage in boss_stages else (1 if stage == 5 else 2)
            self.fight(choice)
            assert (self.stage, self.phase) == (stage, FIGHT)
            assert as_bool(self.calls("RglRequestRoom")[-1]["BossStage"]) == (stage in boss_stages)
            assert self.calls("ApplyRglTrait3745")[-1]["TraitId"] == self.stage_plan["rooms"][choice - 1]["boon"]
            if stage in boss_stages:
                self.defeat(boss_dead=False)
                assert self.phase == FIGHT and self.get_field("RefreshBudget") == budget
                budget += 2
            self.defeat()
            assert self.phase == REWARD
            self.direct("Unlock")
            assert self.get_field("RefreshBudget") == budget
            assert [self.calls("SetRerolls")[-1][f"Left{i}"] for i in (1, 2, 3)] == [budget] * 3
            self.collect()
            assert self.phase == RETIRE and not self.lodge_visible
            self.tick(times=4)
            self.drain()
            if stage in (3, 6, 9, 12):
                assert (self.stage, self.phase) == (stage, REST)
                assert self.lodge_visible and self.prompt is None
                assert self.state["RglRoomState"] == 0
                self.press("F2")
                self.tick()
                assert self.phase == REST and not self.exit_requests
                self.press("F1")
                self.tick()
                assert not self.lodge_visible and not self.state["RglSmugglerReady3745"]
            assert (self.stage, self.phase) == (stage + 1, SELECT)

        assert len(self.stage_plan["rooms"]) == 1 and self.prompt is None
        assert not self.stage_plan["rewards"] and not self.stage_plan["rerolls"]
        self.fight()
        self.defeat(boss_dead=False)
        assert self.phase == FIGHT and not self.exit_requests
        close_calls = len(self.calls("RglCloseRoom"))
        self.defeat()
        assert self.phase == VICTORY and self.state["RglRoomStillLive"]
        assert self.get_field("RefreshBudget") == budget and len(self.gear_requests()) == 14
        self.command(1)
        self.tick(seconds=12)
        assert self.phase == VICTORY and len(self.calls("RglCloseRoom")) == close_calls
        assert not self.exit_requests and not self.result_writes
        self.press("F2")
        self.tick()
        assert self.get_field("ExitPrompt") and not self.exit_requests
        self.press("BackSpace")
        self.tick()
        assert self.phase == VICTORY and not self.get_field("ExitPrompt") and not self.exit_requests
        self.press("F2")
        self.tick()
        assert self.get_field("ExitPrompt") and not self.result_writes
        self.press("F2")
        self.tick()
        assert self.phase == EXTRACT and len(self.exit_requests) == 1

    @property
    def exit_requests(self):
        return self.calls("RequestRglExit3745")

    def run(self, name, **inputs):
        if name == "RequestRglExit3745":
            self.effects.append((name, inputs))
        super().run(name, **inputs)

    def tick(self, seconds=0.05, times=1):
        for _ in range(times):
            super().tick(seconds=seconds)
            while self.pending_opens and self.pending_opens[0][0] <= self.time:
                _, portal = self.pending_opens.pop(0)
                if not portal.destroyed:
                    self.events.append("open")
                    portal.opened = True
            while self.pending_locks and self.pending_locks[0][0] <= self.time:
                _, portal = self.pending_locks.pop(0)
                if not portal.destroyed:
                    self.events.append("lock")
                    self.move_locked = True
            if "PollRglExit3745" in self.timers:
                self.run("PollRglExit3745")

    def operation(self, node, frame):
        name = node.name
        if name == "K2_SetTimer" and "Object" in node.inputs:
            portal = self.read(node.inputs["Object"], frame)
            assert node.inputs["FunctionName"] == "PortalOpen"
            self.pending_opens.append((self.time + 0.001, portal))
            return {}
        if name == "SaveGameToSlot":
            slot = self.read(node.inputs["SlotName"], frame)
            if slot.startswith("DNDRglResult3745_"):
                if self.fail_save:
                    self.fail_save -= 1
                    self.events.append("save-failed")
                    return {"ReturnValue": False}
                self.events.append("save")
        return super().operation(node, frame)

    def return_value(self, name, args):
        subject = args.get("self")
        if name == "IsValid":
            actor = args["Object"]
            return actor is not None and not getattr(actor, "destroyed", False)
        if name == "GetPlayerCharacter":
            return self.player
        if name == "GetMovementComponent":
            return self.movement
        if name in ("IsActive", "IsValidPrimaryAssetId"):
            return True
        if name == "IsSimulatingPhysics":
            return False
        if name == "IsMoveInputIgnored":
            return self.move_locked
        if name == "GetLevel":
            return self.level
        if name == "GetComponentByClass":
            if subject is self.player:
                return self.mesh
            return subject.box
        if name == "K2_GetActorLocation":
            return self.position
        if name == "K2_GetActorRotation":
            return (0, 0, 0)
        if name == "MakeTransform":
            return args["Location"], args["Rotation"]
        if name == "LessEqual_IntInt":
            return int(args["A"]) <= int(args["B"])
        if name == "Percent_IntInt":
            return int(args["A"]) % int(args["B"])
        if name in ("MakeSoftObjectPath", "Conv_SoftObjPathToSoftObjRef",
                    "GetPrimaryAssetIdFromSoftObjectReference", "GetObjectClass"):
            return object()
        if name == "BeginDeferredActorSpawnFromClass":
            assert args["Owner"] is self.manager
            if self.fail_spawn:
                self.fail_spawn -= 1
                self.events.append("spawn-failed")
                return None
            spawner = Object(destroyed=False)
            self.spawners.append(spawner)
            return spawner
        if name == "FinishSpawningActor":
            return args["Actor"]
        if name == "CastSpawner":
            return args["Actor"]
        if name == "SpawnProps":
            portal = Object(destroyed=False, opened=False, box=Object(
                profile=None, generate=False, overlapping=False))
            portal.box.portal = portal
            self.portals.append(portal)
            return portal
        if name == "GetClassDisplayName":
            return "BP_PedestalPortalScrollEscape_C"
        if name == "GetObjectName":
            return "Box"
        if name == "GetAbilitySystemComponent":
            return object()
        if name in ("SetActorHiddenInGame", "SetBoxExtent"):
            return None
        if name == "K2_SetWorldTransform":
            subject.transform = args["NewTransform"]
            return None
        if name == "SetGenerateOverlapEvents":
            subject.generate = as_bool(args["bInGenerateOverlapEvents"])
            return None
        if name == "SetCollisionProfileName":
            subject.profile = args["InCollisionProfileName"]
            if subject.profile == "Aura" and subject.generate:
                assert subject.portal.opened
                subject.overlapping = self.collision != "no-overlap"
                self.events.append("arm")
                if self.collision == "sync":
                    self.events.append("lock")
                    self.move_locked = True
                if self.collision == "async":
                    self.pending_locks.append((self.time + 0.05, subject.portal))
            return None
        if name == "IsOverlappingActor":
            return subject.overlapping
        if name == "K2_DestroyActor":
            subject.destroyed = True
            self.events.append("destroy")
            return None
        return super().return_value(name, args)


class EscapePathTests(unittest.TestCase):
    def test_exit_and_director_can_declare_fields_on_one_manager(self):
        game = EscapePath()
        self.assertIn("RglExitBoundCompletion3745", game.fields)
        self.assertIn("RglExitCompletion3745", game.fields)

    def test_confirmed_f8_retries_failed_spawn_with_same_intent(self):
        game = EscapePath("sync")
        game.fail_spawn = 1
        game.request_withdrawal()
        game.tick(times=4)
        self.assertEqual(game.status, 4)
        self.assertFalse(game.result_writes)
        game.tick(times=60)
        self.assertEqual(game.status, 3)
        self.assertEqual(game.exit_requests, [game.exit_requests[0]] * 2)
        self.assertEqual(game.result_writes[0][-4:], ["1", game.stage_plan["nonce"], "withdrawn", "kills"])
        self.assertEqual(game.events, ["spawn-failed", "save", "open", "arm", "lock"])

    def test_final_boss_uses_the_same_native_portal_after_intent_save(self):
        game = EscapePath("sync")
        game.request_clear()
        self.assertEqual(game.phase, EXTRACT)
        game.tick(times=6)
        self.assertEqual(game.status, 3)
        self.assertEqual(game.result_writes[0][-4:], ["15", game.stage_plan["nonce"], "cleared", "boss"])
        self.assertEqual(game.events, ["save", "open", "arm", "lock"])

    def test_failed_save_closes_both_actors_before_retry(self):
        game = EscapePath("sync")
        game.fail_save = 1
        game.request_withdrawal()
        game.tick(times=4)
        self.assertEqual(game.status, 4)
        self.assertEqual(game.events, ["save-failed", "destroy", "destroy"])
        self.assertTrue(game.portals[0].destroyed and game.spawners[0].destroyed)
        self.assertFalse(game.result_writes)
        game.tick(times=60)
        self.assertEqual(game.status, 3)
        self.assertEqual(len(game.result_writes), 1)

    def test_death_before_arming_stops_the_timer_and_destroys_the_portal(self):
        game = EscapePath("sync")
        game.request_withdrawal()
        self.assertEqual(game.status, 2)
        game.set("EndingRound3744", True)
        game.direct("Stop")
        game.tick(times=65)
        self.assertTrue(game.portals[0].destroyed and game.spawners[0].destroyed)
        self.assertFalse(game.timers)
        self.assertFalse(game.state["AbandonStairAccepted3745"])
        self.assertEqual(game.events, ["save", "destroy", "destroy"])

    def test_world_teardown_after_synchronous_lock_stops_the_director(self):
        game = EscapePath("sync")
        game.request_withdrawal()
        game.tick(times=6)
        self.assertEqual(game.status, 3)
        self.assertFalse(game.portals[0].destroyed)
        game.direct("Stop")
        game.tick(times=200)
        self.assertFalse(game.timers)
        self.assertFalse(game.get_field("Active"))
        self.assertIsNone(game.get_field("View"))
        self.assertEqual(game.calls("EndRGLCombat"), [{"RemovePersistent": "false"}])
        self.assertEqual(len(game.exit_requests), 1)

    def test_late_native_lock_preserves_the_portal_during_travel(self):
        game = EscapePath("async")
        game.request_withdrawal()
        game.tick(times=5)
        self.assertIn("lock", game.events)
        game.tick(times=50)
        self.assertFalse(game.portals[0].destroyed,
                         "The pending native exit loses its portal after the two-second timeout")

    def test_input_becoming_available_again_allows_a_cancelled_exit_to_retry(self):
        game = EscapePath("sync")
        game.request_withdrawal()
        game.tick(times=6)
        self.assertEqual(game.status, 3)
        game.move_locked = False
        game.tick(times=200)
        self.assertGreater(len(game.exit_requests), 1,
                           "Playable pawn remains in EXTRACT after the native travel stops")
        self.assertEqual(game.events.count("save"), 1)
        self.assertFalse(game.state["AbandonStairAccepted3745"])

    def test_missing_ack_without_a_live_pawn_or_with_a_permanent_lock_is_bounded(self):
        for detached in (False, True):
            with self.subTest(detached=detached):
                game = EscapePath("sync")
                game.request_withdrawal()
                game.tick(times=6)
                self.assertEqual(game.status, 3)
                if detached:
                    game.state["RoundPawn3744"] = None
                saved = list(game.result_writes[0])
                game.tick(seconds=11)
                self.assertIn("核对撤离", game.get_field("LastProgress"))
                game.tick(seconds=33)
                self.assertEqual(game.phase, EXTRACT)
                self.assertFalse(game.portals[0].destroyed)
                game.tick(seconds=1)
                self.assertEqual(game.phase, FAULT)
                self.assertEqual(game.get_field("Fault"), "exit-unconfirmed")
                self.assertEqual(game.status, 4)
                self.assertNotIn("PollRglExit3745", game.timers)
                self.assertNotIn("RglDispatch3745", game.timers)
                self.assertTrue(game.portals[0].destroyed and game.spawners[0].destroyed)
                game.tick(seconds=90)
                self.assertEqual(len(game.exit_requests), 1)
                self.assertFalse(game.state["AbandonStairAccepted3745"])
                self.assertEqual(game.result_writes, [saved])
                self.assertIsNone(game.prompt)

    def test_receipt_just_before_last_poll_wins_even_between_throttled_reads(self):
        game = EscapePath("sync")
        game.request_clear(boss_stages=(5,))
        game.tick(times=6)
        game.state["RoundPawn3744"] = None
        game.tick(seconds=44.6)
        self.assertEqual(game.phase, EXTRACT)
        game.slots["DNDRglExitAck3745"] = game.receipt()
        self.assertGreater(game.state["RglExitNextAck3745"], game.time + 0.15)
        game.tick(seconds=0.15)
        self.assertEqual(game.status, 5)
        self.assertTrue(game.state["AbandonStairAccepted3745"])
        self.assertNotIn("PollRglExit3745", game.timers)
        self.assertFalse(game.portals[0].destroyed)
        self.assertFalse(game.get_field("Faulted"))
        self.assertEqual(len(game.exit_requests), 1)

    def test_expired_retries_cannot_keep_extending_the_overall_wait(self):
        game = EscapePath()
        game.request_withdrawal()
        game.tick(times=6)
        saved = list(game.result_writes[0])
        game.tick(seconds=1, times=46)
        self.assertEqual(game.phase, FAULT)
        self.assertGreater(len(game.exit_requests), 1)
        self.assertTrue(all(x == game.exit_requests[0] for x in game.exit_requests))
        self.assertTrue(all(portal.destroyed for portal in game.portals))
        self.assertEqual(game.result_writes, [saved])
        self.assertNotIn("PollRglExit3745", game.timers)

    def test_foreign_or_late_receipt_cannot_claim_a_different_exit(self):
        game = EscapePath("sync")
        game.request_withdrawal()
        game.tick(times=6)
        receipt = game.receipt()
        game.slots["DNDRglExitAck3745"] = [*receipt[:-1], "boss"]
        game.tick(seconds=45)
        self.assertEqual(game.phase, FAULT)
        game.slots["DNDRglExitAck3745"] = receipt
        game.tick(seconds=1)
        self.assertFalse(game.state["AbandonStairAccepted3745"])
        self.assertEqual(game.status, 4)

    def test_acknowledgement_must_match_every_frozen_field_before_retiring(self):
        game = EscapePath("sync")
        game.request_withdrawal()
        game.tick(times=5)
        receipt = game.receipt()
        for rows in [receipt[:-1], [*receipt, "extra"], *(
                [*receipt[:idx], "stale", *receipt[idx+1:]] for idx in range(len(receipt)))]:
            game.slots["DNDRglExitAck3745"] = rows
            game.tick(times=8)
            self.assertEqual(game.status, 3)
            self.assertFalse(game.state["AbandonStairAccepted3745"])
            self.assertIn("PollRglExit3745", game.timers)
        game.slots["DNDRglExitAck3745"] = receipt
        game.tick(times=8)
        self.assertEqual(game.status, 5)
        self.assertTrue(game.state["AbandonStairAccepted3745"])
        self.assertNotIn("PollRglExit3745", game.timers)
        self.assertIsNone(game.state["RglExitAckRecord3745"])
        game.direct("Stop")
        self.assertFalse(game.portals[0].destroyed)
        self.assertEqual(len(game.exit_requests), 1)

    def test_ack_can_arrive_during_retry_before_spawning_a_second_portal(self):
        game = EscapePath()
        game.request_withdrawal()
        for _ in range(60):
            game.tick()
            if game.status == 4:
                break
        self.assertEqual(game.status, 4)
        game.slots["DNDRglExitAck3745"] = game.receipt()
        game.tick(times=80)
        self.assertEqual(game.status, 5)
        self.assertEqual(len(game.portals), 1)
        self.assertEqual(game.events.count("save"), 1)

    def test_boss_completion_accepts_native_receipt_even_without_movement_lock(self):
        game = EscapePath("overlap")
        game.request_clear(boss_stages=())
        game.tick(times=5)
        self.assertFalse(game.state["AbandonStairAccepted3745"])
        self.assertEqual(game.receipt()[-2:], ["cleared", "boss"])
        game.slots["DNDRglExitAck3745"] = game.receipt()
        game.tick(times=80)
        self.assertEqual(game.status, 5)
        self.assertEqual(game.events, ["save", "open", "arm"])

    def test_standing_inside_a_closed_portal_does_not_report_acceptance(self):
        game = EscapePath("overlap")
        game.request_withdrawal()
        game.tick(times=150)
        self.assertFalse(game.state["AbandonStairAccepted3745"])
        self.assertTrue(game.portals[0].destroyed)
        self.assertGreaterEqual(len(game.portals), 2)
        self.assertEqual(game.events.count("save"), 1)

    def test_collision_miss_recreates_the_portal_without_republishing_intent(self):
        game = EscapePath()
        game.request_withdrawal()
        game.tick(times=160)
        self.assertGreaterEqual(len(game.portals), 2)
        self.assertEqual(game.events.count("save"), 1)
        self.assertTrue(game.portals[0].destroyed and game.spawners[0].destroyed)
        self.assertFalse(game.state["AbandonStairAccepted3745"])
        self.assertEqual(game.portals[0].box.transform, game.portals[1].box.transform)

    def test_retry_consumes_native_collision_after_initial_miss(self):
        game = EscapePath()
        game.request_withdrawal()
        for _ in range(60):
            game.tick()
            if game.portals[0].destroyed:
                break
        self.assertTrue(game.portals[0].destroyed)
        game.collision = "sync"
        game.tick(times=40)
        self.assertEqual(game.status, 3)
        self.assertEqual(len(game.portals), 2)
        self.assertFalse(game.portals[1].destroyed)
        self.assertEqual(len(game.result_writes), 1)
        self.assertEqual(game.exit_requests, [game.exit_requests[0]] * 2)


if __name__ == "__main__":
    unittest.main()

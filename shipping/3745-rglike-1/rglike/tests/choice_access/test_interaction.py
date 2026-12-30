"""Replay the authored inputs, director and UMG state across a reward hand."""

from itertools import permutations
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "director"))
from test_director import (CLAIM, EXTRACT, FIGHT, KEYS, REST, RETIRE, REWARD, SELECT, STREAM, VICTORY,
                           Director, WidgetFixture)
from author_input import EXIT_CONTEXT
from graph_runtime import as_bool


UNBOUND_KEYS = ("End", "F8", "F3", "F4", "Left", "Down", "Right", "Up")
EXIT_KEYS = ("F1", "F2", "BackSpace")
PROMPT_KEYS = UNBOUND_KEYS + EXIT_KEYS
REST_STAGES = (3, 6, 9, 12)


def play_to_reward():
    run = Director()
    widget = WidgetFixture()
    run.callbacks.update({name: widget.callback(name) for name in widget.author.FUNCTIONS})
    run.boot()
    run.fight()
    run.defeat()
    return run, widget


def press_and_tick(run, key):
    run.press(key)
    run.tick()


def submit_and_tick(run, command):
    run.command(command)
    run.tick()


def titles(widget):
    return tuple(widget.captions[f"Title{index}"] for index in range(1, 4))


def refresh_balances(run):
    latest = run.calls("SetRerolls")[-1]
    return tuple(latest[f"Left{index}"] for index in range(1, 4))


class RewardInteractionTests(unittest.TestCase):
    def test_home_switches_exclusive_ownership_before_the_next_input_poll(self):
        from unittest.mock import patch
        from test_author_input import CommandFixture
        framework = Path(__file__).resolve().parents[3] / "framework/ue"
        with patch.object(sys, "path", [str(framework), *sys.path]):
            import dev_rgl_test
        install = dev_rgl_test.install_rgl

        def with_input(source, **options):
            # Exercise the production bridge omitted from the admin-only fixture.
            return install("rgl_input.build_manager(bp,rgl_input_class)\n" + source, **options)

        with patch.object(dev_rgl_test, "install_rgl", with_input):
            dev = dev_rgl_test.DevRuntime()
        prompt = CommandFixture(option_count=3, allow_exit=True, compact=True)
        dev.callbacks["RglSyncShortcutOwner3745"] = lambda: prompt.state.update(
            RglDeveloperKeys=dev.state["DevExpanded3745"])
        self.assertEqual(prompt.active_contexts(), {EXIT_CONTEXT})
        dev.home_press()
        self.assertFalse(prompt.active_contexts())
        self.assertEqual(dev.mappings, {"F1", "F2"})
        for key in ("F1", "F2"):
            self.assertTrue(dev.press(key))
            dev.poll()
        self.assertTrue(dev.state["DevProtected3745"])
        self.assertTrue(dev.state["RglDevFatal3745"])
        self.assertFalse(prompt.state["RglArmed"])
        dev.home_press()
        self.assertFalse(dev.mappings)
        self.assertEqual(prompt.active_contexts(), {EXIT_CONTEXT})
        self.assertEqual(prompt.press(KEYS["F2"]), (0, True))


    def test_all_fifteen_stages_select_and_refresh_by_click(self):
        floors = json.loads((Path(__file__).resolve().parents[2] / "rooms/rooms.json")
                            .read_text(encoding="utf-8-sig"))["floors"]
        run = Director()
        widget = WidgetFixture()
        run.callbacks.update({name: widget.callback(name) for name in widget.author.FUNCTIONS})
        run.boot()
        self.assertEqual(set(KEYS), set(EXIT_KEYS))
        budget = 1
        for stage in range(1, 16):
            with self.subTest(stage=stage):
                self.assertEqual((run.stage, run.phase), (stage, SELECT))
                boss_choice = stage in (5, 10)
                slot = 2 if boss_choice else (stage - 1) % 3
                if stage < 15:
                    self.assertEqual(run.prompt.active_contexts(), set())
                    for key in PROMPT_KEYS:
                        run.press(key)
                    self.assertEqual(run.state["RglInputChoice"], 0)
                    choices = run.stage_plan["rooms"]
                    self.assertEqual(len({card["id"] for card in choices}), 3)
                    if boss_choice:
                        floor = floors[run.stage_plan["floor"]]
                        self.assertTrue({card["id"] for card in choices[:2]} <= {room["id"] for room in floor["normal"]})
                        self.assertIn(choices[2]["id"], {room["id"] for room in floor["boss"]})
                    for index, card in enumerate(choices, 1):
                        special = boss_choice and index == 3
                        self.assertTrue(card["boon"] and card["boonLabel"] and card["boonText"])
                        self.assertEqual(widget.captions[f"Title{index}"],
                                         ("首领 · " if special else "") + card["label"])
                        self.assertEqual(widget.captions[f"Subtitle{index}"], card["boonLabel"])
                        self.assertEqual(widget.captions[f"Detail{index}"].endswith("击败后每格刷新 +2"),
                                         special)
                    run.command(1 + slot)
                else:
                    self.assertIsNone(run.prompt)
                run.tick()
                self.assertEqual(run.phase, STREAM)
                self.assertIsNone(run.prompt)
                self.assertEqual(as_bool(run.calls("RglRequestRoom")[-1]["BossStage"]), boss_choice or stage == 15)
                if stage < 15:
                    self.assertEqual(run.calls("ApplyRglTrait3745")[-1]["TraitId"], choices[slot]["boon"])
                for key in PROMPT_KEYS:
                    run.press(key)
                run.land()
                self.assertEqual(run.phase, FIGHT)
                self.assertIsNone(run.prompt)
                for key in PROMPT_KEYS:
                    run.press(key)
                if boss_choice or stage == 15:
                    run.defeat(boss_dead=False)
                    self.assertEqual(run.phase, FIGHT)
                    self.assertEqual(run.get_field("RefreshBudget"), budget)
                run.defeat()
                if stage == 15:
                    self.assertEqual(run.phase, VICTORY)
                    self.assertEqual(widget.panels, ("VictoryPanel",))
                    self.assertEqual(run.prompt.active_contexts(), {EXIT_CONTEXT})
                    self.assertFalse(widget.variables["RglModalOpen"])
                    for key in UNBOUND_KEYS + ("F1", "BackSpace"):
                        run.press(key)
                    run.command(1)
                    run.command(7)
                    run.tick(seconds=3)
                    self.assertEqual(run.phase, VICTORY)
                    self.assertTrue(run.state["RglRoomReady"])
                    self.assertFalse(run.calls("RequestRglExit3745"))
                    self.assertEqual(len(run.gear_requests()), 14)

                    run.press("F2")
                    run.press("F2")
                    run.tick()
                    self.assertEqual(widget.panels, ("ConfirmPanel",))
                    self.assertFalse(run.calls("RequestRglExit3745"))
                    submit_and_tick(run, 5)
                    self.assertEqual(widget.panels, ("VictoryPanel",))
                    self.assertFalse(run.calls("RequestRglExit3745"))
                    press_and_tick(run, "F2")
                    self.assertEqual(widget.panels, ("ConfirmPanel",))
                    press_and_tick(run, "F2")
                    break
                if boss_choice:
                    budget += 2

                self.assertEqual(run.phase, REWARD)
                self.assertEqual(run.prompt.active_contexts(), {EXIT_CONTEXT})
                for key in UNBOUND_KEYS:
                    run.press(key)
                self.assertEqual(run.state["RglInputChoice"], 0)
                press_and_tick(run, "F2")
                self.assertEqual(run.prompt.active_contexts(), set())
                for key in UNBOUND_KEYS + ("F1",):
                    run.press(key)
                self.assertEqual(run.state["RglInputChoice"], 0)
                submit_and_tick(run, 5)
                self.assertEqual(run.prompt.active_contexts(), {EXIT_CONTEXT})

                press_and_tick(run, "F1")
                self.assertEqual(run.prompt.active_contexts(), set())
                for index, card in enumerate(run.stage_plan["rewards"], 1):
                    subtitle, separator, detail = card["detail"].partition("　")
                    self.assertTrue(separator, card["id"])
                    self.assertEqual(widget.captions[f"Subtitle{index}"], subtitle)
                    primary, _, extras = detail.partition("　")
                    self.assertEqual(widget.captions[f"RewardBase{index}"], primary)
                    self.assertEqual(widget.captions[f"RewardAffixes{index}"], extras)
                    self.assertLessEqual(len(primary.splitlines()), 6)
                    self.assertLessEqual(len(extras.splitlines()), 5)
                    self.assertEqual(widget.captions[f"RerollCount{index}"], f"剩 {budget} 次")
                for key in UNBOUND_KEYS:
                    run.press(key)
                self.assertEqual(run.state["RglInputChoice"], 0)
                submit_and_tick(run, 7 + slot)
                remaining = tuple(budget - (index == slot) for index in range(3))
                self.assertEqual(refresh_balances(run), remaining)
                submit_and_tick(run, 1 + slot)
                self.assertEqual(run.phase, CLAIM)
                self.assertIsNone(run.prompt)
                self.assertEqual(len(run.gear_requests()), stage)
                request = run.gear_requests()[-1]
                self.assertEqual(request[6:8], [str(4 + slot), run.stage_plan["rerolls"][slot]["id"]])
                for key in PROMPT_KEYS:
                    run.press(key)
                run.reply("granted")
                run.tick()
                self.assertEqual(run.phase, RETIRE)
                self.assertIsNone(run.prompt)
                run.drain()
                if stage in REST_STAGES:
                    self.assertEqual((run.stage, run.phase), (stage, REST))
                    self.assertIsNone(run.prompt)
                    self.assertTrue(run.lodge_visible)
                    self.assertEqual(run.state["RglRoomState"], 0)
                    self.assertEqual(widget.panels, ())
                    for key in UNBOUND_KEYS + ("F2", "BackSpace"):
                        run.press(key)
                    for command in (1, 4, 7):
                        run.command(command)
                    run.tick()
                    self.assertEqual((run.stage, run.phase), (stage, REST))
                    self.assertFalse(run.calls("RequestRglExit3745"))
                    press_and_tick(run, "F1")
                    self.assertEqual((run.stage, run.phase), (stage + 1, SELECT))
                    self.assertFalse(run.lodge_visible)
                    self.assertFalse(run.get_field("SmugglerReady"))

        self.assertEqual((run.stage, run.phase), (15, EXTRACT))
        self.assertIsNone(run.prompt)
        self.assertEqual(len(run.gear_requests()), 14)
        self.assertEqual([(call["Stage"], call["Outcome"], call["Completion"])
                          for call in run.calls("RequestRglExit3745")], [(15, "cleared", "boss")])
        self.assertEqual(len(run.calls("RglCloseRoom")), 14)
        self.assertEqual([int(stage) for stage, _, step in run.history if step == "rest-finished"],
                         list(REST_STAGES))

    def test_optional_boss_refresh_credit_starts_on_the_winning_hand_and_accumulates(self):
        for boss_wins in ((), (5,), (10,), (5, 10)):
            with self.subTest(boss_wins=boss_wins):
                run = Director()
                run.boot()
                budget = 1
                for stage in range(1, 12):
                    boss = stage in boss_wins
                    option = 3 if boss else 1 + stage % 2
                    plan = run.stage_plan
                    self.assertEqual(run.get_field("RefreshBudget"), budget)
                    run.fight(option)
                    self.assertEqual(as_bool(run.calls("RglRequestRoom")[-1]["BossStage"]), boss)
                    self.assertEqual(run.calls("ApplyRglTrait3745")[-1]["TraitId"], plan["rooms"][option - 1]["boon"])
                    if boss:
                        run.defeat(boss_dead=False)
                        self.assertEqual(run.phase, FIGHT)
                        self.assertEqual(run.get_field("RefreshBudget"), budget)
                        budget += 2
                    run.defeat()
                    self.assertEqual(run.phase, REWARD)
                    self.assertEqual(refresh_balances(run), (budget,) * 3)
                    if stage in (5, 10, 11):
                        press_and_tick(run, "F1")
                        original = run.calls("ShowGearArt")[-1]
                        for used in range(1, budget + 1):
                            run.command(7)
                            run.command(8)
                            run.tick()
                            replacement = plan["rerolls"][3 * (used - 1)]["id"]
                            self.assertEqual(run.calls("ShowGearArt")[-1], dict(original, Id1=replacement))
                            self.assertEqual(refresh_balances(run), (budget - used, budget, budget))
                        submit_and_tick(run, 7)
                        self.assertEqual(refresh_balances(run), (0, budget, budget))
                        self.assertEqual(run.calls("ShowGearArt")[-1], dict(original, Id1=replacement))
                        submit_and_tick(run, 8)
                        replace_second = plan["rerolls"][1]["id"]
                        self.assertEqual(refresh_balances(run), (0, budget - 1, budget))
                        self.assertEqual(run.calls("ShowGearArt")[-1],
                                         dict(original, Id1=replacement, Id2=replace_second))
                    run.collect(option)
                    run.drain()
                    if stage in REST_STAGES:
                        self.assertEqual(run.phase, REST)
                        press_and_tick(run, "F1")
                self.assertEqual(run.get_field("RefreshBudget"), 1 + 2 * len(boss_wins))

    def test_three_refreshes_stay_spent_through_fold_confirm_and_rebind(self):
        run, widget = play_to_reward()
        current = [card["label"] for card in run.stage_plan["rewards"]]
        self.assertEqual(widget.panels, ("CompactPanel",))
        for key in UNBOUND_KEYS:
            press_and_tick(run, key)
        self.assertEqual(titles(widget), tuple(current))
        self.assertFalse(run.gear_requests())
        press_and_tick(run, "F1")

        for index in range(3):
            run.command(7 + index)
            run.command(1)
            run.command(4)
            run.tick()
            current[index] = run.stage_plan["rerolls"][index]["label"]
            self.assertEqual(titles(widget), tuple(current))
            self.assertTrue(widget.controls[f"RerollUsed{index + 1}"])
            self.assertEqual(widget.panels, ("ChoicesPanel",))
            self.assertFalse(run.gear_requests())
            self.assertFalse(run.calls("RequestRglExit3745"))

        submit_and_tick(run, 6)
        self.assertEqual(widget.panels, ("CompactPanel",))
        press_and_tick(run, "F2")
        self.assertEqual(widget.panels, ("ConfirmPanel",))
        for key in ("F1", *UNBOUND_KEYS):
            press_and_tick(run, key)
        self.assertEqual(widget.panels, ("ConfirmPanel",))
        submit_and_tick(run, 5)
        self.assertEqual(widget.panels, ("CompactPanel",))

        run.controller.pawn = None
        run.tick()
        run.controller.pawn = run.player
        run.tick(times=3)
        self.assertEqual(widget.panels, ("CompactPanel",))
        press_and_tick(run, "F1")
        for command in range(7, 10):
            submit_and_tick(run, command)
        self.assertEqual(titles(widget), tuple(current))
        self.assertTrue(all(widget.controls[f"RerollUsed{index}"] for index in range(1, 4)))
        self.assertEqual(sum(step.startswith("reroll:") for _, _, step in run.history), 3)
        self.assertEqual(run.phase, REWARD)
        self.assertFalse(run.gear_requests())
        self.assertFalse(run.calls("RequestRglExit3745"))

    def test_two_refresh_clicks_share_one_pending_command_and_keep_the_other_credit(self):
        for first, second in permutations(range(3), 2):
            with self.subTest(first=first + 1, second=second + 1):
                run, widget = play_to_reward()
                press_and_tick(run, "F1")
                run.command(7 + first)
                run.command(7 + second)
                run.tick()
                self.assertTrue(widget.controls[f"RerollUsed{first + 1}"])
                self.assertTrue(widget.controls[f"RerollReady{second + 1}"])
                self.assertEqual(titles(widget)[second], run.stage_plan["rewards"][second]["label"])

                submit_and_tick(run, 7 + second)
                self.assertTrue(widget.controls[f"RerollUsed{second + 1}"])
                self.assertEqual(titles(widget)[second], run.stage_plan["rerolls"][second]["label"])
                refreshes = [step for _, _, step in run.history if step.startswith("reroll:")]
                self.assertEqual(refreshes, [f"reroll:{first + 1}", f"reroll:{second + 1}"])
                self.assertFalse(run.gear_requests())

    def test_two_fresh_cards_before_dispatch_only_submit_the_first_item(self):
        for first, second in permutations(range(3), 2):
            with self.subTest(first=first + 1, second=second + 1):
                run, _ = play_to_reward()
                press_and_tick(run, "F1")
                run.command(1 + first)
                run.command(1 + second)
                run.tick()
                self.assertEqual(run.phase, CLAIM)
                request, = run.gear_requests()
                self.assertEqual(request[6:8], [str(first + 1), run.stage_plan["rewards"][first]["id"]])

    def test_observed_round_end_preempts_a_buffered_card(self):
        for terminal in ("AbandonStairAccepted3745", "EndingRound3744", None):
            with self.subTest(terminal=terminal or "EndPlay"):
                run, _ = play_to_reward()
                press_and_tick(run, "F1")
                run.command(1)
                self.assertEqual(run.state["RglInputChoice"], 1)
                if terminal:
                    run.set(terminal, True)
                    run.tick()
                run.direct("Stop")
                run.tick()
                self.assertFalse(run.gear_requests())
                self.assertIsNone(run.prompt)
                self.assertEqual(run.state["RglInputChoice"], 0)

    def test_full_bag_preserves_refreshed_id_and_requires_a_visible_confirmation(self):
        run, widget = play_to_reward()
        press_and_tick(run, "F1")
        submit_and_tick(run, 8)
        current = titles(widget)
        submit_and_tick(run, 2)
        self.assertEqual(run.phase, CLAIM)
        request, = run.gear_requests()
        self.assertEqual(request[6:8], ["5", run.stage_plan["rerolls"][1]["id"]])
        run.reply("retry")
        run.tick()
        self.assertEqual(run.phase, REWARD)
        self.assertEqual(titles(widget), current)
        if widget.panels == ("CompactPanel",):
            press_and_tick(run, "F1")
        submit_and_tick(run, 8)
        self.assertEqual(titles(widget), current)
        self.assertTrue(widget.controls["RerollUsed2"])

        run.command(4)
        run.command(4)
        run.tick()
        self.assertEqual(widget.panels, ("ConfirmPanel",))
        self.assertFalse(run.calls("RequestRglExit3745"))
        submit_and_tick(run, 4)
        self.assertEqual(run.phase, EXTRACT)
        self.assertEqual(len(run.calls("RequestRglExit3745")), 1)
        self.assertEqual(run.gear_requests(), [request])


if __name__ == "__main__":
    unittest.main()

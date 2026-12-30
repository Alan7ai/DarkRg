"""Replay input/exit boundaries with the authored graph fixtures."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "director"))
from test_director import CLAIM, EXTRACT, FAULT, REWARD, Director, WidgetFixture
from author_input import EXIT_CONTEXT


def reward_prompt():
    run = Director()
    widget = WidgetFixture()
    run.callbacks.update({name: widget.callback(name) for name in widget.author.FUNCTIONS})
    run.boot()
    run.fight()
    run.defeat()
    return run, widget


class CurrentInputEdges(unittest.TestCase):
    def test_reward_clicks_wait_for_the_expanded_view(self):
        for transition in ("expand", "cancel"):
            for command in (1, 7):
                with self.subTest(transition=transition, command=command):
                    run, widget = reward_prompt()
                    if transition == "expand":
                        self.assertEqual(widget.panels, ("CompactPanel",))
                        run.press("F1")
                    else:
                        run.press("F1")
                        run.tick()
                        run.command(4)
                        run.tick()
                        self.assertEqual(widget.panels, ("ConfirmPanel",))
                        run.command(5)

                    self.assertEqual(run.prompt.active_contexts(), set())
                    self.assertNotIn("ChoicesPanel", widget.panels)
                    run.command(command)
                    run.tick()
                    self.assertEqual(widget.panels, ("ChoicesPanel",))
                    self.assertEqual(run.phase, REWARD)
                    self.assertFalse(run.gear_requests())
                    self.assertFalse(widget.controls.get("RerollUsed1"))
                    self.assertEqual(run.prompt.active_contexts(), set())
                    run.command(command)
                    run.tick()

                    if command == 1:
                        self.assertEqual(run.phase, CLAIM)
                        request, = run.gear_requests()
                        self.assertEqual(request[6:8], ["1", run.stage_plan["rewards"][0]["id"]])
                    else:
                        self.assertEqual(run.phase, REWARD)
                        self.assertTrue(widget.controls["RerollUsed1"])
                        self.assertFalse(run.gear_requests())

    def test_spent_refresh_keeps_following_exit_in_the_same_dispatch(self):
        run, widget = reward_prompt()
        self.assertEqual(run.prompt.active_contexts(), {EXIT_CONTEXT})
        run.press("F1")
        run.tick()
        run.command(7)
        run.tick()
        self.assertTrue(widget.controls["RerollUsed1"])

        run.command(7)
        self.assertEqual(run.prompt.state["RglChoice"], 0)
        run.command(4)
        run.tick()
        self.assertEqual(run.phase, REWARD)
        self.assertEqual(widget.panels, ("ConfirmPanel",))
        self.assertEqual(len(run.calls("ShowExtractConfirmation")), 1)
        self.assertEqual(sum(step == "reroll:1" for _, _, step in run.history), 1)

    def test_unresolved_armed_exit_surfaces_after_one_total_wait_without_reopening_loot(self):
        for exit_status in (2, 3):
            with self.subTest(exit_status=exit_status):
                run, widget = reward_prompt()
                run.press("F2")
                run.tick()
                run.command(4)
                run.tick()
                self.assertEqual(run.phase, EXTRACT)
                run.state["RglExitStatus3745"] = exit_status
                for key in ("BackSpace", "F1", "F2"):
                    run.press(key)
                    run.tick(seconds=40)
                self.assertEqual(run.phase, FAULT)
                self.assertEqual(run.get_field("Fault"), "exit-unconfirmed")
                self.assertIn("Esc", run.get_field("LastProgress"))
                self.assertEqual(len(run.calls("ResolveRglExitTimeout3745")), 1)
                self.assertEqual(widget.panels, ())
                self.assertIsNone(run.prompt)
                self.assertEqual(len(run.calls("RequestRglExit3745")), 1)


if __name__ == "__main__":
    unittest.main()

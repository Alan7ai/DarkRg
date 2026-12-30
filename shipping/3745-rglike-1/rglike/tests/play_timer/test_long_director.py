"""Exercise the authored graph on a synthetic clock across a long run."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'director'))
from test_director import CLAIM, EXTRACT, FIGHT, REST, REST_STAGES, RETIRE, REWARD, SELECT, VICTORY, Director


class LongDirectorTests(unittest.TestCase):
    def test_fifteen_stages_survive_three_hours_without_a_round_expiration(self):
        run = Director()
        run.boot()
        start = run.time

        for index in range(1, 16):
            with self.subTest(stage=index):
                # Sample repeated dispatches in each stable phase. Loading,
                # reward delivery and unloading still use their short budgets.
                if index != 15:
                    run.tick(seconds=60, times=2)
                else:
                    self.assertIsNone(run.prompt)
                self.assertEqual((run.stage, run.phase), (index, SELECT))
                run.fight()
                run.tick(seconds=60, times=9)
                self.assertEqual((run.stage, run.phase), (index, FIGHT))
                self.assertFalse(run.calls('RequestRglExit3745'))
                run.defeat()

                if index == 15:
                    self.assertEqual(run.phase, VICTORY)
                    run.tick(seconds=60, times=2)
                    self.assertEqual(run.phase, VICTORY)
                    self.assertFalse(run.calls('RequestRglExit3745'))
                    run.press('F2')
                    run.tick()
                    self.assertFalse(run.calls('RequestRglExit3745'))
                    run.press('F2')
                    run.tick()
                    self.assertEqual(run.phase, EXTRACT)
                    request, = run.calls('RequestRglExit3745')
                    self.assertEqual((request['Outcome'], int(request['Stage'])), ('cleared', 15))
                    continue

                run.tick(seconds=60, times=2)
                self.assertEqual(run.phase, REWARD)
                run.reward('gear')
                self.assertEqual(run.phase, CLAIM)
                run.reply('granted')
                run.tick()
                self.assertEqual(run.phase, RETIRE)
                run.drain()
                if index in REST_STAGES:
                    self.assertEqual(run.phase, REST)
                    run.tick(seconds=60, times=2)
                    self.assertEqual(run.phase, REST)
                    run.finish_rest()

        self.assertGreater(run.time - start, 3 * 60 * 60)


if __name__ == '__main__':
    unittest.main()

from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest

from arena_entry import patch, prepare


BRANCH = Path(__file__).resolve().parents[2]
REFERENCE = BRANCH.parents[1] / 'collaboration/dnd-local/native/reference/tools'
sys.path.insert(0, str(BRANCH / 'framework/native'))
from client_sources import start_action


def candidate_source():
    return start_action((REFERENCE / 'highroller-entry-3713-r2.cpp').read_text(encoding='utf-8'))


class ArenaEntryTest(unittest.TestCase):
    def test_reuses_lobby_and_checks_published_mode_before_entering(self):
        staged = patch(candidate_source())
        self.assertEqual(staged.count('local_start::request(nonce,'), 1)
        self.assertIn('bool IsLocalDungeonSelection(Address image, Address selection, bool& normalDungeon)', staged)
        self.assertIn('normalDungeon = gameType == 1 || gameType == 3 || gameType == 4;', staged)
        self.assertIn('if (!normalDungeon && gameType != 2 && gameType != 5 && gameType != 6) return false;', staged)
        for tag in ('Ruins.Normal', 'Random.Normal', 'Ruins.HighRoller', 'Random.HighRoller'):
            self.assertEqual(staged.count('u"Id.Dungeon.' + tag + '"'), 1)
        self.assertNotIn('Id.Dungeon.IceCavern', staged)
        self.assertIn('gameType != 8', staged)
        self.assertIn('Read<unsigned>(selection, 0x10) != 0', staged)
        self.assertIn('portal_round::Intern(image, u"Id.Arena")', staged)
        self.assertIn('[[clang::musttail]] return original(widget);', staged)
        self.assertIn('key.nonce != nonce || key.generation != issued', staged)
        self.assertIn('!dnd_round3701::SameKey(layout.key, key)', staged)
        self.assertIn('(layout.magic == dnd_round3701::RglOpeningMagic) != roguelike', staged)
        self.assertIn('layout.reserved != (normalDungeon ? 2021u : 0u)', staged)
        self.assertLess(staged.index('if (!HasUnconsumedSource(image, roguelike, normalDungeon))'),
                        staged.index('image + 0x6D82DB0'))

    def test_prepares_staged_source_and_rejects_unexpected_variants(self):
        candidate = candidate_source()
        with TemporaryDirectory(dir=Path(__file__).resolve().parent) as directory:
            path = Path(directory)
            source = path / 'highroller-entry-3713-r2.cpp'
            source.write_text(candidate, encoding='utf-8')
            prepare(path)
            self.assertEqual(source.read_text(encoding='utf-8'), patch(candidate))
            with self.assertRaises(ValueError):
                prepare(path)
        with self.assertRaises(ValueError):
            patch(candidate.replace('local_start::request', 'unknown_start::request')
                  .replace('key.generation==issued', 'key.generation!=issued'))


if __name__ == '__main__':
    unittest.main()

import ast
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ue import assemble
from ue_shield import adapter
from guard_spawn_check import install_spawn_check


class ShieldAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(adapter, "install", side_effect=lambda source: source):
            cls.before = assemble.compose()
        cls.source = adapter.install(cls.before)

    def test_full_source_compiles_and_keeps_the_same_visibility_guard(self):
        compile(self.source, "rgl_graph.py", "exec")
        start = 'g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"InspectEquippedGear3744")'
        reveal = 'after(reveal,call("Actor","SetActorHiddenInGame",self=item,bNewHidden="false"))'
        before = self.before[self.before.index(start):self.before.index(reveal)]
        after = self.source[self.source.index(start):self.source.index(reveal) - len("revealed = ")]
        self.assertEqual(before, after)
        self.assertEqual(self.source.count(reveal), 1)
        self.assertIn('_, revealed = branch(revealed, external_hidden(item))', self.source)

    def test_hook_uses_the_current_combat_roster_and_keeps_polling(self):
        poll_start = self.source.index('g = graph("PollRGLCombat")')
        poll = self.source[poll_start:]
        hook = 'poll = invoke(poll, "RglRefreshGuardShields3745")'
        self.assertEqual(poll.count(hook), 1)
        for gate in ('token_matches()', 'visible(combat("Stream"))', 'get("RglRoomReady")',
                     'equal(pawn, combat("Pawn"))', 'tag(player_asc, "Mode.Death")'):
            self.assertIn(gate, poll[:poll.index(hook)])
        self.assertIn('ready, first_ready = branch(poll, combat("ReadySeen"))', poll[poll.index(hook):])

    def test_nearby_check_is_scoped_and_throttled(self):
        start = self.source.index('    g = graph("RglRefreshGuardShields3745")')
        end = self.source.index('    g = graph("RglRegisterGuardShield3745")', start)
        self.assertLess(self.source.index('def rgl_is_guard(subject):'), start)
        body = self.source[start:end]
        tree = ast.parse('def author():\n' + body)
        calls = {item.args[1].value for item in ast.walk(tree)
                 if isinstance(item, ast.Call) and isinstance(item.func, ast.Name)
                 and item.func.id in {"call", "invoke"} and len(item.args) >= 2
                 and isinstance(item.args[1], ast.Constant)}
        self.assertEqual(calls, {"RefreshActiveGear3745", "CheckSpawnGuardShield3745"})
        for predicate in ('B=get("RglShieldNextSample3745")', 'B="1.0"', 'combat("Alive")',
                          'contains("KilledSlots", slot)', 'at("AliveASCs", slot)',
                          'tag(component, "Mode.Death")', 'in_play_cell(guard, subject)',
                          'layers(guard, level)', 'contains("Persistent", subject)', 'B="1600"'):
            self.assertIn(predicate, body)

    def test_registration_checks_immediately_and_only_normal_discovery_retries(self):
        self.assertIn('poll = invoke(poll, "RglCombatDiscover", CheckSpawnGuard="true")', self.source)
        self.assertIn('remove = invoke(remove, "RglCombatDiscover", CheckSpawnGuard="false")', self.source)
        discover = self.source[self.source.index('g = graph("RglCombatDiscover")'):]
        self.assertIn('registered = push(join(exact, persistent), "Owned", subject)\n'
                      '    check, _ = branch(registered, arg("CheckSpawnGuard"))\n'
                      '    invoke(check, "RglRegisterGuardShield3745", Subject=subject)', discover)
        register_start = self.source.index('g = graph("RglRegisterGuardShield3745")')
        retry_start = self.source.index('g = graph("RglRetrySpawnGuardShields3745")')
        poll_start = self.source.index('g = graph("PollRGLCombat")')
        register, retry = self.source[register_start:retry_start], self.source[retry_start:poll_start]
        self.assertLess(register.index('invoke(register, "CheckSpawnGuardShield3745"'),
                        register.index('append(pending, "RglShieldPending3745"'))
        self.assertNotIn('GetDistanceTo', register + retry)
        self.assertIn('contains("Owned", guard)', retry)
        self.assertIn('B="0.5"', retry)
        self.assertIn('A=attempts, B="4"', retry)
        self.assertIn('tag(component, "Mode.Death")', retry)
        self.assertIn('flow = after(flow, call(array, "Array_Clear", TargetArray=get(field)))', self.source)

    def test_shared_startup_uses_inherited_attachment_and_display_functions(self):
        ordinary = install_spawn_check(assemble.BASE.read_text(encoding="utf-8"))
        compile(ordinary, "room_graph_3744.py", "exec")
        start = 'g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CheckSpawnGuardShield3745")'
        stop = 'def build_ruins_contact_probe():'
        body = self.source[self.source.index(start):self.source.index(stop)]
        self.assertEqual(body, ordinary[ordinary.index(start):ordinary.index(stop)])
        self.assertIn('empty = spawn_guard_renderable(empty)', body)
        self.assertIn('after(empty, call(manager_class, "CheckOwnedGear3744", Subject=character, SpawnWindow="true"))', body)
        self.assertIn('return join(attacking, idle)', body)
        self.assertIn('crypt_cast_widget(check, guard, u.Character.static_class())', body)
        self.assertIn('spawn_guard_attached(restored)', body)
        self.assertNotIn('GetCharacterOwner', body)
        self.assertIn('idle,_ = branch(idle,(entry()[0],"SpawnWindow"))', self.source)
        self.assertIn('external_hidden(guard)', body)
        self.assertIn('"RevealEquippedGear3744"', body)
        self.assertIn('call("SceneComponent", "SetHiddenInGame"', body)
        self.assertIn('call("SceneComponent", "SetVisibility"', body)
        self.assertNotIn('recently_drawn', body)
        self.assertIn('call(manager_class, "InspectEquippedGear3744", Subject=character, Item=item)', body)
        self.assertIn('B="shield_l"', body)
        self.assertIn('value("Actor", "GetOwner", self=item)', body)
        self.assertIn('external_hidden(item)', body)
        for call_name in ('GetAllActorsOfClass', 'SpawnActor', 'K2_AttachToComponent', 'SetActorHiddenInGame'):
            self.assertNotIn(call_name, body)

    def test_missing_or_duplicate_hook_sites_fail_assembly(self):
        anchor = '    g = graph("PollRGLCombat")\n'
        for replacement in ("", anchor * 2):
            with self.subTest(replacement=replacement), self.assertRaisesRegex(ValueError, "shield adapter anchor"):
                adapter.install(self.before.replace(anchor, replacement))


if __name__ == "__main__":
    unittest.main()

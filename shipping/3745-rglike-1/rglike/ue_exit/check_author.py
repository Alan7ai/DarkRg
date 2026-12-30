"""Validate the exit author patch using the pinned 3745 generator without UE."""

import ast
from pathlib import Path
import sys
import unittest

import install


class ExitAuthorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        baseline = Path(__file__).resolve().parents[3] / '3745' / 'framework' / 'ue'
        sys.path.insert(0, str(baseline))
        import room_adapter
        cls.original = room_adapter.generate()
        cls.integrated = install.install(cls.original)
        cls.new_graphs = cls.integrated[cls.integrated.index('# Inlined after the 3745 manager'):]
        cls.new_graphs = cls.new_graphs[:cls.new_graphs.index(install.COMPILE_ANCHOR)]

    def test_compile_and_preserve_existing_author(self):
        compile(self.integrated, '<3745 Roguelike exit author>', 'exec')
        graph = self.new_graphs.rstrip() + '\n\n'
        declarations = Path(install.__file__).with_name('members.py').read_text(encoding='utf-8')
        self.assertEqual(self.integrated.replace(graph, '', 1).replace('\n\n' + declarations.rstrip(), '', 1),
                         self.original)

    def test_native_portal_flow_only(self):
        tree = ast.parse(self.new_graphs)
        operations = [tuple(arg.value for arg in node.args[:2]) for node in ast.walk(tree)
                      if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ('call', 'value')
                      and len(node.args) >= 2 and all(isinstance(arg, ast.Constant) for arg in node.args[:2])]
        for operation in ('BeginDeferredActorSpawnFromClass', 'FinishSpawningActor', 'SaveGameToSlot'):
            self.assertIn(('GameplayStatics', operation), operations)
        self.assertIn(('PrimitiveComponent', 'SetCollisionProfileName'), operations)
        self.assertNotIn(('GameplayStatics', 'OpenLevel'), operations)
        self.assertNotIn(('KismetSystemLibrary', 'ExecuteConsoleCommand'), operations)
        marker, native = self.new_graphs.split('FunctionName="PortalOpen"')
        self.assertIn('stair_gate(after(needs_marker, save), (save, "ReturnValue"))', marker)
        self.assertIn('after(arming,', marker)
        self.assertIn('InCollisionProfileName="Aura"', native)
        self.assertIn('IsOverlappingActor', native)
        self.assertIn('IsMoveInputIgnored', native)

    def test_before_portal_requires_bound_local_rgl_and_stage_outcome(self):
        pre_spawn = self.new_graphs.split('g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "SpawnRglExit3745")')[0]
        for field in ('RglActive3745', 'PlanReady', 'RoundPawn3744', 'RoundController3744', 'EndingRound3744',
                      'HasAuthority', 'IsLocalController', 'stage_nonce', 'boss', 'withdrawn', 'cleared'):
            self.assertIn(field, pre_spawn)
        self.assertNotIn('phase(6)', self.new_graphs)
        self.assertNotIn('CryptStairDeadline', self.new_graphs)
        self.assertNotIn('InfernoActive3745', self.new_graphs)
        with self.assertRaises(RuntimeError):
            install.install(self.original.replace(install.SPAWN_END, 'changed'))


if __name__ == '__main__':
    unittest.main()

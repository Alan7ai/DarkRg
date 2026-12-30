"""Evaluate the authored projection nodes without a game or an editor."""

from pathlib import Path
import sys
from types import SimpleNamespace as Obj
import unittest
from unittest.mock import patch

Q = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Q), str(Q / 'tests/director')]
from graph_runtime import GraphRuntime, as_bool
from ue_minimap import asset


class SurfaceRuntime(GraphRuntime):
    def __init__(self):
        super().__init__({})
        struct = Obj(static_struct=lambda: None)
        unreal = Obj(Vector=struct, Vector2D=struct, Object=object,
                     BlueprintEditorLibrary=self.env['L'], BlueprintGraphEditor=self.env['u'].BlueprintGraphEditor)
        self.env['L'].get_struct_type = lambda _: 'object'
        self.tile = Obj(shown=False, translation=(0, 0))
        self.pointer = Obj(shown=False)
        self.declare(None, 'RoomTile', 'object')
        self.declare(None, 'PlayerPointer', 'object')
        self.declare(None, 'CryptModuleLabel', 'string')
        self.set('RoomTile', self.tile)
        self.set('PlayerPointer', self.pointer)

        def declare(widget, name, kind):
            if name in self.fields:
                assert name == 'CryptModuleLabel' and kind == 'text'
                return True
            return self.declare(widget, name, kind)

        self.env['L'].add_member_variable = declare
        runtime = self

        class Graph:
            def __init__(self, _widget, name):
                self.start = (runtime.graph(None, name).entry, 'then')

            def argument(self, name):
                return self.start[0], name

            def show(self, flow, name, shown):
                return self.after(flow, self.call('widget', 'Visibility', self=self.read(name), Shown=shown))

            def both(self, first, second):
                return self.value('Math', 'BooleanAND', A=first, B=second)

            call = staticmethod(runtime.call)
            value = staticmethod(runtime.value)
            after = staticmethod(runtime.after)
            read = staticmethod(runtime.get)
            store = staticmethod(runtime.store)
            branch = staticmethod(runtime.branch)
            join = staticmethod(runtime.join)

        with patch.dict(sys.modules, {'unreal': unreal}):
            from ue_ui import author_ui
            with patch.object(author_ui, 'FunctionGraph', Graph):
                asset.populate_graphs(unreal, self.manager)

    def operation(self, node, frame):
        name = node.name
        props = {'Visibility': ('shown', 'Shown'), 'SetBrushResourceObject': ('brush', 'ResourceObject'),
                 'SetSize': ('size', 'InSize'), 'SetRenderTranslation': ('translation', 'Translation'),
                 'SetRenderTransformAngle': ('angle', 'Angle')}
        if name not in props and name not in ('BreakVector2D', 'BreakVector', 'SlotAsCanvasSlot'):
            return super().operation(node, frame)
        a = {k: self.read(v, frame) for k, v in node.inputs.items()}
        if name.startswith('BreakVector'):
            return dict(zip('XYZ', a['InVec']))
        if name == 'SlotAsCanvasSlot':
            return {'ReturnValue': a['Widget']}
        prop, arg = props[name]
        v = a[arg]
        if type(v) is str and v.startswith('(X='):
            v = tuple(float(axis.split('=')[1]) for axis in v[1:-1].split(','))
        setattr(a['self'], prop, v)
        return {}

    def return_value(self, name, a):
        if name == 'MakeSoftObjectPath':
            return a['PathString']
        if name == 'Conv_SoftObjPathToSoftObjRef':
            return a['SoftObjectPath']
        if name == 'LoadAsset_Blocking':
            return a['Asset']
        if name == 'FMin':
            return min(a['A'], a['B'])
        if name == 'Subtract_VectorVector':
            return tuple(x - y for x, y in zip(a['A'], a['B']))
        if name == 'SelectFloat':
            return float(a['A'] if as_bool(a['bPickA']) else a['B'])
        if name == 'MakeVector2D':
            return tuple(float(a[axis]) for axis in 'XY')
        if name == 'Divide_DoubleDouble':
            return float(a['A']) / float(a['B'])
        if name == 'InRange_FloatFloat':
            return float(a['Min']) <= a['Value'] < float(a['Max'])
        return super().return_value(name, a)


class SurfaceTest(unittest.TestCase):
    def test_fixed_tile_and_moving_arrow_under_both_native_map_surfaces(self):
        for mini, extent, tile_size in (
            (False, (300, 370), (267.2, 267.2)),
            (True, (446, 446), (446, 446)),
            (True, (384, 512), (384, 512)),
        ):
            with self.subTest(mini=mini, extent=extent):
                surface = SurfaceRuntime()
                ox, oy = (6400, -6400)
                surface.run('ConfigureRglRoomMap', Texture='room', Origin=(ox, oy, 0),
                            Label='本关', Mini=mini)
                width, height = tile_size
                for dx, dy, u, v, yaw in (
                    (0, 0, .5, .5, 0),
                    (800, 0, .5, .25, 0),
                    (0, 800, .75, .5, 90),
                    (-800, 0, .5, .75, 180),
                    (0, -800, .25, .5, -90),
                    (1599, -1599, 1/3200, 1/3200, 45),
                    (1599, 1599, 3199/3200, 1/3200, 135),
                    (-1599, 1599, 3199/3200, 3199/3200, -135),
                    (-1599, -1599, 1/3200, 3199/3200, -45),
                ):
                    surface.run('SetCryptMapLocation', Location=(ox+dx, oy+dy, 150), Extent=extent)
                    surface.run('SetCryptMapHeading', Yaw=yaw)
                    self.assertEqual(surface.tile.brush, 'room')
                    self.assertTrue(surface.tile.shown and surface.pointer.shown)
                    self.assertEqual(surface.pointer.angle, yaw)
                    self.assertEqual(surface.tile.translation, (0, 0))
                    for actual, expected in zip(surface.tile.size, tile_size):
                        self.assertAlmostEqual(actual, expected)
                    sx, sy = surface.pointer.translation
                    self.assertAlmostEqual(sx/width + .5, u)
                    self.assertAlmostEqual(sy/height + .5, v)
                    self.assertAlmostEqual(oy + sx/width*3200, oy+dy)
                    self.assertAlmostEqual(ox - sy/height*3200, ox+dx)
                for dx, dy, shown in ((-1600, -1600, True), (1600, 0, False), (0, 1600, False),
                                      (-1601, 0, False), (0, -1601, False)):
                    surface.run('SetCryptMapLocation', Location=(ox+dx, oy+dy, 50), Extent=extent)
                    self.assertTrue(surface.tile.shown)
                    self.assertEqual(surface.pointer.shown, shown)

    def test_missing_texture_clears_previous_surface_visibility(self):
        surface = SurfaceRuntime()
        for texture in ('room', None):
            surface.run('ConfigureRglRoomMap', Texture=texture, Origin=(0, 0, 0), Label='本关', Mini=False)
            surface.run('SetCryptMapLocation', Location=(0, 0, 0), Extent=(300, 300))
            self.assertEqual(surface.tile.shown, texture is not None)
            self.assertEqual(surface.pointer.shown, texture is not None)


if __name__ == '__main__':
    unittest.main()

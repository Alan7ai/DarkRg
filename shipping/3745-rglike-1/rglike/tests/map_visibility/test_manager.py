"""Run the actual authored map manager flow with a small synthetic HUD."""

from pathlib import Path
import sys
from types import SimpleNamespace as Obj
import unittest

Q = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Q), str(Q / 'ue'), str(Q / 'tests/director')]
from graph_runtime import GraphRuntime
from ue_minimap import adapter


class MapRuntime(GraphRuntime):
    def __init__(self):
        super().__init__({})
        self.hud_available = True
        self.room_live = True
        self.masked = False
        self.mask_owner = None
        self.unavailable = set()
        self.loaded = []
        self.locations = []
        self.notices = []
        self.owner_history = []
        self.native_mini = Obj(DungeonModuleNameText=Obj(visibility='Visible'))
        for name in ('MiniMapBG', 'MiniMapIcons', 'MiniMapFOW', 'MiniMapDeathSwarm', 'PlayerIcon', 'Compass'):
            setattr(self.native_mini, name, Obj(opacity=.8))
        self.native = Obj(WB_DungeonMiniMap=self.native_mini)
        self.saved_art = []
        self.player.location = (-6300, -6400, 0)
        self.player.yaw = 80
        self.env['u'].PlayerController = type(self.controller)
        self.env['u'].Object = object
        self.env.update({
            'dev_input_type': 'object', 'rgl_map_textures': adapter.thumbnail_index(),
            'map_api': 'map', 'widget_api': '/Script/UMG.Widget',
            'layout_api': '/Script/UMG.WidgetLayoutLibrary', 'canvas_slot_api': '/Script/UMG.CanvasPanelSlot',
            'crypt_map_size': lambda _surface: (446, 446),
            'crypt_map_has_area': lambda _size: True,
            'crypt_other_map_property': self.field_value,
            'crypt_cast_widget': lambda flow, view, _cls: (flow, view),
            'crypt_dungeon_hud_type': Obj(get_path_name=lambda: 'fake_dungeon'),
            'crypt_hud_types': [Obj(get_path_name=lambda: 'fake_mini')],
            'position': lambda pawn: self.field_value(pawn, 'location', 'pawn'),
            'rotation': lambda pawn: self.field_value(pawn, 'yaw', 'pawn'),
        })
        for name, kind in {
            'CryptModuleMap': 'object', 'CryptMaps': 'object', 'CryptMiniLabel': 'object', 'CryptFullLabel': 'object',
            'CryptNativeMapElements': 'array', 'RoomMapViews': 'array', 'RoomMapPreviousVisibility': 'array',
            'RoundController3744': 'object', 'RoundPawn3744': 'object',
            'RglPhase3745': 'int', 'RglNonce3745': 'string', 'RglRoomId3745': 'string',
            'RglRoomReady': 'bool', 'RglRoomStillLive': 'bool', 'RglRoomToken': 'string', 'RglCombatToken': 'string',
        }.items():
            self.declare(None, name, kind)
        self.load(Q / 'ue_minimap/fields.py')
        self.load(Q / 'ue_minimap/manager.py')
        self.callbacks.update({'HideRoomMaps': self.hide, 'RestoreRoomMaps': self.restore,
            'CloseCryptMaps': self.close, 'OpenCryptMaps': self.open, 'FitCryptMiniMap': lambda: None,
            'RglInspectReadyRoom': self.inspect, 'SuppressCryptMapElement': self.suppress})
        self.set('RoundController3744', self.controller)
        self.set('RoundPawn3744', self.player)

    def field_value(self, instance, name, _api):
        return self.value('property', 'GetField', self=instance, Field=name)

    def operation(self, node, frame):
        if node.owner in ('map', 'property', '/Script/UMG.Widget', '/Script/UMG.WidgetBlueprintLibrary') or node.name in (
                'PrintString', 'BreakRotator', 'BreakVector2D', 'MakeVector2D', 'SlotAsCanvasSlot', 'GetSize'):
            a = {k: self.read(v, frame) for k, v in node.inputs.items()}
            if node.name == 'GetField':
                return {'ReturnValue': getattr(a['self'], a['Field'])}
            if node.name == 'SlotAsCanvasSlot':
                return {'ReturnValue': a['Widget'].slot}
            if node.name == 'GetSize':
                return {'ReturnValue': a['self'].size}
            if node.name == 'GetAllWidgetsOfClass':
                return {'FoundWidgets': [self.native] if self.hud_available else []}
            if node.name == 'GetOwningPlayer':
                return {'ReturnValue': self.controller}
            if node.name == 'GetRenderOpacity':
                return {'ReturnValue': a['self'].opacity}
            if node.name == 'SetRenderOpacity':
                a['self'].opacity = float(a['InOpacity'])
                return {}
            if node.name == 'GetVisibility':
                return {'ReturnValue': a['self'].visibility}
            if node.name == 'SetVisibility':
                a['self'].visibility = a['InVisibility']
                return {}
            if node.name == 'RemoveFromParent':
                a['self'].parented = False
                return {}
            if node.name == 'PrintString':
                self.notices.append(a['InString'])
                return {}
            if node.name == 'BreakRotator':
                return {'Yaw': a['InRot']}
            if node.name == 'BreakVector2D':
                return dict(zip('XY', a['InVec']))
            if node.name == 'MakeVector2D':
                return {'ReturnValue': (float(a['X']), float(a['Y']))}
            if node.name == 'SetCryptMapLocation':
                self.locations.append((a['self'].origin, a['Location'], a['Extent']))
                return {}
            if node.name == 'SetCryptMapHeading':
                a['self'].yaw = a['Yaw']
                return {}
            raise AssertionError(node.name)
        return super().operation(node, frame)

    def return_value(self, name, a):
        if name == 'MakeSoftObjectPath':
            return a['PathString']
        if name == 'Conv_SoftObjPathToSoftObjRef':
            return a['SoftObjectPath']
        if name == 'LoadAsset_Blocking':
            self.loaded.append(a['Asset'])
            return None if a['Asset'] in self.unavailable else a['Asset']
        if name == 'ObjectIsA':
            assert a['ObjectClass'] == '/Script/Engine.Texture2D'
            return a['Object'] is not None
        if name == 'SelectFloat':
            return a['A'] if a['bPickA'] else a['B']
        return super().return_value(name, a)

    @staticmethod
    def array(name, a):
        if name == 'Array_Contains':
            return {'ReturnValue': any(item is a['ItemToFind'] for item in a['TargetArray'])}
        return GraphRuntime.array(name, a)

    def suppress(self, Element):
        if all(item is not Element for item, _ in self.saved_art):
            self.saved_art.append((Element, Element.opacity))
            self.state['CryptNativeMapElements'].append(Element)
        Element.opacity = 0

    def hide(self):
        self.masked = True
        self.mask_owner = self.state['RglMapOwner3745']

    def restore(self):
        if self.masked:
            self.owner_history.append(self.mask_owner)
        self.masked = False
        self.mask_owner = None
        for view, visibility in zip(self.state['RoomMapViews'], self.state['RoomMapPreviousVisibility']):
            view.visibility = visibility
        self.state['RoomMapViews'].clear()
        self.state['RoomMapPreviousVisibility'].clear()

    def close(self):
        for field in ('CryptModuleMap', 'CryptMaps'):
            self.set(field, None)
        for item, opacity in self.saved_art:
            item.opacity = opacity
        self.saved_art.clear()
        self.state['CryptNativeMapElements'].clear()

    def open(self):
        if not self.hud_available:
            return
        for field, found in (('CryptModuleMap', 'Mini'), ('CryptMaps', 'Full')):
            if not self.state[field]:
                self.set(field, Obj(AtlasReady=True, origin=self.state['RglMapNonce3745'],
                                    slot=Obj(size=(446, 446))))
            self.set('RglMap' + found + 'Found3745', True)

    def inspect(self):
        self.set('RglRoomStillLive', self.room_live)

    def enter(self, nonce='room-1', room='Id_DungeonModule_Ruins_Armory'):
        self.set('RglPhase3745', 4)
        self.set('RglRoomReady', True)
        self.set('RglNonce3745', nonce)
        self.set('RglRoomToken', nonce)
        self.set('RglCombatToken', nonce)
        self.set('RglRoomId3745', room)
        self.advance()

    def advance(self, time=.4):
        self.time += time
        self.run('RglMapPulse3745')


class MapTest(unittest.TestCase):
    def setUp(self):
        self.runtime = MapRuntime()

    def test_mini_pose_uses_fitted_slot_instead_of_stale_layout_cache(self):
        rt = self.runtime
        rt.enter()
        rt.state['CryptModuleMap'].slot.size = (384, 512)
        rt.advance(.01)
        self.assertEqual(rt.locations[-2:], [('room-1', rt.player.location, (384, 512)),
                                             ('room-1', rt.player.location, (446, 446))])

    def test_first_room_swap_and_exit(self):
        rt = self.runtime
        rt.advance()
        self.assertTrue(rt.masked)
        self.assertEqual(rt.native_mini.MiniMapBG.opacity, 0)
        self.assertEqual(rt.native_mini.DungeonModuleNameText.visibility, 'Collapsed')
        self.assertEqual(rt.native_mini.Compass.opacity, .8)
        rt.enter()
        self.assertFalse(rt.masked)
        self.assertTrue(rt.state['RglMapDisplayed3745'])
        self.assertEqual(rt.state['CryptModuleMap'].yaw, 80)
        self.assertEqual(rt.locations[-1][0], 'room-1')
        self.assertEqual(rt.native_mini.DungeonModuleNameText.visibility, 'Visible')
        mounted = tuple(rt.state[name] for name in ('CryptModuleMap', 'CryptMaps'))
        rt.advance(.1)
        for reference, name in zip(mounted, ('CryptModuleMap', 'CryptMaps')):
            self.assertIs(rt.state[name], reference)
        rt.set('RglPhase3745', 7)
        rt.run('RglMapSuspend3745')
        self.assertTrue(rt.masked)
        self.assertIsNone(rt.state['CryptMaps'])
        rt.player.location = (6300, 3200, 0)
        rt.enter('room-2')
        self.assertEqual(rt.locations[-1], ('room-2', rt.player.location, (446, 446)))
        self.assertEqual(len(rt.loaded), 2)
        rt.run('RglMapRelease3745')
        rt.run('RglMapRelease3745')
        self.assertFalse(rt.masked)
        self.assertEqual(rt.native_mini.MiniMapBG.opacity, .8)
        self.assertEqual(rt.native_mini.DungeonModuleNameText.visibility, 'Visible')

    def test_room_and_hud_loss_hide_then_rebind_same_room(self):
        rt = self.runtime
        rt.enter()
        rt.room_live = False
        rt.advance(.1)
        self.assertTrue(rt.masked)
        self.assertIsNone(rt.state['CryptMaps'])
        rt.room_live = True
        rt.hud_available = False
        rt.advance()
        self.assertTrue(rt.masked)
        rt.hud_available = True
        rt.advance()
        self.assertFalse(rt.masked)
        self.assertEqual(len(rt.loaded), 1)

    def test_unknown_or_missing_texture_remains_masked_without_repeat_load(self):
        rt = self.runtime
        rt.enter(room='/untrusted/texture')
        self.assertTrue(rt.masked)
        self.assertEqual(rt.loaded, [])
        rt.unavailable.update(rt.env['rgl_map_textures'].values())
        rt.enter('room-2')
        rt.advance()
        self.assertTrue(rt.masked)
        self.assertEqual(len(rt.loaded), 1)
        self.assertEqual(len(rt.notices), 2)
        self.assertIsNone(rt.state['CryptMaps'])

    def test_one_sided_hud_bind_is_detached_without_repeating_mask_scan(self):
        for surface, flag in (('CryptModuleMap', 'Mini'), ('CryptMaps', 'Full')):
            with self.subTest(surface=surface):
                rt = MapRuntime()
                rt.advance()
                previous_scan = 10
                rt.set('RglMapNextMask3745', previous_scan)
                mounted = Obj(AtlasReady=True, parented=True)

                def partial_mount():
                    rt.set(surface, mounted)
                    rt.set('RglMap' + flag + 'Found3745', True)

                rt.callbacks['OpenCryptMaps'] = partial_mount
                rt.enter()
                self.assertFalse(mounted.parented)
                self.assertIsNone(rt.state[surface])
                self.assertFalse(rt.state['RglMapDisplayed3745'])
                self.assertEqual(rt.state['RglMapNextMask3745'], previous_scan)
                self.assertTrue(rt.masked)
                self.assertEqual(rt.native_mini.MiniMapBG.opacity, 0)
                rt.run('RglMapRelease3745')
                self.assertEqual(rt.native_mini.MiniMapBG.opacity, .8)

    def test_suspend_detaches_orphaned_surfaces_after_controller_loss(self):
        rt = self.runtime
        rt.advance()
        rt.set('RglMapOwner3745', None)
        rt.set('RglMapDisplayed3745', True)
        surfaces = [Obj(parented=True), Obj(parented=True)]
        names = ('CryptModuleMap', 'CryptMaps')
        for name, surface in zip(names, surfaces):
            rt.set(name, surface)
        deadline = rt.state['RglMapNextMask3745']
        rt.run('RglMapSuspend3745')
        rt.run('RglMapSuspend3745')
        self.assertTrue(all(not surface.parented for surface in surfaces))
        self.assertTrue(all(rt.state[name] is None for name in names))
        self.assertFalse(rt.state['RglMapDisplayed3745'])
        self.assertEqual(rt.state['RglMapNextMask3745'], deadline)

    def test_controller_replacement_restores_the_old_mask(self):
        rt = self.runtime
        rt.advance()
        old = rt.controller
        new = Obj(pawn=rt.player)
        rt.controller = new
        rt.advance()
        self.assertIs(rt.owner_history[-1], old)
        self.assertIs(rt.mask_owner, new)
        self.assertTrue(rt.masked)
        rt.set('RoundController3744', new)
        rt.enter()
        self.assertFalse(rt.masked)
        self.assertIs(rt.state['RglMapOwner3745'], new)

    def test_assembly_remains_a_separate_manager(self):
        import assemble

        source = assemble.compose()
        if 'author_rgl_map_manager' not in source:
            source = adapter.install(source)
        self.assertIn('WBP_DNDRglRoomMap', source)
        self.assertIn("flow=invoke(flow,'RglMapPulse3745')", source)
        self.assertIn('ConfigureRglRoomMap', source)
        base = assemble.BASE.read_text(encoding='utf8')
        self.assertNotIn('WBP_DNDRglRoomMap', base)
        self.assertNotIn('RglMapPulse3745', base)


if __name__ == '__main__':
    unittest.main()

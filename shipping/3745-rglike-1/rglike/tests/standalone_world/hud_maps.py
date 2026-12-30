"""Exercise compiled single-room maps on neutral, off-viewport map hosts.

There is no local input subsystem, viewport, PIE, frame timing or game asset.
Only unpainted engine UMG widgets, transient blank textures and editor actors.
"""
from pathlib import Path
import sys
import json
import traceback
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
from panels import PanelTest, VIEW, WORK, HIDDEN
from encounters import add_asc
from ue_minimap.asset import PLAYER_ICON, ROOM_SIDE
from ue_minimap.adapter import thumbnail_index

OUTPUT = WORK / 'qa-hud-maps.json'
ROOT = '/Game/DungeonCrawler/UI/Widgets/Game/Dungeon/'
MINI, FULL = 'CryptModuleMap', 'CryptMaps'
TEXTURES = thumbnail_index()


class MapTest(PanelTest):
    def texture(self, name):
        if name in self.textures:
            return self.textures[name]
        assert name == PLAYER_ICON or name in TEXTURES.values()
        package, obj = name.split('.')
        assert not u.EditorAssetLibrary.does_asset_exist(package)
        fx = u.Texture2DFactoryNew()
        for field in ('Width','Height'):
            self.scene.system.call_method('SetIntPropertyByName',(fx,field,8))
        asset = u.AssetToolsHelpers.get_asset_tools().create_asset(obj,package.rsplit('/',1)[0],u.Texture2D,fx)
        assert asset and asset.get_path_name()==name
        self.textures[name] = asset
        return asset

    def attach(self, parent, field, obj):
        self.scene.assign(parent,field,obj)
        assert parent.get_editor_property(field)==obj, field

    def create(self, short):
        cls = u.EditorAssetLibrary.load_blueprint_class(ROOT+short)
        assert cls, short
        view = VIEW.call_method('Create',(self.world,cls,self.pc))
        assert view and not view.is_in_viewport()
        # GameState exposes the synthetic PC, but the editor has no
        # viewport controller list for the LocalPlayerContext lookup.
        self.report.setdefault('owning_player', []).append(view.call_method('GetOwningPlayer',()) == self.pc)
        return view

    def setup_hud(self):
        self.hud = self.create('WB_Dungeon')
        self.mini = self.create('MiniMap/WB_DungeonMiniMap')
        self.full = self.create('MiniMap/WB_DungeonFullMap')
        self.group = self.create('MiniMap/WB_DungeonMapGroup')
        self.attach(self.hud,'WB_DungeonMapGroup',self.group)
        self.attach(self.hud,'WB_DungeonMiniMap',self.mini)
        self.attach(self.group,'WB_DungeonMiniMap_FullArea',self.full)
        self.left = u.new_object(u.CanvasPanel,outer=self.hud)
        self.frame = u.new_object(u.CanvasPanel,outer=self.hud)
        self.right = u.new_object(u.CanvasPanel,outer=self.group)
        outer = self.left.add_child_to_canvas(self.frame)
        bottom_right = u.Vector2D(1, 1)
        outer.set_anchors(u.Anchors(bottom_right, bottom_right))
        outer.set_alignment(bottom_right)
        outer.set_size(u.Vector2D(533, 533))
        self.frame.add_child_to_canvas(self.mini)
        self.plates, self.labels = [], []
        for index,(host,canvas) in enumerate(((self.mini,self.frame),(self.full,self.right))):
            bg = u.new_object(u.Image,outer=host)
            label = u.new_object(u.TextBlock,outer=host)
            label.set_text('starting title ' + str(index))
            bg.set_render_opacity(.75)
            w = 446 if index==0 else 1500
            slot = canvas.add_child_to_canvas(bg)
            slot.set_size(u.Vector2D(w, w))
            if index == 0:
                slot.set_position(u.Vector2D(26, 26))
            canvas.add_child_to_canvas(label)
            self.attach(host,'MiniMapBG',bg)
            self.attach(host,'DungeonModuleNameText',label)
            self.plates.append(bg)
            self.labels.append(label)
        self.texture(PLAYER_ICON)
        self.report['hud'] = dict(dummy_widgets=True,pawn_owned=self.pc.call_method('IsLocalPlayerController',()),
                                  topology=[self.left.get_children_count(),self.right.get_children_count()])

    def set_time(self, field, value):
        name = 'RglMap'+field+'3745'
        self.scene.system.call_method('SetDoublePropertyByName',(self.manager,name,float(value)))
        assert abs(self.get(name)-value)<.001

    def mount(self, indices):
        # Supply the HUD references normally discovered by OpenCryptMaps.
        # Run the compiled mount, pose, suspend and release functions on
        # real nested canvas slots. This cannot test native HUD discovery.
        self.scene.assign(self.manager, 'RglMapOwner3745', self.pc)
        self.set_field('MapRoom', self.field('RoomId'))
        self.set_field('MapNonce', self.field('Nonce'))
        self.proc('MapLookup')
        assert self.field('MapTexture')
        for i in indices:
            if i == 0:
                self.call('MountCryptMiniMap', self.mini, self.plates[0])
            else:
                self.call('MountCryptMap', self.plates[1])
            assert self.get((MINI, FULL)[i])
            self.call('SuppressCryptMapElement', self.plates[i])
            kind = ('Mini', 'Full')[i]
            self.scene.assign(self.manager, 'Crypt' + kind + 'Label', self.labels[i])
            self.scene.system.call_method('SetTextPropertyByName', (self.manager,
                     'Crypt' + kind + 'OldName', self.labels[i].get_text()))
        if len(indices)==2:
            self.set_field('MapDisplayed', True)
            self.proc('MapPose')

    def expect_none(self, why):
        self.report.setdefault('removed',[]).append(dict(reason=why,
                mini=bool(self.get(MINI)), full=bool(self.get(FULL)), displayed=self.field('MapDisplayed'),
                topology=[self.left.get_children_count(),self.right.get_children_count()]))
        assert not self.get(MINI) and not self.get(FULL) and not self.field('MapDisplayed'),self.report['removed'][-1]
        assert self.left.get_children_count()==1 and self.right.get_children_count()==2

    def verify_maps(self, stage, room):
        origin=self.room('Origin')
        surfaces = [self.get(MINI), self.get(FULL)]
        info = dict(room=room['id'],mini=bool(surfaces[0]),full=bool(surfaces[1]),
                    discovery='fixture-provided references',
                    texture=bool(self.field('MapTexture')),painted=self.field('MapDisplayed'),
                    ready=self.room('StillLive'),stats=[])
        self.report['bindings'].append(info)
        assert self.field('MapDisplayed') and all(surfaces), info
        assert self.field('MapTexture')==self.textures[TEXTURES[room['id']]]
        mini_slot = surfaces[0].get_editor_property('slot')
        mini_rect = mini_slot.get_size()
        assert abs(mini_rect.x-446)<.01 and abs(mini_rect.y-446)<.01, mini_rect
        frame_size = self.frame.get_editor_property('slot').get_size()
        inset = self.plates[0].get_editor_property('slot').get_position()
        offset = mini_slot.get_position()
        assert abs(frame_size.x + offset.x - mini_rect.x - inset.x)<.01
        assert abs(frame_size.y + offset.y - mini_rect.y - inset.y)<.01
        for index,(surface,canvas) in enumerate(zip(surfaces,(self.left,self.right))):
            assert surface.get_parent()==canvas
            assert surface.get_editor_property('AtlasReady') and surface.get_editor_property('PointerReady')
            assert surface.get_editor_property('IsMiniMap')==(index==0)
            assert surface.get_editor_property('MapOrigin') == origin
            assert self.plates[index].get_render_opacity()==0
            assert str(self.labels[index].get_text())==room['label']
            tile = surface.get_editor_property('RoomTile')
            asset = tile.get_editor_property('Brush').get_editor_property('ResourceObject')
            assert asset == self.field('MapTexture')
        old = self.pawn.get_actor_location()
        edges = [(0,0,0),(-1540,1540,90),(1540,-1540,-90),(1540,1540,135),(-1540,-1540,-135)]
        for dx,dy,yaw in edges:
            self.pawn.set_actor_location(u.Vector(origin.x+dx,origin.y+dy,old.z),False,True)
            self.pawn.set_actor_rotation(u.Rotator(yaw=yaw),True)
            self.proc('MapPose')
            at=self.pawn.get_actor_location()
            assert abs(at.x-origin.x-dx)<.005 and abs(at.y-origin.y-dy)<.005
            pair=[]
            for mini,surface in zip((True,False),surfaces):
                tile=surface.get_editor_property('RoomTile')
                pointer=surface.get_editor_property('PlayerPointer')
                assert pointer.get_visibility()!=HIDDEN and tile.get_visibility()!=HIDDEN
                size=tile.get_editor_property('slot').get_size()
                side=size.x
                assert abs(side-(446 if mini else 1336))<.01 and abs(size.y-side)<.01,side
                a=tile.get_editor_property('RenderTransform')
                b=pointer.get_editor_property('RenderTransform')
                values=[a.translation.x,a.translation.y,b.translation.x,b.translation.y,b.angle]
                scale=side/ROOM_SIDE
                expected=[0,0,dy*scale,-dx*scale,yaw]
                assert all(abs(v-w)<.01 for v,w in zip(values,expected)),(values,expected)
                pair.append([round(v,3) for v in values])
            info['stats'].append(dict(offset=[dx,dy],yaw=yaw,transforms=pair))
        self.pawn.set_actor_location(old,False,True)
        for state in (u.SlateVisibility.COLLAPSED,u.SlateVisibility.VISIBLE):
            self.group.set_visibility(state)
            self.proc('MapPose')
            assert self.get(MINI)==surfaces[0] and self.get(FULL)==surfaces[1]
            assert self.group.get_visibility()==state
        assert self.left.get_children_count()==2 and self.right.get_children_count()==3
        return surfaces

    def partial(self, mini):
        index = 0 if mini else 1
        self.mount([index])
        surface = self.get((MINI, FULL)[index])
        assert surface and surface.get_parent()
        self.set_time('NextMask',500)
        self.proc('MapSuspend')
        assert self.field('MapNextMask')==500
        self.expect_none('first-half-only' if mini else 'second-half-only')
        assert not surface.get_parent()
        assert self.plates[index].get_render_opacity()==0
        self.proc('MapRelease')
        assert self.plates[index].get_render_opacity()==.75

    def run(self):
        self.setup()
        self.bind()
        self.setup_hud()
        add_asc(self.pawn)
        self.retired, self.seq, self.spawned = set(),0,[]
        self.report.update(bindings=[],removed=[],lookups=0)
        for identifier,asset in TEXTURES.items():
            expected=self.texture(asset)
            self.set_field('MapRoom',identifier)
            self.proc('MapLookup')
            assert self.field('MapTexture')==expected and self.field('MapPath')==asset
            self.report['lookups']+=1
        self.set_field('MapRoom','invalid-room')
        self.proc('MapLookup')
        assert not self.field('MapTexture') and not self.field('MapPath')
        self.set_field('Phase',2)
        self.proc('MapPulse')
        self.expect_none('selecting')
        self.report['hidden_plates']=[plate.get_render_opacity() for plate in self.plates]
        for stage in self.fixture['deck']['stages'][:2]:
            self.current = dict(samples=[])
            room=stage['rooms'][0]
            self.set_field('Stage',stage['index'])
            self.set_field('Nonce',stage['nonce'])
            self.set_field('RoomId',room['id'])
            self.set_field('SelectedRoom',room['label'])
            self.set_field('Phase',3)
            self.load(stage,hidden_d=True)
            self.proc('MapPulse')
            self.expect_none('before-landing')
            self.set_field('Phase',4)
            self.mount([0,1])
            refs=self.verify_maps(stage,room)
            self.set_field('Phase',7)
            self.proc('MapPulse')
            self.expect_none('retiring')
            assert all(not w.get_parent() for w in refs)
            self.retire(stage)
        self.set_field('Phase',4)
        self.current = dict(samples=[])
        stage=self.fixture['deck']['stages'][2]
        room=stage['rooms'][0]
        self.set_field('Stage',stage['index'])
        self.set_field('Nonce',stage['nonce'])
        self.set_field('RoomId',room['id'])
        self.set_field('SelectedRoom',room['label'])
        self.load(stage,hidden_d=True)
        for mini in (True,False):
            self.partial(mini)
        self.mount([0,1])
        refs=self.verify_maps(stage,room)
        self.proc('Stop')
        self.expect_none('stop')
        assert all(not w.get_parent() for w in refs)
        self.proc('MapRelease')
        self.expect_none('release')
        assert not self.field('MapOwner') and not self.field('MapTexture')
        assert [bg.get_render_opacity() for bg in self.plates]==[.75,.75]
        assert [str(label.get_text()) for label in self.labels]==['starting title 0','starting title 1']
        self.retire(stage)


def main():
    result = dict(success=False,game_client=False,viewport=False,physical_input=False)
    runner = MapTest(result)
    try:
        runner.run()
        result['success']=True
    except Exception:
        result['error']=traceback.format_exc()
        raise
    finally:
        try:
            runner.close()
        finally:
            OUTPUT.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')


if __name__=='__main__':
    main()

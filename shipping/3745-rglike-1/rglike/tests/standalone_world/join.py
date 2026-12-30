"""Cold boot, waiting for the actual pawn and obtaining the first choice, without PIE."""
from pathlib import Path
import base64
import json
import sys
import traceback

import unreal as u

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from transfer import WORK, QA, BATH, describe
from journey import Journey, IMAGES, neutral_textures, recipes, make_effect, add_asc

OUT = WORK/'qa-join.json'


class Entrance(Journey):
    def opening(self, mode):
        self.report['mode'] = mode
        self.refresh_budget = 1
        self.last_boss_award = 0
        assert self.scene.setup(self.report.setdefault('neutral',{}))
        self.pc, self.pawn, self.ps = self.scene.pc, self.scene.pawn, self.scene.ps
        self.move = self.pawn.get_editor_property('character_movement')
        caps = self.pawn.get_editor_property('capsule_component')
        self.height = caps.get_scaled_capsule_half_height()
        self.move.set_editor_property('run_physics_with_no_controller', True)
        self.move.set_updated_component(caps)
        directory = QA / 'User' / 'Saved' / 'SaveGames'
        directory.mkdir(exist_ok=True)
        def issue(name, key):
            path = directory/(name+'.sav')
            data = base64.b64decode(self.fixture[key],validate=True)
            assert path.resolve()==path and not path.exists() and data.startswith(b'GVAS')
            self.files.append((path,data))
            path.write_bytes(data)
        retry = mode == 'rebind'
        if not retry:
            issue('DNDRoundPlan3744', 'main')
            issue('DNDRglPlan3745', 'rgl')
        klass = u.EditorAssetLibrary.load_blueprint_class(self.manager_path)
        self.manager = self.scene.actors.spawn_actor_from_class(klass,u.Vector(),transient=True)
        self.scene.spawned.append(self.manager)
        assert self.manager and self.manager.get_level() == self.pc.get_level()
        # Supply a pre-created, off-screen UMG tree. Calling AddToViewport
        # has no meaning in a commandlet. Do not preset pawn or controller.
        self.bind()
        for key,slot in [('HealthTrace','DNDFirstFloorSkill3745_'+self.identity),
                         ('Abandon','DNDAbandon3745'),('Death','DNDDeath3744')]:
            path = self.slots/(slot+'.sav')
            assert not path.exists() and path.resolve()==path
            self.paths[key]=path
        self.textures = IMAGES
        first = self.stages[0]
        neutral_textures(self,first['rooms'])
        assert not self.get('RoundController3744') and not self.get('RoundPawn3744')
        self.call('ReceiveBeginPlay')
        if retry:
            assert not self.field('Active') and not self.paths['History'].exists()
            issue('DNDRoundPlan3744','main')
            self.call('AttachRoundHealth3744')
            assert self.get('PlanReady') and not self.get('HealthTask3744')
            self.proc('Boot')
            assert not self.field('Active')
            issue('DNDRglPlan3745','rgl')
            self.proc('Boot')
        self.phase(1)
        assert self.field('Active') and self.get('PlanReady')
        assert self.field('BootTries') == (3 if retry else 1)
        self.proc('Dispatch')
        assert not self.get('RglOnHold3745') and not self.room('AdoptedInitial')
        self.call('AttachRoundHealth3744')
        assert not self.get('HealthTask3744') and not self.get('RoundPawn3744')
        if mode == 'late-pawn':
            self.pc.call_method('UnPossess',())
            self.call('AttachRoundHealth3744')
            self.proc('Dispatch')
            assert not self.get('HealthTask3744') and not self.get('RoundController3744')
            self.pc.call_method('Possess',(self.pawn,))
            assert self.pc.call_method('K2_GetPawn',()) == self.pawn
        self.asc = add_asc(self.pawn)
        attrs = {a.attribute_name:a for a in self.asc.get_all_attributes()}
        self.effects = {}
        for key, attr, path, magnitude_tag, delta, limit in recipes():
            make_effect(attrs[attr], path, magnitude_tag)
            base, ok = self.asc.get_gameplay_attribute_value(attrs[attr])
            assert ok
            self.effects[key] = (attrs[attr],base,float(delta),limit)
        self.call('AttachRoundHealth3744')
        self.watch = self.get('HealthTask3744')
        assert self.watch and self.get('RoundPawn3744') == self.pawn
        assert self.get('RoundController3744') == self.pc
        self.call('AttachRoundHealth3744')
        assert self.watch == self.get('HealthTask3744')
        self.dispatch(1)
        assert not self.room('AdoptedInitial') and not self.get('RglInputActive')
        self.report['prior'] = self.room('CaptureObservation')
        self.initial=[]
        for layer in 'ADS':
            stream = u.EditorLevelUtils.add_level_to_world(self.world,BATH.format(layer),u.LevelStreamingDynamic)
            assert stream and stream.is_level_visible()
            stream.call_method('SetShouldBeLoaded',(True,))
            self.initial.append(stream)
        base = self.walk(u.Vector(0,0,self.height+3))
        assert base and base.get_level() == self.initial[0].get_loaded_level(),describe(base)
        self.scene.system.call_method('SetDoublePropertyByName',(self.manager,'RglRoomNextCapture',-1.0))
        self.dispatch(1)
        assert self.room('AdoptedInitial') and self.room('CapturePrimary')
        assert not self.get('RglOnHold3745') and not self.get('RglInputActive')
        self.hold = self.get('RglHoldFloor3745')
        assert self.hold.get_level() == self.pc.get_level() and self.hold.get_owner() == self.pc
        assert self.walk() == self.hold
        self.dispatch(2)
        assert self.get('RglOnHold3745') and self.get('RglInputActive')
        self.expect_rooms(first['rooms'])
        self.current=dict(index=1,samples=[])
        room = self.route(first)
        self.land(first,room)
        self.verify_traits()
        assert len(self.awarded)==1
        self.report.update(first=self.current, retries=self.field('BootTries'), ability_bound=True,
                           retired=len(self.retired), selected=self.awarded)
        self.proc('Stop')
        self.verify_traits(reset=True)
        labels=[r.split('|')[2] for r in self.read('History')]
        assert labels[0]=='boot' and labels[-1]=='released'
        assert labels.count('bound-after-retry')==int(retry)
        assert labels.count('select')==labels.count('room-request')==labels.count('landed')==1
        self.report['sequence']=labels
        self.report['success']=True


def main():
    out = dict(client=False,editor_only=True,success=False,cases=[])
    for i, mode in enumerate(('regular','late-pawn','rebind')):
        row = dict(success=False)
        out['cases'].append(row)
        active = Entrance(row,i%2)
        try:
            active.opening(mode)
        except Exception:
            row['error']=traceback.format_exc()
            if active.manager:
                row['at']={key:str(active.field(key)) for key in ('Stage','Phase','Fault','LastProgress','BootTries')}
            raise
        finally:
            try:
                active.close()
            finally:
                OUT.write_text(json.dumps(out,indent=2),encoding='utf8')
    out['success']=True
    OUT.write_text(json.dumps(out,indent=2),encoding='utf8')


if __name__=='__main__':
    main()

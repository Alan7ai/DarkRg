"""Compare unsurfaced and visible coordinate systems for newly loaded QA maps."""
from pathlib import Path
import json
import sys
import traceback
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from transfer import RoomTest, WORK, point, describe
from fixture_catalog import REPORT as CATALOG
from make_maps import RGL_CRYPT_BOSS_PATH

OUT = WORK / 'qa-early-starts.json'


def classify(a, world, local):
    def near(v, t):
        return all(abs(a-b)<.2 for a,b in zip(v,t))
    if near(a,world):
        return 'world'
    if near(a,local):
        return 'local'
    return 'neither'


class CaptureTest(RoomTest):
    def resolve(self, layer, name, expected):
        stream = self.room(layer)
        assert stream.is_level_loaded()
        level = stream.get_loaded_level()
        address = level.get_path_name()+'.'+name
        actor = u.find_object(None,address)
        if not actor:
            return dict(status='not-found', path=address)
        assert actor.get_level()==level and actor.get_outer()==level
        assert actor.get_class().get_name()=='BP_QAStart_C'
        assert actor.get_name()==name
        pose = point(actor.get_actor_location())
        return dict(status=classify(pose, point(self.room('Origin')+u.Vector(*expected)),expected),
                    location=pose, yaw=actor.get_actor_rotation().yaw, path=address)

    def run(self):
        self.setup()
        self.retired = set()
        stages = self.fixture['deck']['stages']
        rows = json.loads(CATALOG.read_text(encoding='utf8'))
        self.report.update(rooms=[], placeholders='Neutral fixture classes using observed object names and QA test geometry')
        for index,room in enumerate(rows):
            stage = dict(stages[index%len(stages)])
            stage.update(index=index+1,nonce=f'{index+1:032x}',kind='boss' if room['layers']['D']==RGL_CRYPT_BOSS_PATH else 'normal')
            pose = u.Vector(0,0,room['floor_z'])
            self.request(stage, local_pose=pose, paths=[room['layers'][k] for k in 'ADS'])
            row = self.tick('drain',3)
            if index==0:
                self.flush()
                self.assert_gone([s['name'] for s in row['initial']])
            self.tick('loading',4)
            for layer in 'ADS':
                self.scene.system.call_method('SetBoolPropertyByName',(self.room(layer),'bShouldBeVisibleInEditor',False))
            self.flush()
            for layer in 'ADS':
                assert self.room(layer).is_level_loaded() and not self.room(layer).is_level_visible()
            result = dict(room=room['id'],markers=[])
            self.report['rooms'].append(result)
            for item in room['markers']:
                hidden = self.resolve(item['layer'],item['objectName'],item['location'])
                result['markers'].append(dict(layer=item['layer'],hidden=hidden,synthetic=item['synthetic']))
            for layer in 'AS':
                u.EditorLevelUtils.set_level_visibility(self.room(layer).get_loaded_level(), True, False)
            self.flush()
            self.tick('admit-d',4)
            assert not self.room('WaitingD')
            u.EditorLevelUtils.set_level_visibility(self.room('D').get_loaded_level(), True, False)
            self.flush()
            for item, record in zip(room['markers'],result['markers']):
                visible = self.resolve(item['layer'],item['objectName'],item['location'])
                record['visible'] = visible
                assert visible['status']=='world', visible
            self.tick('landing',5)
            assert self.walk()
            self.tick('ready',6)
            self.retire(stage)
        assert len(self.retired)==123


def main():
    out = dict(success=False, editor_only=True)
    active = CaptureTest(out)
    try:
        active.run()
        out['success']=True
    except Exception:
        out['error']=traceback.format_exc()
        raise
    finally:
        try:
            active.close()
        finally:
            out.pop('timeline',None)
            OUT.write_text(json.dumps(out,indent=2),encoding='utf8')


if __name__=='__main__':
    main()

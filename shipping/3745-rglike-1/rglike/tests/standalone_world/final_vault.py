"""Probe the live final-room loot graph with empty actors in a QA-only level.

No client, stock classes, gameplay rewards, or gameplay saves are used. This
checks room identity, boss death gating, native sequence playback and the
single interaction handoff. It cannot measure a real chest or gold payout.
"""
from pathlib import Path
import json
import sys
import traceback
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
from make_maps import WORK, check_project, FLAT
from local_context import QA
from encounters import EncounterTest, add_asc, tag, BOSS
from ue_combat.boss_loot import DOOR_BASE, HOARD_CLASS, FINAL_SCENE_CLASS, FINAL_SEQUENCE
from ue_combat.combat_graph import RGL_FINAL_BOSS_PATH
OUT = WORK / 'qa-final-vault.json'


def proxy(path, parent):
    package = path.split('.')[0]
    assert package.startswith('/Game/DungeonCrawler/') and '..' not in package
    file = check_project() / (package[6:] + '.uasset')
    assert file.resolve() == file and not file.exists()
    assert not u.EditorAssetLibrary.does_asset_exist(package)
    lib = u.BlueprintEditorLibrary
    bp = lib.create_blueprint_asset_with_parent(package, parent)
    assert bp and lib.compile_blueprint(bp)
    result = lib.generated_class(bp)
    assert result.get_path_name() == path
    return result


class FinalVault(EncounterTest):
    def setv(self, name, val):
        kind = {str:'String', float:'Double', int:'Int'}[type(val)]
        self.scene.system.call_method('Set' + kind + 'PropertyByName', (self.manager, name, val))
        assert self.get(name) == val

    def prop(self, kind, point, owner):
        xf = u.Transform(location=point)
        scale = u.SpawnActorScaleMethod.MULTIPLY_WITH_ROOT
        actor = self.scene.game.call_method('BeginDeferredActorSpawnFromClass', (self.world, kind, xf,
                u.SpawnActorCollisionHandlingMethod.ALWAYS_SPAWN, owner, scale))
        assert actor
        self.scene.spawned.append(actor)
        self.scene.game.call_method('FinishSpawningActor', (actor, xf, scale))
        assert actor.get_level() == owner.get_level(), (actor.get_level(),owner.get_level())
        return actor

    def loot(self, key):
        return self.get('RglLoot' + key)

    def close(self):
        try:
            super().close()
        finally:
            # The native door evidence writes a real history record. Keep
            # the synthetic copy with this report, outside the shared QA
            # profile, so the next campaign can use the same fixture seed.
            history = getattr(self, 'history', None)
            if history and history.exists():
                assert history.resolve() == history and history.read_bytes().startswith(b'GVAS')
                assert history.parent == QA / 'User' / 'Saved' / 'SaveGames'
                target = WORK / 'qa-final-vault-history.sav'
                assert target.resolve() == target
                history.replace(target)

    def run(self):
        identity = self.fixture['identity']['matchKey']
        assert len(identity) == 32 and all(c in '0123456789abcdef' for c in identity)
        history = QA / 'User' / 'Saved' / 'SaveGames' / ('DNDRglHistory3745_' + identity + '.sav')
        assert not history.exists() and history.resolve() == history, history
        self.history = history
        self.setup()
        add_asc(self.pawn)
        self.retired, self.seq, self.spawned = set(), 0, []
        stage = self.fixture['deck']['stages'][-1]
        self.current = self.report['stage'] = dict(index=stage['index'], samples=[])
        assert stage['index'] == 15
        self.setv('RglStage3745', 15)
        self.setv('RglNonce3745', stage['nonce'])
        self.setv('RglPhase3745', 4)
        door_base = proxy(DOOR_BASE, u.Character)
        door_type = proxy(DOOR_BASE.replace('DoorBase', 'Door'), door_base)
        pile_type = proxy(HOARD_CLASS, u.Character)
        scene_type = proxy(FINAL_SCENE_CLASS, u.LevelSequenceActor)
        path, name = FINAL_SEQUENCE.split('.')[0].rsplit('/', 1)
        assert path.startswith('/Game/DungeonCrawler/') and not u.EditorAssetLibrary.does_asset_exist(path + '/' + name)
        seq = u.AssetToolsHelpers.get_asset_tools().create_asset(name, path, u.LevelSequence, u.LevelSequenceFactoryNew())
        assert seq and seq.get_path_name() == FINAL_SEQUENCE
        seq.set_playback_start(0)
        seq.set_playback_end(90)
        self.load(stage, [FLAT.format('A'), RGL_FINAL_BOSS_PATH, FLAT.format('S')], hidden_d=True, initial=True)
        assert self.loot('Final') and self.loot('Token') == stage['nonce']
        assert self.loot('HoardBaselineReady') and self.loot('DoorBaselineReady')
        layer = self.room('D').get_loaded_level()
        # The public world iterator intentionally skips the WorldSettings
        # actors of streaming levels. Resolve only this fixture's subobject.
        owner = next((o for o in u.ObjectIterator(u.WorldSettings)
                      if o.get_outer() == layer), None)
        assert owner and owner.get_level() == layer, layer.get_path_name()
        center = self.combat('Origin')
        actor = self.prop(scene_type, center, owner)
        actor.set_sequence(seq)
        player = actor.call_method('GetSequencePlayer', ())
        assert player and player.get_frame_duration() > 0
        pile = self.prop(pile_type, center + u.Vector(432, 0, -535), owner)
        add_asc(pile)
        tag(pile, 'State.Interactable.Off')
        doors = []
        for x in (-500, 500):
            d = self.prop(door_type, center+u.Vector(x, 0, -500), owner)
            add_asc(d)
            tag(d, 'State.Interactable.Locked')
            doors.append(d)
        boss = self.specimen('BP_DemonOverseer_Nightmare')
        tag(boss, BOSS)
        alive = self.sample('alive')
        assert alive['BossBound'] and not alive['BossDead']
        self.setv('RglLootNext', 0.)
        self.call('RglPollBossLoot')
        assert self.loot('Hoard') == pile and self.loot('HoardOff') and self.loot('HoardBound')
        self.call('RglStartFinalVaultScene')
        assert not player.is_playing() and not self.loot('SceneDone') and not self.loot('HoardConsumed')
        tag(boss)
        killed = self.sample('killed')
        assert killed['Cleared'] and killed['BossDead']
        self.seal(stage)
        self.call('RglStartFinalVaultScene')
        assert not player.is_playing() and not self.loot('SceneDone')
        self.setv('RglPhase3745', 11)
        self.setv('RglLootNext', 0.)
        self.call('RglPollBossLoot')
        assert self.loot('NativeUntil') > 0 and not self.loot('SceneDone')
        # Editor commandlets do not advance world time. Age this timer only.
        self.setv('RglLootNativeUntil', 0.)
        self.call('RglStartFinalVaultScene')
        assert self.loot('SceneCount') == 1, self.loot('SceneCount')
        assert self.loot('SceneDone') and player.is_playing() and not self.loot('SceneActor')
        player.stop()
        self.call('RglStartFinalVaultScene')
        assert not player.is_playing() and self.loot('SceneAttempts') == 1
        for d in doors:
            self.call('RglCheckBossRewardDoor', d)
        assert len(self.loot('DoorReported')) == 2
        assert not self.loot('HoardConsumed') and not self.loot('OpenedDoor')
        tag(doors[0], 'State.Interactable.Locked', False)
        tag(doors[0], 'State.Interactable.Open')
        self.call('RglCheckBossRewardDoor', doors[0])
        assert self.loot('OpenedDoor') == doors[0] and not self.loot('HoardConsumed')
        self.setv('RglLootDoorGrace', 0.)
        self.call('RglCheckBossRewardDoor', doors[0])
        assert self.loot('HoardConsumed') and self.loot('Hoard') == pile
        self.report['gates'] = dict(sequenceStarts=1, doors=2, waitingForOpen=True, sameHoard=True,
                                    originalInteractionTested=False)
        self.retire(stage)
        assert not self.loot('Hoard') and not self.loot('SceneDone') and not self.loot('Token')


if __name__ == '__main__':
    report = dict(client=False, gameAssets=False, success=False)
    runner = FinalVault(report)
    try:
        runner.run()
        report['success'] = True
    except Exception:
        report['failure'] = traceback.format_exc()
        raise
    finally:
        try:
            runner.close()
        finally:
            OUT.write_text(json.dumps(report,indent=2),encoding='utf8')

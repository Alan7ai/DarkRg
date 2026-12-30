"""Exercise the compiled rest-stop stock graphs in an unsaved editor world."""

from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from
import sys
import traceback
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
RGL = HERE.parents[1]
sys.path[:0] = [str(HERE), str(RGL), str(RGL / 'ue_input')]

from author_input import Graph
from local_context import NeutralWorld, QA
from make_maps import WORK, check_project
from shop.shelf import supply_paths
from transfer import ROOT

OUT = WORK / 'qa-merchant.json'
SCHEDULE_BLUEPRINT = '/Game/RglQA/Merchant/BP_QAStockSchedule'
SCHEDULE = ('/Game/DungeonCrawler/Data/Generated/V2/InGameMerchant/InGameMerchantSchedule/'
            'Id_InGameMerchantSchedule_GoblinSmuggler_Crypts_N')
PROFILE = ('/Game/DungeonCrawler/Data/Generated/V2/InGameMerchant/InGameMerchant/'
           'Id_InGameMerchant_GoblinSmuggler_Crypts_N')
IDENTITY = 'qa-merchant-rest-shelf-3745'
MATCH_KEY = sha256(IDENTITY.encode()).hexdigest()[:32]
NONCE = sha256(b'qa-merchant-stage-3').hexdigest()[:32]
DIGEST = sha256(b'qa-merchant-plan').hexdigest()


def original_stock_paths():
    source = json.loads((RGL / 'logs/shop-Crypts_N.json').read_text(encoding='utf8'))[0]
    assert f"/Game/DungeonCrawler/Data/Generated/V2/{source['path']}" == SCHEDULE
    names = source['names']
    fields = bytes.fromhex(source['exports'][0]['fields'])
    count = unpack_from('<I', fields, 22)[0]
    assert len(fields) == 26 + 20 * count + 4 and count == 15

    def name(index, part):
        return names[index] + (f'_{part - 1}' if part else '')

    rows = []
    for i in range(count):
        package, package_part, obj, obj_part, subobject = unpack_from('<5I', fields, 26 + 20 * i)
        assert subobject == 0
        rows.append(f'{name(package, package_part)}.{name(obj, obj_part)}')
    return rows


class MerchantFixture:
    def __init__(self, report, content):
        self.report = report
        self.content = content
        self.scene = None
        self.manager = None
        self.created = {}

    def package_file(self, package):
        assert package.startswith('/Game/') and '..' not in package
        file = self.content / (package[6:] + '.uasset')
        assert file.resolve() == file and file.is_relative_to(self.content)
        return file

    def create(self, package, asset_class, factory):
        assert self.content == check_project()
        assert not self.package_file(package).exists(), package
        assert not u.EditorAssetLibrary.does_asset_exist(package), package
        folder, name = package.rsplit('/', 1)
        asset = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, asset_class, factory)
        assert asset and asset.get_path_name() == f'{package}.{name}', (package, asset)
        self.created[package] = asset
        return asset

    def schedule(self):
        lib = u.BlueprintEditorLibrary
        factory = u.BlueprintFactory()
        factory.set_editor_property('ParentClass', u.PrimaryDataAsset)
        bp = self.create(SCHEDULE_BLUEPRINT, u.Blueprint, factory)
        # The production destination is a typed soft reference array. Use a
        # narrower texture type in QA too, while the manager passes UObject.
        asset_type = lib.get_object_reference_type(u.Texture2D)
        serialized = asset_type.export_text()
        assert 'PinCategory=' in serialized and 'object' in serialized, serialized
        asset_type.import_text(serialized.replace('object', 'softobject', 1))
        assert 'softobject' in asset_type.export_text()
        assert lib.add_member_variable(bp, 'StockBuy', lib.get_array_type(asset_type))
        for name, output_type in [('QAStockCount', 'int'), ('QAStockPath', 'string')]:
            lib.add_function_graph(bp, name)
            edit = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, name)
            assert edit
            if name == 'QAStockPath':
                edit.add_graph_input_parameter('Index', lib.get_basic_type_by_name('int'))
            edit.add_graph_output_parameter('ReturnValue', lib.get_basic_type_by_name(output_type))
        assert lib.compile_blueprint(bp)

        for name in ('QAStockCount', 'QAStockPath'):
            graph = Graph(bp, name)
            result = next(node for node in graph.editor.list_all_nodes() if isinstance(node, u.K2Node_FunctionResult))
            slots = graph.get('StockBuy')
            if name == 'QAStockCount':
                value = graph.value('KismetArrayLibrary', 'Array_Length', TargetArray=slots)
            else:
                row = graph.call('KismetArrayLibrary', 'Array_Get', TargetArray=slots,
                                 Index=(graph.entry()[0], 'Index'))
                value = graph.value('KismetSystemLibrary', 'Conv_SoftObjectReferenceToString',
                                    SoftObjectReference=(row, 'Item'))
            graph.after(graph.entry(), result)
            graph.wire(result, 'ReturnValue', value)
        assert lib.compile_blueprint(bp)
        kind = lib.generated_class(bp)
        assert kind
        factory = u.DataAssetFactory()
        factory.set_editor_property('data_asset_class', kind)
        asset = self.create(SCHEDULE, kind, factory)
        assert asset.get_class() == kind
        return asset

    def texture(self, path):
        factory = u.Texture2DFactoryNew()
        for field in ('Width', 'Height'):
            self.scene.system.call_method('SetIntPropertyByName', (factory, field, 8))
        return self.create(path, u.Texture2D, factory)

    def set_fields(self, **values):
        for name, value in values.items():
            kind = {bool: 'Bool', int: 'Int', str: 'String'}[type(value)]
            self.scene.system.call_method(f'Set{kind}PropertyByName', (self.manager, name, value))
            assert self.manager.get_editor_property(name) == value, name

    def call(self, proc):
        return self.manager.call_method(f'Rgl{proc}3745', ())

    def read_stock(self):
        count = self.stock.call_method('QAStockCount', ())
        return [str(self.stock.call_method('QAStockPath', (i,))) for i in range(count)]

    def verify_stock(self, label, paths, *, bound):
        expected = [f'{path}.{path.rsplit("/", 1)[1]}' for path in paths] if bound else paths
        actual = self.read_stock()
        assert actual == expected, (label, actual, expected)
        assert self.manager.get_editor_property('RglShopBound3745') == bound, label
        assert self.manager.get_editor_property('RglShopOffers3745') == (len(expected) if bound else 0), label
        assert self.manager.get_editor_property('RglShopSchedule3745') == (self.stock if bound else None), label
        assert self.manager.get_editor_property('RglShopMerchantData3745') == (self.profile if bound else None), label
        loaded = list(self.manager.get_editor_property('RglShopLoadedOffers3745'))
        if bound:
            assert [asset.get_path_name() for asset in loaded] == expected
        else:
            assert not loaded
        self.report['stock'].append({'case': label, 'paths': actual, 'bound': bound})

    def verify_listeners(self):
        # Only the isolated editor project, two neutral engine characters
        # and empty ASCs are used here. Neither pawn has a gameplay ability.
        from encounters import GAS, add_asc, tag
        check_project()
        pawn, npc = self.scene.pawn, self.scene.spawn(u.Character, 2800)
        add_asc(pawn)
        add_asc(npc)
        self.scene.assign(self.manager, 'RglSmuggler3745', npc)
        self.set_fields(RglSmugglerReady3745=True)
        get = self.manager.get_editor_property
        watch = ['RglWatch' + name + '3745' for name in ('PlayerPrimary', 'MerchantPrimary', 'NpcEvent', 'NpcTag')]
        def seen(field):
            return get('RglVisit' + field + '3745')
        def notify(who, name, target):
            label = u.GameplayTag()
            label.import_text('(TagName="' + name + '")')
            assert name in label.export_text()
            data = u.GameplayEventData()
            data.set_editor_property('target', target)
            GAS.call_method('SendGameplayEventToActor', (who, label, data))
        primary = 'Event.Interact.Trigger.Primary'
        ability = 'Ability.NPC.Interact'
        try:
            self.call('ArmShopEvents')
            tasks = [get(k) for k in watch]
            assert all(tasks), tasks
            self.call('ArmShopEvents')
            assert [get(k) for k in watch] == tasks
            self.set_fields(RglPhase3745=4)
            notify(pawn, primary, npc)
            assert not seen('PlayerPrimary') and not seen('MerchantTarget')
            self.set_fields(RglPhase3745=10)
            notify(pawn, primary, pawn)
            assert seen('PlayerPrimary') and not seen('MerchantPrimary') and not seen('MerchantTarget')
            notify(npc, primary, npc)
            assert seen('MerchantPrimary') and seen('MerchantTarget') and not seen('MerchantHit')
            notify(pawn, ability, npc)
            assert seen('NpcEvent') and not seen('NpcInteractTagSeen')
            tag(pawn, ability)
            assert seen('NpcInteractTagSeen') and not seen('PanelSeen')
            tag(pawn, ability, False)
            self.call('ResetShopObservation')
            assert not any(get(k) for k in watch)
            notify(pawn, primary, npc)
            assert not seen('PlayerPrimary') and not seen('MerchantTarget')
            self.report['listeners'] = dict(tasks=len(tasks), phase_filtered=True, reset=True,
                                            player=True, npc=True, ability_event=True,
                                            ability_tag=True, target=True, real_panel=False)
        finally:
            self.call('StopShopEvents')
            self.set_fields(RglSmugglerReady3745=False)
            self.scene.assign(self.manager, 'RglSmuggler3745', None)

    def verify_visit(self, offer_count):
        # A cursor without a visible merchant must not imply a purchase or sale.
        slots = QA / 'User/Saved/SaveGames'
        assert slots.resolve() == slots and slots.is_relative_to(QA)
        slots.mkdir(exist_ok=True)
        path = slots / f'DNDRglVisit3745_{MATCH_KEY}_3.sav'
        assert path.resolve() == path and path.is_relative_to(QA) and not path.exists()
        before = self.read_stock()
        world = {}
        self.scene.setup(world)
        self.scene.assign(self.manager, 'RoundController3744', self.scene.pc)
        self.scene.assign(self.manager, 'RoundPawn3744', self.scene.pawn)
        self.scene.system.call_method('SetBoolPropertyByName', (self.scene.pc, 'bShowMouseCursor', True))
        try:
            self.call('ResetShopObservation')
            self.set_fields(RglPhase3745=4)
            self.call('ObserveShop')
            assert not path.exists()
            self.set_fields(RglPhase3745=10, RglGearNonce3745='qa-stale')
            self.call('ObserveShop')
            assert not path.exists()
            self.set_fields(RglGearNonce3745=NONCE)
            self.call('ResetShopObservation')
            self.call('ObserveShop')
            assert path.exists(), path
            snapshot = path.read_bytes()
            visit = u.GameplayStatics.load_game_from_slot(path.stem, 0)
            rows = list(visit.get_editor_property('Events'))
            assert rows[:9] == ['DND3745.RglVisit.1', MATCH_KEY, '412', DIGEST, '3', NONCE, '2',
                                'DesignDataItem:Id_Item_Bandage_2001', '47'], rows
            assert len(rows) == 15 and 'panelSeen=0;' in rows[9] and f'offers={offer_count};' in rows[9], rows
            assert 'cursorSeen=1;' in rows[9] and 'merchantReady=0;' in rows[9], rows
            for metric in ('interactTargetSeen', 'playerMerchantSeen', 'npcInteractTagSeen', 'npcCollisionSeen',
                           'playerPrimary', 'merchantPrimary', 'npcEvent', 'merchantTarget', 'merchantHit'):
                assert f'{metric}=0;' in rows[9], rows
            assert rows[10:] == ['cursor=1','panelOpen=0','panels=0','items=0','scans=1'], rows
            for _ in range(3):
                self.call('ObserveShop')
            assert path.read_bytes() == snapshot
            assert self.manager.get_editor_property('RglVisitSaves3745') == 1
            assert not self.manager.get_editor_property('RglShopPanelOpen3745')
            self.call('ResetShopObservation')
            assert self.manager.get_editor_property('RglVisitSaves3745') == 0
            assert self.read_stock() == before
            self.report['observation'] = dict(cursor_without_merchant=rows[9:], writes=1, protected_stock=True)
            self.verify_listeners()
            assert self.read_stock() == before
        finally:
            if path.exists():
                assert path.resolve() == path and path.read_bytes().startswith(b'GVAS')
                path.unlink()

    def run(self):
        self.scene = NeutralWorld(QA)
        kind = u.EditorAssetLibrary.load_blueprint_class(ROOT)
        assert kind and kind.get_name() == 'BP_DNDRglRun3745_C'
        self.manager = self.scene.actors.spawn_actor_from_class(kind, u.Vector(), transient=True)
        assert self.manager and self.manager.has_authority()
        self.scene.spawned.append(self.manager)
        self.report['manager'] = self.manager.get_class().get_path_name()
        self.stock = self.schedule()
        self.set_fields(PlanMatch=MATCH_KEY, PlanGeneration='412', PlanDigest=DIGEST,
                        RglGearMatch3745=MATCH_KEY, RglGearGeneration3745='412', RglGearDigest3745=DIGEST,
                        RglStage3745=3, RglGearStage3745=3, RglPhase3745=10, RglNonce3745=NONCE,
                        RglGearNonce3745=NONCE, RglGearOption3745=2, RglGearItem3745='DesignDataItem:Id_Item_Bandage_2001',
                        RglGearRequestId3745=47, PlanReady=True, RglActive3745=True, RglOnHold3745=True,
                        RglRoomState=0, EndingRound3744=False)
        supplies = [path.partition('.')[0] for path in supply_paths()]
        assert len(supplies) == len(set(supplies)) == 33
        assert all(path.startswith('/Game/DNDLocal/Roguelike/Stock/DA_RglSupply_') for path in supplies)
        for path in supplies[:-1]:
            self.texture(path)

        self.call('BindShelf')
        self.verify_stock('missing-native-profile', [], bound=False)
        self.profile = self.texture(PROFILE)

        self.call('BindShelf')
        self.verify_stock('missing-mandatory-supply', [], bound=False)
        self.texture(supplies[-1])

        for label, field, invalid in (
            ('outside-rest-phase', 'RglPhase3745', 4),
            ('outside-shop-stage', 'RglStage3745', 4),
            ('final-stage', 'RglStage3745', 15),
            ('not-on-hold', 'RglOnHold3745', False),
            ('round-ending', 'EndingRound3744', True),
            ('plan-not-ready', 'PlanReady', False),
        ):
            previous = self.manager.get_editor_property(field)
            self.set_fields(**{field: invalid})
            self.call('BindShelf')
            self.verify_stock(label, [], bound=False)
            self.report['rejected'].append(label)
            self.set_fields(**{field: previous})

        original = original_stock_paths()
        for stage in (3, 6, 9, 12):
            self.set_fields(RglStage3745=stage, RglGearStage3745=stage)
            self.call('BindShelf')
            self.verify_stock(f'stage-{stage}-stock', supplies, bound=True)
            self.call('RestoreShelf')
            self.verify_stock(f'stage-{stage}-restore', original, bound=False)

        self.set_fields(RglStage3745=3, RglGearStage3745=3)
        self.call('BindShelf')
        self.verify_stock('valid-bound-stock', supplies, bound=True)
        self.call('BindShelf')
        self.verify_stock('repeat-bind', supplies, bound=True)
        self.verify_visit(len(supplies))
        self.verify_stock('unchanged-after-observation', supplies, bound=True)
        self.call('RestoreShelf')
        self.verify_stock('final-restore', original, bound=False)
        self.call('RestoreShelf')
        self.verify_stock('repeat-restore', original, bound=False)

    def close(self):
        try:
            try:
                if self.manager:
                    self.call('RestoreShelf')
            finally:
                if self.scene:
                    self.scene.close()
        finally:
            for package in self.created:
                assert not self.package_file(package).exists(), package


def main():
    content = check_project()
    report = dict(success=False, game_client=False, saved_assets=False, stock=[], rejected=[])
    fixture = MerchantFixture(report, content)
    try:
        try:
            fixture.run()
        finally:
            fixture.close()
        report['success'] = True
    except Exception:
        report['failure'] = traceback.format_exc()
        raise
    finally:
        OUT.write_text(json.dumps(report, indent=2), encoding='utf8')


if __name__ == '__main__':
    main()

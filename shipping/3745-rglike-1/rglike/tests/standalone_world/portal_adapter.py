"""Build a test-only copy of the neutral manager bound to a no-gameplay portal."""
import hashlib
import json
from pathlib import Path
import sys
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fixture_manager as base
from make_maps import check_project, WORK, QA

INFO = WORK / 'fixture-portal.json'
root = '/Game/RglQA/Portal/'
GATE = root + 'BP_PedestalPortalScrollEscape'
SPAWNER = root + 'BP_QAGateSpawner'
DATA = root + 'QA_GateData'
ASSET_ROOT = '/Game/RglQA/BP_QACampaign_'
BEGIN = 'g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "SpawnRglExit3745")'
END = 'g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ReadRglExitAcceptance3745")'


def variant():
    check_project()
    source, info = base.variant()
    start = source.index(BEGIN)
    stop = source.index(END, start)
    block = source[start:stop]
    design = '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollEscape.Id_Props_PedestalPortalScrollEscape'
    original = block
    block = base.replace(block, design, DATA + '.QA_GateData')
    assert block.count('spawner_class') == 2 and 'qa_spawner' not in block
    block = block.replace('spawner_class', 'qa_spawner_class')
    block = base.replace(block, 'class_path = qa_spawner_class.get_path_name()',
                         f'qa_spawner_class = u.EditorAssetLibrary.load_blueprint_class("{SPAWNER}")\n'
                         'class_path = qa_spawner_class.get_path_name()')
    assert block.count('SaveGameToSlot') == 1 and 'IsValidPrimaryAssetId' in block
    source = base.replace(source, original, block)
    signature = hashlib.sha256(source.encode('utf8'))
    assets = {}
    for path in (DATA, SPAWNER, GATE):
        item = QA / 'Content' / (path.removeprefix('/Game/') + '.uasset')
        assert item.resolve() == item and item.is_file() and item.is_relative_to(QA / 'Content' / 'RglQA')
        digest = hashlib.sha256(item.read_bytes()).hexdigest()
        assets[path] = digest
        signature.update(bytes.fromhex(digest))
    asset = ASSET_ROOT + signature.hexdigest()[:16]
    source = base.replace(source, 'asset = "' + info['asset'] + '"', 'asset = "' + asset + '"')
    info['asset'] = asset
    info['fixture_sha256'] = base.digest(source)
    info['substitutions'].extend(['QA PrimaryAssetLabel', 'neutral QA SpawnProps implementation'])
    info['portal_assets'] = assets
    return source, info


def run():
    source, report = variant()
    asset = report['asset']
    if not u.EditorAssetLibrary.does_asset_exist(asset):
        origin = base.Q / 'ue/author.py'
        preamble = origin.read_text(encoding='utf8').split('source=compose(')[0]
        env = {'__file__':str(origin), '__name__':'qa_campaign_manager'}
        exec(compile(preamble, str(origin), 'exec'), env)
        env['WORK'] = WORK
        env['rgl_input_class'] = u.EditorAssetLibrary.load_blueprint_class(base.INPUT)
        assert env['rgl_input_class']
        local = WORK/'fixture-campaign.py'
        assert local.resolve() == QA/'Saved/Package3744/fixture-campaign.py'
        local.write_text(source, encoding='utf8')
        exec(compile(source, str(local), 'exec'), env)
        assert env['bp'].get_path_name().split('.')[0] == asset
    cls = u.EditorAssetLibrary.load_blueprint_class(asset)
    assert cls and cls.get_path_name().startswith(asset+'.')
    INFO.write_text(json.dumps(report, indent=2), encoding='utf8')


if __name__ == '__main__':
    run()

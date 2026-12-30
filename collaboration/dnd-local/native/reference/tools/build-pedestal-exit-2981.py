"""Bounded common-pedestal blue-door candidate, reusing existing Zen builders.

Normal overlap entrypoints in this client are stubs (2939,2976). This candidate
uses the common pedestal's existing local-mode dispatch; no invented extraction
event, qualification result, movement lock, fade, travel or settlement code.
"""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'runtime/refectory-pedestal-exit-2981'


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'tools' / filename)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def main():
    spawner = module('spawner2882', 'build-refectory-portal-spawner-2882.py')
    activation = module('activation2925', 'build-blue-activation-2925.py')
    spawn_bytes, spawn_report = spawner.build_variant(spawner.read_package(spawner.SOURCE),
        'Escape', 'Id_Props_PedestalPortalScrollEscape')
    ability_name = 'GA_PedestalPortalScroll_Activate1'
    source = ROOT / f'research/evidence/{ability_name}-zen-header-study-20261028.bin'
    ability_bytes, ability_report = activation.build_activation(source.read_bytes(),
        'af0344b89c02f2ca916081f185661379685362afedff603e2a494beebbfd691f')
    OUT.mkdir(exist_ok=False)
    (OUT / 'Escape.uasset').write_bytes(spawn_bytes)
    (OUT / f'{ability_name}.uasset').write_bytes(ability_bytes)
    (OUT / 'resource-change.json').write_text(json.dumps({
        'spawner': spawn_report, 'activation': ability_report,
        'mapBytesChanged': False, 'placements': 'same 22 original floor spawners',
        'nativeProps': 'Id_Props_PedestalPortalScrollEscape',
        'tutorialAutoRiseVariantUsed': False,
        'nativeLocalDispatchRequired': True,
        'tutorialCompletionDataDependencies': 'existing native handler; runtime qualification unknown',
        'extractionOrTravelLogicPatched': False,
        'deployed': False, 'runtimeValidated': False,
    }, indent=2), encoding='utf-8')
    print(OUT)


if __name__ == '__main__':
    main()

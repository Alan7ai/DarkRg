"""Preselect one original Bath and one original Stables point for a layout round."""
import argparse
import hashlib
import json
import random
import re
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'research/evidence/two-module-stables-20261107/a-portal-spawner-reference-candidates.json'


def plan(generation, nonce, seed):
    if not 0 < generation <= 0xffffffff or not 0 < nonce <= 0xffffffffffffffff:
        raise ValueError('Nonzero native generation and controller nonce required')
    points = json.loads(EVIDENCE.read_text(encoding='utf-8'))
    rng = random.Random(seed)
    output = {'nonce': str(nonce), 'generation': generation, 'seed': str(seed), 'blocks': []}
    for module, key in (('Bath', 'bathActorNumber'), ('Stables_02', 'stablesActorNumber')):
        source = points[module]
        if hashlib.sha256((ROOT / source['source']).read_bytes()).hexdigest() != source['sha256']:
            raise ValueError(f'Native placement evidence changed for {module}')
        row = rng.choice(sorted(source['rows'], key=lambda point: point['index']))
        actor_number = int(re.fullmatch(r'BP_GameSpawner_C_(\d+)', row['name'])[1]) + 1
        output[key] = actor_number
        output['blocks'].append({
            'module': module, 'actor': row['name'], 'export': row['index'],
            'sourceSHA256': source['sha256'],
        })
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--generation', type=int, required=True)
    parser.add_argument('--nonce', type=int, required=True)
    parser.add_argument('--seed', type=int)
    args = parser.parse_args()
    if not args.output.resolve().is_relative_to(ROOT):
        raise ValueError('Output must stay in DND')
    result = plan(args.generation, args.nonce,
                  secrets.randbits(64) if args.seed is None else args.seed)
    with args.output.open('x', encoding='utf-8') as output:
        json.dump(result, output, indent=2)
        output.write('\n')


if __name__ == '__main__':
    main()

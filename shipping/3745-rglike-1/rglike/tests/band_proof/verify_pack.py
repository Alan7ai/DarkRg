"""Read back the release container and compare its T3 rows to the independent native snapshot."""
from collections import Counter
import json
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(BASE / 'framework/ue'), str(BASE / 'rglike')]
from ruins import nightmare as nm


def inspect_pack():
    toc = BASE / 'runtime/lower-floor-3744/gameplay/pakchunk3744-Windows_22_P.utoc'
    old, pools = nm.plan()
    _, expected = nm.prepare()
    verified = nm.verify(toc, expected)
    totals = Counter()
    per_floor = {}
    for f, high in nm.HIGH.items():
        n = Counter()
        for name, mapping in pools.items():
            if high not in mapping:
                continue
            live = expected[name]['rows']
            original = old[name]['rows']
            assert live[:len(original)] == original, (f, name)
            source = [r for r in original if high in r['grades']]
            private = [r for r in live if r['grades'] == [high + nm.SHIFT]]
            assert len(source) == len(private) > 0
            n['pools'] += 1
            for a, b in zip(source, private, strict=True):
                # Compare all fields except the monster (or spider pot) and band.
                subject = 'monster' if a['monster'] else 'props'
                assert a == {**b, 'grades': a['grades'], subject: a[subject]}, (name, a, b)
                n['rows'] += 1
                if not a['rate'] or not nm.creature(a):
                    assert b[subject] == a[subject]
                    n['other'] += 1
                    continue
                assert nm.family(a) == nm.family(b) and nm.creature(b).endswith('_Nightmare'), (name, a, b)
                n['nightmare'] += 1
                n['promoted'] += int(nm.creature(a) != nm.creature(b))
                n['pots'] += int(subject == 'props')
        per_floor[f] = dict(n)
        totals.update(n)
    assert len(verified) == 43 and totals['pools'] == 64 and totals['nightmare'] == 157
    assert totals['rows'] == 163 and totals['other'] == 6
    assert totals['promoted'] == 81 and totals['pots'] == 6
    originals = sum(len(old[name]['rows']) for name in verified)
    assert originals == 632
    return dict(assets=len(verified), originalRows=originals, totals=dict(totals),
                floors=per_floor, readback=True, gameLaunched=False)


if __name__ == '__main__':
    print(json.dumps(inspect_pack(), ensure_ascii=False, indent=2))

"""Offline regression for the generated graph helpers. No UE process required."""
import ast
from math import dist
import random
import runpy
import unittest

from review import GROUPS, CANDIDATE, estimate


AUTHOR = runpy.run_path(str(CANDIDATE / 'framework/ue/range_author.py'))
SCRIPT = AUTHOR['build']()
TRIAL = ('Sight', 'Steering')


def helpers(namespace):
    # Execute the generated helper bodies with the small set of synchronous
    # operations they emit. UE pin wiring is checked separately by range_check.
    functions = [f for f in ast.parse(SCRIPT).body if isinstance(f, ast.FunctionDef) and
                 f.name in ('range_index', 'range_keep_unique', 'range_contains', 'split_range')]
    exec(compile(ast.Module(functions, type_ignores=[]), 'range helpers', 'exec'), namespace)
    return namespace


def branch(active, condition):
    return active and condition, active and not condition


def execute(active, operation):
    if active:
        operation()
    return active


def set_op(owner, method, TargetSet, **args):
    assert owner == 'BlueprintSetLibrary'
    if method == 'Set_Contains':
        return args['ItemToFind'] in TargetSet
    if method == 'Set_AddItems':
        return lambda: TargetSet.update(args['NewItems'])
    if method == 'Set_Add':
        return lambda: TargetSet.add(args['NewItem'])
    assert method == 'Set_Clear'
    return TargetSet.clear


class RangeTests(unittest.TestCase):
    def test_authored_path(self):
        compile(SCRIPT, 'manager', 'exec')
        compile(AUTHOR['start'](), 'bootstrap', 'exec')
        self.assertEqual(SCRIPT.count('src=range_index(src,group,restore_all)'), 2)
        self.assertEqual(SCRIPT.count('=range_batch('), 2)
        self.assertEqual(SCRIPT.count('=split_range('), 3)
        self.assertNotIn('arr("Contains"', SCRIPT)
        self.assertNotIn('arr("AddUnique",get("Kept', SCRIPT)
        self.assertEqual(SCRIPT.count('bootstrap_candidates(src)'), 1)
        self.assertIn('TickInterval="1"', SCRIPT)
        self.assertIn('RefreshActiveGear3745', SCRIPT)
        self.assertIn('finish=join(env_done,inactive)', SCRIPT)
        self.assertIn('end_done=reconcile_trial(end_done,group,True)', SCRIPT)

    def test_index_and_order(self):
        rng = random.Random(3745)
        for group in GROUPS:
            kept, seen, index = [], set(), set()
            fields = {'RangeIndex'+group:index, 'Kept'+group:kept, 'RangeSeen'+group:seen}
            api = helpers(dict(get=fields.__getitem__, trial_components=TRIAL,
                               fun=set_op, pure=set_op, branch=branch, chain=execute,
                               join=lambda *paths:any(paths), arr=lambda op,items,x:lambda:items.append(x)))
            owned = []
            for step in range(18):
                kept.clear()
                # Native objects originally off must stay untouched. Remove
                # expired refs, skip near entries and simulate player loss.
                active = set(rng.sample(range(512), 160))
                valid = set(rng.sample(range(512), 480))
                far = rng.sample(range(512), 460) if step not in (5, 12) else []
                if group in TRIAL:
                    far += far[::3]
                eligible = [x for x in far if x in valid and (x in active or x in owned)]
                for item in far:
                    if item not in valid or not (item in active or api['range_contains'](group,item)):
                        continue
                    if group in TRIAL:
                        api['range_keep_unique'](True,group,item)
                    else:
                        kept.append(item)
                self.assertEqual(kept, list(dict.fromkeys(eligible)))
                api['range_index'](True,group,False)
                self.assertFalse(seen)
                self.assertEqual([x for x in owned if x in valid and not api['range_contains'](group,x)],
                                 [x for x in owned if x in valid and x not in eligible])
                owned = list(kept)
            api['range_index'](True,group,True)
            self.assertFalse(index)

    def test_distance_band(self):
        def math(name, **kwargs):
            if name == 'Vector_DistanceSquared':
                return dist(kwargs['V1'],kwargs['V2']) ** 2
            self.assertEqual(name,'Greater_DoubleDouble')
            return kwargs['A'] > float(kwargs['B'])
        for limit in (800,1600):
            api = helpers(dict(get=lambda key:(0,0,0), math=math, branch=branch, join=lambda *p:any(p),
                               far_position=lambda p:dist(p,(0,0,0))>limit))
            for d in (0,799,800,800.001,999,1599,1600,1600.001,40000):
                for point in ((-d,0,0),(0,0,d)):
                    self.assertEqual(api['split_range'](True,point),(d>limit,d<=limit))

    def test_complexity(self):
        a,b = [estimate(dict.fromkeys(GROUPS,n)) for n in (256,512)]
        self.assertGreater(b['previousArrayComparisons'],3*a['previousArrayComparisons'])
        for key in ('currentHashLookups','currentHashInsertions'):
            self.assertEqual(b[key], 2*a[key])


if __name__ == '__main__':
    unittest.main()

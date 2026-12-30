"""Exercise the backend's published bytes with the same C++ input structures."""
import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PROJECT = ROOT.parents[1]
sys.path.insert(0,str(ROOT/'framework/native'))
import class_preparations

def verify():
    env = dict(os.environ,ZIG_GLOBAL_CACHE_DIR=str(ROOT/'qa/.zig-global'),
               ZIG_LOCAL_CACHE_DIR=str(ROOT/'qa/.zig-local'))
    zig = PROJECT/'tools/portable/zig-x86_64-windows-0.14.1/zig.exe'
    with tempfile.TemporaryDirectory(dir=ROOT/'qa',prefix='verify-preparations-') as scratch:
        out = Path(scratch)
        sample = out/'input.bin'
        selected = out/'selected.bin'
        class_preparations.prepare(PROJECT/'collaboration/dnd-local/native/reference/runtime',out)
        subprocess.run(['node',str(HERE/'record.test.cjs'),'--fixture',str(sample)],check=True,stdout=subprocess.DEVNULL)
        subprocess.run(['node',str(HERE.parent/'class-kits/roundtrip.test.cjs'),'--fixture',str(selected)],
                       check=True,stdout=subprocess.DEVNULL)
        stride = 64 + 608 + 0x9000
        fixtures, actual = sample.read_bytes(), selected.read_bytes()
        assert len(fixtures) == 12 * stride and len(actual) == 10 * stride
        for i in range(10):
            start = i * stride + 64 + 608 + 0x8390
            assert fixtures[start:(i+1)*stride] == actual[start:(i+1)*stride]
        # Feed the native test the ten complete selections made by the local
        # lobby, then the sparse wizard and deliberately empty druid records.
        selected.write_bytes(actual + fixtures[len(actual):])
        exe=out/'roundtrip.exe'
        subprocess.run([str(zig),'cc','-x','c++','-std=c++17','-O2','-fno-rtti','-fno-exceptions',
                        '-I',str(out),str(HERE/'roundtrip.cpp'),'-o',str(exe)],env=env,check=True)
        results = [json.loads(subprocess.check_output([str(exe),str(batch)]))
                   for batch in (sample,selected)]
        if results[0]!=results[1]:
            raise AssertionError(results)
        result=results[0]
        if result['records']!=12 or result['allocations']<=0 or result['allocations']!=result['frees']:
            raise AssertionError(result)
        print(json.dumps(dict(result, batches=2, lobbySelections=10, matchedPreparationRecords=10)))

if __name__=='__main__':
    verify()

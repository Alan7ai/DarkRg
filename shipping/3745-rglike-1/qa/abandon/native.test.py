"""Compile the production round reset and source reader with simulated files."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
CANDIDATE = HERE.parents[1]
PROJECT = CANDIDATE.parents[1]
NATIVE = CANDIDATE / 'framework/native'
REFERENCE = PROJECT / 'collaboration/dnd-local/native/reference/tools'
ZIG = PROJECT / 'tools/portable/zig-x86_64-windows-0.14.1/zig.exe'
sys.path.insert(0, str(NATIVE))
from client_sources import layout_header


def main():
    with tempfile.TemporaryDirectory(dir=PROJECT / 'out', prefix='abandon-native-') as directory:
        work = Path(directory)
        header = REFERENCE / 'map-ui-3701-round.hpp'
        (work / header.name).write_text(layout_header(header.read_text(encoding='utf-8-sig')), encoding='utf-8')
        # Layout generation is outside this test. Supply only its declarations.
        (work / 'round-catalog.generated.inc').write_text(
            'constexpr ModuleSpec Catalog[1]{};\n'
            'constexpr unsigned CatalogCount=1;\n'
            'inline bool ValidPortal(unsigned,unsigned,unsigned) { return false; }\n', encoding='utf-8')
        executable = work / 'abandon-native.exe'
        env = dict(os.environ, ZIG_LOCAL_CACHE_DIR=str(work / 'cache'),
                   ZIG_GLOBAL_CACHE_DIR=str(PROJECT / 'tools/zig-global-cache'))
        subprocess.run([ZIG, 'c++', '-std=c++17', '-O2', '-I', work, '-I', NATIVE,
                        HERE / 'native.test.cpp', '-o', executable], cwd=work, env=env, check=True)
        subprocess.run([executable], cwd=work, check=True)


if __name__ == '__main__':
    main()

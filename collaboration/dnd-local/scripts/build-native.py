"""Compile selected native adapters on a hash-locked accepted client, offline."""
import argparse, hashlib, importlib.util, json, os, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT/'native'))
import linker, pe

def sha(data): return hashlib.sha256(data).hexdigest()
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-root',type=Path,required=True)
    parser.add_argument('--zig',required=True)
    parser.add_argument('--module',action='append',required=True,help='Module name in native/modules.json; repeat or use all')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    output=args.output.resolve()
    if not output.is_relative_to(ROOT/'out') or output.exists():
        parser.error('Use a new directory below this checkout/out')
    config=json.loads((ROOT/'native/modules.json').read_bytes())
    source=args.game_root.resolve()/'Client/DungeonCrawler/Binaries/Win64/DungeonCrawler.exe'
    parent=source.read_bytes()
    if sha(parent)!=config['baselineSHA256']: raise ValueError('Unsupported baseline EXE; no writes performed')
    zig=str(Path(args.zig).resolve())
    if subprocess.check_output([zig,'version'],text=True).strip()!='0.14.1': raise ValueError('Zig 0.14.1 required')
    selected=list(config['modules']) if args.module==['all'] else args.module
    if len(selected)!=len(set(selected)) or any(m not in config['modules'] for m in selected): raise ValueError('Unknown/duplicate module')
    output.mkdir(parents=True)
    sys.path.insert(0,str(ROOT/'native/reference/tools'))
    import importlib
    generated=importlib.import_module('map-ui-3701-build-repeat')
    generated.TOOLS=ROOT/'native/reference/tools'
    catalog=json.loads((ROOT/'Server/Assets/layout-catalog.json').read_bytes())
    catalog['moduleType']=5
    generated.CATALOG=output/'native-layout-catalog.json'
    generated.CATALOG.write_text(json.dumps(catalog),encoding='utf-8')
    generated.prepare_sources(output)
    registry_path=ROOT/'native/reference/tools/affix-rework-3711-registry.py'
    spec=importlib.util.spec_from_file_location('operation_registry',registry_path)
    registry=importlib.util.module_from_spec(spec); spec.loader.exec_module(registry)
    operations=registry.load_registry((ROOT/'Server/backend/config/affix-rework-3711-operations.v1.json').read_bytes())
    (output/'affix-rework-3711-operations.hpp').write_text(registry.cpp_registry(operations,include_art=True),encoding='utf-8')
    image=parent
    reports=[]
    env=dict(os.environ,ZIG_LOCAL_CACHE_DIR=str(output/'zig-local'),ZIG_GLOBAL_CACHE_DIR=str(ROOT/'.cache/zig-native'))
    for name in selected:
        module=config['modules'][name]
        cpp=ROOT/'native'/module['source']; obj=output/(name+'.obj')
        command=[zig,'c++','-target','x86_64-windows-gnu','-std=c++17','-O2','-ffreestanding',
                 '-fno-builtin','-fno-exceptions','-fno-rtti','-fno-stack-protector','-mno-stack-arg-probe',
                 '-I',str(output),'-I',str(ROOT/'native/reference/tools'),'-c',str(cpp),'-o',str(obj)]
        compiled=subprocess.run(command,env=env,capture_output=True,text=True)
        (output/(name+'.log')).write_text(compiled.stdout+compiled.stderr,encoding='utf-8')
        compiled.check_returncode()
        for hook in module['hooks']:
            expected=bytes.fromhex(hook['expected']); at=pe.offset(image,int(hook['rva'],16),len(expected))
            if image[at:at+len(expected)]!=expected: raise ValueError('Hook mismatch: '+hook['rva'])
        # The accepted image already reserves metadata space. The linker checks
        # capacity before each append; never move virtual addresses to make room.
        prepared,growth=image,{'bytes':0,'reusedReservedSpace':True}
        patched=bytearray(prepared)
        linker.CALLS=tuple((int(h['rva'],16),h['expected'][:10],h['symbol']) for h in module['hooks'])
        report=linker.link(patched,obj.read_bytes())
        for hook,change in zip(module['hooks'],report['patches'],strict=True):
            at=change['fileOffset']; patched[at]=hook['opcode']
            length=len(bytes.fromhex(hook['expected']))
            if length>5: patched[at+5:at+length]=b'\x90'*(length-5)
            change.update(before=hook['expected'],after=patched[at:at+length].hex(),symbol=hook['symbol'])
        report.update(module=name,source=module['source'],sourceSHA256=sha(cpp.read_bytes()),unwindGrowth=growth)
        reports.append(report); image=bytes(patched)
    executable=output/'DungeonCrawler.exe'
    executable.write_bytes(image)
    linker.check_mapping(executable)
    receipt={'schemaVersion':1,'inputSHA256':sha(parent),'outputSHA256':sha(image),'modules':reports,
             'gameStarted':False,'clientAcceptance':'required after a source change',
             'rollback':'Restore the unchanged accepted EXE from your external baseline copy.'}
    (output/'native-build.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'output':str(executable),'sha256':sha(image),'modules':selected}))

if __name__=='__main__': main()


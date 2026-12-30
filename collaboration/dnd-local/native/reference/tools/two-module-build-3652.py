from pathlib import Path
import subprocess,os,hashlib,json
root=Path(__file__).resolve().parents[1]
out=root/'runtime/tutorial-inventory-input-3652';out.mkdir(exist_ok=True)
env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR=str(root/'tools/zig-global-cache'),ZIG_LOCAL_CACHE_DIR=str(root/'tools/zig-local-cache'))
cmd=[str(root/'tools/portable/zig-x86_64-windows-0.14.1/zig.exe'),'c++','-target','x86_64-windows-gnu','-std=c++17','-O2','-ffreestanding','-fno-builtin','-fno-exceptions','-fno-rtti','-fno-stack-protector','-mno-stack-arg-probe','-DDND_ROLE_CLASS_INPUT','-DDND_ROLE_LOADOUT','-c','tools/two-module-observation-3652.cpp','-o',str(out/'core.obj')]
subprocess.run(cmd,cwd=root,env=env,check=True)
for kind,args in [('relocate',['--tutorial-native-init','--tutorial-version','3652']),('package',['--native-init','--native-version','3652','--parent','runtime/runs/InventoryRoundtrip-20261106-104914287/DungeonCrawler.parent.exe'])]:
 subprocess.run([os.sys.executable,str(root/'tools'/f'two-module-{kind}-3652.py'),*args],cwd=root,check=True)
manifest=root/'runtime/tutorial-inventory-candidate-3652/manifest.json'
m=json.loads(manifest.read_text());m.update(diagnosticOnly=True,observationRva=0x14561000,observationBytes=72,defaultObservationEnabled=False,source='tools/two-module-observation-3652.cpp',sourceSHA256=hashlib.sha256((root/'tools/two-module-observation-3652.cpp').read_bytes()).hexdigest(),gameLaunched=False)
manifest.write_text(json.dumps(m,indent=2))



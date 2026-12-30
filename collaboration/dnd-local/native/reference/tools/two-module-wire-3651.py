from pathlib import Path
import json,hashlib
r=Path(__file__).resolve().parents[1];m=json.loads((r/'runtime/tutorial-inventory-candidate-3651/manifest.json').read_text());b=(r/'runtime/tutorial-inventory-candidate-3651/DungeonCrawler.exe').read_bytes();s=m['sections'][1];h=hashlib.sha256(b[s['raw']:s['raw']+s['virtualSize']]).hexdigest();old='7df9b21582f15a211fa8d40672695de4717c93176bc4fe6617f591efb7b65c7e';new=m['patchedSHA256']
t=(r/'runtime/SelectedRoleRecord748.cs').read_text().replace(old,new).replace('hitCatalog?41276:',f"hitCatalog?{s['virtualSize']}:").replace('797ff639be8c9edfc80dda6994cb17d9cfd9152163111068cd0fd63d49882835',h).replace('hitCatalog?352362448:',f"hitCatalog?{m['bridgeRva']}:")
(r/'runtime/TwoModuleSelectedRole3651.cs').write_text(t)
t=(r/'runtime/Watch-TutorialInventory3037.ps1').read_text().replace('3622','3651').replace(old,new).replace('SelectedRoleRecord748.cs','TwoModuleSelectedRole3651.cs')
(r/'runtime/Watch-TwoModuleObservation3651.ps1').write_text(t)
p=r/'runtime/Start-TwoModuleObservation3651.ps1';p.write_text(p.read_text().replace('Watch-TutorialInventory3037.ps1','Watch-TwoModuleObservation3651.ps1'))
print(s,m['bridgeRva'],h)

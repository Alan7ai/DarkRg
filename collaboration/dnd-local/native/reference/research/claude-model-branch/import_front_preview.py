import json
from pathlib import Path
import unreal

project = Path(unreal.Paths.project_dir())
task = unreal.AssetImportTask()
task.filename = str(project / "ClaudeFrontPreview.glb")
task.destination_path = "/Game/ClaudeFrontPreview"
task.automated = True
task.save = True
task.replace_existing = False
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
assets = []
for path in unreal.EditorAssetLibrary.list_assets("/Game/ClaudeFrontPreview", recursive=True):
    obj = unreal.EditorAssetLibrary.load_asset(path)
    assets.append({"path": path, "class": obj.get_class().get_name() if obj else None})
(project / "import-front-preview-result.json").write_text(json.dumps(assets, indent=2), encoding="utf-8")
if sum(row["class"] == "SkeletalMesh" for row in assets) != 1:
    raise RuntimeError("Import did not produce a SkeletalMesh")






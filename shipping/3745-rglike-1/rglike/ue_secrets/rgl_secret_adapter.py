"""Legacy authoring import. Runtime generation and offline fixtures share one source."""
from pathlib import Path
import sys

UE = Path(__file__).resolve().parents[2] / "framework/ue"
if str(UE) not in sys.path:
    sys.path.insert(0, str(UE))
from shared_runtime.switches.rgl_secret_adapter import (
    binding_rows, original_intermediate, watcher_rules, trigger_class_path,
    declarations_source, helpers_source, binding_repairs, body_source,
)

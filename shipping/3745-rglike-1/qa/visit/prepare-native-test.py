"""Build test inputs from the same courier adapter used by the client build."""
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
candidate = here.parents[1]
workspace = candidate.parents[1]
sys.path.insert(0, str(candidate / 'framework/native'))
import client_sources
import compile_gameplay

# The pinned source is read only. The test's generated files stay under qa.
compile_gameplay.ROOT = workspace
generated = client_sources.courier()
begin = generated.index('using dnd_round3701::CourierStage;')
end = generated.index('bool OpenCourierBox(', begin)
(here / 'courier-acquire.generated.inc').write_text(generated[begin:end], encoding='utf8')
source = workspace / 'tools/map-ui-3701-round.hpp'
(here / 'map-ui-3701-round.hpp').write_text(client_sources.layout_header(source.read_text(encoding='utf-8-sig')), encoding='utf8')
(here / 'native_courier.generated.cpp').write_text(generated, encoding='utf8')

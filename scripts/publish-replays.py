"""Publish validated, synthetic local acceptance runs as public replay examples."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.online.contracts import validate_export
from core.online.environment import ENGINE_VERSION

for source, target, policy in [
    ("live-run.json", "online-example.json", "heuristic"),
    ("learned-run.json", "learned-example.json", "gnn-mappo"),
]:
    data = validate_export(
        json.loads((Path("runs/acceptance") / source).read_text(encoding="utf-8"))
    )
    if (
        data["config"]["engine_version"] != ENGINE_VERSION
        or data["snapshot"]["policy"]["name"] != policy
    ):
        raise ValueError("Unexpected acceptance source")
    (Path("web/data") / target).write_text(
        json.dumps(data, separators=(",", ":")), encoding="utf-8"
    )
    print(target, data["snapshot"]["status"], data["metrics"]["delivered"])

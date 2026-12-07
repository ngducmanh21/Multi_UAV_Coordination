"""Verify paused recovery after restarting the locally owned acceptance backend."""

import json
import time
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import httpx
from core.online.contracts import validate_export
from core.online.environment import ENGINE_VERSION


def main():
    token = Path("runs/service/local-token.txt").read_text().strip()
    before = json.loads(Path("runs/acceptance/pre-restart.json").read_text())
    with httpx.Client(
        base_url="http://127.0.0.1:8000",
        headers={"Authorization": "Bearer " + token},
        timeout=30,
    ) as client:

        def get(path):
            response = client.get(path)
            response.raise_for_status()
            return response.json()

        health = get("/api/system")
        assert health["engine_version"] == ENGINE_VERSION
        after = get("/api/snapshot")
        assert (
            after["run_id"] == before["run_id"] and after["control_state"] == "paused"
        )
        assert after["sim_time"] == before["sim_time"]
        assert (
            after["policy"]["checkpoint_sha256"]
            == before["policy"]["checkpoint_sha256"]
        )
        for left, right in zip(before["vehicles"], after["vehicles"]):
            for field in (
                "uav_id",
                "position",
                "energy_wh",
                "cargo",
                "edge",
                "service",
            ):
                assert left[field] == right[field], field
        response = client.post("/api/control/resume")
        response.raise_for_status()
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            current = get("/api/snapshot")
            if current["control_state"] == "ended":
                break
            time.sleep(0.2)
        else:
            raise TimeoutError("Learned run did not finish")
        result = validate_export(get("/api/export"))
        Path("runs/acceptance/learned-run.json").write_text(
            json.dumps(result), encoding="utf-8"
        )
        path = Path("docs/online/acceptance-results/service-check.json")
        evidence = json.loads(path.read_text())
        evidence.update(
            paused_recovery_verified=True,
            auto_resume=False,
            learned_status=result["snapshot"]["status"],
            learned_failure_reason=result["snapshot"].get("failure_reason"),
            learned_metrics=result["metrics"],
        )
        path.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(evidence), flush=True)


if __name__ == "__main__":
    main()

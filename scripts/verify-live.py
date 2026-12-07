"""Exercise the documented acceptance demo against a running local backend."""

import asyncio
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import httpx
import websockets
from core.online.contracts import validate_export


def main():
    token = Path("runs/service/local-token.txt").read_text().strip()
    base = "http://127.0.0.1:8000"
    client = httpx.Client(
        base_url=base, headers={"Authorization": "Bearer " + token}, timeout=30
    )

    def call(method, path, body=None):
        response = client.request(method, path, json=body)
        response.raise_for_status()
        return response.json()

    assert httpx.get(base + "/api/snapshot").status_code == 401
    assert call("GET", "/health")["storage"] == "postgresql"
    current = call("GET", "/api/snapshot")
    if current and current["control_state"] in ("ready", "paused", "running"):
        raise RuntimeError(
            "An active run exists; stop it before running the acceptance demo"
        )
    created = call(
        "POST",
        "/api/runs",
        dict(seed=1, uavs=4, orders=12, policy="heuristic", dispatcher="alns"),
    )
    run_id = created["run_id"]
    assert client.post("/api/runs", json={}).status_code == 409
    call("POST", "/api/control/start")
    events = {
        15: {
            "type": "new_order",
            "order": {
                "order_id": "ACCEPTANCE-NEW",
                "goal": "6",
                "mass_kg": 0.5,
                "deadline_s": 160,
            },
        },
        25: {"type": "close_edge", "edge": ["4", "5"]},
        35: {"type": "slow_uav", "uav_id": "UAV-01", "factor": 0.5},
    }
    sent = []
    deadline = time.monotonic() + 150
    while time.monotonic() < deadline:
        state = call("GET", "/api/snapshot")
        if state["control_state"] == "ended":
            break
        for when, event in events.items():
            if state["sim_time"] >= when and when not in sent:
                call("POST", "/api/events", event)
                sent.append(when)
        time.sleep(0.1)
    else:
        raise TimeoutError("Acceptance demo timed out")
    assert len(sent) == 3, "Scenario ended before all demo events"
    data = validate_export(call("GET", "/api/export"))
    Path("runs/acceptance").mkdir(exist_ok=True)
    Path("runs/acceptance/live-run.json").write_text(
        json.dumps(data, indent=2), encoding="utf-8"
    )
    assert data["snapshot"]["status"] == "completed", data["snapshot"].get(
        "failure_reason"
    )
    assert data["metrics"]["delivered"] == data["metrics"]["total_orders"]
    assert data["metrics"]["separation_violation_steps"] == 0
    saved = call("GET", f"/api/runs/{run_id}/export")
    assert saved["snapshot"]["sequence"] == data["snapshot"]["sequence"]
    assert any(r["run_id"] == run_id for r in call("GET", "/api/runs"))
    learned = call(
        "POST", "/api/runs", dict(seed=2, uavs=4, orders=12, policy="gnn-mappo")
    )
    expected = json.loads(Path("models/manifest.json").read_text())["gnn-mappo"][
        "sha256"
    ]
    assert learned["policy"]["checkpoint_sha256"] == expected
    call("POST", "/api/control/start")
    time.sleep(2)
    paused = call("POST", "/api/control/pause")
    assert paused["sim_time"] > 0 and paused["policy_decisions"]
    assert call("GET", "/api/snapshot")["run_id"] == learned["run_id"]

    async def stream():
        async with websockets.connect(
            "ws://127.0.0.1:8000/api/stream", origin=base
        ) as ws:
            await ws.send(json.dumps({"token": token}))
            snapshot = json.loads(await asyncio.wait_for(ws.recv(), 5))
            assert (
                snapshot["run_id"] == learned["run_id"]
                and snapshot["control_state"] == "paused"
            )

    asyncio.run(stream())
    evidence = dict(
        storage="postgresql",
        engine_version=data["config"]["engine_version"],
        auth_rejected_without_token=True,
        single_active_run=True,
        events_sent=len(sent),
        demo_run_id=run_id,
        demo_status=data["snapshot"]["status"],
        demo_metrics=data["metrics"],
        learned_run_id=learned["run_id"],
        learned_sim_time=paused["sim_time"],
        checkpoint_sha256=expected,
        websocket_snapshot=True,
    )
    Path("docs/online/acceptance-results/service-check.json").write_text(
        json.dumps(evidence, indent=2), encoding="utf-8"
    )
    Path("runs/acceptance/pre-restart.json").write_text(
        json.dumps(paused), encoding="utf-8"
    )
    print(json.dumps(evidence), flush=True)
    client.close()


if __name__ == "__main__":
    main()

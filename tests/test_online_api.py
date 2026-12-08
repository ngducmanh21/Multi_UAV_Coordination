import importlib.util
import os
import tempfile
import unittest


@unittest.skipUnless(
    importlib.util.find_spec("fastapi") and importlib.util.find_spec("httpx"),
    "Install requirements-online.txt for API tests",
)
class ApiTests(unittest.TestCase):
    def test_campus_api_restore_and_checkpoint_rejection(self):
        from fastapi.testclient import TestClient
        from unittest.mock import patch
        from core.online.contracts import validate_export
        with tempfile.TemporaryDirectory() as temporary, patch.dict(os.environ, {"UAV_STORE":temporary,"UAV_API_TOKEN":"unit-test-only-token"}):
            from backend import app as service
            service.session = None
            service.repository = service.FileStore(temporary)
            import asyncio
            service.lock = asyncio.Lock()
            headers={"Authorization":"Bearer unit-test-only-token"}
            with TestClient(service.app) as client:
                response=client.post("/api/runs",headers=headers,json={"map_id":"utc-campus","policy":"gnn-mappo","horizon_s":1200})
                self.assertEqual(response.status_code,422,response.text)
                response=client.post("/api/runs",headers=headers,json={"map_id":"utc-campus","policy":"heuristic","horizon_s":1200,"orders":4})
                self.assertEqual(response.status_code,200,response.text)
                for _ in range(5):service.advance()
                service.save();before=service.snapshot();service.session=None;service.restore()
                self.assertEqual(before["vehicles"],service.snapshot()["vehicles"])
                service.advance()
                exported=client.get("/api/export",headers=headers).json()
                validate_export(exported)
                self.assertEqual(exported["config"]["map_id"],"utc-campus")
                with client.websocket_connect("/api/stream",headers={"origin":"http://127.0.0.1:8000"}) as ws:
                    ws.send_json({"token":"unit-test-only-token"})
                    self.assertEqual(ws.receive_json()["scenario"]["campus"]["sha256"],exported["config"]["campus"]["sha256"])
                client.post("/api/control/stop",headers=headers)
            service.session=None

    @unittest.skipUnless(importlib.util.find_spec("torch"), "PyTorch optional")
    def test_learned_campus_uses_model_and_restores(self):
        import torch, asyncio
        from pathlib import Path
        from unittest.mock import patch
        from fastapi.testclient import TestClient
        from core.online.learning import Policy
        from core.online.environment import scenario, ENGINE_VERSION
        from core.online.campus_learning import CAMPUS_OBS_VERSION, CampusEnv
        from core.online.contracts import validate_export
        with tempfile.TemporaryDirectory() as temporary:
            from backend import app as service
            model=Policy("gnn",obs_size=66,action_size=7)
            path=Path(temporary)/"test-only-random.pt"
            torch.save(dict(spec=model.spec,state_dict=model.state_dict(),observation_version=CAMPUS_OBS_VERSION,env_steps=0,seed=1,training_config={"engine_version":ENGINE_VERSION,"campus_sha256":scenario(map_id="utc-campus")["campus"]["sha256"]}),path)
            service.session=None;service.repository=service.FileStore(temporary);service.lock=asyncio.Lock()
            headers={"Authorization":"Bearer unit-test-only-token"}
            with patch.object(service,"TOKEN","unit-test-only-token"), patch.dict(service.CHECKPOINTS,{"campus-gnn-mappo":str(path)}), TestClient(service.app) as client:
                rejected=client.post("/api/runs",headers=headers,json={"map_id":"grid","policy":"campus-gnn-mappo"})
                self.assertEqual(rejected.status_code,422)
                response=client.post("/api/runs",headers=headers,json={"map_id":"utc-campus","policy":"campus-gnn-mappo","horizon_s":900,"orders":2,"uavs":2})
                self.assertEqual(response.status_code,200,response.text)
                self.assertIsInstance(service.session["env"],CampusEnv)
                with patch.object(CampusEnv,"heuristic",side_effect=AssertionError("No teacher at inference")):
                    for _ in range(3):service.advance()
                service.save();before=service.snapshot();service.session=None;service.restore()
                self.assertEqual(before["vehicles"],service.snapshot()["vehicles"])
                exported=service.export_run();validate_export(exported)
                self.assertTrue(all(d["observation_version"]==CAMPUS_OBS_VERSION for d in exported["policy_decisions"]))
                client.post("/api/control/stop",headers=headers)
            service.session=None

    @unittest.skipUnless(importlib.util.find_spec("torch"), "PyTorch optional")
    def test_learned_campus_v2_uses_model_and_restores(self):
        import torch, asyncio
        from pathlib import Path
        from unittest.mock import patch
        from fastapi.testclient import TestClient
        from core.online.learning import Policy
        from core.online.environment import scenario, ENGINE_VERSION
        from core.online.campus_learning import CAMPUS_V2_VERSION, CampusEnvV2
        from core.online.contracts import validate_export
        with tempfile.TemporaryDirectory() as temporary:
            from backend import app as service
            model=Policy("gnn",obs_size=88,action_size=7,actor_layout="campus-edge-v2")
            path=Path(temporary)/"test-only-random.pt"
            torch.save(dict(spec=model.spec,state_dict=model.state_dict(),observation_version=CAMPUS_V2_VERSION,env_steps=0,seed=1,training_config={"engine_version":ENGINE_VERSION,"campus_sha256":scenario(map_id="utc-campus")["campus"]["sha256"]}),path)
            service.session=None;service.repository=service.FileStore(temporary);service.lock=asyncio.Lock()
            headers={"Authorization":"Bearer unit-test-only-token"}
            with patch.object(service,"TOKEN","unit-test-only-token"), patch.dict(service.CHECKPOINTS,{"campus-gnn-mappo-v2":str(path)}), TestClient(service.app) as client:
                rejected=client.post("/api/runs",headers=headers,json={"map_id":"grid","policy":"campus-gnn-mappo-v2"})
                self.assertEqual(rejected.status_code,422)
                response=client.post("/api/runs",headers=headers,json={"map_id":"utc-campus","policy":"campus-gnn-mappo-v2","horizon_s":900,"orders":2,"uavs":2})
                self.assertEqual(response.status_code,200,response.text)
                self.assertIsInstance(service.session["env"],CampusEnvV2)
                with patch.object(CampusEnvV2,"heuristic",side_effect=AssertionError("No teacher at inference")):
                    for _ in range(3):service.advance()
                service.save();before=service.snapshot();service.session=None;service.restore()
                self.assertEqual(before["vehicles"],service.snapshot()["vehicles"])
                exported=service.export_run();validate_export(exported)
                self.assertTrue(all(d["observation_version"]==CAMPUS_V2_VERSION for d in exported["policy_decisions"]))
                client.post("/api/control/stop",headers=headers)
            service.session=None

    def test_auth_export_restore_and_stream(self):
        from fastapi.testclient import TestClient

        with tempfile.TemporaryDirectory() as temporary:
            os.environ["UAV_STORE"] = temporary
            os.environ["UAV_API_TOKEN"] = "unit-test-only-token"
            from backend import app as service

            headers = {"Authorization": "Bearer unit-test-only-token"}
            with TestClient(service.app) as client:
                self.assertEqual(client.get("/api/snapshot").status_code, 401)
                self.assertEqual(
                    client.post(
                        "/api/runs", headers=headers, json={"uavs": 3}
                    ).status_code,
                    422,
                )
                response = client.post(
                    "/api/runs", headers=headers, json={"seed": 3, "orders": 10}
                )
                self.assertEqual(response.status_code, 200, response.text)
                run_id = response.json()["run_id"]
                self.assertEqual(
                    client.post("/api/runs", headers=headers, json={}).status_code, 409
                )
                self.assertEqual(
                    client.post(
                        "/api/events",
                        headers=headers,
                        json={
                            "type": "new_order",
                            "order": {
                                "order_id": "added",
                                "goal": "6",
                                "mass_kg": 1,
                                "deadline_s": 200,
                            },
                        },
                    ).status_code,
                    200,
                )
                for _ in range(12):
                    service.advance()
                before = service.snapshot()
                service.save()
                service.session = None
                service.restore()
                restored = service.snapshot()
                self.assertEqual(restored["run_id"], run_id)
                self.assertEqual(restored["control_state"], "paused")
                self.assertEqual(restored["vehicles"], before["vehicles"])
                with client.websocket_connect(
                    "/api/stream", headers={"origin": "http://127.0.0.1:8000"}
                ) as websocket:
                    websocket.send_json({"token": "unit-test-only-token"})
                    data = websocket.receive_json()
                    self.assertEqual(data["run_id"], run_id)
                data = client.get("/api/export", headers=headers).json()
                self.assertEqual(data["schema_version"], "3.0")
                self.assertEqual(len(data["telemetry"]), 4 * 13)
                from core.online.contracts import validate_export

                validate_export(data)
                self.assertEqual(
                    client.get("/api/runs", headers=headers).json()[0]["run_id"], run_id
                )
                self.assertEqual(
                    client.get(f"/api/runs/{run_id}/export", headers=headers).json()[
                        "run_id"
                    ],
                    run_id,
                )
                self.assertEqual(
                    len(client.get("/api/scenarios", headers=headers).json()), 3
                )
                self.assertEqual(
                    client.get("/api/system", headers=headers).json()["storage"], "json"
                )
                self.assertEqual(
                    client.post("/api/control/stop", headers=headers).status_code, 200
                )
                self.assertEqual(
                    client.post("/api/control/resume", headers=headers).status_code, 409
                )
                self.assertEqual(
                    client.post(
                        "/api/runs", headers=headers, json={"policy": "unknown"}
                    ).status_code,
                    422,
                )
                if importlib.util.find_spec("torch"):
                    import torch
                    from pathlib import Path
                    from unittest.mock import patch
                    from core.online.learning import Policy
                    from core.online.environment import ENGINE_VERSION
                    from core.online.history_features import HISTORY_VERSION, HistoryEnv

                    model = Policy("gnn", "mappo", obs_size=45)
                    checkpoint_path = Path(temporary) / "history.pt"
                    torch.save(
                        dict(
                            state_dict=model.state_dict(),
                            spec=model.spec,
                            observation_version=HISTORY_VERSION,
                            training_config={"engine_version": ENGINE_VERSION},
                            env_steps=0,
                            seed=1,
                        ),
                        checkpoint_path,
                    )
                    with patch.dict(
                        service.CHECKPOINTS, {"gnn-mappo": str(checkpoint_path)}
                    ):
                        response = client.post(
                            "/api/runs",
                            headers=headers,
                            json={"policy": "gnn-mappo", "seed": 4, "orders": 4},
                        )
                        self.assertEqual(response.status_code, 200, response.text)
                        self.assertIsInstance(service.session["env"], HistoryEnv)
                        for _ in range(3):
                            service.advance()
                        service.save()
                        before = service.snapshot()
                        service.session = None
                        service.restore()
                        self.assertIsInstance(service.session["env"], HistoryEnv)
                        self.assertEqual(
                            before["vehicles"], service.snapshot()["vehicles"]
                        )
                        self.assertEqual(service.snapshot()["control_state"], "paused")
                        exported = service.export_run()
                        validate_export(exported)
                        self.assertTrue(
                            all(
                                d["observation_version"] == HISTORY_VERSION
                                for d in exported["policy_decisions"]
                            )
                        )
                        self.assertEqual(
                            exported["run_metadata"]["observation_version"],
                            HISTORY_VERSION,
                        )
                        client.post("/api/control/stop", headers=headers)
            os.environ.pop("UAV_STORE", None)
            os.environ.pop("UAV_API_TOKEN", None)


if __name__ == "__main__":
    unittest.main()

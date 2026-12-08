import importlib.util
import os
import tempfile
import unittest


@unittest.skipUnless(
    importlib.util.find_spec("fastapi") and importlib.util.find_spec("httpx"),
    "Install requirements-online.txt for API tests",
)
class ApiTests(unittest.TestCase):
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
                    len(client.get("/api/scenarios", headers=headers).json()), 2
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

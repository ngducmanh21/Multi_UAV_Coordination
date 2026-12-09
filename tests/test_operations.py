import asyncio
from io import BytesIO
import importlib.util
import os
import tempfile
import unittest
from unittest.mock import patch

required = ("fastapi", "httpx", "openpyxl", "defusedxml", "jsonschema")


@unittest.skipUnless(all(importlib.util.find_spec(module) for module in required), "Online dependencies required")
class OperationsTests(unittest.TestCase):
    def test_open_import_dispatch_restore_and_accept_next_batch(self):
        from fastapi.testclient import TestClient
        from openpyxl import load_workbook
        from backend import app as service
        from backend.operations import awaiting_work
        from core.online.contracts import validate_export

        headers = {"Authorization": "Bearer operations-test-token"}
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ):
            os.environ.pop("DATABASE_URL", None)
            # Production DB is never used by this test.
            with patch.multiple(service, TOKEN="operations-test-token", session=None,
                                repository=service.FileStore(folder), lock=asyncio.Lock()):
                with TestClient(service.app) as client:
                    self.assertEqual(client.post("/api/operations/open", json={}).status_code, 401)
                    opened = client.post("/api/operations/open", headers=headers, json={})
                    self.assertEqual(opened.status_code, 200, opened.text)
                    info = opened.json()
                    self.assertTrue(info["waiting"])
                    self.assertEqual(client.post("/api/control/stop", headers=headers).status_code, 409)
                    self.assertEqual(client.post("/api/events", headers=headers, json={"type": "new_order"}).status_code, 409)
                    run_id = info["run_id"]
                    path = f"/api/operations/{run_id}"
                    self.assertEqual(client.get("/api/snapshot", headers=headers).json()["orders"], [])
                    self.assertEqual(client.post(path + "/control/pause", headers=headers).status_code, 200)

                    template = client.get(path + "/template", headers=headers)
                    self.assertEqual(template.status_code, 200, template.text if template.status_code != 200 else "")
                    book = load_workbook(BytesIO(template.content))
                    self.assertEqual(book["Orders"]["A1"].value, "order_id")
                    self.assertIn("P-A1", [r[0] for r in book["Diem giao"].values])
                    sheet = book["Orders"]
                    for row, values in enumerate([("EX-001", "P-A1", 0.6, 20), ("BAD", "P-HUB", 1, 20)], 2):
                        for column, value in enumerate(values, 1):
                            sheet.cell(row, column, value)
                    stream = BytesIO()
                    book.save(stream)
                    invalid = client.post(path + "/import-preview", headers=headers, content=stream.getvalue())
                    self.assertEqual(invalid.json()["orders"], [])
                    self.assertEqual(invalid.json()["errors"][0]["row"], 3)
                    self.assertEqual(client.get("/api/snapshot", headers=headers).json()["orders"], [])

                    sheet.delete_rows(3)
                    stream = BytesIO()
                    book.save(stream)
                    valid = client.post(path + "/import-preview", headers=headers, content=stream.getvalue()).json()
                    self.assertEqual(valid["errors"], [])
                    self.assertEqual(valid["orders"][0]["order_id"], "EX-001")
                    manual = dict(order_id="UI-001", pad_code="P-A1", mass_kg=1, due_in_min=20)
                    body = {"run_id": run_id, "orders": [manual, *valid["orders"]]}
                    sent = client.post("/api/operations/orders", headers=headers, json=body)
                    self.assertEqual(sent.status_code, 200, sent.text)
                    self.assertEqual(sent.json()["added"], 2)
                    self.assertEqual(client.post("/api/operations/orders", headers=headers, json=body).json()["existing"], 2)
                    self.assertEqual(client.post("/api/operations/orders", headers=headers, json={
                        "run_id": run_id, "orders": [dict(manual, mass_kg=0.3)]
                    }).status_code, 422)

                    service.session = None
                    service.restore()
                    self.assertEqual(service.snapshot()["control_state"], "paused")
                    for _ in range(360):
                        service.advance()
                        if awaiting_work(service.session["env"]):
                            break
                    result = validate_export(service.export_run())
                    self.assertEqual(result["metrics"]["delivered"], 2)
                    self.assertEqual(result["metrics"]["separation_violation_steps"], 0)
                    self.assertEqual(result["snapshot"]["status"], "running")
                    late_batch = {"run_id": run_id, "orders": [dict(manual, order_id="UI-002")]}
                    self.assertEqual(client.post("/api/operations/orders", headers=headers, json=late_batch).json()["added"], 1)

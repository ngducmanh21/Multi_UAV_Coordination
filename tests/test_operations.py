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
                    manual.update(pickup_code="P-HUB", priority="urgent", sku="MED")
                    valid["orders"][0].update(pickup_code="P-MEDICAL", sku="MED")
                    body = {"run_id": run_id, "orders": [manual, *valid["orders"]]}
                    sent = client.post("/api/operations/orders", headers=headers, json=body)
                    self.assertEqual(sent.status_code, 200, sent.text)
                    self.assertEqual(sent.json()["added"], 2)
                    self.assertEqual(client.post("/api/operations/orders", headers=headers, json=body).json()["existing"], 2)
                    self.assertEqual(client.post("/api/operations/orders", headers=headers, json={
                        "run_id": run_id, "orders": [dict(manual, mass_kg=0.3)]
                    }).status_code, 422)

                    workflow_path = path + "/workflow"

                    def command(action, **values):
                        return client.post(workflow_path, headers=headers, json={"action": action, **values})

                    def status():
                        return client.get("/api/snapshot", headers=headers).json()

                    current = status()
                    self.assertEqual(current["workflow"]["orders"]["UI-001"]["phase"], "queued")
                    self.assertIn("Thiếu tồn", current["workflow"]["orders"]["UI-001"]["reason"])
                    self.assertFalse(current["vehicles"][0]["cargo"])
                    pickups = {pad["code"]: pad["node"] for pad in info["pickups"]}
                    for code in ("P-HUB", "P-MEDICAL"):
                        added_stock = command("stock", warehouse=pickups[code], sku="MED", name="Thuốc thử", amount=2)
                        self.assertEqual(added_stock.status_code, 200, added_stock.text)
                    current = status()
                    first_plans = {order_id: flow["plan"]["id"] for order_id, flow in current["workflow"]["orders"].items()}
                    self.assertTrue(all(flow["phase"] == "approval" for flow in current["workflow"]["orders"].values()))
                    protected = command("incident", kind="weather")
                    self.assertEqual(protected.status_code, 200, protected.text)
                    self.assertEqual(client.post(path + "/control/resume", headers=headers).status_code, 409)
                    self.assertEqual(command("approve", order_id="UI-001", plan_id=first_plans["UI-001"]).status_code, 409)
                    self.assertEqual(command("resolve", incident_id=1).status_code, 200)
                    self.assertEqual(command("receipt", order_id="UI-001", outcome="accepted", condition="intact").status_code, 409)

                    for order_id in ("UI-001", "EX-001"):
                        plan = status()["workflow"]["orders"][order_id]["plan"]
                        self.assertIsNotNone(plan, order_id)
                        approved = command("approve", order_id=order_id, plan_id=plan["id"])
                        self.assertEqual(approved.status_code, 200, approved.text)
                    assigned = [order["assigned_uav"] for order in status()["orders"]]
                    self.assertEqual(len(set(assigned)), 2)
                    self.assertEqual(status()["workflow"]["stock"][pickups["P-HUB"]]["MED"]["quantity"], 1)

                    service.session = None
                    service.restore()
                    self.assertEqual(service.snapshot()["control_state"], "paused")
                    for _ in range(720):
                        service.advance()
                        if awaiting_work(service.session["env"]):
                            break
                    result = validate_export(service.export_run())
                    self.assertEqual(result["metrics"]["delivered"], 2)
                    self.assertEqual(result["metrics"]["separation_violation_steps"], 0)
                    self.assertEqual(status()["business_metrics"]["awaiting_confirmation"], 2)
                    self.assertEqual(client.post(path + "/control/stop", headers=headers).status_code, 409)
                    self.assertEqual(command("receipt", order_id="UI-001", outcome="accepted", condition="intact").status_code, 200)
                    self.assertEqual(command("receipt", order_id="EX-001", outcome="rejected", condition="damaged").status_code, 200)
                    self.assertEqual(status()["business_metrics"]["confirmed"], 1)
                    self.assertEqual(status()["business_metrics"]["failed"], 1)
                    late_batch = {"run_id": run_id, "orders": [dict(manual, order_id="UI-002")]}
                    self.assertEqual(client.post("/api/operations/orders", headers=headers, json=late_batch).json()["added"], 1)
                    self.assertEqual(client.post(path + "/control/stop", headers=headers).status_code, 200)
                    closed = status()["workflow"]["orders"]["UI-002"]
                    self.assertEqual(closed["phase"], "canceled")
                    self.assertIsNone(closed["plan"])
                    next_shift = client.post("/api/operations/open", headers=headers, json={})
                    self.assertEqual(next_shift.status_code, 200, next_shift.text)
                    self.assertNotEqual(next_shift.json()["run_id"], run_id)
                    self.assertEqual(status()["workflow"]["stock"][pickups["P-HUB"]]["MED"]["quantity"], 1)

    def test_urgent_order_replaces_draft_and_incidents_block_dispatch(self):
        from core.online.campus import campus_scenario
        from core.online.workflow import WorkflowEnv

        env = WorkflowEnv(campus_scenario(1, 4, 0, 1200, "greedy"))
        vehicle = env.vehicles[0]
        home = vehicle["home"]
        goal = next(pad["node"] for pad in env.config["campus"]["pads"] if pad["code"] == "P-A1")
        env.adjust_stock(home, "MED", "Thuốc thử", 1)

        def receive(order_id, priority):
            env.orders.append(dict(order_id=order_id, goal=goal, mass_kg=1,
                                   deadline_s=1000, release_time_s=0, state="pending",
                                   assigned_uav=None, delivered_at=None))
            env.add_order_details(order_id, dict(
                pickup_node=home, priority=priority, quantity=1, sku="MED",
                dimensions_cm=[20, 15, 10],
            ))
            env.plan_pending()

        receive("NORMAL", "normal")
        normal_plan = env.workflow["orders"]["NORMAL"]["plan"]["id"]
        receive("MEDICAL", "urgent")
        self.assertEqual(env.workflow["orders"]["NORMAL"]["phase"], "queued")
        self.assertIsNotNone(env.workflow["orders"]["MEDICAL"]["plan"])
        self.assertFalse(vehicle["cargo"])
        with self.assertRaisesRegex(ValueError, "đã thay đổi"):
            env.approve("NORMAL", normal_plan)

        env.set_maintenance(vehicle["uav_id"], True)
        self.assertIsNone(env.workflow["orders"]["MEDICAL"]["plan"])
        env.set_maintenance(vehicle["uav_id"], False)
        env.inject("offline", vehicle["uav_id"])
        self.assertIsNone(env.workflow["orders"]["MEDICAL"]["plan"])
        env.resolve(1)
        env.inject("battery", vehicle["uav_id"])
        self.assertLess(vehicle["energy_wh"], vehicle["battery_wh"])
        self.assertIsNone(env.workflow["orders"]["MEDICAL"]["plan"])
        env.resolve(2)
        self.assertEqual(vehicle["energy_wh"], vehicle["battery_wh"])
        before = env.workflow["orders"]["MEDICAL"]["plan"]
        edge = before["edges"][len(before["edges"])//3]
        env.inject("obstacle", edge=edge)
        self.assertIn(tuple(sorted(edge)), env.closed)
        after = env.workflow["orders"]["MEDICAL"]["plan"]
        if after:
            self.assertNotIn(tuple(sorted(edge)), [tuple(sorted(e)) for e in after["edges"]])
        env.resolve(3)
        self.assertNotIn(tuple(sorted(edge)), env.closed)
        urgent = env.workflow["orders"]["MEDICAL"]["plan"]
        initial_alternate_eta = urgent["alternate"]["eta_s"]
        for _ in range(20):
            env.step(env.heuristic())
        env.approve("MEDICAL", urgent["id"])
        self.assertEqual(urgent["alternate"]["eta_s"], initial_alternate_eta + 20)
        self.assertEqual(env.workflow["stock"][home]["MED"]["quantity"], 0)
        self.assertEqual(vehicle["cargo"][0]["order_id"], "MEDICAL")
        self.assertEqual(len(env.assignments), 1)

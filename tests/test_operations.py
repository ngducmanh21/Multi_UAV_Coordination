import asyncio
from io import BytesIO
import importlib.util
import math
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
                    self.assertTrue(info["single_hub"])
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
                    for row, values in enumerate([
                        ("EX-001", "P-SPORTS", 0.6, 20, "P-LIBRARY"),
                        ("BAD", "P-HUB", 1, 20, "P-HUB"),
                    ], 2):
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
                    manual.update(pickup_code="P-MEDICAL", priority="urgent", sku="MED")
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
                    self.assertNotIn("stock", current["workflow"])
                    self.assertEqual(current["workflow"]["orders"]["UI-001"]["phase"], "approval")
                    self.assertFalse(current["vehicles"][0]["cargo"])
                    pickups = {pad["code"]: pad["node"] for pad in info["pickups"]}
                    self.assertEqual(command("stock", status=422).status_code, 422)
                    self.assertEqual(len({v["home"] for v in current["vehicles"]}), 4)
                    self.assertEqual(
                        set(current["scenario"]["campus"]["operations_hub"]["stands"]),
                        {v["home"] for v in current["vehicles"]},
                    )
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
                    assigned = [o["plan"]["uav_id"] for o in status()["workflow"]["orders"].values()]
                    self.assertEqual(len(set(assigned)), 2)
                    self.assertTrue(all(o["state"] == "pending" for o in status()["orders"]))
                    self.assertTrue(all(not v["cargo"] for v in status()["vehicles"]))
                    for _ in range(30):
                        service.advance()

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
                    self.assertEqual({a["pickup_node"] for a in result["assignments"]},
                                     {pickups["P-MEDICAL"], pickups["P-LIBRARY"]})
                    fleet = {v["uav_id"]: v for v in result["config"]["fleet"]}
                    samples = {(s["uav_id"], s["time_s"]): [s["x"], s["y"], s["z"]]
                               for s in result["telemetry"]}
                    prior = {}
                    for frame in result["vehicle_state"]:
                        uid, time = frame["uav_id"], frame["time_s"]
                        if uid in prior and frame["energy_wh"] > prior[uid] + 1e-8:
                            home = result["config"]["nodes"][fleet[uid]["home"]]
                            self.assertLess(math.dist(samples[uid, time], home), 1e-6)
                        prior[uid] = frame["energy_wh"]
                    self.assertTrue(any(i["event_type"] == "charge_complete" for i in result["events"]))
                    self.assertTrue(all(v["energy_wh"] == v["battery_wh"] for v in status()["vehicles"]))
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
                    self.assertNotIn("stock", status()["workflow"])

    def test_hub_can_collect_next_parcel_before_returning(self):
        from backend.operations import check_orders
        from core.online.campus import campus_hub_scenario
        from core.online.hub_workflow import HubWorkflowEnv

        env = HubWorkflowEnv(campus_hub_scenario())
        for vehicle in env.vehicles[1:]:
            env.set_maintenance(vehicle["uav_id"], True)
        parsed, errors = check_orders(env, [
            (2, dict(order_id="FIRST", pickup_code="P-MEDICAL", pad_code="P-A1",
                     mass_kg=1, due_in_min=20, priority="urgent")),
            (3, dict(order_id="SECOND", pickup_code="P-A1", pad_code="P-B",
                     mass_kg=1, due_in_min=20)),
        ])
        self.assertFalse(errors)
        for order, details in parsed:
            env.orders.append(order)
            env.add_order_details(order["order_id"], details)
        env.plan_pending()
        first, second = (env.workflow["orders"][order_id] for order_id in ("FIRST", "SECOND"))
        env.approve("FIRST", first["plan"]["id"])
        for _ in range(500):
            env.prepare()
            env.step(env.heuristic())
            if first["phase"] == "receipt":
                break
        self.assertEqual(first["phase"], "receipt")
        self.assertEqual(second["phase"], "approval")
        vehicle = env.vehicles[0]
        self.assertNotEqual(vehicle["node"], vehicle["home"])
        self.assertEqual(vehicle["node"], second["pickup_node"])
        env.approve("SECOND", second["plan"]["id"])
        self.assertEqual(second["phase"], "pickup")
        for _ in range(750):
            env.prepare()
            env.step(env.heuristic())
            if env.idle():
                break
        self.assertEqual(second["phase"], "receipt")
        self.assertEqual(env.trips[0]["order_ids"], ["FIRST", "SECOND"])
        self.assertEqual(env.assignments[-1]["pickup_node"], second["pickup_node"])
        self.assertEqual(env.metrics()["separation_violation_steps"], 0)
        self.assertEqual(vehicle["node"], vehicle["home"])

    def test_urgent_order_replaces_draft_and_incidents_block_dispatch(self):
        from core.online.campus import campus_hub_scenario
        from core.online.hub_workflow import HubWorkflowEnv

        env = HubWorkflowEnv(campus_hub_scenario())
        vehicle = env.vehicles[0]
        for other in env.vehicles[1:]:
            env.set_maintenance(other["uav_id"], True)
        goal = next(pad["node"] for pad in env.config["campus"]["pads"] if pad["code"] == "P-A1")
        pickup = next(pad["node"] for pad in env.config["campus"]["pads"] if pad["code"] == "P-MEDICAL")

        def receive(order_id, priority):
            env.orders.append(dict(order_id=order_id, goal=goal, mass_kg=1,
                                   deadline_s=1000, release_time_s=0, state="pending",
                                   assigned_uav=None, delivered_at=None))
            env.add_order_details(order_id, dict(
                pickup_node=pickup, priority=priority, quantity=1, sku="MED",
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
        self.assertEqual(vehicle["energy_wh"], vehicle["reserve_wh"])
        for _ in range(90):
            env.prepare()
            env.step(env.heuristic())
        self.assertGreater(vehicle["energy_wh"], vehicle["reserve_wh"])
        self.assertLess(vehicle["energy_wh"], vehicle["battery_wh"])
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
        self.assertEqual(env.workflow["orders"]["MEDICAL"]["plan"]["alternate"]["eta_s"], initial_alternate_eta + 20)
        self.assertEqual(vehicle["cargo"], [])
        for _ in range(300):
            env.prepare()
            env.step(env.heuristic())
            if vehicle["cargo"]:
                break
        self.assertEqual(vehicle["cargo"][0]["order_id"], "MEDICAL")
        self.assertEqual(vehicle["node"], pickup)
        self.assertEqual(len(env.assignments), 1)

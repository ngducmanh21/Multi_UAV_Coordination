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
    def test_closing_only_access_to_a1_can_be_saved_and_reopened(self):
        from fastapi.testclient import TestClient
        from backend import app as service

        async def freeze_clock():
            await asyncio.Event().wait()

        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ):
            os.environ.pop("DATABASE_URL", None)
            with patch.multiple(service, TOKEN="operations-test-token", session=None,
                                repository=service.FileStore(folder), lock=asyncio.Lock(),
                                worker=freeze_clock):
                with TestClient(service.app, headers={"Authorization": "Bearer operations-test-token"}) as client:
                    shift = client.post("/api/operations/open", json={}).json()
                    run_id = shift["run_id"]
                    path = f"/api/operations/{run_id}"
                    a1 = next(p["node"] for p in shift["pads"] if p["code"] == "P-A1")
                    order = dict(order_id="SOLE-ACCESS", pad_code="P-A1", mass_kg=1, due_in_min=20)
                    accepted = client.post("/api/operations/orders", json={"run_id": run_id, "orders": [order]})
                    self.assertEqual(accepted.json()["dispatched"], 1)
                    env = service.session["env"]
                    shaft, = [e for e in env.config["edges"] if a1 in e]
                    for _ in range(120):
                        service.advance()
                        if any(v["edge"] and v["cargo"] for v in env.vehicles):
                            break
                    else:
                        self.fail("UAV chưa cất cánh với kiện hàng")

                    map_url = "/api/operations/map"
                    head = client.get(map_url, params={"run_id": run_id}).json()
                    cursor = head["event_cursor"]
                    closed = client.post(path + "/workflow", json={
                        "action": "incident", "kind": "obstacle", "edge": shaft,
                    })
                    self.assertEqual(closed.status_code, 200, closed.text)
                    self.assertTrue(closed.json()["paused_by_incident"])
                    packet = client.get(map_url, params={
                        "run_id": run_id, "after_s": env.time, "sequence": head["info"]["sequence"], "after_event": cursor,
                    }).json()
                    self.assertIn("close_edge", [event["event_type"] for event in packet["events"]])
                    self.assertEqual(packet["telemetry"], [])
                    self.assertNotIn("events", packet["snapshot"])
                    empty = client.get(map_url, params={
                        "run_id": run_id, "after_s": env.time, "sequence": env.sequence,
                        "after_event": packet["event_cursor"],
                    }).json()
                    self.assertEqual(empty["events"], [])
                    self.assertNotIn("route_cache", service.repository.load()["engine"])
                    self.assertEqual(client.post(path + "/control/resume").status_code, 409)
                    service.restore()
                    env = service.session["env"]
                    self.assertIn(tuple(sorted(shaft)), env.closed)
                    self.assertEqual(client.post(path + "/control/resume").status_code, 409)
                    resolved = client.post(path + "/workflow", json={"action": "resolve", "incident_id": 1})
                    self.assertEqual(resolved.status_code, 200, resolved.text)
                    self.assertEqual(client.post(path + "/control/resume").status_code, 200)
                    for _ in range(300):
                        service.advance()
                        if env.metrics()["delivered"]:
                            break
                    self.assertEqual(env.metrics()["delivered"], 1)
                    self.assertEqual(env.metrics()["separation_violation_steps"], 0)
                    for _ in range(45):
                        env._event("test_log_tail", "Limit the Live Map log window")
                    tail = client.get(map_url, params={
                        "run_id": run_id, "after_s": env.time, "sequence": env.sequence, "after_event": cursor,
                    }).json()
                    self.assertIsNone(tail["snapshot"])
                    self.assertEqual(len(tail["events"]), 40)
                    self.assertEqual(tail["events"][-1]["event_id"], f"event-{tail['event_cursor'] - 1}")

    def test_native_browser_can_operate_only_on_the_local_origin(self):
        from fastapi.testclient import TestClient
        from backend import app as service

        async def freeze_clock():
            await asyncio.Event().wait()

        origin = "http://127.0.0.1:8000"
        local = {"Sec-Fetch-Site": "same-origin", "X-UAV-Local": "1"}
        browser = {**local, "Origin": origin}
        bearer = {"Authorization": "Bearer operations-test-token"}
        status = "/api/operations/status"
        open_shift = "/api/operations/open"
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ):
            os.environ.pop("DATABASE_URL", None)
            with patch.multiple(service, TOKEN="operations-test-token", session=None,
                                repository=service.FileStore(folder), lock=asyncio.Lock(),
                                worker=freeze_clock, LOCAL_BROWSER_ACCESS=True):
                with TestClient(service.app, base_url=origin, client=("127.0.0.1", 41500)) as client:
                    self.assertEqual(client.get(status, headers=local).status_code, 200)
                    self.assertEqual(client.get(status).status_code, 401)
                    self.assertEqual(client.get(status, headers={**local, "Host": "other.test"}).status_code, 401)
                    self.assertEqual(client.get(status, headers={**local, "Authorization": "Bearer wrong"}).status_code, 401)
                    with patch.object(service, "LOCAL_BROWSER_ACCESS", False):
                        self.assertEqual(client.get(status, headers=local).status_code, 401)
                        self.assertEqual(client.get(status, headers=bearer).status_code, 200)
                    for rejected in (
                        local,
                        {**browser, "Origin": "https://other.test"},
                        {**browser, "Sec-Fetch-Site": "cross-site"},
                    ):
                        self.assertEqual(client.post(open_shift, headers=rejected, json={}).status_code, 401)
                    remote = TestClient(service.app, base_url=origin, client=("192.0.2.1", 41500))
                    self.addCleanup(remote.close)
                    self.assertEqual(remote.get(status, headers=local).status_code, 401)
                    opened = client.post(open_shift, headers=browser, json={})
                    self.assertEqual(opened.status_code, 200, opened.text)
                    run_id = opened.json()["run_id"]
                    response = client.get(f"/api/operations/{run_id}/export", headers=local)
                    self.assertEqual(response.status_code, 200, response.text)
                    self.assertEqual(response.json()["run_id"], run_id)
                    for path in ("/api/snapshot", "/api/export"):
                        self.assertEqual(client.get(path, headers=local).status_code, 401)
                        self.assertEqual(client.get(path, headers=bearer).status_code, 200)

    def test_open_import_dispatch_restore_and_accept_next_batch(self):
        from fastapi.testclient import TestClient
        from openpyxl import load_workbook
        from backend import app as service
        from backend.operations import awaiting_work
        from core.online.contracts import validate_export

        async def freeze_clock():
            await asyncio.Event().wait()

        headers = {"Authorization": "Bearer operations-test-token"}
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ):
            os.environ.pop("DATABASE_URL", None)
            # Production DB is never used by this test.
            with patch.multiple(service, TOKEN="operations-test-token", session=None,
                                repository=service.FileStore(folder), lock=asyncio.Lock(),
                                worker=freeze_clock):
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
                    map_path = "/api/operations/map"
                    self.assertEqual(client.get(map_path, params={"run_id": run_id}).status_code, 401)
                    initial_map = client.get(map_path, headers=headers, params={"run_id": run_id}).json()
                    self.assertTrue(initial_map["reset"])
                    self.assertIn("config", initial_map)
                    self.assertEqual({row["time_s"] for row in initial_map["telemetry"]}, {0})
                    self.assertEqual(len(initial_map["telemetry"]), 4)
                    unchanged = client.get(map_path, headers=headers, params={
                        "run_id": run_id, "after_s": 0, "sequence": initial_map["info"]["sequence"]
                    }).json()
                    self.assertIsNone(unchanged["snapshot"])
                    self.assertEqual(unchanged["telemetry"], [])
                    self.assertNotIn("config", unchanged)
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
                    self.assertEqual(sent.json()["dispatched"], 0)
                    self.assertEqual(sent.json()["queued"], 2)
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
                    self.assertEqual(current["workflow"]["orders"]["UI-001"]["phase"], "queued")
                    self.assertFalse(current["vehicles"][0]["cargo"])
                    pickups = {pad["code"]: pad["node"] for pad in info["pickups"]}
                    self.assertEqual(command("stock", status=422).status_code, 422)
                    self.assertEqual(len({v["home"] for v in current["vehicles"]}), 4)
                    self.assertEqual(
                        set(current["scenario"]["campus"]["operations_hub"]["stands"]),
                        {v["home"] for v in current["vehicles"]},
                    )
                    protected = command("incident", kind="weather")
                    self.assertEqual(protected.status_code, 200, protected.text)
                    self.assertEqual(client.post(path + "/control/resume", headers=headers).status_code, 409)
                    self.assertEqual(command("resolve", incident_id=1).status_code, 200)
                    self.assertEqual(status()["control_state"], "paused")
                    self.assertEqual(client.post(path + "/control/resume", headers=headers).status_code, 200)
                    assigned = [o["plan"]["uav_id"] for o in status()["workflow"]["orders"].values()]
                    self.assertGreaterEqual(len(set(assigned)), 1)
                    self.assertTrue(all(o["phase"] == "to_pickup" for o in status()["workflow"]["orders"].values()))
                    self.assertTrue(all(o["state"] == "pending" for o in status()["orders"]))
                    self.assertTrue(all(not v["cargo"] for v in status()["vehicles"]))
                    self.assertEqual(client.post(path + "/control/stop", headers=headers).status_code, 409)
                    for _ in range(30):
                        service.advance()
                    delta = client.get(map_path, headers=headers, params={
                        "run_id": run_id, "after_s": 27, "sequence": initial_map["info"]["sequence"]
                    }).json()
                    self.assertFalse(delta["reset"])
                    self.assertNotIn("config", delta)
                    self.assertNotIn("events", delta["snapshot"])
                    self.assertEqual({row["time_s"] for row in delta["telemetry"]}, {28, 29, 30})
                    self.assertEqual(len(delta["telemetry"]), 12)
                    self.assertTrue(all(row["run_id"] == run_id for row in delta["telemetry"]))
                    jumped = client.get(map_path, headers=headers, params={
                        "run_id": run_id, "after_s": 0, "sequence": initial_map["info"]["sequence"]
                    }).json()
                    self.assertTrue(jumped["reset"])
                    self.assertEqual({row["time_s"] for row in jumped["telemetry"]}, {26, 27, 28, 29, 30})
                    ahead = client.get(map_path, headers=headers, params={
                        "run_id": run_id, "after_s": 31, "sequence": initial_map["info"]["sequence"]
                    }).json()
                    self.assertTrue(ahead["rewound"])
                    self.assertEqual(command("incident", kind="weather").json()["paused_by_incident"], True)
                    self.assertEqual(command("resolve", incident_id=2).json()["control_state"], "running")

                    service.session = None
                    service.restore()
                    self.assertEqual(service.snapshot()["control_state"], "paused")
                    self.assertEqual(client.post(path + "/control/resume", headers=headers).status_code, 200)
                    for _ in range(720):
                        service.advance()
                        if awaiting_work(service.session["env"]):
                            break
                    result = validate_export(service.export_run())
                    self.assertEqual(result["metrics"]["delivered"], 2)
                    delivered_by_id = {o["order_id"]: o["delivered_at"] for o in status()["orders"]}
                    self.assertLess(delivered_by_id["UI-001"], delivered_by_id["EX-001"])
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
                    self.assertEqual(status()["business_metrics"]["confirmed"], 2)
                    self.assertEqual(status()["business_metrics"]["failed"], 0)
                    self.assertEqual(len(status()["monitor"]["fleet"]), 4)
                    for flow in status()["workflow"]["orders"].values():
                        self.assertEqual(flow["receipt"]["source"], "simulation")
                        self.assertEqual(flow["receipt"]["time_s"], flow["receipt"]["arrival_s"])
                    self.assertEqual(client.post(path + "/control/stop", headers=headers).status_code, 200)
                    next_shift = client.post("/api/operations/open", headers=headers, json={})
                    self.assertEqual(next_shift.status_code, 200, next_shift.text)
                    self.assertNotEqual(next_shift.json()["run_id"], run_id)
                    self.assertNotIn("stock", status()["workflow"])
                    late_batch = {"run_id": next_shift.json()["run_id"], "orders": [dict(manual, order_id="UI-002")]}
                    reply = client.post("/api/operations/orders", headers=headers, json=late_batch).json()
                    self.assertEqual((reply["added"], reply["dispatched"], reply["queued"]), (1, 1, 0))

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
        self.assertEqual(env.dispatch_pending(), ["FIRST", "SECOND"])
        first, second = (env.workflow["orders"][order_id] for order_id in ("FIRST", "SECOND"))
        for _ in range(500):
            env.prepare()
            env.step(env.heuristic())
            if first["phase"] == "confirmed":
                break
        self.assertEqual(first["phase"], "confirmed")
        self.assertEqual(second["phase"], "pickup")
        vehicle = env.vehicles[0]
        self.assertNotEqual(vehicle["node"], vehicle["home"])
        self.assertEqual(vehicle["node"], second["pickup_node"])
        for _ in range(750):
            env.prepare()
            env.step(env.heuristic())
            if env.idle():
                break
        self.assertEqual(second["phase"], "confirmed")
        self.assertEqual(env.trips[0]["order_ids"], ["FIRST", "SECOND"])
        self.assertEqual(env.assignments[-1]["pickup_node"], second["pickup_node"])
        self.assertEqual(env.metrics()["separation_violation_steps"], 0)
        self.assertEqual(vehicle["node"], vehicle["home"])

    def test_urgent_batch_waits_for_eligible_uav_and_charges(self):
        from core.online.campus import campus_hub_scenario
        from core.online.hub_workflow import HubWorkflowEnv

        cfg = campus_hub_scenario()
        cfg["campus"]["battery_swap"]["enabled"] = False
        env = HubWorkflowEnv(cfg)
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

        receive("NORMAL", "normal")
        receive("MEDICAL", "urgent")
        env.set_maintenance(vehicle["uav_id"], True)
        self.assertEqual(env.dispatch_pending(), [])
        self.assertIsNone(env.workflow["orders"]["MEDICAL"]["plan"])
        env.set_maintenance(vehicle["uav_id"], False)
        env.inject("offline", vehicle["uav_id"])
        self.assertEqual(env.dispatch_pending(), [])
        self.assertIsNone(env.workflow["orders"]["MEDICAL"]["plan"])
        env.resolve(1)
        env.inject("battery", vehicle["uav_id"])
        self.assertLess(vehicle["energy_wh"], vehicle["battery_wh"])
        self.assertIsNone(env.workflow["orders"]["MEDICAL"]["plan"])
        env.resolve(2)
        self.assertEqual(vehicle["energy_wh"], vehicle["reserve_wh"])
        for _ in range(120):
            env.prepare()
            env.step(env.heuristic())
            if env.workflow["orders"]["MEDICAL"]["plan"]:
                break
        self.assertGreater(vehicle["energy_wh"], vehicle["reserve_wh"])
        self.assertLessEqual(vehicle["energy_wh"], vehicle["battery_wh"])
        self.assertEqual(env.workflow["orders"]["MEDICAL"]["phase"], "to_pickup")
        self.assertEqual(env.workflow["orders"]["NORMAL"]["phase"], "queued")
        self.assertEqual(vehicle["cargo"], [])
        for _ in range(300):
            env.prepare()
            env.step(env.heuristic())
            if vehicle["cargo"]:
                break
        self.assertEqual(vehicle["cargo"][0]["order_id"], "MEDICAL")
        self.assertEqual(vehicle["node"], pickup)
        self.assertEqual(len(env.assignments), 1)

    def test_conflict_alert_distinguishes_prevention_and_actual_clearance(self):
        from core.online.campus import campus_hub_scenario
        from core.online.hub_workflow import HubWorkflowEnv
        from core.online.monitoring import observe_conflicts

        env = HubWorkflowEnv(campus_hub_scenario())
        guarded = {"conflicts": {(0, 1): (4.0, 1)}, "clearances": {(0, 1): 8.0},
                   "executed": [0, 0, 0, 0]}
        active = {"UAV-01", "UAV-02"}
        observe_conflicts(env, guarded, active)
        env.time += 1
        observe_conflicts(env, guarded, active)
        alerts = env.snapshot()["monitor"]["alerts"]
        self.assertEqual({a["kind"] for a in alerts}, {"shield", "near"})
        self.assertEqual([a["count"] for a in alerts], [2, 2])
        self.assertEqual(sum(e["event_type"] == "conflict_opened" for e in env.events), 2)
        env.time += 3
        observe_conflicts(env, {"conflicts": {}, "clearances": {(0, 1): 10.0},
                               "executed": [0, 0, 0, 0]}, active)
        self.assertFalse(env.snapshot()["monitor"]["alerts"])
        self.assertEqual(sum(e["event_type"] == "conflict_cleared" for e in env.events), 2)

    def test_hub_batches_same_pickup_orders_on_single_trip(self):
        from core.online.campus import campus_hub_scenario
        from core.online.hub_workflow import HubWorkflowEnv
        from backend.operations import check_orders

        env = HubWorkflowEnv(campus_hub_scenario())
        for v in env.vehicles[1:]:
            env.set_maintenance(v["uav_id"], True)
        items = [
            (2, dict(order_id="BATCH-1", pad_code="P-A1", mass_kg=1.0, due_in_min=20, priority="urgent")),
            (3, dict(order_id="BATCH-2", pad_code="P-LIBRARY", mass_kg=1.0, due_in_min=20, priority="normal")),
        ]
        added, errors = check_orders(env, items)
        self.assertEqual(errors, [])
        for order, details in added:
            env.orders.append(order)
            env.add_order_details(order["order_id"], details)
        dispatched = env.dispatch_pending()
        self.assertEqual(set(dispatched), {"BATCH-1", "BATCH-2"})
        uav = env.vehicles[0]
        self.assertEqual(set(uav.get("collection_batch", [])), {"BATCH-1", "BATCH-2"})
        self.assertEqual(len(env.trips), 1)
        for _ in range(400):
            env.prepare()
            env.step(env.heuristic())
            if env.metrics()["delivered"] == 2 and env.parked(uav):
                break
        self.assertEqual(env.metrics()["delivered"], 2)
        self.assertEqual(env.metrics()["separation_violation_steps"], 0)
        self.assertEqual(len(env.trips), 1)

    def test_backend_save_and_restore_midflight_pdptw_shift(self):
        from fastapi.testclient import TestClient
        from backend import app as service

        async def freeze_clock():
            await asyncio.Event().wait()

        headers = {"Authorization": "Bearer pdptw-test-token"}
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ):
            os.environ.pop("DATABASE_URL", None)
            with patch.multiple(
                service,
                TOKEN="pdptw-test-token",
                session=None,
                repository=service.FileStore(folder),
                lock=asyncio.Lock(),
                worker=freeze_clock,
            ):
                with TestClient(service.app, headers=headers) as client:
                    opened = client.post("/api/operations/open", json={"service_time_s": 10, "rolling_horizon_s": 12})
                    self.assertEqual(opened.status_code, 200, opened.text)
                    run_id = opened.json()["run_id"]
                    orders = [
                        dict(order_id="PD-1", pickup_code="P-MEDICAL", pad_code="P-A1", mass_kg=1.0, due_in_min=25, priority="urgent"),
                        dict(order_id="PD-2", pickup_code="P-A1", pad_code="P-SPORTS", mass_kg=1.0, due_in_min=25, priority="normal"),
                    ]
                    resp = client.post("/api/operations/orders", json={"run_id": run_id, "orders": orders})
                    self.assertEqual(resp.status_code, 200, resp.text)
                    for _ in range(15):
                        service.advance()
                    service.save()
                    service.session = None
                    service.restore()
                    restored = service.snapshot()
                    self.assertEqual(restored["run_id"], run_id)
                    self.assertEqual(restored["control_state"], "paused")
                    self.assertTrue(any(v.get("route_stops") for v in restored["vehicles"]))

    def test_reset_operations_replaces_active_midflight_shift_with_clean_state(self):
        from fastapi.testclient import TestClient
        from backend import app as service

        async def freeze_clock():
            await asyncio.Event().wait()

        headers = {"Authorization": "Bearer reset-test-token"}
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ):
            os.environ.pop("DATABASE_URL", None)
            with patch.multiple(
                service,
                TOKEN="reset-test-token",
                session=None,
                repository=service.FileStore(folder),
                lock=asyncio.Lock(),
                worker=freeze_clock,
            ):
                with TestClient(service.app) as anon_client:
                    self.assertEqual(anon_client.post("/api/operations/reset", json={}).status_code, 401)
                with TestClient(service.app, headers=headers) as client:
                    opened = client.post("/api/operations/open", json={})
                    self.assertEqual(opened.status_code, 200, opened.text)
                    old_run_id = opened.json()["run_id"]
                    order = dict(order_id="RST-1", pickup_code="P-MEDICAL", pad_code="P-A1", mass_kg=1.0, due_in_min=20, priority="urgent")
                    resp = client.post("/api/operations/orders", json={"run_id": old_run_id, "orders": [order]})
                    self.assertEqual(resp.status_code, 200, resp.text)
                    env = service.session["env"]
                    for _ in range(25):
                        service.advance()
                    a1 = next(p["node"] for p in opened.json()["pads"] if p["code"] == "P-A1")
                    shaft, = [e for e in env.config["edges"] if a1 in e]
                    inc = client.post(f"/api/operations/{old_run_id}/workflow", json={"action": "incident", "kind": "obstacle", "edge": shaft})
                    self.assertEqual(inc.status_code, 200, inc.text)
                    self.assertTrue(inc.json()["paused_by_incident"])
                    env.workflow["battery_stations"]["P-HUB"]["packs"][0]["energy_wh"] = 5.0
                    env.workflow["battery_stations"]["P-HUB"]["total_swaps"] = 3

                    reset = client.post("/api/operations/reset", json={})
                    self.assertEqual(reset.status_code, 200, reset.text)
                    payload = reset.json()
                    new_run_id = payload["run_id"]
                    self.assertNotEqual(new_run_id, old_run_id)
                    self.assertTrue(payload["operation"])
                    self.assertEqual(payload["control_state"], "running")
                    self.assertEqual(payload["sim_time"], 0)
                    self.assertFalse(payload["paused_by_incident"])

                    snap = service.snapshot()
                    self.assertEqual(snap["orders"], [])
                    self.assertEqual(snap["closed_edges"], [])
                    self.assertEqual(snap["workflow"]["incidents"], [])
                    self.assertTrue(all(v["node"] == v["home"] and v["energy_wh"] == v["battery_wh"] for v in snap["vehicles"]))
                    stations = snap["workflow"]["battery_stations"]
                    self.assertTrue(all(s["total_swaps"] == 0 for s in stations.values()))
                    self.assertTrue(all(p["energy_wh"] == p["battery_wh"] for s in stations.values() for p in s["packs"]))
                    self.assertEqual(service.repository.load()["run_id"], new_run_id)

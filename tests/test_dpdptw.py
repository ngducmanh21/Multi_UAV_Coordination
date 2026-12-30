import importlib.util
import unittest

from core.online.campus import campus_hub_scenario
from core.online.hub_workflow import HubWorkflowEnv
from core.online.pdptw import (
    evaluate_stops_preliminary,
    pdptw_config,
    pdptw_power_w,
)
from core.online.reservations import itinerary_stops

_require_online = unittest.skipUnless(
    importlib.util.find_spec("pydantic") is not None,
    "Online dependencies required",
)


class DpdptwTests(unittest.TestCase):
    def test_bidirectional_mass_vertical_energy_and_reserve(self):
        env = HubWorkflowEnv(campus_hub_scenario(reserve_ratio=0.15))
        cfg = pdptw_config(env)
        self.assertTrue(cfg["enabled"])
        self.assertEqual(env.vehicles[0]["reserve_wh"], 4.5)

        p_empty = pdptw_power_w(cfg, 0.0, horiz_mps=3.0, vert_mps=0.0)
        p_loaded = pdptw_power_w(cfg, 2.0, horiz_mps=3.0, vert_mps=0.0)
        self.assertGreater(p_loaded, p_empty)
        p_climb = pdptw_power_w(cfg, 1.0, horiz_mps=0.0, vert_mps=3.0)
        p_level = pdptw_power_w(cfg, 1.0, horiz_mps=0.0, vert_mps=0.0)
        p_desc = pdptw_power_w(cfg, 1.0, horiz_mps=0.0, vert_mps=-3.0)
        self.assertGreater(p_climb, p_desc)
        self.assertGreater(p_desc, p_level)

    def test_coupling_precedence_and_capacity_constraints(self):
        env = HubWorkflowEnv(campus_hub_scenario())
        v = env.vehicles[0]
        pads = {p["code"]: p["node"] for p in env.config["campus"]["pads"]}
        orders = {
            "O1": dict(order_id="O1", goal=pads["P-A1"], mass_kg=2.0, deadline_s=1500),
            "O2": dict(order_id="O2", goal=pads["P-B"], mass_kg=2.0, deadline_s=1500),
        }
        # Invalid precedence: delivery before pickup.
        bad_order = [
            {"kind": "delivery", "order_id": "O1", "node": pads["P-A1"]},
            {"kind": "pickup", "order_id": "O1", "node": pads["P-MEDICAL"]},
        ]
        self.assertIsNone(
            evaluate_stops_preliminary(env, v, bad_order, orders, v["home"], 0, v["energy_wh"], 0.0)
        )
        # Invalid capacity: picking up O2 before delivering O1 exceeds 3.0 kg.
        overload = [
            {"kind": "pickup", "order_id": "O1", "node": pads["P-MEDICAL"]},
            {"kind": "pickup", "order_id": "O2", "node": pads["P-LIBRARY"]},
            {"kind": "delivery", "order_id": "O1", "node": pads["P-A1"]},
            {"kind": "delivery", "order_id": "O2", "node": pads["P-B"]},
        ]
        self.assertIsNone(
            evaluate_stops_preliminary(env, v, overload, orders, v["home"], 0, v["energy_wh"], 0.0)
        )
        # Valid PDPTW interleaving: deliver O1 first, then pick up O2.
        valid = [
            {"kind": "pickup", "order_id": "O1", "node": pads["P-MEDICAL"]},
            {"kind": "delivery", "order_id": "O1", "node": pads["P-A1"]},
            {"kind": "pickup", "order_id": "O2", "node": pads["P-LIBRARY"]},
            {"kind": "delivery", "order_id": "O2", "node": pads["P-B"]},
        ]
        res = evaluate_stops_preliminary(env, v, valid, orders, v["home"], 0, v["energy_wh"], 0.0)
        self.assertIsNotNone(res)

    @_require_online
    def test_dynamic_enroute_insertion_after_commitment_point(self):
        from backend.operations import check_orders

        env = HubWorkflowEnv(campus_hub_scenario())
        for other in env.vehicles[1:]:
            env.set_maintenance(other["uav_id"], True)
        added1, err1 = check_orders(
            env,
            [(2, dict(order_id="DYN-1", pickup_code="P-MEDICAL", pad_code="P-A1", mass_kg=1.0, due_in_min=25, priority="urgent"))],
        )
        self.assertEqual(err1, [])
        for order, details in added1:
            env.orders.append(order)
            env.add_order_details(order["order_id"], details)
        self.assertEqual(env.dispatch_pending(), ["DYN-1"])
        uav = env.vehicles[0]
        for _ in range(15):
            env.prepare()
            env.step(env.heuristic())
            if uav["edge"]:
                break
        self.assertIsNotNone(uav["edge"])
        # Inject a second order while UAV-01 is mid-flight toward P-MEDICAL.
        added2, err2 = check_orders(
            env,
            [(2, dict(order_id="DYN-2", pickup_code="P-A1", pad_code="P-SPORTS", mass_kg=1.0, due_in_min=25, priority="urgent"))],
        )
        self.assertEqual(err2, [])
        for order, details in added2:
            env.orders.append(order)
            env.add_order_details(order["order_id"], details)
        committed_edge = dict(uav["edge"])
        dispatched = env.dispatch_pending()
        self.assertEqual(dispatched, ["DYN-2"])
        # Committed edge must never be mutated or teleported.
        self.assertEqual(uav["edge"], committed_edge)
        self.assertEqual([s["order_id"] for s in uav["route_stops"]], ["DYN-1", "DYN-1", "DYN-2", "DYN-2"])
        for _ in range(800):
            env.prepare()
            env.step(env.heuristic())
            if env.metrics()["delivered"] == 2 and env.idle():
                break
        self.assertEqual(env.metrics()["delivered"], 2)
        self.assertEqual(env.metrics()["separation_violation_steps"], 0)
        self.assertTrue(all(env.workflow["orders"][oid]["phase"] == "confirmed" for oid in ("DYN-1", "DYN-2")))

    def test_terminal_resource_locking_and_speed_modulation(self):
        env = HubWorkflowEnv(campus_hub_scenario(service_time_s=30))
        pads = {p["code"]: p["node"] for p in env.config["campus"]["pads"]}
        target_pad = pads["P-A1"]
        o1 = dict(order_id="LOCK-1", goal=target_pad, mass_kg=1.0, deadline_s=1500)
        o2 = dict(order_id="LOCK-2", goal=target_pad, mass_kg=1.0, deadline_s=1500)
        orders_by_id = {"LOCK-1": o1, "LOCK-2": o2}
        stops1 = [
            {"kind": "pickup", "order_id": "LOCK-1", "node": pads["P-MEDICAL"]},
            {"kind": "delivery", "order_id": "LOCK-1", "node": target_pad},
        ]
        stops2 = [
            {"kind": "pickup", "order_id": "LOCK-2", "node": pads["P-LIBRARY"]},
            {"kind": "delivery", "order_id": "LOCK-2", "node": target_pad},
        ]
        plan1, err1 = itinerary_stops(env, env.vehicles[0], stops1, [], orders_by_id)
        self.assertIsNone(err1)
        locks = {}
        for pad, s_t, e_t in plan1["terminal_slots"]:
            locks.setdefault(pad, []).append((s_t, e_t))
        plan2, err2 = itinerary_stops(
            env, env.vehicles[1], stops2, [plan1["segments"]], orders_by_id, terminal_locks=locks
        )
        self.assertIsNone(err2)
        slots1 = [(s, e) for p, s, e in plan1["terminal_slots"] if p == target_pad]
        slots2 = [(s, e) for p, s, e in plan2["terminal_slots"] if p == target_pad]
        self.assertEqual(len(slots1), 1)
        self.assertEqual(len(slots2), 1)
        self.assertEqual(slots1[0][1] - slots1[0][0], 30)
        self.assertEqual(slots2[0][1] - slots2[0][0], 30)
        # Non-overlapping terminal slots at P-A1.
        self.assertTrue(slots1[0][1] <= slots2[0][0] or slots2[0][1] <= slots1[0][0])

    @_require_online
    def test_energy_feedback_reassigns_when_lower_layer_exceeds_reserve(self):
        from backend.operations import check_orders

        env = HubWorkflowEnv(campus_hub_scenario())
        for v in env.vehicles[2:]:
            env.set_maintenance(v["uav_id"], True)
        # Put UAV-01 at an intermediate corridor node closer to P-MEDICAL so Upper Layer prefers it,
        # but give it just enough energy for the ideal path (not enough once a detour/wait occurs).
        u1, u2 = env.vehicles[0], env.vehicles[1]
        pads = {p["code"]: p["node"] for p in env.config["campus"]["pads"]}
        _, path = env.route(u1["home"], pads["P-MEDICAL"])
        mid_node = path[len(path) // 2]
        u1["node"] = mid_node
        u1["position"] = list(env.nodes[mid_node])

        added, errors = check_orders(
            env,
            [(2, dict(order_id="FB-1", pickup_code="P-MEDICAL", pad_code="P-SPORTS", mass_kg=1.0, due_in_min=30, priority="urgent"))],
        )
        self.assertEqual(errors, [])
        order, details = added[0]
        env.orders.append(order)
        env.add_order_details(order["order_id"], details)
        stops = [
            {"kind": "pickup", "order_id": "FB-1", "node": pads["P-MEDICAL"]},
            {"kind": "delivery", "order_id": "FB-1", "node": pads["P-SPORTS"]},
        ]
        orders_by_id = {"FB-1": order}
        res_u1 = evaluate_stops_preliminary(env, u1, stops, orders_by_id, u1["node"], 0, u1["battery_wh"], 0.0)
        self.assertIsNotNone(res_u1)
        # Give UAV-01 preliminary feasibility + 0.05 Wh margin, but put UAV-02 blocking mid_node -> P-MEDICAL
        # so Lower Layer detour/delay pushes UAV-01 over its 15% reserve and triggers Energy Feedback to UAV-02.
        wait_buf = pdptw_power_w(pdptw_config(env), 0.0, 0.0, 0.0) * env.config.get("planning_wait_budget_s", 0) / 3600.0
        u1["energy_wh"] = res_u1[1] + wait_buf + u1["reserve_wh"] + 0.01
        # Block UAV-01's immediate departure path using a stationary reservation from UAV-03 parked nearby,
        # forcing UAV-01 to detour/delay in Lower Layer while UAV-02 has full 30 Wh battery.
        blocker_node = path[len(path) // 2 + 1]
        env.vehicles[2]["node"] = blocker_node
        env.vehicles[2]["position"] = list(env.nodes[blocker_node])

        dispatched = env.dispatch_pending()
        self.assertEqual(dispatched, ["FB-1"])
        self.assertEqual(env.workflow["orders"]["FB-1"]["plan"]["uav_id"], "UAV-02")
        self.assertGreaterEqual(env.workflow["dpdptw"]["energy_feedback_reroutes"], 1)
        self.assertTrue(any(e["event_type"] == "energy_feedback" for e in env.events))

    @_require_online
    def test_excel_30_and_50_order_bursts_complete_within_budget(self):
        from pathlib import Path
        from time import perf_counter
        from backend.operations import check_orders, read_excel

        for filename in ("06-a1-30-burst.xlsx", "07-50-shift-capacity.xlsx"):
            env = HubWorkflowEnv(campus_hub_scenario())
            items, parse_errors = read_excel(Path("scenarios/excel", filename).read_bytes())
            self.assertEqual(parse_errors, [], filename)
            added, check_errors = check_orders(env, items)
            self.assertEqual(check_errors, [], filename)
            for order, details in added:
                env.orders.append(order)
                env.add_order_details(order["order_id"], details)
            t0 = perf_counter()
            dispatched = env.dispatch_pending()
            elapsed = perf_counter() - t0
            self.assertLess(elapsed, 3.0, f"{filename} dispatch took {elapsed:.2f}s")
            self.assertGreaterEqual(len(dispatched), 1, filename)
            for _ in range(20):
                env.prepare()
                env.step(env.heuristic())
            self.assertEqual(env.metrics()["separation_violation_steps"], 0, filename)
            self.assertTrue(
                all(
                    env.workflow["orders"][o["order_id"]]["phase"] in ("to_pickup", "pickup", "in_flight", "confirmed", "queued")
                    for o in env.orders
                )
            )

    @_require_online
    def test_urgent_orders_spread_across_idle_uavs_and_never_delayed_by_normal(self):
        from pathlib import Path
        from backend.operations import check_orders, read_excel

        env = HubWorkflowEnv(campus_hub_scenario())
        items, parse_errors = read_excel(Path("scenarios/excel/07-50-shift-capacity.xlsx").read_bytes())
        self.assertEqual(parse_errors, [])
        added, check_errors = check_orders(env, items)
        self.assertEqual(check_errors, [])
        for order, details in added:
            env.orders.append(order)
            env.add_order_details(order["order_id"], details)

        env.dispatch_pending()
        urgent_ids = ("C07-48", "C07-49", "C07-50")
        assigned_uavs = []
        for oid in urgent_ids:
            flow = env.workflow["orders"][oid]
            self.assertEqual(flow["phase"], "to_pickup")
            uid = flow["plan"]["uav_id"]
            assigned_uavs.append(uid)
            veh = next(v for v in env.vehicles if v["uav_id"] == uid)
            # Each urgent order must be the very first pickup/delivery on its assigned UAV.
            self.assertEqual(veh["route_stops"][0]["order_id"], oid)
        self.assertEqual(len(set(assigned_uavs)), 3)

    @_require_online
    def test_orphaned_to_pickup_orders_are_requeued_and_dispatched(self):
        from backend.operations import check_orders

        env = HubWorkflowEnv(campus_hub_scenario())
        added, errors = check_orders(
            env,
            [(2, dict(order_id="ORPHAN-1", pickup_code="P-MEDICAL", pad_code="P-A1", mass_kg=1.0, due_in_min=20, priority="normal"))],
        )
        self.assertEqual(errors, [])
        order, details = added[0]
        env.orders.append(order)
        env.add_order_details(order["order_id"], details)
        # Simulate an orphaned order stuck in to_pickup with no UAV holding it in route_stops.
        flow = env.workflow["orders"]["ORPHAN-1"]
        flow["phase"] = "to_pickup"
        flow["plan"] = {"uav_id": "UAV-01", "edges": []}
        self.assertEqual(env._requeue_orphaned_pickups(), 1)
        self.assertEqual(flow["phase"], "queued")
        self.assertIsNone(flow["plan"])
        self.assertEqual(env.dispatch_pending(), ["ORPHAN-1"])
        self.assertEqual(flow["phase"], "to_pickup")

    @_require_online
    def test_normal_order_cannot_preempt_onboard_important_delivery(self):
        from backend.operations import check_orders

        env = HubWorkflowEnv(campus_hub_scenario())
        for v in env.vehicles[1:]:
            env.set_maintenance(v["uav_id"], True)
        added1, err1 = check_orders(
            env,
            [(2, dict(order_id="IMP-1", pickup_code="P-HUB", pad_code="P-LIBRARY", mass_kg=1.25, due_in_min=30, priority="important"))],
        )
        self.assertEqual(err1, [])
        for order, details in added1:
            env.orders.append(order)
            env.add_order_details(order["order_id"], details)
        self.assertEqual(env.dispatch_pending(), ["IMP-1"])
        uav = env.vehicles[0]
        for _ in range(50):
            env.prepare()
            env.step(env.heuristic())
            if env.orders[0]["state"] == "onboard":
                break
        self.assertEqual(env.orders[0]["state"], "onboard")
        imp_eta_before = env.workflow["orders"]["IMP-1"]["plan"]["eta_s"]

        added2, err2 = check_orders(
            env,
            [(2, dict(order_id="NRM-1", pickup_code="P-A1", pad_code="P-A8", mass_kg=0.5, due_in_min=30, priority="normal"))],
        )
        self.assertEqual(err2, [])
        for order, details in added2:
            env.orders.append(order)
            env.add_order_details(order["order_id"], details)
        env.dispatch_pending()

        delivery_stops = [s["order_id"] for s in uav["route_stops"] if s["kind"] == "delivery"]
        if "NRM-1" in delivery_stops:
            self.assertLess(delivery_stops.index("IMP-1"), delivery_stops.index("NRM-1"))
        self.assertLessEqual(env.workflow["orders"]["IMP-1"]["plan"]["eta_s"], imp_eta_before)

    @_require_online
    def test_urgent_and_important_preempt_unlocked_normal_orders(self):
        from backend.operations import check_orders

        env = HubWorkflowEnv(campus_hub_scenario())
        for v in env.vehicles[2:]:
            env.set_maintenance(v["uav_id"], True)
        added_n, err_n = check_orders(
            env,
            [
                (2, dict(order_id="NRM-1", pickup_code="P-MEDICAL", pad_code="P-A1", mass_kg=1.0, due_in_min=30, priority="normal")),
                (3, dict(order_id="NRM-2", pickup_code="P-LIBRARY", pad_code="P-B", mass_kg=1.0, due_in_min=30, priority="normal")),
            ],
        )
        self.assertEqual(err_n, [])
        for order, details in added_n:
            env.orders.append(order)
            env.add_order_details(order["order_id"], details)
        self.assertEqual(set(env.dispatch_pending()), {"NRM-1", "NRM-2"})

        # Before UAVs commit to pickup edges, urgent + important arrive.
        added_hi, err_hi = check_orders(
            env,
            [
                (4, dict(order_id="URG-1", pickup_code="P-HUB", pad_code="P-A8", mass_kg=0.65, due_in_min=30, priority="urgent")),
                (5, dict(order_id="IMP-1", pickup_code="P-A1", pad_code="P-SPORTS", mass_kg=1.25, due_in_min=30, priority="important")),
            ],
        )
        self.assertEqual(err_hi, [])
        for order, details in added_hi:
            env.orders.append(order)
            env.add_order_details(order["order_id"], details)
        env.dispatch_pending()

        self.assertEqual(env.workflow["orders"]["URG-1"]["phase"], "to_pickup")
        self.assertEqual(env.workflow["orders"]["IMP-1"]["phase"], "to_pickup")
        u_uid = env.workflow["orders"]["URG-1"]["plan"]["uav_id"]
        i_uid = env.workflow["orders"]["IMP-1"]["plan"]["uav_id"]
        self.assertNotEqual(u_uid, i_uid)
        self.assertEqual(next(v for v in env.vehicles if v["uav_id"] == u_uid)["route_stops"][0]["order_id"], "URG-1")
        self.assertEqual(next(v for v in env.vehicles if v["uav_id"] == i_uid)["route_stops"][0]["order_id"], "IMP-1")
        # Consistency: no orphaned pickup phase.
        active_pickups = {
            s["order_id"]
            for v in env.vehicles
            for s in (v.get("route_stops") or [])
            if s["kind"] == "pickup"
        }
        for oid, flow in env.workflow["orders"].items():
            if flow["phase"] in ("to_pickup", "pickup"):
                self.assertIn(oid, active_pickups)
            if flow["phase"] == "queued":
                self.assertIsNone(flow["plan"])

    @_require_online
    def test_tier_gate_blocks_normal_while_feasible_important_waits(self):
        from backend.operations import check_orders

        env = HubWorkflowEnv(campus_hub_scenario())
        for v in env.vehicles[1:]:
            env.set_maintenance(v["uav_id"], True)
        added, err = check_orders(
            env,
            [
                (2, dict(order_id="URG-1", pickup_code="P-HUB", pad_code="P-LIBRARY", mass_kg=1.2, due_in_min=30, priority="urgent")),
                (3, dict(order_id="IMP-1", pickup_code="P-MEDICAL", pad_code="P-B", mass_kg=2.5, due_in_min=6, priority="important")),
                (4, dict(order_id="NRM-1", pickup_code="P-HUB", pad_code="P-A1", mass_kg=0.35, due_in_min=30, priority="normal")),
            ],
        )
        self.assertEqual(err, [])
        for order, details in added:
            env.orders.append(order)
            env.add_order_details(order["order_id"], details)
        env.dispatch_pending()
        # URG-1 takes the single active UAV; IMP-1 (due 240s, ~180s solo) cannot fit after URG-1 right now,
        # so the Tier Gate must block NRM-1 (0.35 kg) from hitching a ride ahead of IMP-1.
        self.assertEqual(env.workflow["orders"]["URG-1"]["phase"], "to_pickup")
        self.assertEqual(env.workflow["orders"]["IMP-1"]["phase"], "queued")
        self.assertEqual(env.workflow["orders"]["NRM-1"]["phase"], "queued")

    @_require_online
    def test_hub_battery_swap_replenishes_uav_quickly_and_recharges_depleted_pack(self):
        from backend.operations import check_orders

        env = HubWorkflowEnv(campus_hub_scenario())
        for v in env.vehicles[1:]:
            env.set_maintenance(v["uav_id"], True)
        added, err = check_orders(
            env,
            [(2, dict(order_id="SWAP-HUB-1", pickup_code="P-MEDICAL", pad_code="P-A1", mass_kg=0.5, due_in_min=30, priority="urgent"))],
        )
        self.assertEqual(err, [])
        order, details = added[0]
        # Release slightly later so UAV-01 swaps cleanly at hub first, keeping the episode active.
        order["release_time_s"] = 40
        env.orders.append(order)
        env.add_order_details(order["order_id"], details)
        uav = env.vehicles[0]
        uav["energy_wh"] = 6.0
        for _ in range(15):
            env.prepare()
            env.step(env.heuristic())
            if uav["energy_wh"] >= 29.9 and not uav.get("swapping"):
                break
        self.assertFalse(uav.get("swapping", False))
        self.assertEqual(uav["energy_wh"], 30.0)
        hub_station = env.workflow["battery_stations"]["P-HUB"]
        self.assertEqual(hub_station["total_swaps"], 1)
        depleted_packs = [p for p in hub_station["packs"] if p["energy_wh"] < 15.0]
        self.assertEqual(len(depleted_packs), 1)
        energy_before_recharge = depleted_packs[0]["energy_wh"]
        for _ in range(10):
            env.prepare()
            env.step(env.heuristic())
        self.assertGreater(depleted_packs[0]["energy_wh"], energy_before_recharge)
        self.assertTrue(any(e["event_type"] == "battery_swapped" for e in env.events))

    @_require_online
    def test_field_pad_battery_swap_at_delivery_point(self):
        from backend.operations import check_orders

        env = HubWorkflowEnv(campus_hub_scenario())
        for v in env.vehicles[1:]:
            env.set_maintenance(v["uav_id"], True)
        added, err = check_orders(
            env,
            [(2, dict(order_id="SWAP-FIELD", pickup_code="P-HUB", pad_code="P-A1", mass_kg=0.5, due_in_min=30, priority="urgent"))],
        )
        self.assertEqual(err, [])
        order, details = added[0]
        env.orders.append(order)
        env.add_order_details(order["order_id"], details)
        # Keep energy slightly above hub swap threshold (19.5 < 21.0) if dispatched immediately at t=0,
        # OR set energy right after takeoff once UAV clears P-HUB so it reaches P-A1 with <= 65% (19.5 Wh).
        self.assertEqual(env.dispatch_pending(), ["SWAP-FIELD"])
        uav = env.vehicles[0]
        for _ in range(25):
            env.prepare()
            env.step(env.heuristic())
            if uav["cargo"]:
                break
        uav["energy_wh"] = 18.0
        saw_field_swap = False
        for _ in range(300):
            env.prepare()
            env.step(env.heuristic())
            if uav.get("swapping") and uav.get("swap_station_id") == "P-A1":
                saw_field_swap = True
                self.assertIn(uav["state"], ("idle", "pickup", "delivery", "waiting", "flying", "returning"))
            if saw_field_swap and not uav.get("swapping"):
                break
        self.assertTrue(saw_field_swap)
        self.assertGreaterEqual(uav["energy_wh"], 28.0)
        a1_station = env.workflow["battery_stations"]["P-A1"]
        self.assertEqual(a1_station["total_swaps"], 1)
        ready_after = [p for p in a1_station["packs"] if p["status"] == "ready"]
        charging_after = [p for p in a1_station["packs"] if p["status"] != "ready"]
        self.assertEqual(len(ready_after), a1_station["capacity"] - 1)
        self.assertEqual(len(charging_after), 1)
        self.assertLess(charging_after[0]["energy_wh"], 19.5)

    @_require_online
    def test_strict_global_priority_delivery_order_50_orders(self):
        from pathlib import Path
        from backend.operations import check_orders, read_excel

        env = HubWorkflowEnv(campus_hub_scenario())
        items, parse_errors = read_excel(Path("scenarios/excel/07-50-shift-capacity.xlsx").read_bytes())
        self.assertEqual(parse_errors, [])
        added, check_errors = check_orders(env, items)
        self.assertEqual(check_errors, [])
        for order, details in added:
            env.orders.append(order)
            env.add_order_details(order["order_id"], details)

        env.dispatch_pending()
        flows = env.workflow["orders"]
        for _ in range(700):
            env.prepare()
            env.step(env.heuristic())
            urgent_done = all(
                o["state"] == "delivered" for o in env.orders if flows[o["order_id"]]["priority"] == "urgent"
            )
            important_done = all(
                o["state"] == "delivered" for o in env.orders if flows[o["order_id"]]["priority"] == "important"
            )
            normal_delivered = sum(
                o["state"] == "delivered" for o in env.orders if flows[o["order_id"]]["priority"] == "normal"
            )
            if urgent_done and important_done and normal_delivered >= 3:
                break

        self.assertEqual(env.metrics()["separation_violation_steps"], 0)
        urgent_times = [
            o["delivered_at"] for o in env.orders if flows[o["order_id"]]["priority"] == "urgent" and o["delivered_at"] is not None
        ]
        important_times = [
            o["delivered_at"] for o in env.orders if flows[o["order_id"]]["priority"] == "important" and o["delivered_at"] is not None
        ]
        normal_times = [
            o["delivered_at"] for o in env.orders if flows[o["order_id"]]["priority"] == "normal" and o["delivered_at"] is not None
        ]
        self.assertEqual(len(urgent_times), 3)
        self.assertEqual(len(important_times), 8)
        self.assertGreaterEqual(len(normal_times), 3)
        self.assertLess(max(urgent_times), min(important_times))
        self.assertLess(max(urgent_times), min(normal_times))
        self.assertLess(max(important_times), min(normal_times))


if __name__ == "__main__":
    unittest.main()

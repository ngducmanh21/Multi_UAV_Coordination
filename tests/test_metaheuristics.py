"""Unit tests for Tabu Search and Genetic Algorithm upper-layer D-PDPTW solvers."""

import importlib.util
import unittest

from core.online.campus import campus_hub_scenario
from core.online.hub_workflow import HubWorkflowEnv


def _sample_rows():
    return [
        (2, {"order_id": "M-URG-1", "pickup_code": "P-MEDICAL", "pad_code": "P-A1", "mass_kg": 0.8, "due_in_min": 20, "priority": "urgent"}),
        (3, {"order_id": "M-NRM-1", "pickup_code": "P-HUB", "pad_code": "P-LIBRARY", "mass_kg": 0.9, "due_in_min": 25, "priority": "normal"}),
        (4, {"order_id": "M-NRM-2", "pickup_code": "P-LIBRARY", "pad_code": "P-SPORTS", "mass_kg": 0.8, "due_in_min": 25, "priority": "normal"}),
        (5, {"order_id": "M-NRM-3", "pickup_code": "P-A1", "pad_code": "P-C", "mass_kg": 0.7, "due_in_min": 25, "priority": "normal"}),
        (6, {"order_id": "M-NRM-4", "pickup_code": "P-HUB", "pad_code": "P-B", "mass_kg": 0.8, "due_in_min": 25, "priority": "normal"}),
        (7, {"order_id": "M-NRM-5", "pickup_code": "P-B", "pad_code": "P-DORM", "mass_kg": 0.9, "due_in_min": 25, "priority": "normal"}),
    ]


def _run_solver(solver_name, ticks=120):
    from backend.operations import check_orders

    cfg = campus_hub_scenario(rolling_horizon_s=10)
    cfg["horizon_s"] = 1800
    cfg["campus"]["dpdptw"]["upper_solver"] = solver_name
    env = HubWorkflowEnv(cfg)
    added, errors = check_orders(env, _sample_rows())
    if errors:
        raise AssertionError(errors)
    for order, details in added:
        env.orders.append(order)
        env.add_order_details(order["order_id"], details)
    env.dispatch_pending()
    for _ in range(ticks):
        env.prepare()
        env.step(env.heuristic())
    return env


@unittest.skipUnless(importlib.util.find_spec("pydantic") is not None, "Online dependencies required")
class TestUpperLayerMetaheuristics(unittest.TestCase):
    def test_solvers_preserve_coupling_precedence_and_separation(self):
        for solver in ("regret2", "alns", "tabu", "ga"):
            with self.subTest(solver=solver):
                env = _run_solver(solver, ticks=180)
                metrics = env.metrics()
                self.assertEqual(metrics["separation_violation_steps"], 0)
                # Every active route_stops sequence must satisfy pickup before delivery.
                for v in env.vehicles:
                    stops = v.get("route_stops") or []
                    picked = set()
                    onboard = {o["order_id"] for o in v["cargo"]}
                    for st in stops:
                        oid = st["order_id"]
                        if st["kind"] == "pickup":
                            self.assertNotIn(oid, onboard)
                            self.assertNotIn(oid, picked)
                            picked.add(oid)
                        else:
                            self.assertTrue(oid in onboard or oid in picked)
                # Urgent order must be dispatched or already delivered early.
                urg = next(o for o in env.orders if o["order_id"] == "M-URG-1")
                self.assertTrue(
                    urg["state"] == "delivered" or env.workflow["orders"]["M-URG-1"]["phase"] in ("to_pickup", "pickup", "in_flight")
                )

    def test_unknown_upper_solver_raises(self):
        with self.assertRaises(ValueError):
            _run_solver("nonexistent_solver", ticks=0)


if __name__ == "__main__":
    unittest.main()

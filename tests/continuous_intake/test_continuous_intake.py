"""Automated unit tests for continuous random order intake and mid-flight urgent injection."""

import importlib.util
import random
import unittest

from core.online.campus import campus_hub_scenario
from core.online.hub_workflow import HubWorkflowEnv
from tests.continuous_intake.generator import (
    DEFAULT_PRIORITY_WEIGHTS,
    build_random_order,
    compute_min_separation_m,
    parse_weights,
)
from tests.continuous_intake.scenario_urgent_interrupt import (
    parse_args as parse_scenario_args,
    run_offline as run_urgent_interrupt_offline,
)
from tests.continuous_intake.stream_random_orders import (
    parse_args as parse_stream_args,
    run_offline_stream,
)


@unittest.skipUnless(importlib.util.find_spec("pydantic") is not None, "Online dependencies required")
class ContinuousIntakeTests(unittest.TestCase):
    def test_priority_weights_make_urgent_rarest(self):
        rng = random.Random(2026)
        weights = parse_weights("normal=0.68,important=0.22,urgent=0.10")
        self.assertEqual(weights, DEFAULT_PRIORITY_WEIGHTS)
        counts = {"normal": 0, "important": 0, "urgent": 0}
        for seq in range(1, 2001):
            order = build_random_order(seq, rng, weights=weights)
            self.assertIsNotNone(order)
            counts[order["priority"]] += 1
        self.assertLess(counts["urgent"], counts["important"])
        self.assertLess(counts["important"], counts["normal"])
        self.assertGreater(counts["urgent"], 120)
        self.assertLess(counts["urgent"], 280)

    def test_generated_orders_pass_backend_validation(self):
        from backend.operations import check_orders, delivery_pads

        env = HubWorkflowEnv(campus_hub_scenario())
        pad_codes = tuple(p["code"] for p in delivery_pads(env))
        rng = random.Random(77)
        items = []
        for seq in range(1, 31):
            order = build_random_order(
                seq,
                rng,
                pad_codes=pad_codes,
                remaining_s=env.config["horizon_s"] - env.time,
            )
            self.assertIsNotNone(order)
            self.assertNotEqual(order["pickup_code"], order["pad_code"])
            items.append((seq + 1, order))
        added, errors = check_orders(env, items)
        self.assertEqual(errors, [])
        self.assertEqual(len(added), 30)

    def test_urgent_order_interrupts_normal_delivery_safely(self):
        args = parse_scenario_args(
            ["--offline", "--normal-count", "4", "--urgent-count", "1", "--offline-mid-s", "25", "--seed", "101"]
        )
        result = run_urgent_interrupt_offline(args)
        env = result["env"]
        urgent_id = result["urgent_ids"][0]
        self.assertIn(urgent_id, result["dispatched_after_interrupt"])
        self.assertEqual(result["metrics"]["separation_violation_steps"], 0)
        self.assertGreaterEqual(result["min_separation_m"], 6.0)
        self.assertEqual(env.workflow["orders"][urgent_id]["phase"], "confirmed")
        self.assertEqual(result["metrics"]["delivered"], 5)

    def test_stream_runner_offline_bounded_stops_cleanly(self):
        args = parse_stream_args(
            [
                "--offline",
                "--max-orders",
                "5",
                "--min-interval",
                "1",
                "--max-interval",
                "2",
                "--sim-speed",
                "2",
                "--seed",
                "42",
            ]
        )
        stats = run_offline_stream(args, parse_weights(args.weights), [False])
        self.assertEqual(stats.total_sent, 5)
        self.assertEqual(sum(stats.by_priority.values()), 5)
        self.assertEqual(stats.dispatched + stats.queued, 5)


if __name__ == "__main__":
    unittest.main()

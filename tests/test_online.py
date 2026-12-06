import unittest
from core.online.environment import CorridorEnv, scenario, OBS_SIZE


class OnlineTests(unittest.TestCase):
    def test_heuristic_delivers_returns_and_keeps_aircraft_present(self):
        env = CorridorEnv(scenario(seed=1))
        while env.status not in ("completed", "failed", "truncated"):
            env.prepare()
            env.step(env.heuristic())
        self.assertEqual(env.status, "completed")
        self.assertEqual(env.metrics()["delivered"], 12)
        self.assertEqual(env.violations, 0)
        self.assertTrue(all(v["node"] == v["home"] for v in env.vehicles))
        self.assertEqual(len(env.telemetry), 4 * (env.time + 1))
        self.assertEqual(
            len({a["order_id"] for a in env.assignments}), len(env.assignments)
        )
        self.assertTrue(
            all(s["load_kg"] <= 3 and s["energy_wh"] >= 0 for s in env.states)
        )

    def test_repeatability_and_observation(self):
        a, b = CorridorEnv(), CorridorEnv()
        for _ in range(20):
            self.assertEqual(a.prepare(), b.prepare())
            self.assertTrue(all(len(r) == OBS_SIZE for r in a.observe()["observation"]))
            a.step(a.heuristic())
            b.step(b.heuristic())
        left, right = a.snapshot(), b.snapshot()
        for snapshot in (left, right):
            snapshot["metrics"].pop("replan_ms_mean")
            snapshot["metrics"].pop("replan_ms_max")
        self.assertEqual(left, right)

    def test_masks_and_closure(self):
        env = CorridorEnv()
        env.prepare()
        env.add_event({"type": "close_edge", "edge": ["0", "1"]})
        for _ in range(2):
            env.step([0] * 4)
        self.assertFalse(env.masks()[0][1])
        env.step([1, 0, 0, 0])
        self.assertEqual(env.decisions[-4]["intervention_reason"], "action_mask")
        self.assertEqual(env.vehicles[0]["node"], "0")

    def test_joint_conflict_is_rejected(self):
        env = CorridorEnv(scenario(uavs=2))
        a, b = env.vehicles
        a.update(node="4", position=list(env.nodes["4"]), target="6")
        b.update(node="6", position=list(env.nodes["6"]), target="4")
        actions = [env.adj[v["node"]].index("5") + 1 for v in (a, b)]
        _, _, _, _, info = env.step(actions)
        self.assertIn("joint_reservation", info["reasons"])
        self.assertEqual(env.violations, 0)

    def test_new_order_not_teleported_and_timeout_distinct(self):
        env = CorridorEnv(scenario(horizon=4))
        env.prepare()
        env.add_event(
            {
                "type": "new_order",
                "order": {
                    "order_id": "NEW",
                    "goal": "6",
                    "mass_kg": 1,
                    "deadline_s": 120,
                },
            }
        )
        self.assertEqual(env.orders[-1]["state"], "pending")
        for _ in range(4):
            _, _, terminal, truncated, _ = env.step([0] * 4)
        self.assertFalse(terminal)
        self.assertTrue(truncated)
        self.assertEqual(env.orders[-1]["assigned_uav"], None)

    def test_energy_includes_pickup_and_wait(self):
        env = CorridorEnv()
        env.prepare()
        before = env.vehicles[0]["energy_wh"]
        env.step([0] * 4)
        self.assertLess(env.vehicles[0]["energy_wh"], before)

    def test_slowdown_preserves_committed_edge_power(self):
        env = CorridorEnv()
        v = env.vehicles[0]
        v["edge"] = {"to": "4", "remaining": 3, "speed_mps": 10}
        before = env.power(v, True)
        env.add_event({"type": "slow_uav", "uav_id": v["uav_id"], "factor": 0.5})
        self.assertEqual(env.power(v, True), before)
        v["edge"] = None
        self.assertLess(env.power(v, True), before)


if __name__ == "__main__":
    unittest.main()

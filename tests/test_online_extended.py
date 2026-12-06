import unittest
from core.online.environment import CorridorEnv, scenario
from core.online.dispatch import allocate, route_cost


class ExtendedTests(unittest.TestCase):
    def test_alns_feasibility_and_never_worse_than_insertion(self):
        env = CorridorEnv(scenario(seed=7, orders=20, dispatcher="alns"))
        pending = [o for o in env.orders if o["release_time_s"] == 0]
        greedy = allocate(env, env.vehicles, pending, 0)
        optimized = allocate(env, env.vehicles, pending, 40)

        def objective(plan):
            return (len(pending) - sum(map(len, plan.values()))) * 10000 + sum(
                route_cost(env, v, plan[v["uav_id"]]) if plan[v["uav_id"]] else 0
                for v in env.vehicles
            )

        self.assertLessEqual(objective(optimized), objective(greedy))
        assigned = [o["order_id"] for orders in optimized.values() for o in orders]
        self.assertEqual(len(assigned), len(set(assigned)))
        self.assertEqual(optimized, allocate(env, env.vehicles, pending, 40))

    def test_event_replan_cannot_transfer_onboard_parcels(self):
        env = CorridorEnv(scenario(dispatcher="alns"))
        env.prepare()
        owners = {
            o["order_id"]: o["assigned_uav"]
            for o in env.orders
            if o["state"] == "onboard"
        }
        env.add_event({"type": "close_edge", "edge": ["5", "6"]})
        env.add_event(
            {
                "type": "new_order",
                "order": {
                    "order_id": "NEW",
                    "goal": "6",
                    "mass_kg": 1,
                    "deadline_s": 200,
                },
            }
        )
        env.prepare()
        self.assertTrue(
            all(
                next(o for o in env.orders if o["order_id"] == key)["assigned_uav"]
                == owner
                for key, owner in owners.items()
            )
        )
        self.assertGreaterEqual(env.metrics()["replan_ms_max"], 0)

    def test_deadlock_is_distinct_from_timeout(self):
        env = CorridorEnv(scenario())
        env.prepare()
        for _ in range(40):
            _, _, terminal, truncated, _ = env.step([0] * 4)
            if terminal:
                break
        self.assertTrue(terminal)
        self.assertFalse(truncated)
        self.assertEqual(env.failure_reason, "deadlock")
        self.assertEqual(env.deadlocks, 1)

    def test_eight_uav_and_unseen_map_preserve_inventory_and_safety(self):
        env = CorridorEnv(
            scenario(
                seed=21,
                uavs=8,
                orders=50,
                map_id="detour",
                horizon=120,
                dispatcher="alns",
            )
        )
        while env.status not in ("completed", "failed", "truncated"):
            env.prepare()
            env.step(env.heuristic())
        self.assertEqual(env.violations, 0)
        self.assertTrue(all(s["load_kg"] <= 3 for s in env.states))
        self.assertEqual(
            len(env.assignments), len({a["order_id"] for a in env.assignments})
        )
        self.assertEqual(len(env.telemetry), 8 * (env.time + 1))

    def test_velocity_observation_tracks_committed_speed(self):
        env = CorridorEnv()
        v = env.vehicles[0]
        v["edge"] = {"to": "4", "remaining": 4, "speed_mps": 10}
        row = env.observe()["observation"][0]
        self.assertEqual(row[-4:], [0.0, 1.0, 0.0, 1.0])


if __name__ == "__main__":
    unittest.main()

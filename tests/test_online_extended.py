import unittest
from core.online.environment import CorridorEnv, scenario
from core.online.dispatch import allocate, route_cost


class ExtendedTests(unittest.TestCase):
    def test_loaded_wait_at_own_pad_does_not_consume_hover_power(self):
        env = CorridorEnv(scenario())
        env.prepare()
        env.step([0] * 4)
        env.step([0] * 4)
        vehicle = env.vehicles[0]
        self.assertTrue(vehicle["cargo"])
        energy = vehicle["energy_wh"]
        for _ in range(10):
            env.step([0] * 4)
        self.assertEqual(vehicle["energy_wh"], energy)
        # A hold outside its pad is still airborne and consumes power.
        vehicle.update(node="4", position=list(env.nodes["4"]))
        env.step([0] * 4)
        self.assertLess(vehicle["energy_wh"], energy)

    def test_seeded_events_reach_both_worker_modes(self):
        from core.online.events import training_events
        from core.online.vector import VectorEnv

        config = scenario(seed=33)
        schedule = training_events(config)
        self.assertEqual(schedule, training_events(config))
        self.assertNotEqual(schedule, training_events(scenario(seed=34)))
        self.assertEqual([t for t, _ in schedule], sorted(t for t, _ in schedule))
        for processes in (False, True):
            pool = VectorEnv([config], processes=processes)
            try:
                for _, event in schedule:
                    pool.add_event(0, event)
                self.assertEqual(pool.call("metrics", [()])[0]["total_orders"], 13)
            finally:
                pool.close()

    def test_fractional_travel_deadline_is_not_accepted(self):
        import math

        for dispatcher in ("greedy", "alns"):
            config = scenario(uavs=2, orders=1, dispatcher=dispatcher)
            config["orders"] = [
                dict(
                    order_id="tight",
                    goal="4",
                    mass_kg=0.5,
                    release_time_s=0,
                    deadline_s=17.5,
                )
            ]
            env = CorridorEnv(config)
            env.add_event(dict(type="slow_uav", uav_id="UAV-01", factor=0.3))
            self.assertTrue(math.isinf(route_cost(env, env.vehicles[0], env.orders)))
            env.prepare()
            self.assertNotEqual(env.orders[0]["assigned_uav"], "UAV-01")

    def test_fractional_forecast_matches_every_executed_step(self):
        env = CorridorEnv(scenario(uavs=2))
        v = env.vehicles[0]
        v.update(target="4", slow=0.3)
        action = env.adj["0"].index("4") + 1
        forecast = env._forecast(v, action)
        for tick in range(1, 15):
            env.step([action if tick == 1 else 0, 0])
            segment = next(s for s in forecast if s[0] <= tick <= s[1])
            begin, end, p, q, _ = segment
            fraction = (tick - begin) / (end - begin)
            expected = [a + (b - a) * fraction for a, b in zip(p, q)]
            for actual, predicted in zip(v["position"], expected):
                self.assertAlmostEqual(actual, predicted)

    def test_terminal_episode_is_immutable_to_prepare_and_events(self):
        import copy

        config = scenario(uavs=2, orders=1, horizon=1)
        config["orders"][0].update(release_time_s=1, deadline_s=100)
        env = CorridorEnv(config)
        env.prepare()
        env.step([0, 0])
        before = copy.deepcopy(env.__dict__)
        env.prepare()
        with self.assertRaisesRegex(ValueError, "ended"):
            env.add_event(dict(type="close_edge", edge=["0", "1"]))
        self.assertEqual(env.__dict__, before)

    def test_shared_destination_uses_single_service_and_actual_energy(self):
        config = scenario(uavs=2, orders=2)
        config["orders"] = [
            dict(order_id=str(i), goal="4", mass_kg=0.5, release_time_s=0, deadline_s=8)
            for i in range(2)
        ]
        env = CorridorEnv(config)
        self.assertEqual(route_cost(env, env.vehicles[0], env.orders), 80)
        while env.status not in ("completed", "failed", "truncated"):
            env.prepare()
            env.step(env.heuristic())
        self.assertEqual([o["delivered_at"] for o in env.orders], [8, 8])
        self.assertAlmostEqual(env.energy_used, (28 * 4 + 48 * 4 + 40 * 4) / 3600)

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

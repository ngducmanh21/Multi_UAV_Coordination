import unittest
from core.online.environment import CorridorEnv, scenario
from core.online.reservations import itinerary, leg, motion
from core.coordination.separation import separation


class ReservationTests(unittest.TestCase):
    def test_wait_is_in_deadline_and_energy_budget(self):
        env = CorridorEnv(scenario(uavs=2, orders=1))
        v = env.vehicles[0]
        order = dict(order_id="x", goal="1", mass_kg=1, deadline_s=100)
        clear = itinerary(env, v, [order], [])
        obstacle = [(0, 12, env.nodes["1"], env.nodes["1"], "waiting")]
        delayed = itinerary(env, v, [order], [obstacle])
        self.assertIsNotNone(delayed)
        self.assertGreater(delayed["deliveries"]["x"], clear["deliveries"]["x"])
        self.assertGreaterEqual(
            separation(delayed["segments"], obstacle), env.config["separation_m"] - 1e-7
        )
        order["deadline_s"] = clear["deliveries"]["x"]
        self.assertIsNone(itinerary(env, v, [order], [obstacle]))
        order["deadline_s"] = 100
        exhausted = dict(v, energy_wh=clear["energy_wh"] + v["reserve_wh"] - 0.001)
        self.assertIsNone(itinerary(env, exhausted, [order], []))

    def test_fractional_edge_prediction_matches_engine(self):
        env = CorridorEnv(scenario(uavs=2, orders=1))
        v = env.vehicles[0]
        v.update(target="4", slow=0.3)
        predicted = motion(env, "0", "4", 0, 3)
        from core.simulation.trajectory import position

        action = env.adj["0"].index("4") + 1
        for tick in range(1, 15):
            env.step([action if tick == 1 else 0, 0])
            segment = next(p for p in predicted if p[0] <= tick <= p[1])
            for a, b in zip(v["position"], position(segment, tick)):
                self.assertAlmostEqual(a, b)

    def test_private_pads_are_not_transit_nodes(self):
        env = CorridorEnv(scenario(uavs=8, orders=1))
        _, path = env.route("0", "6")
        self.assertFalse(set(path[1:-1]) & {v["home"] for v in env.vehicles})
        v = env.vehicles[0]
        v["target"] = "6"
        self.assertFalse(env.masks()[0][env.adj["0"].index("1") + 1])

    def test_policy_deviation_invalidates_reserved_motion(self):
        env = CorridorEnv(scenario(uavs=2, orders=3))
        env.prepare()
        for _ in range(3):
            env.step([0, 0])
            env.prepare()
        for v in env.vehicles:
            plan = env.reservations.get(v["uav_id"])
            if plan:
                self.assertTrue(any(p[0] <= env.time <= p[1] for p in plan["segments"]))


if __name__ == "__main__":
    unittest.main()

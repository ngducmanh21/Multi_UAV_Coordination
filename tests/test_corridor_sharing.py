from types import SimpleNamespace
import unittest

from core.online.reservations import safe


class CorridorSharingTest(unittest.TestCase):
    def test_shared_track_and_levels(self):
        env = SimpleNamespace(config={"map_id": "utc-campus", "separation_m": 6})

        def flight(start, x, end_x, z=35):
            return [(start, start + 3, [x, 0, z], [end_x, 0, z], "flying")]

        booked = [flight(0, 0, 20)]
        # The same destination is reserved for another 21 seconds after arrival.
        self.assertFalse(safe(env, flight(2, 0, 20), booked))
        self.assertTrue(safe(env, flight(25, 0, 20), booked))
        # Opposite trajectories cross halfway between integer samples.
        self.assertFalse(safe(env, flight(0, 20, 0), booked))
        self.assertTrue(safe(env, flight(0, 20, 0, 65), booked))
        self.assertTrue(safe(env, flight(0, 20, 0, 105), booked))

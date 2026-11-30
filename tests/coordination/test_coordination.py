import json
import unittest
from pathlib import Path
from core.geometry.obstacles import intersects
from core.planning.routes import shortest_path
from core.coordination.separation import separation
from core.coordination.scheduler import simulate
from core.telemetry.sampling import telemetry
from core.validation.scenario import validate

class CoordinationTests(unittest.TestCase):
    def setUp(self):
        self.scene=json.loads(Path('scenarios/examples/small-campus.json').read_text())

    def test_between_sample_collision(self):
        a=[(0,1,[-1,0,0],[1,0,0],'flying')]
        b=[(0,1,[0,-1,0],[0,1,0],'flying')]
        self.assertAlmostEqual(separation(a,b),0)

    def test_dispatch_and_determinism(self):
        plans=simulate(self.scene)
        self.assertEqual(plans,simulate(self.scene))
        self.assertGreater(plans[1]['delay_s'],0)
        self.assertGreaterEqual(separation(*[p['segments'] for p in plans]),12)

    def test_waiting_is_occupied(self):
        a=[(0,10,[0,0,0],[0,0,0],'waiting')]
        b=[(0,10,[-5,0,0],[5,0,0],'flying')]
        self.assertEqual(separation(a,b),0)

    def test_budget_failure(self):
        self.scene['rules']['max_delay_s']=0
        with self.assertRaises(ValueError): simulate(self.scene)


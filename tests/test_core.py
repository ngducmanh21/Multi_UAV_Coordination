import json
import unittest
from pathlib import Path
from core.geometry.obstacles import intersects
from core.planning.routes import shortest_path
from core.coordination.separation import separation
from core.coordination.scheduler import simulate
from core.telemetry.sampling import telemetry
from core.validation.scenario import validate

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.scene=json.loads(Path('scenarios/small-campus.json').read_text())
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
    def test_obstacle_blocks_route(self):
        self.scene['obstacles'].append({'min':[-2,-2,0],'max':[2,2,50]})
        with self.assertRaises(ValueError): shortest_path(self.scene,'west','east')
    def test_contact_is_collision(self):
        self.assertTrue(intersects([-2,1,0],[2,1,0],{'min':[-1,-1,-1],'max':[1,1,1]}))
    def test_reject_nan(self):
        self.scene['missions'][0]['speed_mps']=float('nan')
        with self.assertRaises(ValueError): validate(self.scene)
    def test_budget_failure(self):
        self.scene['rules']['max_delay_s']=0
        with self.assertRaises(ValueError): simulate(self.scene)
    def test_states_and_unique_rows(self):
        rows=telemetry(simulate(self.scene),'test',1)
        self.assertEqual(len(rows),len({(r['uav_id'],r['time_s']) for r in rows}))
        self.assertEqual({r['status'] for r in rows},{'waiting','pickup','flying','delivery','completed'})

if __name__=='__main__': unittest.main()

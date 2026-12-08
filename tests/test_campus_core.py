import json, math, unittest
from pathlib import Path
from core.online.environment import CorridorEnv, scenario
from core.online.campus import edge_clear

class CampusCoreTests(unittest.TestCase):
    def test_shared_graph_and_real_replay_geometry(self):
        graph=json.loads(Path('web/assets/campus/network.json').read_text(encoding='utf-8'))
        data=json.loads(Path('web/data/campus-example.json').read_text(encoding='utf-8'))
        self.assertEqual(data['config']['campus']['sha256'],graph['sha256'])
        self.assertEqual(data['config']['nodes'],graph['nodes'])
        self.assertEqual(data['config']['edges'],graph['edges'])
        previous={}
        for row in data['telemetry']:
            p=[row[k] for k in ('x','y','z')]
            if row['uav_id'] in previous:
                a=previous[row['uav_id']]
                self.assertTrue(edge_clear(graph,a,p),(a,p))
            previous[row['uav_id']]=p
        self.assertEqual(data['snapshot']['status'],'completed')
        self.assertEqual(data['metrics']['separation_violation_steps'],0)
        for v in data['snapshot']['vehicles']:
            self.assertLess(math.dist(v['position'],graph['nodes'][v['home']]),1e-8)

    def test_eight_aircraft_shared_destination_and_fixed_stands(self):
        config=scenario(seed=9,uavs=8,orders=8,horizon=1800,map_id='utc-campus')
        goal=next(p['node'] for p in config['campus']['pads'] if p['id']=='a1')
        for order in config['orders']:order['goal']=goal
        env=CorridorEnv(config)
        self.assertTrue(all(len(mask)==config['action_size'] for mask in env.masks()))
        with self.assertRaises(ValueError):
            env.add_event({'type':'new_order','order':{'order_id':'INVALID','goal':'0','mass_kg':1,'deadline_s':1800}})
        while env.status not in ('completed','failed','truncated'):
            env.prepare();env.step(env.heuristic())
        self.assertEqual(env.status,'completed',env.metrics())
        self.assertEqual(env.metrics()['delivered'],8)
        self.assertEqual(env.violations,0)
        self.assertTrue(all(v['node']==v['home'] for v in env.vehicles))

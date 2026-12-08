import importlib.util, unittest, tempfile, copy
from pathlib import Path

@unittest.skipUnless(importlib.util.find_spec('torch'), 'PyTorch optional')
class CampusLearningTests(unittest.TestCase):
    def test_all_neighbors_vertical_features_mask_and_no_teacher_at_inference(self):
        import torch
        from unittest.mock import patch
        from core.online.campus_learning import CampusEnv,CAMPUS_OBS_SIZE
        from core.online.environment import scenario
        from core.online.learning import Policy,infer,tensors
        torch.set_num_threads(1)
        env=CampusEnv(scenario(map_id='utc-campus',orders=2,horizon=900,uavs=2))
        node=next(n for n,a in env.adj.items() if len(a)==6)
        v=env.vehicles[0];v.update(node=node,position=list(env.nodes[node]),target=v['home'])
        observation=env.observe()
        self.assertEqual(len(observation['observation'][0]),CAMPUS_OBS_SIZE)
        self.assertEqual(len(observation['action_mask'][0]),7)
        for i in range(6):
            self.assertAlmostEqual(observation['observation'][0][52+i],(env.nodes[env.adj[node][i]][2]-v['position'][2])/105)
        model=Policy('gnn',obs_size=66,action_size=7,actor_layout='campus-edge-v1')
        with patch.object(env,'heuristic',side_effect=AssertionError('Teacher called at inference')):
            actions=infer(model,observation)
        self.assertTrue(all(mask[a] for mask,a in zip(observation['action_mask'],actions)))
        with self.assertRaisesRegex(ValueError,'observation size|action size'):
            infer(Policy('gnn'),observation)
        model.campus_sha256='different'
        with self.assertRaisesRegex(ValueError,'geometry mismatch'):infer(model,observation)

    def test_checkpoint_roundtrip_and_dynamic_events_only_use_stands(self):
        import torch
        from core.online.learning import Policy,load_policy
        from core.online.campus_learning import CAMPUS_OBS_VERSION
        from core.online.environment import scenario,ENGINE_VERSION
        from core.online.events import training_events
        config=scenario(map_id='utc-campus')
        pads={p['node'] for p in config['campus']['pads']}
        for _,event in training_events(config):
            if event['type']=='new_order':self.assertIn(event['order']['goal'],pads)
        model=Policy('gnn',obs_size=66,action_size=7,actor_layout='campus-edge-v1')
        checkpoint=dict(spec=model.spec,state_dict=model.state_dict(),observation_version=CAMPUS_OBS_VERSION,training_config={'engine_version':ENGINE_VERSION,'campus_sha256':config['campus']['sha256']})
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'model.pt';torch.save(checkpoint,path)
            loaded,_=load_policy(path)
            self.assertEqual(loaded.spec['action_size'],7)
            self.assertEqual(loaded.campus_sha256,config['campus']['sha256'])
            checkpoint['spec']['action_size']=5;torch.save(checkpoint,path)
            with self.assertRaisesRegex(ValueError,'action layout'):load_policy(path)

    def test_campus_multiprocess_worker_uses_versioned_observation(self):
        from core.online.vector import VectorEnv
        from core.online.environment import scenario
        from core.online.campus_learning import CAMPUS_OBS_VERSION
        pool=VectorEnv([scenario(map_id='utc-campus',uavs=2,orders=1,horizon=4)],processes=True)
        try:
            obs=pool.prepare()[0]
            self.assertEqual(obs['observation_version'],CAMPUS_OBS_VERSION)
            self.assertEqual(len(obs['action_mask'][0]),7)
            self.assertEqual(len(pool.step([[0,0]])[0][0]['observation'][0]),66)
        finally:pool.close()

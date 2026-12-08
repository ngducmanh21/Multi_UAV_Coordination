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
        from core.online.campus_learning import CAMPUS_V2_VERSION
        for version,size in ((CAMPUS_OBS_VERSION,66),(CAMPUS_V2_VERSION,88)):
            with self.subTest(version=version):
                pool=VectorEnv([scenario(map_id='utc-campus',uavs=2,orders=1,horizon=4)],processes=True,observation_version=version)
                try:
                    obs=pool.prepare()[0]
                    self.assertEqual(obs['observation_version'],version)
                    self.assertEqual(len(obs['action_mask'][0]),7)
                    self.assertEqual(len(pool.step([[0,0]])[0][0]['observation'][0]),size)
                    reset=pool.reset_one(0,scenario(map_id='utc-campus',uavs=2,orders=1,horizon=4))
                    self.assertEqual(reset['observation_version'],version)
                finally:pool.close()



    def test_v2_migration_preserves_logits_and_exposes_pad_conflict(self):
        import json, copy, torch
        from unittest.mock import patch
        from core.online.campus_learning import CampusEnv, CampusEnvV2, extend_campus_policy, CAMPUS_V2_VERSION
        from core.online.learning import load_policy, tensors, infer
        from core.online.history_features import environment_for_observation
        torch.set_num_threads(1)
        replay=json.loads(Path('web/data/campus-learned-example.json').read_text(encoding='utf-8'))
        env=CampusEnvV2(replay['config'])
        env.vehicles=copy.deepcopy(replay['snapshot']['vehicles'])
        env.orders=copy.deepcopy(replay['snapshot']['orders']);env.time=521
        old,_=load_policy('models/campus-gnn-mappo.pt');new=extend_campus_policy(old)
        old.eval();new.eval()
        with patch.object(env,'heuristic',side_effect=AssertionError('Teacher at inference')):
            obs=env.observe();legacy=CampusEnv.observe(env)
            self.assertEqual(len(obs['observation'][0]),88)
            self.assertEqual(obs['observation_version'],CAMPUS_V2_VERSION)
            with torch.no_grad():
                before,_=old(*tensors(legacy));after,_=new(*tensors(obs))
            torch.testing.assert_close(before.logits,after.logits)
            self.assertEqual(infer(old,legacy),infer(new,obs))
        # Incoming aircraft's descent and parked aircraft's ascent conflict.
        self.assertEqual(obs['observation'][1][72+4],0)
        self.assertEqual(obs['observation'][2][72+1],0)
        self.assertIsInstance(environment_for_observation(replay['config'],CAMPUS_V2_VERSION),CampusEnvV2)
        with self.assertRaisesRegex(ValueError,'observation size'):infer(new,legacy)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'v2.pt'
            from core.online.environment import ENGINE_VERSION
            torch.save(dict(spec=new.spec,state_dict=new.state_dict(),observation_version=CAMPUS_V2_VERSION,training_config={'engine_version':ENGINE_VERSION,'campus_sha256':new.campus_sha256}),path)
            restored,_=load_policy(path)
            self.assertEqual(infer(new,obs),infer(restored,obs))

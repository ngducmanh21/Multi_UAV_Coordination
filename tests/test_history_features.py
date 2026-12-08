import importlib.util
import unittest


@unittest.skipUnless(importlib.util.find_spec("torch"), "PyTorch optional")
class HistoryFeatureTests(unittest.TestCase):
    def test_extension_preserves_incumbent_before_learning(self):
        import torch
        from core.online.learning import Policy, tensors
        from core.online.history_features import HistoryEnv, extend_policy
        from core.online.environment import scenario

        torch.set_num_threads(1)
        torch.manual_seed(1)
        old = Policy("gnn", "mappo").eval()
        new = extend_policy(old).eval()
        env = HistoryEnv(scenario())
        env.vehicles[0]["hold_ticks"] = 15
        env.vehicles[0]["recent_nodes"] = [env.adj[env.vehicles[0]["node"]][0]]
        observation = env.observe()
        obs, masks, neighbors = tensors(observation)
        self.assertEqual(obs.shape[-1], 45)
        self.assertAlmostEqual(float(obs[0, 0, 40]), 0.5)
        self.assertAlmostEqual(float(obs[0, 0, 41]), 1 / 3)
        a, av = old(obs[..., :40], masks, neighbors)
        b, bv = new(obs, masks, neighbors)
        self.assertTrue(torch.allclose(a.logits, b.logits, atol=1e-6))
        self.assertTrue(torch.allclose(av, bv, atol=1e-6))

    def test_loader_rejects_unknown_observation(self):
        import torch, tempfile
        from pathlib import Path
        from core.online.learning import load_policy
        from core.online.history_features import HISTORY_VERSION

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "history.pt"
            torch.save({"observation_version": "unknown-history-version"}, path)
            with self.assertRaisesRegex(ValueError, "observation version"):
                load_policy(path)

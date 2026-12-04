import importlib.util
import unittest


@unittest.skipUnless(importlib.util.find_spec("torch"), "PyTorch optional")
class LearningTests(unittest.TestCase):
    def test_mask_probability_and_decentralized_actor(self):
        import torch
        from core.online.learning import Policy, tensors
        from core.online.environment import CorridorEnv

        torch.set_num_threads(1)
        obs, mask, neighbors = tensors(CorridorEnv().prepare())
        for architecture in ("mlp", "gnn"):
            model = Policy(architecture)
            obs, mask, neighbors = tensors(CorridorEnv().prepare())
            isolated = torch.eye(4, dtype=torch.bool).unsqueeze(0)
            dist, _ = model(obs, mask, isolated)
            self.assertTrue(
                torch.equal(dist.sample(), torch.zeros((1, 4), dtype=torch.long))
            )
            # No hidden access to distant agents through centralized critic.
            mask = torch.ones_like(mask)
            original, _ = model(obs, mask, isolated)
            changed = obs.clone()
            changed[:, 1:] += 10
            after, _ = model(changed, mask, isolated)
            self.assertTrue(
                torch.allclose(original.logits[:, 0], after.logits[:, 0], atol=1e-6)
            )


if __name__ == "__main__":
    unittest.main()

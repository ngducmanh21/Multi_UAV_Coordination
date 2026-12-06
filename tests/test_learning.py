import importlib.util
import unittest


@unittest.skipUnless(importlib.util.find_spec("torch"), "PyTorch optional")
class LearningTests(unittest.TestCase):
    def test_gae_bootstraps_truncation_but_cuts_episode_trace(self):
        import torch
        from core.online.training import advantages_for

        def entry(reward, next_value, done):
            return (
                None,
                None,
                None,
                None,
                None,
                torch.zeros((1, 1)),
                torch.tensor([reward]),
                torch.tensor([[next_value]]),
                torch.tensor([done]),
            )

        truncated = advantages_for(
            [entry(1.0, 2.0, False), entry(3.0, 5.0, True)], 1, "cpu"
        )
        self.assertAlmostEqual(truncated[1, 0, 0].item(), 7.95, places=5)
        self.assertAlmostEqual(
            truncated[0, 0, 0].item(), 1 + 0.99 * 2 + 0.99 * 0.95 * 7.95, places=5
        )
        terminated = advantages_for([entry(3.0, 0.0, True)], 1, "cpu")
        self.assertEqual(terminated.item(), 3.0)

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

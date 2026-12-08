import importlib.util
import unittest


@unittest.skipUnless(importlib.util.find_spec("torch"), "PyTorch optional")
class LearningTests(unittest.TestCase):
    def test_resume_preserves_better_incumbent_in_new_directory(self):
        import argparse
        import contextlib
        import io
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        import torch
        from core.online.training import train

        with tempfile.TemporaryDirectory() as folder:
            first, second = Path(folder) / "first", Path(folder) / "resumed"
            args = argparse.Namespace(
                updates=1,
                rollout=4,
                num_envs=1,
                eval_every=1,
                uavs=2,
                threads=1,
                seed=1,
                output=str(first),
                model="mlp",
                algorithm="mappo",
                device="cpu",
                resume=None,
                reward_json=None,
                orders=2,
                horizon=8,
                map_id="grid",
                dispatcher="greedy",
                processes=False,
                teacher_coef=0.2,
                curriculum_updates=0,
            )

            def rows(score):
                return [dict(completion_rate=score, intervention_rate=0)]

            with (
                patch("core.online.training.evaluate", return_value=rows(0.9)),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                train(args)
            args.resume, args.output, args.updates = (
                str(first / "last.pt"),
                str(second),
                2,
            )
            with (
                patch(
                    "core.online.training.evaluate",
                    side_effect=[rows(0.9)] + [rows(0.1)] * 5,
                ),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                train(args)
            best = torch.load(second / "best.pt", weights_only=True)
            last = torch.load(second / "last.pt", weights_only=True)
            self.assertEqual(best["update"], 1)
            self.assertEqual(last["update"], 2)
            self.assertAlmostEqual(best["validation_score"], 0.9)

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

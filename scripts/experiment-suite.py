"""Run the same budget/dispatcher for IPPO, MAPPO and Graph-MAPPO, three seeds."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    from core.online.training import train

    parser = argparse.ArgumentParser()
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--updates", type=int, default=12)
    parser.add_argument("--rollout", type=int, default=64)
    parser.add_argument("--num-envs", type=int, default=4)
    parser.add_argument("--processes", action="store_true")
    parser.add_argument("--warmstart-episodes", type=int, default=0)
    parser.add_argument("--output", default="runs/acceptance-training")
    parser.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
    parser.add_argument(
        "--methods",
        nargs="+",
        choices=["ippo-mlp", "mappo-mlp", "mappo-gnn"],
        default=["ippo-mlp", "mappo-mlp", "mappo-gnn"],
    )
    opts = parser.parse_args()
    if opts.device.startswith("cuda"):
        import torch

        if not torch.cuda.is_available():
            raise RuntimeError("CUDA unavailable; no silent CPU fallback")
    for seed in opts.seeds:
        for method in opts.methods:
            algorithm, model = method.split("-")
            args = argparse.Namespace(
                model=model,
                algorithm=algorithm,
                seed=seed,
                updates=opts.updates,
                rollout=opts.rollout,
                eval_every=max(1, opts.updates // 2),
                orders=12,
                threads=1,
                device=opts.device,
                output=str(Path(opts.output) / f"{algorithm}-{model}-seed{seed}"),
                num_envs=opts.num_envs,
                processes=opts.processes,
                uavs=4,
                curriculum_updates=max(1, opts.updates // 4),
                horizon=240,
                map_id="grid",
                dispatcher="greedy",
                reward_json=None,
                resume=None,
                dynamic_training=True,
                warmstart_episodes=opts.warmstart_episodes,
            )
            train(args)
            print(f"Finished {algorithm}-{model}-seed{seed}", flush=True)


if __name__ == "__main__":
    main()

"""Small inspectable shared-actor PPO implementation (MAPPO/IPPO, MLP/GAT).

No pretrained or synthetic checkpoints. Shield is part of the environment:
PPO stores proposed actions and their original masked distribution log-probs.
"""

import argparse
import time

import numpy as np
import torch
from torch import nn
from torch.distributions import Categorical

from .environment import (
    CorridorEnv,
    scenario,
    OBS_SIZE,
    OBS_VERSION,
    ACTION_SIZE,
    ENGINE_VERSION,
)


class Policy(nn.Module):
    def __init__(self, model="mlp", algorithm="mappo", hidden=64, obs_size=OBS_SIZE):
        super().__init__()
        self.spec = dict(
            model=model, algorithm=algorithm, hidden=hidden, obs_size=obs_size
        )
        self.encoder = nn.Sequential(
            nn.Linear(obs_size, hidden), nn.Tanh(), nn.Linear(hidden, hidden), nn.Tanh()
        )
        self.attention = (
            nn.MultiheadAttention(hidden, 2, batch_first=True)
            if model == "gnn"
            else None
        )
        self.actor = nn.Linear(hidden, ACTION_SIZE)
        critic_size = obs_size if algorithm == "ippo" else obs_size * 3
        self.critic = nn.Sequential(
            nn.Linear(critic_size, hidden),
            nn.Tanh(),
            nn.Linear(hidden, hidden),
            nn.Tanh(),
            nn.Linear(hidden, 1),
        )

    def forward(self, obs, masks, neighbors):
        x = self.encoder(obs)
        if self.attention:
            # Disclosed observation: agents within 80 m exchange local features.
            blocked = (~neighbors).repeat_interleave(2, dim=0)
            messages, _ = self.attention(x, x, x, attn_mask=blocked, need_weights=False)
            x = x + messages
        distribution = Categorical(logits=self.actor(x).masked_fill(~masks, -1e9))
        state = obs
        if self.spec["algorithm"] == "mappo":
            # Centralized critic only; global pooling never reaches actor.
            state = torch.cat(
                [
                    obs,
                    obs.mean(1, keepdim=True).expand_as(obs),
                    obs.amax(1, keepdim=True).expand_as(obs),
                ],
                -1,
            )
        return distribution, self.critic(state).squeeze(-1)


def tensors(observation, device="cpu"):
    return (
        torch.tensor(
            observation["observation"], dtype=torch.float32, device=device
        ).unsqueeze(0),
        torch.tensor(
            observation["action_mask"], dtype=torch.bool, device=device
        ).unsqueeze(0),
        torch.tensor(
            observation["neighbors"], dtype=torch.bool, device=device
        ).unsqueeze(0),
    )


def load_policy(path, device="cpu"):
    checkpoint = torch.load(path, map_location=device, weights_only=True)
    from .history_features import HISTORY_VERSION

    if checkpoint["observation_version"] not in (
        OBS_VERSION,
        "corridor-local-v1",
        HISTORY_VERSION,
    ):
        raise ValueError("Checkpoint observation version mismatch")
    if checkpoint.get("training_config", {}).get("engine_version") != ENGINE_VERSION:
        raise ValueError(
            "Checkpoint engine version mismatch; retrain for current engine"
        )
    spec = dict(checkpoint["spec"])
    spec.setdefault(
        "obs_size",
        36 if checkpoint["observation_version"] == "corridor-local-v1" else OBS_SIZE,
    )
    expected_size = {
        OBS_VERSION: OBS_SIZE,
        "corridor-local-v1": 36,
        HISTORY_VERSION: 45,
    }[checkpoint["observation_version"]]
    if spec["obs_size"] != expected_size:
        raise ValueError("Checkpoint observation size mismatch")
    model = Policy(**spec).to(device)
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()
    model.observation_version = checkpoint["observation_version"]
    return model, checkpoint


@torch.no_grad()
def infer(model, observation, device="cpu", deterministic=True):
    if (
        model.spec["obs_size"] != 36
        and len(observation["observation"][0]) != model.spec["obs_size"]
    ):
        raise ValueError("Policy and environment observation size mismatch")
    obs, masks, neighbors = tensors(observation, device)
    distribution, _ = model(obs[..., : model.spec["obs_size"]], masks, neighbors)
    action = distribution.logits.argmax(-1) if deterministic else distribution.sample()
    return action[0].cpu().tolist()


def evaluate(
    model,
    seeds,
    orders=12,
    dynamic=False,
    device="cpu",
    uavs=4,
    map_id="grid",
    dispatcher="greedy",
    horizon=240,
    env_factory=CorridorEnv,
):
    rows = []
    for seed in seeds:
        env = env_factory(
            scenario(
                seed=seed,
                orders=orders,
                uavs=uavs,
                map_id=map_id,
                dispatcher=dispatcher,
                horizon=horizon,
            )
        )
        timings = []
        while env.status not in ("completed", "truncated", "failed"):
            if dynamic:
                if env.time == 15:
                    env.add_event(
                        {
                            "type": "new_order",
                            "order": {
                                "order_id": "dynamic-1",
                                "goal": "6",
                                "mass_kg": 0.5,
                                "deadline_s": 160,
                            },
                        }
                    )
                if env.time == 25:
                    env.add_event({"type": "close_edge", "edge": ["4", "5"]})
                if env.time == 35:
                    env.add_event(
                        {"type": "slow_uav", "uav_id": "UAV-01", "factor": 0.5}
                    )
            obs = env.prepare()
            start = time.perf_counter()
            actions = (
                infer(model, obs, device) if model is not None else env.heuristic()
            )
            timings.append((time.perf_counter() - start) * 1000)
            env.step(actions)
        rows.append(
            dict(
                seed=seed,
                status=env.status,
                failure_reason=env.failure_reason,
                dynamic=dynamic,
                inference_ms=float(np.mean(timings)),
                **env.metrics(),
            )
        )
    return rows


def train(args):
    from .training import train as batched_train

    return batched_train(args)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--model", choices=["mlp", "gnn"], default="mlp")
    p.add_argument("--algorithm", choices=["mappo", "ippo"], default="mappo")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--updates", type=int, default=30)
    p.add_argument("--rollout", type=int, default=128)
    p.add_argument("--eval-every", type=int, default=10)
    p.add_argument("--orders", type=int, default=12)
    p.add_argument("--threads", type=int, default=1)
    p.add_argument("--device", default="cpu")
    p.add_argument("--output", default="runs/training/mappo-mlp-seed1")
    p.add_argument("--num-envs", type=int, default=1)
    p.add_argument("--processes", action="store_true")
    p.add_argument("--uavs", type=int, default=4)
    p.add_argument("--curriculum-updates", type=int, default=0)
    p.add_argument("--horizon", type=int, default=240)
    p.add_argument("--map-id", choices=["grid", "detour"], default="grid")
    p.add_argument("--dispatcher", choices=["greedy", "alns"], default="greedy")
    p.add_argument("--reward-json")
    p.add_argument("--resume")
    p.add_argument("--warmstart-episodes", type=int, default=0)
    p.add_argument("--validation-seed-count", type=int, default=3)
    p.add_argument("--validation-dynamic", action="store_true")
    p.add_argument("--skip-test", action="store_true")
    p.add_argument(
        "--dynamic-training", action=argparse.BooleanOptionalAction, default=True
    )
    train(p.parse_args())

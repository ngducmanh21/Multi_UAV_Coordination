"""Small inspectable shared-actor PPO implementation (MAPPO/IPPO, MLP/GAT).

No pretrained or synthetic checkpoints. Shield is part of the environment:
PPO stores proposed actions and their original masked distribution log-probs.
"""

import argparse
import csv
import hashlib
import json
import random
import subprocess
import time
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.distributions import Categorical

from .environment import CorridorEnv, scenario, OBS_SIZE, OBS_VERSION, ACTION_SIZE


class Policy(nn.Module):
    def __init__(self, model="mlp", algorithm="mappo", hidden=64):
        super().__init__()
        self.spec = dict(model=model, algorithm=algorithm, hidden=hidden)
        self.encoder = nn.Sequential(
            nn.Linear(OBS_SIZE, hidden), nn.Tanh(), nn.Linear(hidden, hidden), nn.Tanh()
        )
        self.attention = (
            nn.MultiheadAttention(hidden, 2, batch_first=True)
            if model == "gnn"
            else None
        )
        self.actor = nn.Linear(hidden, ACTION_SIZE)
        critic_size = OBS_SIZE if algorithm == "ippo" else OBS_SIZE * 3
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
    if checkpoint["observation_version"] != OBS_VERSION:
        raise ValueError("Checkpoint observation version mismatch")
    model = Policy(**checkpoint["spec"]).to(device)
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()
    return model, checkpoint


@torch.no_grad()
def infer(model, observation, device="cpu", deterministic=True):
    distribution, _ = model(*tensors(observation, device))
    action = distribution.logits.argmax(-1) if deterministic else distribution.sample()
    return action[0].cpu().tolist()


def evaluate(model, seeds, orders=12, dynamic=False, device="cpu"):
    rows = []
    for seed in seeds:
        env = CorridorEnv(scenario(seed=seed, orders=orders))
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
                    env.add_event({"type": "close_edge", "edge": ["5", "6"]})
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
                dynamic=dynamic,
                inference_ms=float(np.mean(timings)),
                **env.metrics(),
            )
        )
    return rows


def train(args):
    torch.set_num_threads(args.threads)
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    random.seed(args.seed)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    model = Policy(args.model, args.algorithm).to(args.device)
    optimizer = torch.optim.Adam(model.parameters(), lr=3e-4, eps=1e-5)
    env = CorridorEnv(scenario(args.seed, orders=args.orders))
    start = time.perf_counter()
    steps = 0
    best = -float("inf")
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip()
    except Exception:
        commit = "unknown"
    metadata = dict(
        vars(args),
        observation_version=OBS_VERSION,
        reward_version="delivery-progress-v1",
        commit=commit,
        source_sha256={
            name: hashlib.sha256(
                Path(__file__).with_name(name).read_bytes()
            ).hexdigest()
            for name in ("environment.py", "learning.py")
        },
        torch_version=str(torch.__version__),
        validation_seeds=[10001, 10002, 10003],
        test_seeds=[20001, 20002, 20003],
        note="Training experiment, no claim of convergence. Fixed 4-UAV grid; no generalization claim.",
    )
    (out / "config.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    with (out / "learning.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "update",
                "env_steps",
                "reward",
                "loss",
                "entropy",
                "env_steps_per_s",
                "validation_completion",
                "validation_intervention",
            ],
        )
        writer.writeheader()
        for update in range(args.updates):
            buffer = []
            for _ in range(args.rollout):
                obs = tensors(env.prepare(), args.device)
                with torch.no_grad():
                    dist, value = model(*obs)
                    action = dist.sample()
                    logp = dist.log_prob(action)
                _, reward, terminal, truncated, _ = env.step(action[0].cpu().tolist())
                with torch.no_grad():
                    _, next_value = model(
                        *tensors(
                            env.prepare()
                            if not terminal and not truncated
                            else env.observe(),
                            args.device,
                        )
                    )
                buffer.append(
                    (
                        *[t[0] for t in obs],
                        action[0],
                        logp[0],
                        value[0],
                        reward,
                        next_value[0] * (not terminal),
                        terminal or truncated,
                    )
                )
                steps += 1
                if terminal or truncated:
                    env = CorridorEnv(
                        scenario(seed=100000 + args.seed + steps, orders=args.orders)
                    )
            advantages = []
            gae = torch.zeros(len(env.vehicles), device=args.device)
            for entry in reversed(buffer):
                delta = entry[6] + 0.99 * entry[7] - entry[5]
                gae = delta + 0.99 * 0.95 * (not entry[8]) * gae
                advantages.append(gae)
            advantages = torch.stack(advantages[::-1])
            values = torch.stack([b[5] for b in buffer])
            returns = advantages + values
            advantages = (advantages - advantages.mean()) / (advantages.std() + 1e-8)
            obs, masks, neighbors, actions, oldlog = [
                torch.stack([b[i] for b in buffer]) for i in range(5)
            ]
            for _ in range(4):
                for indices in torch.randperm(args.rollout, device=args.device).split(
                    64
                ):
                    dist, value = model(
                        obs[indices], masks[indices], neighbors[indices]
                    )
                    ratio = (dist.log_prob(actions[indices]) - oldlog[indices]).exp()
                    policy_loss = -torch.minimum(
                        ratio * advantages[indices],
                        ratio.clamp(0.8, 1.2) * advantages[indices],
                    ).mean()
                    entropy = dist.entropy().mean()
                    loss = (
                        policy_loss
                        + 0.5 * (value - returns[indices]).square().mean()
                        - 0.01 * entropy
                    )
                    optimizer.zero_grad()
                    loss.backward()
                    nn.utils.clip_grad_norm_(model.parameters(), 0.5)
                    optimizer.step()
            checkpoint = dict(
                state_dict=model.state_dict(),
                spec=model.spec,
                observation_version=OBS_VERSION,
                env_steps=steps,
                seed=args.seed,
                commit=commit,
                training_config=metadata,
            )
            torch.save(checkpoint, out / "last.pt")
            validation = (
                evaluate(model, [10001, 10002, 10003], args.orders, device=args.device)
                if (update + 1) % args.eval_every == 0 or update == args.updates - 1
                else []
            )
            score = (
                np.mean([r["completion_rate"] for r in validation])
                if validation
                else None
            )
            if score is not None and score > best:
                best = score
                torch.save(checkpoint, out / "best.pt")
            row = dict(
                update=update + 1,
                env_steps=steps,
                reward=np.mean([b[6] for b in buffer]),
                loss=loss.item(),
                entropy=entropy.item(),
                env_steps_per_s=steps / (time.perf_counter() - start),
                validation_completion=score,
                validation_intervention=np.mean(
                    [r["intervention_rate"] for r in validation]
                )
                if validation
                else None,
            )
            writer.writerow(row)
            f.flush()
            print(json.dumps(row), flush=True)
    selected, _ = load_policy(out / "best.pt", args.device)
    report = {
        "note": "Held-out test; checkpoint selected only using validation completion. Training may be insufficient.",
        "checkpoint_sha256": hashlib.sha256((out / "best.pt").read_bytes()).hexdigest(),
        "heuristic": evaluate(None, [20001, 20002, 20003], args.orders),
        "policy": evaluate(
            selected, [20001, 20002, 20003], args.orders, device=args.device
        ),
        "heuristic_dynamic": evaluate(None, [20001, 20002, 20003], args.orders, True),
        "policy_dynamic": evaluate(
            selected, [20001, 20002, 20003], args.orders, True, args.device
        ),
    }
    (out / "benchmark.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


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
    train(p.parse_args())

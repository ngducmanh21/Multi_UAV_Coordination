"""Batched CTDE PPO with CPU workers, curriculum and optimizer checkpoints."""

import csv
import hashlib
import json
from pathlib import Path
import random
import subprocess
import time

import numpy as np
import torch
from torch import nn

from .environment import scenario, OBS_VERSION
from .learning import Policy, tensors, evaluate, load_policy
from .vector import VectorEnv


def batch(observations, device):
    return tuple(
        torch.cat([tensors(o, device)[i] for o in observations]) for i in range(3)
    )


def advantages_for(buffer, agents, device):
    gae = torch.zeros((len(buffer[0][6]), agents), device=device)
    result = []
    for entry in reversed(buffer):
        delta = entry[6][:, None] + 0.99 * entry[7] - entry[5]
        gae = delta + 0.99 * 0.95 * (~entry[8])[:, None] * gae
        result.append(gae)
    return torch.stack(result[::-1])


def atomic_checkpoint(value, path):
    temporary = path.with_suffix(".tmp")
    torch.save(value, temporary)
    temporary.replace(path)


def train(args):
    if min(args.updates, args.rollout, args.num_envs, args.eval_every) < 1:
        raise ValueError("Training counts must be positive")
    if args.uavs not in (2, 4, 8):
        raise ValueError("Unsupported fleet size")
    torch.set_num_threads(args.threads)
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    random.seed(args.seed)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    model = Policy(args.model, args.algorithm).to(args.device)
    optimizer = torch.optim.Adam(model.parameters(), lr=3e-4, eps=1e-5)
    steps, first_update = 0, 0
    if args.resume:
        previous = torch.load(args.resume, map_location="cpu", weights_only=True)
        if (
            previous["spec"] != model.spec
            or previous["observation_version"] != OBS_VERSION
        ):
            raise ValueError("Resume architecture/observation mismatch")
        model.load_state_dict(previous["state_dict"])
        optimizer.load_state_dict(previous["optimizer"])
        steps, first_update = previous["env_steps"], previous["update"]
        torch.set_rng_state(previous["torch_rng"])
        random.setstate(previous["python_rng"])
        if args.updates <= first_update:
            raise ValueError("Resume updates must exceed saved update")
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip()
    except Exception:
        commit = "unknown"
    reward = (
        json.loads(Path(args.reward_json).read_text())
        if args.reward_json
        else scenario()["reward"]
    )
    if set(reward) != set(scenario()["reward"]) or not all(
        isinstance(v, (int, float)) and np.isfinite(v) and v >= 0
        for v in reward.values()
    ):
        raise ValueError("Invalid reward weights")
    metadata = dict(
        vars(args),
        commit=commit,
        engine_version="corridor-2",
        observation_version=OBS_VERSION,
        reward_version="delivery-progress-deadlock-v2",
        reward=reward,
        torch_version=str(torch.__version__),
        validation_seeds=[10001, 10002, 10003],
        test_seeds=[20001, 20002, 20003],
        source_sha256={
            name: hashlib.sha256(
                Path(__file__).with_name(name).read_bytes()
            ).hexdigest()
            for name in (
                "environment.py",
                "dispatch.py",
                "learning.py",
                "training.py",
                "vector.py",
            )
        },
        resume_note="Optimizer/RNG restored; rollout environments start fresh. Not bitwise continuation.",
        note="Research checkpoint; no convergence or generalization claim.",
    )
    (out / "config.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    source_dir = out / "source"
    source_dir.mkdir(exist_ok=True)
    for name in metadata["source_sha256"]:
        (source_dir / name).write_bytes(Path(__file__).with_name(name).read_bytes())

    def config(seed, agents):
        result = scenario(
            seed, agents, args.orders, args.horizon, args.map_id, args.dispatcher
        )
        result["reward"] = reward
        return result

    pool, stage = None, None
    start, best = time.perf_counter(), -float("inf")
    starting_steps = steps
    fields = [
        "update",
        "env_steps",
        "agents",
        "num_envs",
        "reward",
        "loss",
        "entropy",
        "env_steps_per_s",
        "update_s",
        "gpu_peak_mb",
        "validation_completion",
        "validation_intervention",
    ]
    append = bool(args.resume and (out / "learning.csv").exists())
    try:
        with (out / "learning.csv").open(
            "a" if append else "w", newline="", encoding="utf-8"
        ) as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            if not append:
                writer.writeheader()
            for update in range(first_update, args.updates):
                started = time.perf_counter()
                agents = 2 if update < args.curriculum_updates else args.uavs
                if stage != agents:
                    if pool:
                        pool.close()
                    pool = VectorEnv(
                        [
                            config(100000 + args.seed * 1000000 + steps + i, agents)
                            for i in range(args.num_envs)
                        ],
                        args.processes,
                    )
                    stage = agents
                buffer = []
                for _ in range(args.rollout):
                    obs = batch(pool.prepare(), args.device)
                    with torch.no_grad():
                        dist, value = model(*obs)
                        actions = dist.sample()
                        logp = dist.log_prob(actions)
                    results = pool.step(actions.cpu().tolist())
                    prepared = pool.prepare()
                    next_obs = [
                        result[0] if result[2] or result[3] else prepared[i]
                        for i, result in enumerate(results)
                    ]
                    with torch.no_grad():
                        _, next_value = model(*batch(next_obs, args.device))
                    terminal = torch.tensor([r[2] for r in results], device=args.device)
                    done = torch.tensor(
                        [r[2] or r[3] for r in results], device=args.device
                    )
                    rewards = torch.tensor(
                        [r[1] for r in results], dtype=torch.float32, device=args.device
                    )
                    buffer.append(
                        (
                            *obs,
                            actions,
                            logp,
                            value,
                            rewards,
                            next_value * (~terminal)[:, None],
                            done,
                        )
                    )
                    steps += args.num_envs
                    for i, result in enumerate(results):
                        if result[2] or result[3]:
                            pool.reset_one(
                                i,
                                config(
                                    100000 + args.seed * 1000000 + steps + i, agents
                                ),
                            )
                advantage = advantages_for(buffer, agents, args.device)
                returns = advantage + torch.stack([b[5] for b in buffer])
                advantage = (advantage - advantage.mean()) / (advantage.std() + 1e-8)
                obs, masks, neighbors, actions, oldlog = [
                    torch.stack([b[i] for b in buffer]).flatten(0, 1) for i in range(5)
                ]
                advantage, returns = advantage.flatten(0, 1), returns.flatten(0, 1)
                for _ in range(4):
                    for indices in torch.randperm(len(obs), device=args.device).split(
                        64
                    ):
                        dist, value = model(
                            obs[indices], masks[indices], neighbors[indices]
                        )
                        ratio = (
                            dist.log_prob(actions[indices]) - oldlog[indices]
                        ).exp()
                        decision = (masks[indices].sum(-1) > 1).float()
                        policy_loss = -(
                            torch.minimum(
                                ratio * advantage[indices],
                                ratio.clamp(0.8, 1.2) * advantage[indices],
                            )
                            * decision
                        ).sum() / decision.sum().clamp_min(1)
                        entropy = (
                            dist.entropy() * decision
                        ).sum() / decision.sum().clamp_min(1)
                        loss = (
                            policy_loss
                            + 0.5 * (value - returns[indices]).square().mean()
                            - 0.01 * entropy
                        )
                        optimizer.zero_grad()
                        loss.backward()
                        nn.utils.clip_grad_norm_(model.parameters(), 0.5)
                        optimizer.step()
                validation = (
                    evaluate(
                        model,
                        [10001, 10002, 10003],
                        args.orders,
                        device=args.device,
                        uavs=args.uavs,
                        map_id=args.map_id,
                        dispatcher=args.dispatcher,
                        horizon=args.horizon,
                    )
                    if (update + 1) % args.eval_every == 0 or update == args.updates - 1
                    else []
                )
                score = (
                    float(np.mean([r["completion_rate"] for r in validation]))
                    if validation
                    else None
                )
                checkpoint = dict(
                    state_dict=model.state_dict(),
                    optimizer=optimizer.state_dict(),
                    spec=model.spec,
                    observation_version=OBS_VERSION,
                    env_steps=steps,
                    update=update + 1,
                    seed=args.seed,
                    commit=commit,
                    training_config=metadata,
                    torch_rng=torch.get_rng_state(),
                    python_rng=random.getstate(),
                )
                atomic_checkpoint(checkpoint, out / "last.pt")
                if score is not None and score > best:
                    best = score
                    atomic_checkpoint(checkpoint, out / "best.pt")
                row = dict(
                    update=update + 1,
                    env_steps=steps,
                    agents=agents,
                    num_envs=args.num_envs,
                    reward=float(torch.stack([b[6] for b in buffer]).mean()),
                    loss=loss.item(),
                    entropy=entropy.item(),
                    env_steps_per_s=(steps - starting_steps)
                    / (time.perf_counter() - start),
                    update_s=time.perf_counter() - started,
                    gpu_peak_mb=torch.cuda.max_memory_allocated() / 1024**2
                    if str(args.device).startswith("cuda")
                    else 0,
                    validation_completion=score,
                    validation_intervention=float(
                        np.mean([r["intervention_rate"] for r in validation])
                    )
                    if validation
                    else None,
                )
                writer.writerow(row)
                f.flush()
                print(json.dumps(row), flush=True)
    finally:
        if pool:
            pool.close()
    selected, _ = load_policy(out / "best.pt", args.device)
    report = {
        "checkpoint_sha256": hashlib.sha256((out / "best.pt").read_bytes()).hexdigest(),
        "engine_version": "corridor-2",
        "note": "Held-out tests; validation-selected checkpoint.",
    }
    for dynamic in (False, True):
        for name, policy in (("heuristic", None), ("policy", selected)):
            report[name + ("_dynamic" if dynamic else "")] = evaluate(
                policy,
                [20001, 20002, 20003],
                args.orders,
                dynamic,
                args.device,
                uavs=args.uavs,
                map_id=args.map_id,
                dispatcher=args.dispatcher,
                horizon=args.horizon,
            )
    (out / "benchmark.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

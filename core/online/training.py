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

from .environment import scenario, OBS_VERSION, ENGINE_VERSION
from .learning import Policy, tensors, evaluate, load_policy
from .vector import VectorEnv
from .events import training_events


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
    if not 0 <= getattr(args,"teacher_coef",0.0) <= 1:
        raise ValueError("Teacher coefficient must be in [0,1]")
    if args.uavs not in (2, 4, 8):
        raise ValueError("Unsupported fleet size")
    torch.set_num_threads(args.threads)
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    random.seed(args.seed)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    from .campus_learning import CAMPUS_OBS_VERSION, CAMPUS_OBS_SIZE, CAMPUS_ACTION_SIZE, CAMPUS_V2_VERSION, CAMPUS_V2_SIZE
    campus = args.map_id == "utc-campus"
    v2 = campus and getattr(args,"campus_policy_version","v1")=="v2"
    observation_version = (CAMPUS_V2_VERSION if v2 else CAMPUS_OBS_VERSION) if campus else OBS_VERSION
    campus_hash = scenario(map_id="utc-campus")["campus"]["sha256"] if campus else None
    model = Policy(args.model, args.algorithm, **({"obs_size":CAMPUS_V2_SIZE if v2 else CAMPUS_OBS_SIZE,"action_size":CAMPUS_ACTION_SIZE,"actor_layout":"campus-edge-v2" if v2 else "campus-edge-v1"} if campus else {})).to(args.device)
    model.observation_version=observation_version
    model.campus_sha256=campus_hash
    optimizer = torch.optim.Adam(model.parameters(), lr=getattr(args,"learning_rate",3e-4), eps=1e-5)
    steps, first_update = 0, 0
    if args.resume:
        previous = torch.load(args.resume, map_location="cpu", weights_only=True)
        if (
            dict(previous["spec"], action_size=previous["spec"].get("action_size",5), actor_layout=previous["spec"].get("actor_layout","flat")) != model.spec
            or previous["observation_version"] != observation_version
            or previous.get("training_config",{}).get("campus_sha256") != campus_hash
            or previous.get("training_config", {}).get("engine_version")
            != ENGINE_VERSION
        ):
            raise ValueError("Resume architecture/observation mismatch")
        model.load_state_dict(previous["state_dict"])
        if not previous.get("corrective_training"):
            optimizer.load_state_dict(previous["optimizer"])
        # Corrective imitation has a different optimizer and migrated tensors.
        # Restart PPO moments explicitly, while keeping actor/critic weights.
        for group in optimizer.param_groups:group["lr"]=getattr(args,"learning_rate",3e-4)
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
    validation_seeds = list(
        range(getattr(args,"validation_seed_base",10001), getattr(args,"validation_seed_base",10001) + getattr(args, "validation_seed_count", 3))
    )
    if not validation_seeds:
        raise ValueError("Validation requires at least one seed")
    metadata = dict(
        vars(args),
        commit=commit,
        engine_version=ENGINE_VERSION,
        observation_version=observation_version,
        campus_sha256=campus_hash,
        reward_version="delivery-progress-deadlock-v2",
        reward=reward,
        torch_version=str(torch.__version__),
        validation_seeds=validation_seeds,
        test_seeds=[] if getattr(args, "skip_test", False) else [40001, 40002, 40003],
        development_seeds=[20001, 20002, 20003],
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
                "events.py",
                "reservations.py",
                "warmstart.py",
                "campus_learning.py",
                "campus.py",
            )
        },
        resume_note="Optimizer/RNG restored; rollout environments start fresh. Not bitwise continuation.",
        note="Research checkpoint; no convergence or generalization claim.",
    )
    if args.resume and previous.get("corrective_training"):
        metadata["parent_corrective_training"] = previous["corrective_training"]
        metadata["ppo_optimizer_reset"] = True
    if args.resume and not previous.get("corrective_training") and previous.get("training_config",{}).get("parent_corrective_training"):
        metadata["parent_corrective_training"] = previous["training_config"]["parent_corrective_training"]
    if args.resume and previous.get("training_config",{}).get("warmstart"):
        metadata["warmstart"]=previous["training_config"]["warmstart"]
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

    warmstart = None
    if not args.resume and getattr(args, "warmstart_episodes", 0):
        from .warmstart import initialize_actor

        warmstart = initialize_actor(model, args, args.warmstart_episodes, epochs=getattr(args,"warmstart_epochs",30))
        metadata["warmstart"] = warmstart
        (out / "config.json").write_text(
            json.dumps(metadata, indent=2), encoding="utf-8"
        )
        print(json.dumps({"warmstart": warmstart}), flush=True)

    def validate(policy):
        rows = []
        for dynamic in (
            (False, True) if getattr(args, "validation_dynamic", False) else (False,)
        ):
            rows.extend(
                evaluate(
                    policy,
                    validation_seeds,
                    args.orders,
                    dynamic=dynamic,
                    device=args.device,
                    uavs=args.uavs,
                    map_id=args.map_id,
                    dispatcher=args.dispatcher,
                    horizon=args.horizon,
                )
            )
        return rows

    def validation_score(rows):
        if v2:
            # Complete missions dominate parcel counts; waiting only breaks
            # ties between otherwise equally successful campus policies.
            return (10*float(np.mean([r["status"]=="completed" for r in rows]))
                    +float(np.mean([r["completion_rate"] for r in rows]))
                    +0.1*float(np.mean([r["on_time_rate"] for r in rows]))
                    -0.01*float(np.mean([r["wait_s"] for r in rows]))/(args.horizon*args.uavs))
        # Rank only on validation, reward completed missions as well as parcels.
        return float(np.mean([r["completion_rate"] for r in rows])) + (
            0.1 * float(np.mean([r["status"] == "completed" for r in rows]))
            if getattr(args, "validation_dynamic", False)
            else 0.0
        )

    pool, stage = None, None
    start, best = time.perf_counter(), -float("inf")
    if args.resume:
        # Preserve the incumbent even when resuming into a different directory.
        # Re-evaluate it under this run's validation setup instead of trusting a
        # stale score or allowing the first resumed update to win unconditionally.
        incumbent_path = Path(args.resume).parent / "best.pt"
        if not incumbent_path.exists():
            incumbent_path = Path(args.resume)
        incumbent, incumbent_checkpoint = load_policy(incumbent_path, args.device)
        if incumbent.spec != model.spec:
            raise ValueError("Best checkpoint architecture mismatch")
        incumbent_rows = validate(incumbent)
        best = validation_score(incumbent_rows)
        incumbent_checkpoint["validation_score"] = best
        atomic_checkpoint(incumbent_checkpoint, out / "best.pt")
        (out / "best-validation.json").write_text(
            json.dumps(incumbent_rows, indent=2), encoding="utf-8"
        )
    starting_steps = steps
    event_count = previous.get("training_events_applied", 0) if args.resume else 0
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
        "training_events_applied",
        "validation_completion",
        "validation_intervention",
    ]
    append = bool(args.resume and (out / "learning.csv").exists())
    if append:
        csv_path = out / "learning.csv"
        with csv_path.open(newline="", encoding="utf-8") as previous_log:
            reader = csv.DictReader(previous_log)
            old_fields = reader.fieldnames
            old_rows = list(reader)
        if old_fields != fields:
            if set(old_fields or []) - set(fields):
                raise ValueError(
                    "Unsupported learning CSV columns; resume into a new output directory"
                )
            temporary = csv_path.with_suffix(".tmp")
            with temporary.open("w", newline="", encoding="utf-8") as migrated:
                writer = csv.DictWriter(migrated, fieldnames=fields)
                writer.writeheader()
                writer.writerows(old_rows)
            temporary.replace(csv_path)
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
                    configs = [
                        config(100000 + args.seed * 1000000 + steps + i, agents)
                        for i in range(args.num_envs)
                    ]
                    pool = VectorEnv(configs, args.processes, observation_version=observation_version if campus else None)
                    clocks = [0] * args.num_envs
                    schedules = [
                        (
                            training_events(c)
                            if getattr(args, "dynamic_training", False)
                            else []
                        )
                        for c in configs
                    ]
                    stage = agents
                buffer = []
                teacher_actions=[]
                for _ in range(args.rollout):
                    obs = batch(pool.prepare(), args.device)
                    if getattr(args,"teacher_coef",0.0):
                        teacher_actions.append(torch.tensor(pool.call("heuristic",[()] * len(pool)),dtype=torch.long,device=args.device))
                    with torch.no_grad():
                        dist, value = model(*obs)
                        actions = dist.sample()
                        logp = dist.log_prob(actions)
                    results = pool.step(actions.cpu().tolist())
                    for i, result in enumerate(results):
                        clocks[i] += 1
                        if not (result[2] or result[3]):
                            while schedules[i] and schedules[i][0][0] <= clocks[i]:
                                _, event = schedules[i].pop(0)
                                pool.add_event(i, event)
                                event_count += 1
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
                            next_config = config(
                                100000 + args.seed * 1000000 + steps + i, agents
                            )
                            pool.reset_one(i, next_config)
                            clocks[i] = 0
                            schedules[i] = (
                                training_events(next_config)
                                if getattr(args, "dynamic_training", False)
                                else []
                            )
                advantage = advantages_for(buffer, agents, args.device)
                returns = advantage + torch.stack([b[5] for b in buffer])
                advantage = (advantage - advantage.mean()) / (advantage.std() + 1e-8)
                obs, masks, neighbors, actions, oldlog = [
                    torch.stack([b[i] for b in buffer]).flatten(0, 1) for i in range(5)
                ]
                advantage, returns = advantage.flatten(0, 1), returns.flatten(0, 1)
                teacher=torch.stack(teacher_actions).flatten(0,1) if teacher_actions else None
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
                        if teacher is not None:
                            imitation=-(dist.log_prob(teacher[indices])*decision).sum()/decision.sum().clamp_min(1)
                            loss=loss+args.teacher_coef*imitation
                        optimizer.zero_grad()
                        loss.backward()
                        nn.utils.clip_grad_norm_(model.parameters(), 0.5)
                        optimizer.step()
                validation = (
                    validate(model)
                    if (update + 1) % args.eval_every == 0 or update == args.updates - 1
                    else []
                )
                score = validation_score(validation) if validation else None
                checkpoint = dict(
                    state_dict=model.state_dict(),
                    optimizer=optimizer.state_dict(),
                    spec=model.spec,
                    observation_version=observation_version,
                    env_steps=steps,
                    update=update + 1,
                    seed=args.seed,
                    commit=commit,
                    training_config=metadata,
                    torch_rng=torch.get_rng_state(),
                    python_rng=random.getstate(),
                    validation_score=score,
                    training_events_applied=event_count,
                )
                atomic_checkpoint(checkpoint, out / "last.pt")
                if score is not None and score > best:
                    best = score
                    atomic_checkpoint(checkpoint, out / "best.pt")
                    (out / "best-validation.json").write_text(
                        json.dumps(validation, indent=2), encoding="utf-8"
                    )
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
                    gpu_peak_mb=(
                        torch.cuda.max_memory_allocated() / 1024**2
                        if str(args.device).startswith("cuda")
                        else 0
                    ),
                    validation_completion=(
                        float(np.mean([r["completion_rate"] for r in validation]))
                        if validation
                        else None
                    ),
                    training_events_applied=event_count,
                    validation_intervention=(
                        float(np.mean([r["intervention_rate"] for r in validation]))
                        if validation
                        else None
                    ),
                )
                writer.writerow(row)
                f.flush()
                print(json.dumps(row), flush=True)
    finally:
        if pool:
            pool.close()
    if getattr(args, "skip_test", False):
        return
    selected, _ = load_policy(out / "best.pt", args.device)
    report = {
        "checkpoint_sha256": hashlib.sha256((out / "best.pt").read_bytes()).hexdigest(),
        "engine_version": ENGINE_VERSION,
        "note": "Held-out tests; validation-selected checkpoint.",
    }
    for dynamic in (False, True):
        for name, policy in (("heuristic", None), ("policy", selected)):
            report[name + ("_dynamic" if dynamic else "")] = evaluate(
                policy,
                [40001, 40002, 40003],
                args.orders,
                dynamic,
                args.device,
                uavs=args.uavs,
                map_id=args.map_id,
                dispatcher=args.dispatcher,
                horizon=args.horizon,
            )
    (out / "benchmark.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

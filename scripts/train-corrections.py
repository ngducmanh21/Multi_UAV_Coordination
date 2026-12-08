"""DAgger-style corrective imitation on training seeds; inference remains neural only."""

import argparse, hashlib, json, random, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch
from core.online.learning import load_policy, infer, tensors, evaluate
from core.online.environment import CorridorEnv, scenario
from core.online.events import training_events


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--checkpoint", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--rounds", type=int, default=8)
    p.add_argument("--episodes", type=int, default=16)
    p.add_argument("--epochs", type=int, default=10)
    p.add_argument("--seed-base", type=int, default=9000000)
    p.add_argument("--history-features", action="store_true")
    p.add_argument("--permanent-closures", type=float, default=0.0)
    p.add_argument("--learning-rate", type=float, default=2e-4)
    p.add_argument("--expert-floor", type=float, default=0.0)
    p.add_argument("--static-fraction", type=float, default=0.0)
    p.add_argument("--validation-seed-count", type=int, default=10)
    args = p.parse_args()
    if (
        not 0 <= args.expert_floor <= 1
        or not 0 <= args.static_fraction <= 1
        or args.validation_seed_count < 1
    ):
        raise ValueError("Invalid training mixture or validation count")
    if not 0 <= args.permanent_closures <= 1:
        raise ValueError("Permanent closure probability must be in [0,1]")
    if args.output.exists():
        raise ValueError("Use a new output directory")
    args.output.mkdir(parents=True)
    source = args.output / "source"
    source.mkdir()
    for source_file in [
        Path(__file__),
        Path("core/online/history_features.py"),
        Path("core/online/learning.py"),
        Path("core/online/environment.py"),
        Path("core/online/events.py"),
    ]:
        (source / source_file.name).write_bytes(source_file.read_bytes())
    torch.set_num_threads(1)
    torch.manual_seed(8128)
    rng = random.Random(8128)
    original = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    from core.online.history_features import HISTORY_VERSION

    if original["observation_version"] == HISTORY_VERSION:
        if not args.history_features:
            raise ValueError("History checkpoint requires --history-features")
        from core.online.learning import Policy
        from core.online.environment import ENGINE_VERSION

        if original["training_config"]["engine_version"] != ENGINE_VERSION:
            raise ValueError("Engine version mismatch")
        model = Policy(**original["spec"])
        model.load_state_dict(original["state_dict"])
        model.eval()
    else:
        model, original = load_policy(args.checkpoint)
    env_factory = CorridorEnv
    if args.history_features:
        from core.online.history_features import (
            HistoryEnv,
            extend_policy,
            HISTORY_VERSION,
        )

        if model.spec["obs_size"] == 40:
            model = extend_policy(model)
        env_factory = HistoryEnv
    optimizer = torch.optim.Adam(model.parameters(), lr=args.learning_rate)
    dataset = []
    best = (-1, -1)
    steps = 0
    provenance = {
        "method": "DAgger-style corrective imitation after MAPPO",
        "history_features": args.history_features,
        "permanent_closure_probability": args.permanent_closures,
        "seed_base": args.seed_base,
        "parent_corrective_training": original.get("corrective_training"),
        "input_sha256": hashlib.sha256(args.checkpoint.read_bytes()).hexdigest(),
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "validation_seeds": list(range(10001, 10001 + args.validation_seed_count)),
        "static_fraction": args.static_fraction,
        "expert_floor": args.expert_floor,
        "selection_rule": "quality gate first; then on-time rate + 0.5 * completed-run rate",
        "test_used": False,
        "rounds": args.rounds,
        "episodes_per_round": args.episodes,
        "epochs": args.epochs,
        "learning_rate": args.learning_rate,
        "note": "Expert labels at training only; inference uses only neural actor and standard safety shield.",
    }
    (args.output / "config.json").write_text(json.dumps(provenance, indent=2))

    def validation():
        rows = []
        for dynamic in (False, True):
            rows += evaluate(
                model,
                range(10001, 10001 + args.validation_seed_count),
                dynamic=dynamic,
                env_factory=env_factory,
            )
        return rows

    def record(round_id, rows, loss=None):
        nonlocal best
        delivery = sum(r["completion_rate"] for r in rows) / len(rows)
        completed = sum(r["status"] == "completed" for r in rows) / len(rows)
        ontime = sum(r["on_time_rate"] for r in rows) / len(rows)
        target_met = (
            all(
                sum(r["on_time_rate"] for r in rows if r["dynamic"] == dynamic)
                / args.validation_seed_count
                >= 0.98
                and sum(
                    r["status"] == "completed" for r in rows if r["dynamic"] == dynamic
                )
                / args.validation_seed_count
                >= 0.95
                for dynamic in (False, True)
            )
            and sum(r["separation_violation_steps"] for r in rows) == 0
        )
        score = (int(target_met), ontime + 0.5 * completed)
        entry = dict(
            round=round_id,
            delivery=delivery,
            completed=completed,
            on_time=ontime,
            loss=loss,
            env_steps=steps,
            samples=len(dataset),
        )
        with (args.output / "progress.jsonl").open("a") as f:
            f.write(json.dumps(entry) + "\n")
        print(json.dumps(entry), flush=True)
        if score > best:
            best = score
            checkpoint = dict(
                original,
                state_dict=model.state_dict(),
                spec=model.spec,
                observation_version=(
                    HISTORY_VERSION
                    if args.history_features
                    else original["observation_version"]
                ),
                optimizer=optimizer.state_dict(),
                torch_rng=torch.get_rng_state(),
                python_rng=rng.getstate(),
                corrective_training=dict(provenance, round=round_id, steps=steps),
                validation_score=score[1],
                quality_gate_met=target_met,
            )
            tmp = args.output / "best.tmp"
            torch.save(checkpoint, tmp)
            tmp.replace(args.output / "best.pt")
            (args.output / "best-validation.json").write_text(
                json.dumps(rows, indent=2)
            )
        return target_met

    if record(0, validation()):
        return
    for round_id in range(1, args.rounds + 1):
        model.eval()
        for episode in range(args.episodes):
            env = env_factory(scenario(seed=args.seed_base + round_id * 1000 + episode))
            events = (
                {}
                if rng.random() < args.static_fraction
                else dict(training_events(env.config))
            )
            if rng.random() < args.permanent_closures:
                events = {t: e for t, e in events.items() if e["type"] != "open_edge"}
            while env.status not in ("completed", "failed", "truncated"):
                if env.time in events:
                    env.add_event(events[env.time])
                obs = env.prepare()
                expert = env.heuristic()
                values = tensors(obs)
                active = values[1].sum(-1) > 1
                if active.any():
                    dataset.append((*values, torch.tensor([expert]), active))
                # Mix teacher/student whole joint actions; never substitute at evaluation.
                actions = (
                    expert
                    if rng.random() < max(args.expert_floor, 0.5**round_id)
                    else infer(model, obs)
                )
                env.step(actions)
                steps += 1
        model.train()
        for epoch in range(args.epochs):
            rng.shuffle(dataset)
            for start in range(0, len(dataset), 64):
                obs, masks, neighbors, actions, active = [
                    torch.cat([b[i] for b in dataset[start : start + 64]])
                    for i in range(5)
                ]
                dist, _ = model(obs, masks, neighbors)
                loss = -dist.log_prob(actions)[active].mean()
                optimizer.zero_grad()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 0.5)
                optimizer.step()
        model.eval()
        if record(round_id, validation(), float(loss.detach())):
            break


if __name__ == "__main__":
    main()

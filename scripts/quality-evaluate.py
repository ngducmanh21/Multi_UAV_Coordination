"""Evaluate a frozen checkpoint on explicitly registered seeds; never select weights."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch
from core.online.learning import load_policy, evaluate


def summarize(rows):
    total = sum(r["total_orders"] for r in rows)
    return {
        "runs": len(rows),
        "completed_runs": sum(r["status"] == "completed" for r in rows),
        "completed_run_rate": sum(r["status"] == "completed" for r in rows) / len(rows),
        "delivery_rate": sum(r["delivered"] for r in rows) / total,
        "on_time_rate": sum(r["on_time_rate"] * r["total_orders"] for r in rows)
        / total,
        "separation_violation_steps": sum(
            r["separation_violation_steps"] for r in rows
        ),
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--checkpoint", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--seed-start", type=int, default=60001)
    p.add_argument("--seed-count", type=int, default=50)
    p.add_argument("--uavs", type=int, default=4)
    p.add_argument("--map-id", default="grid", choices=["grid", "detour"])
    p.add_argument("--history-features", action="store_true")
    args = p.parse_args()
    if args.seed_count < 1 or args.output.exists():
        raise ValueError("Use positive seed count and a new report path")
    torch.set_num_threads(1)
    env_options = {}
    if args.history_features:
        from core.online.learning import Policy
        from core.online.history_features import HistoryEnv, HISTORY_VERSION
        from core.online.environment import ENGINE_VERSION

        checkpoint = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
        if (
            checkpoint["observation_version"] != HISTORY_VERSION
            or checkpoint["training_config"]["engine_version"] != ENGINE_VERSION
        ):
            raise ValueError("Experimental checkpoint version mismatch")
        model = Policy(**checkpoint["spec"]).eval()
        model.load_state_dict(checkpoint["state_dict"])
        env_options["env_factory"] = HistoryEnv
    else:
        model, checkpoint = load_policy(args.checkpoint)
    report = {
        "checkpoint_sha256": hashlib.sha256(args.checkpoint.read_bytes()).hexdigest(),
        "update": checkpoint.get("update"),
        "config": {
            k: str(v) if isinstance(v, Path) else v for k, v in vars(args).items()
        },
        "selection": "Frozen before this evaluation; report does not select checkpoints.",
        "groups": {},
    }
    started = time.perf_counter()
    for dynamic in (False, True):
        rows = evaluate(
            model,
            range(args.seed_start, args.seed_start + args.seed_count),
            dynamic=dynamic,
            uavs=args.uavs,
            map_id=args.map_id,
            **env_options,
        )
        summary = summarize(rows)
        summary["target_met"] = (
            summary["on_time_rate"] >= 0.98
            and summary["completed_run_rate"] >= 0.95
            and summary["separation_violation_steps"] == 0
        )
        report["groups"]["dynamic" if dynamic else "static"] = {
            "summary": summary,
            "rows": rows,
        }
        print(json.dumps(summary), flush=True)
    report["seconds"] = time.perf_counter() - started
    report["target_met"] = all(
        g["summary"]["target_met"] for g in report["groups"].values()
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

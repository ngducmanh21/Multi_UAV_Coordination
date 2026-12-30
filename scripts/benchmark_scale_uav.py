"""Benchmark comparing current D-PDPTW Pair-ALNS vs. paper-inspired Scalable Corridor-ALNS
across fleet sizes 4, 8, and 16 UAVs on the exact same CAMPUS_CORE problem (50 orders).
"""

import json
import math
from pathlib import Path
import random
import statistics
import sys
from time import perf_counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.operations import delivery_pads
from core.online.campus import campus_hub_scenario
from core.online.hub_workflow import HubWorkflowEnv
from core.online.pdptw import run_rolling_horizon
from core.online.scalable_pdptw import scalable_corridor_plan
from scripts.benchmark_methods import _add_rows

EXTRA_PAD_CODES = (
    "P-MEDICAL", "P-LOGISTICS", "P-LIBRARY", "P-SPORTS",
    "P-B", "P-C", "P-DORM", "P-TECH",
    "P-ENERGY", "P-RESEARCH", "P-NHA-DE-XE", "P-GATE",
)


def make_fleet_cfg(n_uav, window_orders=16):
    cfg = campus_hub_scenario(rolling_horizon_s=10)
    cfg["horizon_s"] = 3600
    cfg["campus"]["dpdptw"]["max_window_orders"] = window_orders
    if n_uav > 4:
        pad_by_code = {p["code"]: p for p in cfg["campus"]["pads"]}
        for idx, code in enumerate(EXTRA_PAD_CODES[: n_uav - 4], 5):
            cfg["fleet"].append({
                "uav_id": f"UAV-{idx:02d}",
                "home": pad_by_code[code]["node"],
                "capacity_kg": 3.0,
                "battery_wh": 30.0,
                "reserve_wh": 4.5,
                "speed_mps": 3.0,
            })
    cfg["max_active_uavs"] = n_uav
    return cfg


def make_orders(env, n_orders=48, seed=2026):
    rng = random.Random(seed)
    pad_codes = [p["code"] for p in delivery_pads(env)]
    rows = []
    for i in range(1, n_orders + 1):
        pk, gl = rng.sample(pad_codes, 2)
        prio = "urgent" if i <= 4 else ("important" if i <= 12 else "normal")
        rows.append((
            i + 1,
            {
                "order_id": f"SC-{i:02d}",
                "pickup_code": pk,
                "pad_code": gl,
                "mass_kg": round(rng.uniform(0.6, 1.3), 2),
                "due_in_min": 20 if prio == "urgent" else (30 if prio == "important" else 45),
                "priority": prio,
            },
        ))
    return rows


def bench_current(n_uav, n_orders=48, seed=2026, repeats=3):
    times_ms = []
    assigned_counts = []
    energies = []
    for rep in range(repeats):
        # Use same order batch across algorithms; window matches fleet capacity up to 48
        cfg = make_fleet_cfg(n_uav, window_orders=min(n_orders, max(16, n_uav * 3)))
        cfg["seed"] = seed + rep
        env = HubWorkflowEnv(cfg)
        _add_rows(env, make_orders(env, n_orders=n_orders, seed=seed))
        t0 = perf_counter()
        run_rolling_horizon(env)
        elapsed_ms = (perf_counter() - t0) * 1000.0
        times_ms.append(elapsed_ms)
        assigned = sum(1 for v in env.vehicles for st in (v.get("route_stops") or []) if st["kind"] == "pickup")
        assigned_counts.append(assigned)
        e_est = sum(
            max(0.0, v["battery_wh"] - v["energy_wh"])
            for v in env.vehicles
        )
        energies.append(e_est)
    return {
        "fleet_size": n_uav,
        "algorithm": "current_pair_alns",
        "orders_in_batch": n_orders,
        "assigned_mean": round(statistics.mean(assigned_counts), 1),
        "dispatch_ms_mean": round(statistics.mean(times_ms), 1),
        "dispatch_ms_max": round(max(times_ms), 1),
        "conflicts_resolved": None,
        "wh_per_assigned": None,
    }


def bench_scalable(n_uav, n_orders=48, seed=2026, repeats=3, top_m=4):
    times_ms, upper_ms, lower_ms, assigned_counts, wh_vals, conflicts = [], [], [], [], [], []
    for rep in range(repeats):
        cfg = make_fleet_cfg(n_uav, window_orders=n_orders)
        cfg["seed"] = seed + rep
        env = HubWorkflowEnv(cfg)
        _add_rows(env, make_orders(env, n_orders=n_orders, seed=seed))
        res = scalable_corridor_plan(env, list(env.orders), top_m=top_m, alns_budget_s=0.12, alns_iter=10, bucket_s=10)
        times_ms.append(res["total_ms"])
        upper_ms.append(res["upper_ms"])
        lower_ms.append(res["lower_ms"])
        assigned_counts.append(res["assigned"])
        wh_vals.append(res["wh_per_assigned"])
        conflicts.append(res["conflicts_resolved"])
    return {
        "fleet_size": n_uav,
        "algorithm": "scalable_corridor_alns",
        "orders_in_batch": n_orders,
        "assigned_mean": round(statistics.mean(assigned_counts), 1),
        "dispatch_ms_mean": round(statistics.mean(times_ms), 1),
        "dispatch_ms_max": round(max(times_ms), 1),
        "upper_ms_mean": round(statistics.mean(upper_ms), 1),
        "lower_ms_mean": round(statistics.mean(lower_ms), 1),
        "wh_per_assigned": round(statistics.mean(wh_vals), 3),
        "conflicts_resolved": round(statistics.mean(conflicts), 1),
    }


def make_chart(rows, out_path):
    plt.rcParams["font.family"] = "Segoe UI"
    plt.rcParams["axes.unicode_minus"] = False
    NAVY, GREEN, AMBER, SLATE = "#132E49", "#15803D", "#D97706", "#334155"
    fleets = [4, 8, 16]
    cur = {r["fleet_size"]: r for r in rows if r["algorithm"] == "current_pair_alns"}
    sca = {r["fleet_size"]: r for r in rows if r["algorithm"] == "scalable_corridor_alns"}

    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.0), dpi=300)
    x = np.arange(len(fleets))
    w = 0.34

    # Panel 1: Dispatch latency (ms)
    ax = axes[0]
    b1 = ax.bar(x - w / 2, [cur[f]["dispatch_ms_mean"] for f in fleets], w, label="Hiện tại (Pair-ALNS)", color=AMBER, zorder=3)
    b2 = ax.bar(x + w / 2, [sca[f]["dispatch_ms_mean"] for f in fleets], w, label="Mới (Corridor-ALNS)", color=GREEN, zorder=3)
    ax.set_xticks(x); ax.set_xticklabels([f"{f} UAV" for f in fleets], fontsize=9.2)
    ax.set_ylabel("Độ trễ lập lịch trung bình (ms)", fontsize=9.0, color=SLATE)
    ax.set_title("Tốc độ lập lịch khi mở rộng 4 → 8 → 16 UAV", fontsize=10.4, fontweight="bold", color=NAVY, pad=9)
    ax.grid(axis="y", linestyle="--", color="#CBD5E1", linewidth=0.6, zorder=0)
    ax.legend(fontsize=8.2, frameon=True, facecolor="white", edgecolor="#CBD5E1")
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    for bars in (b1, b2):
        for b in bars:
            v = b.get_height()
            ax.text(b.get_x() + b.get_width() / 2, v + 30, f"{v:.0f} ms", ha="center", va="bottom", fontsize=7.6, fontweight="bold", color=NAVY)

    # Panel 2: Orders assigned in 1 dispatch cycle (out of 48)
    ax = axes[1]
    b1 = ax.bar(x - w / 2, [cur[f]["assigned_mean"] for f in fleets], w, label="Hiện tại (Pair-ALNS)", color=AMBER, zorder=3)
    b2 = ax.bar(x + w / 2, [sca[f]["assigned_mean"] for f in fleets], w, label="Mới (Corridor-ALNS)", color=GREEN, zorder=3)
    ax.set_xticks(x); ax.set_xticklabels([f"{f} UAV" for f in fleets], fontsize=9.2)
    ax.set_ylabel("Số đơn được phân công / chu kỳ (trên 48 đơn)", fontsize=9.0, color=SLATE)
    ax.set_title("Thông lượng phân công trong 1 chu kỳ (48 đơn)", fontsize=10.4, fontweight="bold", color=NAVY, pad=9)
    ax.set_ylim(0, 56)
    ax.axhline(48, color="#94A3B8", linestyle=":", linewidth=1.0, zorder=1)
    ax.grid(axis="y", linestyle="--", color="#CBD5E1", linewidth=0.6, zorder=0)
    ax.legend(fontsize=8.2, frameon=True, facecolor="white", edgecolor="#CBD5E1")
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    for bars in (b1, b2):
        for b in bars:
            v = b.get_height()
            ax.text(b.get_x() + b.get_width() / 2, v + 1.0, f"{v:.0f}", ha="center", va="bottom", fontsize=8.0, fontweight="bold", color=NAVY)

    fig.suptitle("So sánh thuật toán hiện tại vs. Scalable Corridor-ALNS (lấy cảm hứng từ bài báo 2024–2026)", fontsize=11.0, fontweight="bold", color=NAVY, y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(out_path, dpi=300, facecolor="white")
    plt.close(fig)


def main():
    rows = []
    for n_uav in (4, 8, 16):
        r_cur = bench_current(n_uav, n_orders=48, repeats=3)
        rows.append(r_cur)
        print(f"[CURRENT ] {n_uav:2d} UAV | assigned={r_cur['assigned_mean']:4.1f}/48 | mean={r_cur['dispatch_ms_mean']:7.1f} ms | max={r_cur['dispatch_ms_max']:7.1f} ms", flush=True)
        r_sca = bench_scalable(n_uav, n_orders=48, repeats=3, top_m=4)
        rows.append(r_sca)
        print(f"[SCALABLE] {n_uav:2d} UAV | assigned={r_sca['assigned_mean']:4.1f}/48 | mean={r_sca['dispatch_ms_mean']:7.1f} ms (up={r_sca['upper_ms_mean']}, lo={r_sca['lower_ms_mean']}) | Wh/o={r_sca['wh_per_assigned']} | conflicts_resolved={r_sca['conflicts_resolved']}", flush=True)

    out_json = ROOT / "docs/project/benchmark_scale_results.json"
    out_json.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    out_png = ROOT / "docs/project/figures/fig12_scalability_4_8_16.png"
    make_chart(rows, out_png)
    print(f"Saved {out_json} and {out_png}", flush=True)


if __name__ == "__main__":
    main()

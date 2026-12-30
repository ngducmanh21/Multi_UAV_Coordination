"""Comprehensive scientific benchmark suite for Group 2.

Runs 5 complementary experiments on the SAME 3D payload+vertical energy model:
  1. Multi-seed statistical benchmark (5 seeds x 5 methods = 25 runs)
  2. Budget sensitivity sweep (alns_time_budget_s in {0.05, 0.15, 0.30, 0.50} s x 3 metaheuristics)
  3. Battery swap ablation (disabled vs field_trigger_ratio in {0.50, 0.65, 0.80})
  4. Exact Optimality Gap on a small static 4-order, 2-UAV instance
  5. Fleet scalability comparison (4 UAVs vs 8 UAVs)
"""

from concurrent.futures import ProcessPoolExecutor, as_completed
import itertools
import json
import math
from pathlib import Path
import random
import statistics
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.operations import check_orders, delivery_pads, read_excel
from core.online.campus import campus_hub_scenario, campus_scenario
from core.online.hub_workflow import HubWorkflowEnv
from core.online.metaheuristics import pair_genetic_algorithm, pair_tabu_search
from core.online.pdptw import (
    _commit_eval_state,
    _total_plan_cost,
    pair_alns,
    regret_k_insert,
)
from scripts.benchmark_methods import _add_rows, _priority_inversions


def _make_seeded_orders(env, seed, n_normal=12, n_urgent=2):
    rng = random.Random(seed)
    pad_codes = [p["code"] for p in delivery_pads(env)]
    rows = []
    for i in range(1, n_normal + 1):
        pk, gl = rng.sample(pad_codes, 2)
        rows.append((
            i + 1,
            {
                "order_id": f"S{seed}-N{i:02d}",
                "pickup_code": pk,
                "pad_code": gl,
                "mass_kg": round(rng.uniform(0.6, 1.4), 2),
                "due_in_min": rng.randint(25, 38),
                "priority": "normal",
            },
        ))
    late = []
    for j in range(1, n_urgent + 1):
        pk, gl = rng.sample(pad_codes, 2)
        late.append((
            n_normal + j + 1,
            {
                "order_id": f"S{seed}-U{j:02d}",
                "pickup_code": pk,
                "pad_code": gl,
                "mass_kg": round(rng.uniform(0.5, 1.0), 2),
                "due_in_min": 15,
                "priority": "urgent",
            },
        ))
    return rows, late


def _run_sim(cfg, excel_path=None, seed_orders=None, late_orders=None, inject_at_s=60):
    env = HubWorkflowEnv(cfg)
    dispatch_ms = []
    orig_dispatch = env.dispatch_pending

    def timed_dispatch():
        t0 = perf_counter()
        out = orig_dispatch()
        dispatch_ms.append((perf_counter() - t0) * 1000.0)
        return out

    env.dispatch_pending = timed_dispatch

    if excel_path is not None:
        items, errs = read_excel((ROOT / excel_path).read_bytes())
        if errs:
            raise RuntimeError(errs)
        _add_rows(env, items)
    else:
        _add_rows(env, seed_orders)

    wall0 = perf_counter()
    env.dispatch_pending()
    flows = env.workflow["orders"]
    injected = late_orders is None
    charge_s = 0
    swap_s = 0

    for _ in range(cfg["horizon_s"]):
        if not injected and env.time == inject_at_s:
            injected = True
            _add_rows(env, late_orders)
            env.dispatch_pending()
        if env.status in ("completed", "truncated", "failed", "stopped"):
            break
        env.prepare()
        env.step(env.heuristic())
        charge_s += sum(1 for v in env.vehicles if v.get("charging"))
        swap_s += sum(1 for v in env.vehicles if v.get("swapping"))
        done_orders = all(
            o["state"] == "delivered" or flows[o["order_id"]]["phase"] in ("expired", "failed", "canceled")
            for o in env.orders
        )
        all_parked = all(env.parked(v) and not v.get("swapping") for v in env.vehicles)
        if done_orders and all_parked and injected:
            break

    wall_s = perf_counter() - wall0
    m = env.metrics()
    dispatch_time = {}
    for ev in env.events:
        if ev["event_type"] == "mission_dispatched":
            oid = ev.get("order_id")
            if oid and oid not in dispatch_time:
                dispatch_time[oid] = ev["time_s"]
    delivered = [o for o in env.orders if o["state"] == "delivered"]
    urgent_deliv = [o for o in delivered if flows[o["order_id"]]["priority"] == "urgent"]
    urg_inv, imp_inv = _priority_inversions(env.orders, flows, dispatch_time)
    stations = env.workflow.get("battery_stations") or {}
    swaps = sum(st.get("total_swaps", 0) for st in stations.values())
    return {
        "delivered": len(delivered),
        "total_orders": len(env.orders),
        "makespan_s": max((o["delivered_at"] for o in delivered), default=None),
        "avg_delivery_s": round(sum(o["delivered_at"] - o["release_time_s"] for o in delivered) / len(delivered), 1) if delivered else None,
        "max_urgent_s": max((o["delivered_at"] - o["release_time_s"] for o in urgent_deliv), default=None),
        "inversions_urgent": urg_inv,
        "inversions_important": imp_inv,
        "wh_per_order": round(m["energy_wh"] / len(delivered), 3) if delivered else None,
        "charge_uav_s": charge_s,
        "swap_uav_s": swap_s,
        "battery_swaps": swaps,
        "energy_feedbacks": env.workflow.get("dpdptw", {}).get("energy_feedback_reroutes", 0),
        "separation_violations": m["separation_violation_steps"],
        "dispatch_mean_ms": round(statistics.mean(dispatch_ms), 2) if dispatch_ms else 0.0,
        "dispatch_max_ms": round(max(dispatch_ms), 2) if dispatch_ms else 0.0,
        "sim_wall_s": round(wall_s, 2),
    }


def _job_multiseed(args):
    seed, method_key, dpdptw_on, upper_solver = args
    cfg = campus_hub_scenario(rolling_horizon_s=10)
    cfg["seed"] = seed
    cfg["horizon_s"] = 2400
    cfg["campus"]["dpdptw"]["enabled"] = dpdptw_on
    cfg["campus"]["dpdptw"]["force_3d_energy"] = True
    cfg["campus"]["dpdptw"]["upper_solver"] = upper_solver
    cfg["campus"]["battery_swap"]["enabled"] = True
    tmp_env = HubWorkflowEnv(cfg)
    rows, late = _make_seeded_orders(tmp_env, seed, n_normal=12, n_urgent=2)
    res = _run_sim(cfg, seed_orders=rows, late_orders=late, inject_at_s=60)
    res.update(seed=seed, method=method_key)
    return res


def _job_budget(args):
    upper_solver, budget_s = args
    cfg = campus_hub_scenario(rolling_horizon_s=10)
    cfg["horizon_s"] = 1800
    cfg["campus"]["dpdptw"]["upper_solver"] = upper_solver
    cfg["campus"]["dpdptw"]["alns_time_budget_s"] = budget_s
    cfg["campus"]["dpdptw"]["total_time_budget_s"] = max(1.2, budget_s + 1.0)
    cfg["campus"]["dpdptw"]["alns_iterations"] = max(12, int(budget_s * 120))
    cfg["campus"]["dpdptw"]["tabu_iterations"] = max(16, int(budget_s * 160))
    cfg["campus"]["dpdptw"]["ga_generations"] = max(8, int(budget_s * 80))
    res = _run_sim(cfg, excel_path="scenarios/excel/05-a1-12-midflight-closure.xlsx")
    res.update(upper_solver=upper_solver, budget_s=budget_s)
    return res


def _job_swap_ablation(args):
    label, enabled, trigger = args
    cfg = campus_hub_scenario(rolling_horizon_s=20)
    cfg["horizon_s"] = 3600
    cfg["campus"]["dpdptw"]["upper_solver"] = "alns"
    cfg["campus"]["battery_swap"]["enabled"] = enabled
    if enabled:
        cfg["campus"]["battery_swap"]["field_trigger_ratio"] = trigger
    res = _run_sim(cfg, excel_path="scenarios/excel/07-50-shift-capacity.xlsx")
    res.update(config=label, swap_enabled=enabled, field_trigger_ratio=trigger)
    return res


def _job_scalability(args):
    n_uav, upper_solver = args
    cfg = campus_hub_scenario(rolling_horizon_s=20)
    cfg["horizon_s"] = 3600
    cfg["campus"]["dpdptw"]["upper_solver"] = upper_solver
    if n_uav == 8:
        # Clone 4 additional UAVs starting at existing non-overlapping pads.
        base_fleet = list(cfg["fleet"])
        extra_pads = [p for p in cfg["campus"]["pads"] if p["code"] in ("P-MEDICAL", "P-LOGISTICS", "P-LIBRARY", "P-SPORTS")]
        for idx, pad in enumerate(extra_pads, 5):
            cfg["fleet"].append({
                "uav_id": f"UAV-{idx:02d}",
                "home": pad["node"],
                "capacity_kg": 3.0,
                "battery_wh": 30.0,
                "reserve_wh": 4.5,
                "speed_mps": 3.0,
            })
        cfg["max_active_uavs"] = 8
    res = _run_sim(cfg, excel_path="scenarios/excel/06-a1-30-burst.xlsx")
    res.update(fleet_size=n_uav, upper_solver=upper_solver)
    return res


def run_exact_optimality_gap():
    """Brute-force exact minimum cost on a small 4-order, 2-UAV static PDPTW instance."""
    cfg = campus_hub_scenario(rolling_horizon_s=10)
    cfg["fleet"] = cfg["fleet"][:2]
    cfg["max_active_uavs"] = 2
    env = HubWorkflowEnv(cfg)
    raw = [
        (2, {"order_id": "OPT-1", "pickup_code": "P-HUB", "pad_code": "P-A1", "mass_kg": 1.0, "due_in_min": 25, "priority": "normal"}),
        (3, {"order_id": "OPT-2", "pickup_code": "P-LIBRARY", "pad_code": "P-B", "mass_kg": 0.9, "due_in_min": 25, "priority": "normal"}),
        (4, {"order_id": "OPT-3", "pickup_code": "P-A1", "pad_code": "P-C", "mass_kg": 0.8, "due_in_min": 25, "priority": "normal"}),
        (5, {"order_id": "OPT-4", "pickup_code": "P-MEDICAL", "pad_code": "P-SPORTS", "mass_kg": 1.0, "due_in_min": 25, "priority": "normal"}),
    ]
    _add_rows(env, raw)
    orders_by_id = {o["order_id"]: o for o in env.orders}
    commits = {v["uav_id"]: _commit_eval_state(env, v, orders_by_id) for v in env.vehicles}
    cand_ids = [o["order_id"] for o in env.orders]
    flows = env.workflow["orders"]

    def make_stop_seqs(order_subset):
        if not order_subset:
            return [[]]
        stops = []
        for oid in order_subset:
            stops.append({"kind": "pickup", "order_id": oid, "node": flows[oid]["pickup_node"]})
            stops.append({"kind": "delivery", "order_id": oid, "node": orders_by_id[oid]["goal"]})
        valid = []
        for perm in itertools.permutations(stops):
            seen_p = set()
            ok = True
            for st in perm:
                if st["kind"] == "pickup":
                    seen_p.add(st["order_id"])
                elif st["order_id"] not in seen_p:
                    ok = False
                    break
            if ok:
                valid.append(list(perm))
        return valid

    # Enumerate all 2^4 = 16 partitions across 2 UAVs and all valid precedence orderings.
    t0 = perf_counter()
    best_exact = math.inf
    checked = 0
    for mask in range(1 << len(cand_ids)):
        sub0 = [cand_ids[i] for i in range(len(cand_ids)) if (mask >> i) & 1]
        sub1 = [cand_ids[i] for i in range(len(cand_ids)) if not ((mask >> i) & 1)]
        if len(sub0) > 3 or len(sub1) > 3:
            continue
        seqs0 = make_stop_seqs(sub0)
        seqs1 = make_stop_seqs(sub1)
        for s0 in seqs0:
            for s1 in seqs1:
                checked += 1
                plan = {env.vehicles[0]["uav_id"]: s0, env.vehicles[1]["uav_id"]: s1}
                c = _total_plan_cost(env, plan, orders_by_id, commits, cand_ids)
                if c < best_exact:
                    best_exact = c
    exact_ms = (perf_counter() - t0) * 1000.0

    # Compare all 4 upper-layer solvers on the exact same instance.
    empty = {v["uav_id"]: [] for v in env.vehicles}
    base = {k: list(v) for k, v in empty.items()}
    regret_k_insert(env, base, list(env.orders), orders_by_id, set(), commits, k=2)
    c_regret = _total_plan_cost(env, base, orders_by_id, commits, cand_ids)
    p_alns = pair_alns(env, base, orders_by_id, set(), commits, cand_ids, budget_s=0.15, max_iter=20)
    c_alns = _total_plan_cost(env, p_alns, orders_by_id, commits, cand_ids)
    p_tabu = pair_tabu_search(env, base, orders_by_id, set(), commits, cand_ids, budget_s=0.15, max_iter=20)
    c_tabu = _total_plan_cost(env, p_tabu, orders_by_id, commits, cand_ids)
    p_ga = pair_genetic_algorithm(env, base, orders_by_id, set(), commits, cand_ids, budget_s=0.15, pop_size=12, generations=10)
    c_ga = _total_plan_cost(env, p_ga, orders_by_id, commits, cand_ids)

    def gap(val):
        return round(100.0 * (val - best_exact) / best_exact, 3) if math.isfinite(best_exact) and best_exact > 0 else None

    return {
        "instance": "4-order 2-UAV static PDPTW",
        "feasible_plans_checked": checked,
        "exact_optimal_cost": round(best_exact, 2),
        "exact_wall_ms": round(exact_ms, 1),
        "solvers": {
            "regret2": {"cost": round(c_regret, 2), "gap_pct": gap(c_regret)},
            "pair_alns": {"cost": round(c_alns, 2), "gap_pct": gap(c_alns)},
            "tabu_search": {"cost": round(c_tabu, 2), "gap_pct": gap(c_tabu)},
            "ga": {"cost": round(c_ga, 2), "gap_pct": gap(c_ga)},
        },
    }


def main():
    out = {}

    print("=== [4] Exact Optimality Gap (4 orders, 2 UAVs) ===", flush=True)
    out["optimality_gap"] = run_exact_optimality_gap()
    print(json.dumps(out["optimality_gap"], indent=2), flush=True)

    print("\n=== [3] Battery Swap Ablation (07_shift_50_orders, pair_alns) ===", flush=True)
    ablation_jobs = [
        ("hub_charge_only", False, None),
        ("swap_trigger_0.50", True, 0.50),
        ("swap_trigger_0.65", True, 0.65),
        ("swap_trigger_0.80", True, 0.80),
    ]
    out["swap_ablation"] = []
    with ProcessPoolExecutor(max_workers=4) as pool:
        for res in pool.map(_job_swap_ablation, ablation_jobs):
            out["swap_ablation"].append(res)
            print(f"  {res['config']:20s} | make={res['makespan_s']}s avg={res['avg_delivery_s']}s Wh/o={res['wh_per_order']} chg={res['charge_uav_s']}s swap={res['battery_swaps']} fb={res['energy_feedbacks']} viol={res['separation_violations']}", flush=True)

    print("\n=== [2] Budget Sensitivity (05_mid_12_orders) ===", flush=True)
    budget_jobs = [(s, b) for s in ("alns", "tabu", "ga") for b in (0.05, 0.15, 0.30, 0.50)]
    out["budget_sensitivity"] = []
    with ProcessPoolExecutor(max_workers=4) as pool:
        for res in pool.map(_job_budget, budget_jobs):
            out["budget_sensitivity"].append(res)
            print(f"  {res['upper_solver']:5s} budget={res['budget_s']:.2f}s | make={res['makespan_s']}s avg={res['avg_delivery_s']}s Wh/o={res['wh_per_order']} ms={res['dispatch_mean_ms']}", flush=True)

    print("\n=== [1] Multi-Seed Statistical Benchmark (5 seeds x 5 methods) ===", flush=True)
    seeds = [101, 202, 303, 404, 505]
    methods = [
        ("greedy_3d", False, "none"),
        ("regret2", True, "regret2"),
        ("pair_alns", True, "alns"),
        ("tabu_search", True, "tabu"),
        ("ga", True, "ga"),
    ]
    ms_jobs = [(sd, mk, dp, up) for sd in seeds for mk, dp, up in methods]
    ms_rows = []
    with ProcessPoolExecutor(max_workers=4) as pool:
        for fut in as_completed([pool.submit(_job_multiseed, j) for j in ms_jobs]):
            r = fut.result()
            ms_rows.append(r)
            print(f"  seed={r['seed']} {r['method']:12s} | make={r['makespan_s']}s avg={r['avg_delivery_s']}s urgMax={r['max_urgent_s']}s inv=({r['inversions_urgent']},{r['inversions_important']}) Wh/o={r['wh_per_order']}", flush=True)
    out["multiseed_raw"] = sorted(ms_rows, key=lambda x: (x["method"], x["seed"]))

    # Aggregate mean ± std per method
    summary = {}
    for mk, _, _ in methods:
        grp = [r for r in ms_rows if r["method"] == mk]
        def stats(k):
            vals = [r[k] for r in grp if r[k] is not None]
            return {"mean": round(statistics.mean(vals), 2), "std": round(statistics.stdev(vals), 2) if len(vals) > 1 else 0.0}
        summary[mk] = {
            "makespan_s": stats("makespan_s"),
            "avg_delivery_s": stats("avg_delivery_s"),
            "max_urgent_s": stats("max_urgent_s"),
            "wh_per_order": stats("wh_per_order"),
            "inversions_urgent": stats("inversions_urgent"),
            "dispatch_mean_ms": stats("dispatch_mean_ms"),
            "violations_total": sum(r["separation_violations"] for r in grp),
        }
    out["multiseed_summary"] = summary

    print("\n=== [5] Fleet Scalability (4 UAV vs 8 UAV on 06_burst_30_a1) ===", flush=True)
    scale_jobs = [(n, s) for n in (4, 8) for s in ("alns", "tabu", "ga")]
    out["scalability"] = []
    with ProcessPoolExecutor(max_workers=4) as pool:
        for res in pool.map(_job_scalability, scale_jobs):
            out["scalability"].append(res)
            print(f"  uavs={res['fleet_size']} {res['upper_solver']:5s} | make={res['makespan_s']}s avg={res['avg_delivery_s']}s Wh/o={res['wh_per_order']} dispMean={res['dispatch_mean_ms']}ms dispMax={res['dispatch_max_ms']}ms viol={res['separation_violations']}", flush=True)

    out_path = ROOT / "docs/project/benchmark_scientific_results.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved full scientific suite to {out_path}", flush=True)


if __name__ == "__main__":
    main()

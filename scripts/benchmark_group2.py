"""Fair 5-method benchmark for Group 2 on HubWorkflowEnv.

Compares on the SAME 3D payload+vertical energy model and SAME battery swap network:
  1. greedy_3d   : Legacy Greedy dispatch (with forced 3D energy model)
  2. regret2     : D-PDPTW Bi-Layer with Regret-2 Insertion only
  3. pair_alns   : D-PDPTW Bi-Layer with Regret-2 + Pair-ALNS (default)
  4. tabu_search : D-PDPTW Bi-Layer with Regret-2 + Tabu Search
  5. ga          : D-PDPTW Bi-Layer with Regret-2 + Genetic Algorithm
"""

from concurrent.futures import ProcessPoolExecutor, as_completed
import json
from pathlib import Path
import statistics
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.operations import check_orders, read_excel
from core.online.campus import campus_hub_scenario
from core.online.hub_workflow import HubWorkflowEnv
from scripts.benchmark_methods import (
    DYN_INITIAL_ORDERS,
    DYN_LATE_URGENT,
    _add_rows,
    _priority_inversions,
)

METHODS = (
    ("greedy_3d", "Greedy (3D energy + swap)", False, True, "none"),
    ("regret2", "D-PDPTW Regret-2", True, True, "regret2"),
    ("pair_alns", "D-PDPTW Pair-ALNS", True, True, "alns"),
    ("tabu_search", "D-PDPTW Tabu Search", True, True, "tabu"),
    ("ga", "D-PDPTW Genetic Algorithm", True, True, "ga"),
)


def run_case(scenario_name, excel_path, horizon_s, rolling_horizon_s, method_key, dpdptw_enabled, swap_enabled, upper_solver):
    cfg = campus_hub_scenario(rolling_horizon_s=rolling_horizon_s)
    cfg["horizon_s"] = horizon_s
    cfg["campus"]["dpdptw"]["enabled"] = dpdptw_enabled
    cfg["campus"]["dpdptw"]["force_3d_energy"] = True
    cfg["campus"]["dpdptw"]["upper_solver"] = upper_solver
    cfg["campus"]["battery_swap"]["enabled"] = swap_enabled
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
        items, parse_errors = read_excel((ROOT / excel_path).read_bytes())
        if parse_errors:
            raise RuntimeError(f"Excel parse errors in {excel_path}: {parse_errors}")
        _add_rows(env, items)
    else:
        rows = [
            (
                idx,
                {
                    "order_id": oid,
                    "pickup_code": pk,
                    "pad_code": gl,
                    "mass_kg": mass,
                    "due_in_min": 35,
                    "priority": "normal",
                },
            )
            for idx, (oid, pk, gl, mass) in enumerate(DYN_INITIAL_ORDERS, 2)
        ]
        _add_rows(env, rows)

    wall_start = perf_counter()
    env.dispatch_pending()
    flows = env.workflow["orders"]
    injected_dynamic = False
    charge_uav_s = 0
    swap_uav_s = 0

    for _ in range(horizon_s):
        if excel_path is None and env.time == 60 and not injected_dynamic:
            injected_dynamic = True
            late_rows = [
                (
                    idx,
                    {
                        "order_id": oid,
                        "pickup_code": pk,
                        "pad_code": gl,
                        "mass_kg": mass,
                        "due_in_min": due,
                        "priority": "urgent",
                    },
                )
                for idx, (oid, pk, gl, mass, due) in enumerate(DYN_LATE_URGENT, 20)
            ]
            _add_rows(env, late_rows)
            env.dispatch_pending()

        if env.status in ("completed", "truncated", "failed", "stopped"):
            break
        env.prepare()
        env.step(env.heuristic())
        charge_uav_s += sum(1 for v in env.vehicles if v.get("charging"))
        swap_uav_s += sum(1 for v in env.vehicles if v.get("swapping"))

        done_orders = all(
            o["state"] == "delivered" or flows[o["order_id"]]["phase"] in ("expired", "failed", "canceled")
            for o in env.orders
        )
        all_parked = all(env.parked(v) and not v.get("swapping") for v in env.vehicles)
        if done_orders and all_parked and (excel_path is not None or injected_dynamic):
            break

    sim_wall_s = perf_counter() - wall_start
    m = env.metrics()
    bm = env.business_metrics()

    dispatch_time = {}
    dyn_ins_count = 0
    for ev in env.events:
        if ev["event_type"] == "mission_dispatched":
            oid = ev.get("order_id")
            if oid and oid not in dispatch_time:
                dispatch_time[oid] = ev["time_s"]
            if (ev.get("payload") or {}).get("dynamic_insertion"):
                dyn_ins_count += 1

    delivered_orders = [o for o in env.orders if o["state"] == "delivered"]
    on_time = sum(1 for o in delivered_orders if o["delivered_at"] <= o["deadline_s"])
    expired = sum(1 for o in env.orders if flows[o["order_id"]]["phase"] == "expired")
    makespan_s = max((o["delivered_at"] for o in delivered_orders), default=None)
    avg_delivery_s = (
        round(sum(o["delivered_at"] - o["release_time_s"] for o in delivered_orders) / len(delivered_orders), 1)
        if delivered_orders
        else None
    )

    urgent_orders = [o for o in env.orders if flows[o["order_id"]]["priority"] == "urgent"]
    urgent_deliv = [o for o in urgent_orders if o["delivered_at"] is not None]
    max_urgent_s = max((o["delivered_at"] - o["release_time_s"] for o in urgent_deliv), default=None)

    urg_inv, imp_inv = _priority_inversions(env.orders, flows, dispatch_time)
    stations = env.workflow.get("battery_stations") or {}
    hub_swaps = sum(st.get("total_swaps", 0) for st in stations.values() if st.get("role") == "hub")
    field_swaps = sum(st.get("total_swaps", 0) for st in stations.values() if st.get("role") != "hub")

    return {
        "scenario": scenario_name,
        "method": method_key,
        "upper_solver": upper_solver,
        "energy_model": "3d_payload_vertical",
        "total_orders": len(env.orders),
        "delivered": len(delivered_orders),
        "on_time": on_time,
        "on_time_pct": round(100.0 * on_time / len(delivered_orders), 1) if delivered_orders else 0.0,
        "expired": expired,
        "makespan_s": makespan_s,
        "throughput_per_hr": round(len(delivered_orders) * 3600.0 / makespan_s, 1) if makespan_s else 0.0,
        "avg_delivery_s": avg_delivery_s,
        "urgent_delivered": len(urgent_deliv),
        "urgent_total": len(urgent_orders),
        "max_urgent_s": max_urgent_s,
        "inversions_urgent_vs_lower": urg_inv,
        "inversions_important_vs_normal": imp_inv,
        "trips": len(env.trips),
        "orders_per_trip": round(len(delivered_orders) / len(env.trips), 2) if env.trips else 0.0,
        "dynamic_insertions": dyn_ins_count,
        "charge_uav_s": charge_uav_s,
        "swap_uav_s": swap_uav_s,
        "battery_swaps": hub_swaps + field_swaps,
        "hub_swaps": hub_swaps,
        "field_swaps": field_swaps,
        "energy_wh": round(m["energy_wh"], 2),
        "wh_per_order": round(m["energy_wh"] / len(delivered_orders), 2) if delivered_orders else None,
        "min_separation_m": round(m["minimum_separation_m"], 2) if m["minimum_separation_m"] is not None else None,
        "separation_violations": m["separation_violation_steps"],
        "deadlocks": m["deadlock_count"],
        "dpdptw_speed_adjustments": env.workflow.get("dpdptw", {}).get("speed_adjustments", 0),
        "dpdptw_energy_feedbacks": env.workflow.get("dpdptw", {}).get("energy_feedback_reroutes", 0),
        "dispatch_calls": len(dispatch_ms),
        "dispatch_mean_ms": round(statistics.mean(dispatch_ms), 2) if dispatch_ms else 0.0,
        "dispatch_max_ms": round(max(dispatch_ms), 2) if dispatch_ms else 0.0,
        "sim_wall_s": round(sim_wall_s, 2),
        "loaded_uav_rate": bm.get("loaded_uav_rate"),
    }


def _worker(job):
    s_idx, m_idx, *args = job
    return s_idx, m_idx, run_case(*args)


def main():
    cases = [
        ("01_priority_deadline", "scenarios/excel/01-priority-deadline.xlsx", 1800, 10),
        ("05_mid_12_orders", "scenarios/excel/05-a1-12-midflight-closure.xlsx", 1800, 10),
        ("06_burst_30_a1", "scenarios/excel/06-a1-30-burst.xlsx", 3600, 20),
        ("07_shift_50_orders", "scenarios/excel/07-50-shift-capacity.xlsx", 3600, 20),
        ("dyn_midflight_urgent", None, 2400, 10),
    ]
    jobs = []
    for s_idx, (scenario_name, excel_path, horizon_s, rolling_horizon_s) in enumerate(cases):
        for m_idx, (method_key, _, dpdptw_enabled, swap_enabled, upper_solver) in enumerate(METHODS):
            jobs.append((s_idx, m_idx, scenario_name, excel_path, horizon_s, rolling_horizon_s, method_key, dpdptw_enabled, swap_enabled, upper_solver))

    ordered = {}
    with ProcessPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(_worker, job) for job in jobs]
        for fut in as_completed(futures):
            s_idx, m_idx, row = fut.result()
            ordered[(s_idx, m_idx)] = row
            print(
                f"[{row['scenario']:22s}] {row['method']:12s} | deliv={row['delivered']:2d}/{row['total_orders']:2d} "
                f"make={str(row['makespan_s']):>5s}s avg={str(row['avg_delivery_s']):>6s}s "
                f"urgMax={str(row['max_urgent_s']):>4s}s inv=({row['inversions_urgent_vs_lower']},{row['inversions_important_vs_normal']}) "
                f"Wh/o={row['wh_per_order']} swap={row['battery_swaps']:2d} "
                f"viol={row['separation_violations']} ms={row['dispatch_mean_ms']} wall={row['sim_wall_s']}s",
                flush=True,
            )

    results = [ordered[key] for key in sorted(ordered)]
    out_path = ROOT / "docs/project/benchmark_group2_results.json"
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved {len(results)} rows to {out_path}", flush=True)


if __name__ == "__main__":
    main()

"""Scenario test: inject urgent orders mid-flight while UAVs are delivering normal orders."""

from __future__ import annotations

import argparse
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.continuous_intake.generator import (
    ApiError,
    DEFAULT_PAD_CODES,
    OperationsClient,
    build_random_order,
    compute_min_separation_m,
)


def _configure_utf8_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def _format_fleet_brief(snapshot: dict) -> str:
    vehicles = snapshot.get("vehicles") or []
    parts = []
    for v in vehicles:
        stops = v.get("route_stops") or []
        stop_ids = []
        for st in stops:
            oid = st.get("order_id")
            if oid and oid not in stop_ids:
                stop_ids.append(oid)
        stops_text = ",".join(stop_ids) if stop_ids else "-"
        pct = round(100.0 * float(v.get("energy_wh", 0.0)) / max(1e-6, float(v.get("battery_wh", 30.0))))
        parts.append(f"{v['uav_id']}[{v.get('state', '?')}|{pct}%|đơn:{stops_text}]")
    return "  ".join(parts)


def _format_urgent_assignments(snapshot: dict, urgent_ids: list[str]) -> list[str]:
    workflow_orders = (snapshot.get("workflow") or {}).get("orders") or {}
    orders_by_id = {o["order_id"]: o for o in (snapshot.get("orders") or [])}
    lines = []
    for oid in urgent_ids:
        flow = workflow_orders.get(oid) or {}
        order = orders_by_id.get(oid) or {}
        plan = flow.get("plan") or {}
        phase = flow.get("phase", "?")
        uav = order.get("assigned_uav") or plan.get("uav_id") or "-"
        eta = plan.get("eta_s")
        eta_str = f"{eta}s" if eta is not None else "-"
        lines.append(f"  * {oid}: phase={phase}, uav={uav}, eta={eta_str}")
    return lines


def run_live(args: argparse.Namespace) -> int:
    rng = random.Random(args.seed)
    client = OperationsClient(args.url, args.token)

    health = client.health()
    print(f"[Kết nối] Backend {args.url} · status={health.get('status')} · storage={health.get('storage')}")

    status = client.status(include_pads=True)
    if not status.get("operation") or status.get("control_state") in ("ended", "stopped", None):
        status = client.open_shift()
        print(f"[Mở ca] Đã mở ca điều phối mới run_id={status['run_id']}")
    else:
        print(f"[Ca hiện tại] run_id={status['run_id']} · control={status.get('control_state')} · t={status.get('sim_time')}s")
        if status.get("control_state") == "paused" and not status.get("paused_by_incident"):
            status = client.control_shift(status["run_id"], "resume")
            print("[Điều khiển] Đã tiếp tục ca đang tạm dừng.")

    run_id = status["run_id"]
    pad_codes = tuple(p["code"] for p in (status.get("pads") or [])) or DEFAULT_PAD_CODES
    horizon_s = int(status.get("horizon_s") or 3600)
    sim_time = int(status.get("sim_time") or 0)
    remaining_s = max(0, horizon_s - sim_time)
    stamp = int(time.time()) % 10000

    # Batch 1: normal orders
    normal_orders = []
    for i in range(1, args.normal_count + 1):
        order = build_random_order(
            stamp * 10 + i,
            rng,
            pad_codes=pad_codes,
            prefix="NRM",
            remaining_s=remaining_s,
            forced_priority="normal",
        )
        if order:
            normal_orders.append(order)

    if not normal_orders:
        print("[Cảnh báo] Ca sắp hết horizon, hãy mở ca mới rồi chạy lại.")
        return 1

    res1 = client.submit_orders(run_id, normal_orders)
    print(f"\n[Đợt 1 · Đơn thường] Đã gửi {len(normal_orders)} đơn normal → {res1}")
    for o in normal_orders:
        print(f"  + {o['order_id']}: {o['pickup_code']} -> {o['pad_code']} ({o['mass_kg']} kg, hạn {o['due_in_min']} phút)")

    print(f"\n[Chờ {args.delay:.1f}s] Để UAV cất cánh và đang bay giao đơn thường...")
    t_end = time.monotonic() + args.delay
    while time.monotonic() < t_end:
        time.sleep(min(4.0, max(0.2, t_end - time.monotonic())))
        pkt = client.map_snapshot(run_id)
        snap = pkt.get("snapshot")
        info = pkt.get("info") or {}
        if snap:
            print(f"  t={info.get('sim_time', '?')}s | {_format_fleet_brief(snap)}")

    # Batch 2: urgent interrupt mid-flight
    status_mid = client.status(include_pads=False)
    remaining_s = max(0, int(status_mid.get("horizon_s") or 3600) - int(status_mid.get("sim_time") or 0))
    urgent_orders = []
    for j in range(1, args.urgent_count + 1):
        order = build_random_order(
            stamp * 10 + 50 + j,
            rng,
            pad_codes=pad_codes,
            prefix="URG",
            remaining_s=remaining_s,
            forced_priority="urgent",
        )
        if order:
            urgent_orders.append(order)

    if not urgent_orders:
        print("[Cảnh báo] Không đủ thời gian còn lại để chèn đơn khẩn cấp.")
        return 1

    res2 = client.submit_orders(run_id, urgent_orders)
    urgent_ids = [o["order_id"] for o in urgent_orders]
    print(f"\n[Đợt 2 · CHÈN ĐƠN KHẨN CẤP] Gửi {len(urgent_orders)} đơn urgent khi đang bay → {res2}")
    for o in urgent_orders:
        print(f"  ! {o['order_id']}: {o['pickup_code']} -> {o['pad_code']} ({o['mass_kg']} kg, hạn {o['due_in_min']} phút)")

    print(f"\n[Theo dõi {args.watch:.1f}s] Quan sát cách Tầng trên/Tầng dưới ưu tiên và điều phối đơn khẩn...")
    t_watch_end = time.monotonic() + args.watch
    while time.monotonic() < t_watch_end:
        time.sleep(min(5.0, max(0.2, t_watch_end - time.monotonic())))
        pkt = client.map_snapshot(run_id)
        snap = pkt.get("snapshot")
        info = pkt.get("info") or {}
        if snap:
            print(f"  t={info.get('sim_time', '?')}s | {_format_fleet_brief(snap)}")
            for line in _format_urgent_assignments(snap, urgent_ids):
                print(line)

    print("\n[Hoàn tất kịch bản] Mở Live Map http://127.0.0.1:8000/app/ để quan sát toàn cảnh 3D.")
    return 0


def run_offline(args: argparse.Namespace) -> dict:
    from backend.operations import check_orders, delivery_pads
    from core.online.campus import campus_hub_scenario
    from core.online.hub_workflow import HubWorkflowEnv

    rng = random.Random(args.seed)
    env = HubWorkflowEnv(campus_hub_scenario())
    pad_codes = tuple(p["code"] for p in delivery_pads(env))

    normal_orders = [
        build_random_order(
            i,
            rng,
            pad_codes=pad_codes,
            prefix="NRM",
            remaining_s=env.config["horizon_s"] - env.time,
            forced_priority="normal",
        )
        for i in range(1, args.normal_count + 1)
    ]
    normal_orders = [o for o in normal_orders if o is not None]
    added1, err1 = check_orders(env, list(enumerate(normal_orders, 1)))
    assert not err1, f"Lỗi validate đơn thường: {err1}"
    for order, details in added1:
        env.orders.append(order)
        env.add_order_details(order["order_id"], details)
    dispatched1 = env.dispatch_pending()
    print(f"[Offline t={env.time}s] Thả {len(added1)} đơn normal -> đã điều phối ngay: {dispatched1}")

    # Advance simulation until mid-flight (~25s simulated)
    mid_ticks = max(5, int(args.offline_mid_s))
    for _ in range(mid_ticks):
        env.prepare()
        env.step(env.heuristic())

    flying = [v["uav_id"] for v in env.vehicles if v["edge"] or v["cargo"] or v.get("route_stops")]
    print(f"[Offline t={env.time}s] Đội UAV đang thực hiện đơn thường: {flying}")

    urgent_orders = [
        build_random_order(
            100 + j,
            rng,
            pad_codes=pad_codes,
            prefix="URG",
            remaining_s=env.config["horizon_s"] - env.time,
            forced_priority="urgent",
        )
        for j in range(1, args.urgent_count + 1)
    ]
    urgent_orders = [o for o in urgent_orders if o is not None]
    added2, err2 = check_orders(env, list(enumerate(urgent_orders, 1)))
    assert not err2, f"Lỗi validate đơn khẩn: {err2}"
    for order, details in added2:
        env.orders.append(order)
        env.add_order_details(order["order_id"], details)
    dispatched2 = env.dispatch_pending()
    urgent_ids = [o["order_id"] for o in urgent_orders]
    print(f"[Offline t={env.time}s] CHÈN {len(added2)} đơn urgent {urgent_ids} -> điều phối: {dispatched2}")
    for line in _format_urgent_assignments(env.snapshot(), urgent_ids):
        print(line)

    max_steps = int(args.max_sim_s)
    for _ in range(max_steps):
        env.prepare()
        env.step(env.heuristic())
        if all(env.workflow["orders"][o["order_id"]]["phase"] == "confirmed" for o in env.orders) and env.idle():
            break

    min_sep = compute_min_separation_m(env)
    metrics = env.metrics()
    print("\n[Tổng kết Offline]")
    print(f"  Thời gian kết thúc: t={env.time}s · Giao thành công: {metrics['delivered']}/{len(env.orders)}")
    print(f"  Khoảng cách nhỏ nhất: {min_sep:.2f} m · Bước vi phạm (< 6m): {metrics['separation_violation_steps']}")
    for o in env.orders:
        oid = o["order_id"]
        flow = env.workflow["orders"][oid]
        plan = flow.get("plan") or {}
        uav = o.get("assigned_uav") or plan.get("uav_id") or "-"
        delivered = o.get("delivered_at")
        deliv_str = f"{delivered}s" if delivered is not None else "-"
        print(
            f"  - {oid} [{flow['priority']}]: phase={flow['phase']}, uav={uav}, "
            f"release={o.get('release_time_s')}s, delivered={deliv_str}"
        )
    return {
        "env": env,
        "urgent_ids": urgent_ids,
        "dispatched_after_interrupt": dispatched2,
        "min_separation_m": min_sep,
        "metrics": metrics,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Kịch bản kiểm thử chèn đơn khẩn cấp giữa lúc UAV đang bay giao đơn thường."
    )
    parser.add_argument("--url", default="http://127.0.0.1:8000", help="URL backend FastAPI local.")
    parser.add_argument("--token", default=None, help="API token (mặc định đọc UAV_API_TOKEN hoặc runs/service/local-token.txt).")
    parser.add_argument("--normal-count", type=int, default=4, help="Số đơn thường thả ở đợt 1.")
    parser.add_argument("--urgent-count", type=int, default=2, help="Số đơn khẩn cấp chèn ở đợt 2.")
    parser.add_argument("--delay", type=float, default=12.0, help="Thời gian chờ (giây thực) trước khi chèn đơn khẩn ở chế độ live.")
    parser.add_argument("--watch", type=float, default=25.0, help="Thời gian theo dõi (giây thực) sau khi chèn đơn khẩn ở chế độ live.")
    parser.add_argument("--seed", type=int, default=2026, help="Seed sinh dữ liệu ngẫu nhiên.")
    parser.add_argument("--offline", action="store_true", help="Chạy mô phỏng trực tiếp trong bộ nhớ, không cần server.")
    parser.add_argument("--offline-mid-s", type=int, default=25, help="Số giây mô phỏng trước khi chèn đơn khẩn ở chế độ offline.")
    parser.add_argument("--max-sim-s", type=int, default=1200, help="Giới hạn bước mô phỏng tối đa ở chế độ offline.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    _configure_utf8_stdout()
    args = parse_args(argv)
    if args.offline:
        run_offline(args)
        return 0
    try:
        return run_live(args)
    except ApiError as exc:
        print(f"[Lỗi API] {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\n[Dừng] Người dùng đã ngắt kịch bản.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())

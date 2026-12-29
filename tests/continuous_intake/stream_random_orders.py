"""Continuous random order injector until stopped (Ctrl+C)."""

from __future__ import annotations

import argparse
import random
import signal
import sys
import time
from dataclasses import dataclass, field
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
    parse_weights,
)


def _configure_utf8_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


@dataclass
class StreamStats:
    total_sent: int = 0
    dispatched: int = 0
    queued: int = 0
    shift_rotations: int = 0
    by_priority: dict[str, int] = field(default_factory=lambda: {"normal": 0, "important": 0, "urgent": 0})
    started_at: float = field(default_factory=time.monotonic)

    def record(self, orders: list[dict], dispatched_count: int, queued_count: int) -> None:
        self.total_sent += len(orders)
        self.dispatched += dispatched_count
        self.queued += queued_count
        for order in orders:
            p = order.get("priority", "normal")
            self.by_priority[p] = self.by_priority.get(p, 0) + 1

    def print_summary(self, *, min_sep_m: float | None = None, sim_time_s: int | None = None) -> None:
        elapsed = max(0.0, time.monotonic() - self.started_at)
        print("\n================ TỔNG KẾT PHIÊN NHẬN ĐƠN LIÊN TỤC ================")
        print(f"Thời gian chạy thực : {elapsed:.1f} s" + (f" (mô phỏng: {sim_time_s} s)" if sim_time_s is not None else ""))
        print(f"Tổng số đơn đã chèn : {self.total_sent} (điều phối ngay: {self.dispatched}, xếp hàng đợi: {self.queued})")
        if self.total_sent > 0:
            for p, label in (("normal", "Thường (normal)"), ("important", "Quan trọng (important)"), ("urgent", "Khẩn cấp (urgent)")):
                cnt = self.by_priority.get(p, 0)
                pct = 100.0 * cnt / self.total_sent
                print(f"  - {label:24s}: {cnt:4d} ({pct:5.1f}%)")
        print(f"Số lần xoay ca mới  : {self.shift_rotations}")
        if min_sep_m is not None and min_sep_m < float("inf"):
            print(f"Khoảng cách nhỏ nhất: {min_sep_m:.2f} m")
        print("==================================================================")


def _interruptible_sleep(seconds: float, stop_flag: list[bool]) -> None:
    deadline = time.monotonic() + max(0.0, seconds)
    while not stop_flag[0] and time.monotonic() < deadline:
        time.sleep(min(0.25, max(0.0, deadline - time.monotonic())))


def _wait_and_rotate_shift(client: OperationsClient, run_id: str, stop_flag: list[bool], stats: StreamStats) -> tuple[str, dict] | tuple[None, None]:
    print("[Xoay ca] Ca hiện tại đã đầy 50 đơn hoặc gần hết horizon. Chờ đội UAV hoàn tất về hub...")
    while not stop_flag[0]:
        st = client.status(include_pads=True)
        ctrl = st.get("control_state")
        if not st.get("operation") or ctrl in ("ended", "stopped"):
            new_st = client.open_shift()
            stats.shift_rotations += 1
            print(f"[Xoay ca] Đã mở ca mới run_id={new_st['run_id']} (lần #{stats.shift_rotations}).")
            return new_st["run_id"], new_st
        if st.get("waiting") and not st.get("charging"):
            try:
                client.control_shift(run_id, "stop")
                new_st = client.open_shift()
                stats.shift_rotations += 1
                print(f"[Xoay ca] Đã đóng ca cũ và mở ca mới run_id={new_st['run_id']} (lần #{stats.shift_rotations}).")
                return new_st["run_id"], new_st
            except ApiError as exc:
                # Pending receipts or active UAV; retry briefly.
                if exc.status != 409:
                    raise
        _interruptible_sleep(2.0, stop_flag)
    return None, None


def run_live_stream(args: argparse.Namespace, weights: dict[str, float], stop_flag: list[bool]) -> int:
    rng = random.Random(args.seed)
    client = OperationsClient(args.url, args.token)
    stats = StreamStats()

    if args.dry_run:
        pad_codes = DEFAULT_PAD_CODES
        print(f"[Dry-Run] Sinh đơn ngẫu nhiên (trọng số {weights}) · Nhấn Ctrl+C để dừng.")
        seq = 1
        while not stop_flag[0] and (args.max_orders <= 0 or stats.total_sent < args.max_orders):
            batch_size = rng.randint(args.batch_min, args.batch_max)
            if args.max_orders > 0:
                batch_size = min(batch_size, args.max_orders - stats.total_sent)
            orders = [
                build_random_order(seq + idx, rng, pad_codes=pad_codes, weights=weights)
                for idx in range(batch_size)
            ]
            orders = [o for o in orders if o is not None]
            seq += len(orders)
            stats.record(orders, 0, len(orders))
            for o in orders:
                print(
                    f"[Dry-Run #{stats.total_sent:03d}] {o['order_id']} | {o['priority']:9s} | "
                    f"{o['pickup_code']} -> {o['pad_code']} | {o['mass_kg']} kg | hạn {o['due_in_min']}p"
                )
            if args.max_orders > 0 and stats.total_sent >= args.max_orders:
                break
            wait_s = rng.uniform(args.min_interval, args.max_interval)
            print(f"  ... chờ {wait_s:.1f}s")
            _interruptible_sleep(wait_s, stop_flag)
        stats.print_summary()
        return 0

    health = client.health()
    print(f"[Kết nối] Backend {args.url} · status={health.get('status')} · storage={health.get('storage')}")
    status = client.status(include_pads=True)
    if not status.get("operation") or status.get("control_state") in ("ended", "stopped", None):
        status = client.open_shift()
        print(f"[Mở ca] Đã mở ca điều phối run_id={status['run_id']}")
    else:
        print(f"[Ca hiện tại] run_id={status['run_id']} · control={status.get('control_state')} · t={status.get('sim_time')}s")
        if status.get("control_state") == "paused" and not status.get("paused_by_incident"):
            status = client.control_shift(status["run_id"], "resume")
            print("[Điều khiển] Đã tiếp tục ca đang tạm dừng.")

    run_id = status["run_id"]
    pad_codes = tuple(p["code"] for p in (status.get("pads") or [])) or DEFAULT_PAD_CODES
    print(
        f"[Bắt đầu chèn đơn] Trọng số={weights} · Chu kỳ={args.min_interval:.1f}–{args.max_interval:.1f}s "
        f"· Nhấn Ctrl+C để ngừng tạo đơn.\n"
    )

    seq = int(time.time()) % 100000
    while not stop_flag[0] and (args.max_orders <= 0 or stats.total_sent < args.max_orders):
        status = client.status(include_pads=False)
        if not status.get("operation") or status.get("control_state") in ("ended", "stopped"):
            if not args.auto_rotate:
                print("[Chờ] Ca đã kết thúc (--no-auto-rotate). Đang đợi ca mới...")
                _interruptible_sleep(3.0, stop_flag)
                continue
            new_id, new_st = _wait_and_rotate_shift(client, run_id, stop_flag, stats)
            if not new_id:
                break
            run_id = new_id
            pad_codes = tuple(p["code"] for p in (new_st.get("pads") or [])) or pad_codes
            status = new_st

        remaining_s = int(status.get("horizon_s") or 3600) - int(status.get("sim_time") or 0)
        batch_size = rng.randint(args.batch_min, args.batch_max)
        if args.max_orders > 0:
            batch_size = min(batch_size, args.max_orders - stats.total_sent)

        orders = []
        for idx in range(batch_size):
            item = build_random_order(
                seq + idx,
                rng,
                pad_codes=pad_codes,
                weights=weights,
                remaining_s=remaining_s,
            )
            if item is not None:
                orders.append(item)
        seq += max(1, len(orders))

        if not orders:
            if args.auto_rotate:
                new_id, new_st = _wait_and_rotate_shift(client, run_id, stop_flag, stats)
                if not new_id:
                    break
                run_id = new_id
                continue
            _interruptible_sleep(2.0, stop_flag)
            continue

        try:
            res = client.submit_orders(run_id, orders)
            stats.record(orders, int(res.get("dispatched", 0)), int(res.get("queued", 0)))
            sim_t = status.get("sim_time", "?")
            for o in orders:
                tag = "[KHẨN]" if o["priority"] == "urgent" else f"[{o['priority']}]"
                print(
                    f"[t={sim_t}s | #{stats.total_sent:03d}] {tag:11s} {o['order_id']} "
                    f"({o['pickup_code']} -> {o['pad_code']}, {o['mass_kg']}kg, {o['due_in_min']}p) "
                    f"| điều phối={res.get('dispatched')}, chờ={res.get('queued')}"
                )
        except ApiError as exc:
            msg = exc.detail
            if exc.status in (409, 422) and ("tối đa" in msg or "hết" in msg.lower() or "kết thúc" in msg or "thay đổi" in msg):
                if args.auto_rotate:
                    new_id, new_st = _wait_and_rotate_shift(client, run_id, stop_flag, stats)
                    if not new_id:
                        break
                    run_id = new_id
                    continue
                print(f"[Tạm chờ] {msg}")
            else:
                print(f"[Lỗi gửi đơn] {exc}")

        if args.max_orders > 0 and stats.total_sent >= args.max_orders:
            break

        wait_s = rng.uniform(args.min_interval, args.max_interval)
        _interruptible_sleep(wait_s, stop_flag)

    stats.print_summary()
    return 0


def run_offline_stream(args: argparse.Namespace, weights: dict[str, float], stop_flag: list[bool]) -> StreamStats:
    from backend.operations import MAX_ORDERS, check_orders, delivery_pads
    from core.online.campus import campus_hub_scenario
    from core.online.hub_workflow import HubWorkflowEnv

    rng = random.Random(args.seed)
    env = HubWorkflowEnv(campus_hub_scenario())
    pad_codes = tuple(p["code"] for p in delivery_pads(env))
    stats = StreamStats()
    seq = 1
    next_inject_sim_s = 0

    print(f"[Offline Stream] Chạy mô phỏng liên tục trong bộ nhớ (weights={weights}) · Nhấn Ctrl+C để dừng.")
    while not stop_flag[0] and (args.max_orders <= 0 or stats.total_sent < args.max_orders):
        if len(env.orders) >= MAX_ORDERS or env.time >= env.config["horizon_s"] - 300:
            if not args.auto_rotate:
                break
            # Finish current shift cleanly before rotating
            for _ in range(1200):
                if env.idle() or env.time >= env.config["horizon_s"] - 1:
                    break
                env.prepare()
                env.step(env.heuristic())
            env = HubWorkflowEnv(campus_hub_scenario(), previous=env.workflow)
            stats.shift_rotations += 1
            next_inject_sim_s = 0

        if env.time >= next_inject_sim_s:
            batch_size = rng.randint(args.batch_min, args.batch_max)
            batch_size = min(batch_size, MAX_ORDERS - len(env.orders))
            if args.max_orders > 0:
                batch_size = min(batch_size, args.max_orders - stats.total_sent)
            orders = []
            for idx in range(batch_size):
                item = build_random_order(
                    seq + idx,
                    rng,
                    pad_codes=pad_codes,
                    weights=weights,
                    remaining_s=env.config["horizon_s"] - env.time,
                )
                if item is not None:
                    orders.append(item)
            seq += max(1, len(orders))
            if orders:
                added, errors = check_orders(env, list(enumerate(orders, 1)))
                if not errors and added:
                    for order, details in added:
                        env.orders.append(order)
                        env.add_order_details(order["order_id"], details)
                    dispatched = env.dispatch_pending()
                    incoming = {o["order_id"] for o, _ in added}
                    active = sum(oid in incoming for oid in dispatched)
                    accepted_payloads = [o for o in orders if o["order_id"] in incoming]
                    stats.record(accepted_payloads, active, len(accepted_payloads) - active)
                    for o in accepted_payloads:
                        print(
                            f"[Offline t={env.time:4d}s | #{stats.total_sent:03d}] [{o['priority']:9s}] "
                            f"{o['order_id']} ({o['pickup_code']} -> {o['pad_code']})"
                        )
            step_gap_s = max(1, round(rng.uniform(args.min_interval, args.max_interval) * args.sim_speed))
            next_inject_sim_s = env.time + step_gap_s

        env.prepare()
        env.step(env.heuristic())
        if args.offline_realtime_sleep > 0:
            _interruptible_sleep(args.offline_realtime_sleep, stop_flag)

    min_sep = compute_min_separation_m(env)
    stats.print_summary(min_sep_m=min_sep, sim_time_s=env.time)
    return stats


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Bắn đơn hàng ngẫu nhiên liên tục (vị trí, thời gian chờ, mức ưu tiên) đến khi ngừng script (Ctrl+C)."
    )
    parser.add_argument("--url", default="http://127.0.0.1:8000", help="URL backend FastAPI local.")
    parser.add_argument("--token", default=None, help="API token (mặc định đọc UAV_API_TOKEN hoặc runs/service/local-token.txt).")
    parser.add_argument("--min-interval", type=float, default=3.0, help="Thời gian chờ tối thiểu giữa các đợt (giây).")
    parser.add_argument("--max-interval", type=float, default=10.0, help="Thời gian chờ tối đa giữa các đợt (giây).")
    parser.add_argument("--batch-min", type=int, default=1, help="Số đơn tối thiểu mỗi đợt chèn.")
    parser.add_argument("--batch-max", type=int, default=1, help="Số đơn tối đa mỗi đợt chèn.")
    parser.add_argument(
        "--weights",
        default="normal=0.68,important=0.22,urgent=0.10",
        help="Trọng số xác suất mức ưu tiên (ví dụ normal=0.68,important=0.22,urgent=0.10).",
    )
    parser.add_argument("--seed", type=int, default=None, help="Seed cố định nếu muốn tái lập chuỗi đơn.")
    parser.add_argument("--max-orders", type=int, default=0, help="Giới hạn số đơn (0 = chạy vô hạn đến khi nhấn Ctrl+C).")
    parser.add_argument("--auto-rotate", action=argparse.BooleanOptionalAction, default=True, help="Tự mở ca mới khi ca đạt 50 đơn hoặc hết horizon.")
    parser.add_argument("--dry-run", action="store_true", help="Chỉ sinh và in đơn ra console, không gọi API.")
    parser.add_argument("--offline", action="store_true", help="Chạy mô phỏng trực tiếp trong bộ nhớ (không cần server).")
    parser.add_argument("--sim-speed", type=float, default=4.0, help="Hệ số quy đổi giây mô phỏng/giây chờ ở chế độ --offline.")
    parser.add_argument("--offline-realtime-sleep", type=float, default=0.0, help="Độ trễ nghỉ giữa các tick khi chạy --offline.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    _configure_utf8_stdout()
    args = parse_args(argv)
    if args.min_interval <= 0 or args.max_interval < args.min_interval:
        print("Khoảng thời gian chờ phải thỏa 0 < min-interval <= max-interval.", file=sys.stderr)
        return 2
    if args.batch_min < 1 or args.batch_max < args.batch_min:
        print("Số đơn mỗi đợt phải thỏa 1 <= batch-min <= batch-max.", file=sys.stderr)
        return 2

    try:
        weights = parse_weights(args.weights)
    except ValueError as exc:
        print(f"[Tham số lỗi] {exc}", file=sys.stderr)
        return 2

    stop_flag = [False]

    def _on_signal(_signum, _frame):
        if not stop_flag[0]:
            print("\n[Tín hiệu dừng] Đang ngừng tạo đơn và tổng hợp kết quả...")
        stop_flag[0] = True

    signal.signal(signal.SIGINT, _on_signal)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _on_signal)

    try:
        if args.offline:
            run_offline_stream(args, weights, stop_flag)
            return 0
        return run_live_stream(args, weights, stop_flag)
    except ApiError as exc:
        print(f"[Lỗi API] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

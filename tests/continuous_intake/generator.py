"""Shared random order generator and local Operations API client."""

from __future__ import annotations

import json
import math
import os
import random
import urllib.error
import urllib.request
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TOKEN_PATH = ROOT / "runs" / "service" / "local-token.txt"

PRIORITIES = ("normal", "important", "urgent")
DEFAULT_PRIORITY_WEIGHTS: dict[str, float] = {
    "normal": 0.68,
    "important": 0.22,
    "urgent": 0.10,
}

# Fallback pad codes from Campus UTC network (updated dynamically from backend when live).
DEFAULT_PAD_CODES: tuple[str, ...] = (
    "P-HUB",
    "P-A1",
    "P-LIBRARY",
    "P-MEDICAL",
    "P-ENERGY",
    "P-SPORTS",
    "P-B",
    "P-C",
    "P-DORM",
    "P-A8",
    "P-LOGISTICS",
)

SKU_PREFIX = {
    "normal": "PKG-NRM",
    "important": "DOC-IMP",
    "urgent": "MED-URG",
}

DUE_MIN_RANGE = {
    "urgent": (8, 14),
    "important": (12, 20),
    "normal": (16, 28),
}


class ApiError(RuntimeError):
    """Raised when the backend Operations API returns an HTTP or network error."""

    def __init__(self, status: int, detail: str):
        super().__init__(f"HTTP {status}: {detail}")
        self.status = status
        self.detail = detail


def parse_weights(spec: str | None) -> dict[str, float]:
    """Parse CLI priority weights such as 'normal=0.68,important=0.22,urgent=0.10'."""
    if not spec:
        return dict(DEFAULT_PRIORITY_WEIGHTS)
    weights = dict(DEFAULT_PRIORITY_WEIGHTS)
    for part in spec.split(","):
        item = part.strip()
        if not item:
            continue
        if "=" not in item:
            raise ValueError(f"Định dạng trọng số không hợp lệ: '{item}' (dùng key=value).")
        key, raw_val = item.split("=", 1)
        key = key.strip().lower()
        if key not in PRIORITIES:
            raise ValueError(f"Mức ưu tiên '{key}' không hợp lệ; chỉ nhận normal, important, urgent.")
        val = float(raw_val.strip())
        if not math.isfinite(val) or val < 0.0:
            raise ValueError(f"Trọng số cho '{key}' phải >= 0.")
        weights[key] = val
    if sum(weights.values()) <= 0.0:
        raise ValueError("Tổng trọng số ưu tiên phải > 0.")
    return weights


def choose_priority(rng: random.Random, weights: dict[str, float] | None = None) -> str:
    """Sample a priority level according to configured weights."""
    w = weights or DEFAULT_PRIORITY_WEIGHTS
    ordered_weights = [float(w.get(p, 0.0)) for p in PRIORITIES]
    return rng.choices(PRIORITIES, weights=ordered_weights, k=1)[0]


def load_api_token(explicit: str | None = None, token_file: Path = DEFAULT_TOKEN_PATH) -> str:
    """Resolve API bearer token without printing or hardcoding secrets."""
    if explicit and explicit.strip():
        return explicit.strip()
    env_token = os.environ.get("UAV_API_TOKEN", "").strip()
    if env_token:
        return env_token
    if token_file.is_file():
        return token_file.read_text(encoding="utf-8").strip()
    return ""


def build_random_order(
    seq: int,
    rng: random.Random,
    *,
    pad_codes: Iterable[str] = DEFAULT_PAD_CODES,
    weights: dict[str, float] | None = None,
    prefix: str = "CONT",
    hub_pickup_prob: float = 0.25,
    remaining_s: int | None = None,
    forced_priority: str | None = None,
) -> dict | None:
    """Build one schema-valid random order payload; returns None if shift horizon is almost exhausted."""
    codes = [c for c in pad_codes if c]
    non_hub = [c for c in codes if c.upper() != "P-HUB"]
    if len(codes) < 2 or not non_hub:
        raise ValueError("Cần ít nhất 2 bãi hợp lệ (trong đó có bãi ngoài P-HUB).")

    priority = forced_priority if forced_priority in PRIORITIES else choose_priority(rng, weights)

    if "P-HUB" in {c.upper() for c in codes} and rng.random() < hub_pickup_prob:
        pickup_code = "P-HUB"
        pad_code = rng.choice(non_hub)
    else:
        pickup_code = rng.choice(codes)
        other_targets = [c for c in codes if c != pickup_code]
        pad_code = rng.choice(other_targets)

    low_min, high_min = DUE_MIN_RANGE[priority]
    if remaining_s is not None:
        max_due = int(remaining_s // 60)
        if max_due < 4:
            return None
        high_min = min(high_min, max_due)
        low_min = min(low_min, max(4, high_min - 2))
        if low_min > high_min:
            low_min = high_min
    due_in_min = rng.randint(low_min, high_min)

    mass_kg = round(rng.uniform(0.4, 2.4), 1)
    quantity = rng.randint(1, 3)
    prio_tag = {"normal": "NRM", "important": "IMP", "urgent": "URG"}[priority]
    order_id = f"{prefix}-{seq:04d}-{prio_tag}"

    return {
        "order_id": order_id,
        "pickup_code": pickup_code,
        "pad_code": pad_code,
        "mass_kg": mass_kg,
        "due_in_min": due_in_min,
        "sku": f"{SKU_PREFIX[priority]}-{seq % 100:02d}",
        "quantity": quantity,
        "length_cm": float(rng.choice((18, 20, 24, 28, 32))),
        "width_cm": float(rng.choice((14, 15, 18, 20, 24))),
        "height_cm": float(rng.choice((8, 10, 12, 16, 18))),
        "priority": priority,
    }


def compute_min_separation_m(env) -> float:
    """Measure continuous pairwise minimum UAV separation across exported telemetry."""
    by_t: dict[int, list[tuple[float, float, float]]] = {}
    for sample in env.telemetry:
        by_t.setdefault(int(sample["time_s"]), []).append(
            (float(sample["x"]), float(sample["y"]), float(sample["z"]))
        )
    min_d = math.inf
    for pts in by_t.values():
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                d = math.dist(pts[i], pts[j])
                if d < min_d:
                    min_d = d
    return min_d


class OperationsClient:
    """Minimal HTTP client for the local FastAPI Operations endpoints."""

    def __init__(self, base_url: str = "http://127.0.0.1:8000", token: str | None = None, timeout_s: float = 10.0):
        self.base_url = base_url.rstrip("/")
        self.token = load_api_token(token)
        self.timeout_s = float(timeout_s)

    def _request(self, method: str, path: str, payload: dict | None = None) -> dict:
        url = f"{self.base_url}{path}"
        headers = {"Accept": "application/json"}
        body = None
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")
            try:
                detail = json.loads(err_body).get("detail", err_body)
            except Exception:
                detail = err_body
            raise ApiError(exc.code, str(detail)) from exc
        except urllib.error.URLError as exc:
            raise ApiError(0, f"Không kết nối được {self.base_url}: {exc.reason}") from exc

    def health(self) -> dict:
        return self._request("GET", "/health")

    def status(self, include_pads: bool = True) -> dict:
        q = "?include_pads=true" if include_pads else ""
        return self._request("GET", f"/api/operations/status{q}")

    def open_shift(self, switch_from: str | None = None) -> dict:
        payload = {"switch_from": switch_from} if switch_from else {}
        return self._request("POST", "/api/operations/open", payload)

    def submit_orders(self, run_id: str, orders: list[dict]) -> dict:
        return self._request("POST", "/api/operations/orders", {"run_id": run_id, "orders": orders})

    def control_shift(self, run_id: str, command: str) -> dict:
        return self._request("POST", f"/api/operations/{run_id}/control/{command}", {})

    def map_snapshot(self, run_id: str) -> dict:
        return self._request("GET", f"/api/operations/map?run_id={run_id}")

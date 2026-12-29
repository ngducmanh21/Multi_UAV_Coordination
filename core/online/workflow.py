"""Operational Campus workflow on top of the existing corridor simulator."""

from copy import deepcopy
from time import perf_counter

from .environment import CorridorEnv

PRIORITY_RANK = {"urgent": 0, "important": 1, "normal": 2}
MAX_DIM_CM = (40, 30, 25)


class WorkflowEnv(CorridorEnv):
    def __init__(self, config, previous=None):
        super().__init__(config)
        self.init_workflow(previous)

    def init_workflow(self, previous=None):
        self.workflow = {
            "fleet": {
                v["uav_id"]: {
                    "maintenance": bool((previous or {}).get("fleet", {}).get(v["uav_id"], {}).get("maintenance"))
                } for v in self.vehicles
            },
            "orders": {},
            "incidents": [],
            "plan_counter": 0,
        }

    def _dispatch(self):
        # The operations worker commits routes with the shift lock held.
        return

    @staticmethod
    def parked(v):
        return v["node"] == v["home"] and not (v["edge"] or v["target"] or v["service"] or v["cargo"])

    def idle(self):
        return all(self.parked(v) for v in self.vehicles)

    def add_order_details(self, order_id, details):
        self.workflow["orders"][order_id] = dict(
            details, intake_priority=details["priority"], phase="queued", reason=None, plan=None, receipt=None,
            history=[{"time_s": self.time, "phase": "accepted"},
                     {"time_s": self.time, "phase": "checked"}],
        )

    def _stage(self, record, phase, reason=None, *, at=None):
        if record["phase"] != phase or record["reason"] != reason:
            record.update(phase=phase, reason=reason)
            record["history"].append({"time_s": self.time if at is None else at, "phase": phase, "reason": reason})

    def active_incidents(self, kind=None, uav=None):
        return [i for i in self.workflow["incidents"] if i["resolved_at"] is None
                and (kind is None or i["kind"] == kind)
                and (uav is None or i["uav_id"] == uav)]

    def _distance(self, route):
        return sum(self.distance(a, b) for a, b in route["edges"])

    def _alternative(self, order, v, route):
        # Try at most one alternate on the same campus graph per proposal.
        horizontal = [edge for edge in route["edges"]
                      if abs(self.nodes[edge[0]][2] - self.nodes[edge[1]][2]) < 1e-7]
        if not horizontal:
            return None
        edge = tuple(sorted(horizontal[len(horizontal) // 2]))
        old_cache = self.route_cache
        self.route_cache = {}
        self.closed.add(edge)
        try:
            other = self._forecast_trip(order, v)
        finally:
            self.closed.remove(edge)
            self.route_cache = old_cache
        if other:
            return {
                "avoid_edge": list(edge),
                "edges": other["edges"],
                "eta_s": other["deliveries"][order["order_id"]],
            }
        return None

    def _proposal(self, order, v, route, alternate):
        self.workflow["plan_counter"] += 1
        return {
            "id": self.workflow["plan_counter"],
            "uav_id": v["uav_id"],
            "pickup_node": self._pickup_node(order),
            "edges": route["edges"],
            "estimated_wh": round(route["energy_wh"], 3),
            "distance_m": round(self._distance(route), 1),
            "eta_s": route["deliveries"].get(order["order_id"]),
            "return_s": route["finish"],
            "alternate": alternate,
        }

    def pending_orders(self):
        return (o for o in self.orders if o["state"] == "pending"
                and self.workflow["orders"][o["order_id"]]["phase"] in ("queued", "approval"))

    def _select_batch(self, order, v, route, remaining):
        return [order], route

    def dispatch_pending(self):
        """Reserve each approved itinerary before evaluating the next order."""
        flows = self.workflow["orders"]
        ranked = sorted(self.pending_orders(), key=lambda o: (
            PRIORITY_RANK[flows[o["order_id"]]["priority"]],
            o["deadline_s"], o["release_time_s"],
        ))
        dispatched = []
        claimed = set()
        for index, order in enumerate(ranked):
            if order["order_id"] in claimed:
                continue
            record = flows[order["order_id"]]
            if order["deadline_s"] <= self.time:
                record["plan"] = None
                self._stage(record, "expired", "Hết hạn trước khi được điều phối.")
                self._event("order_expired", "Đơn quá hạn trước khi có chuyến khả thi",
                            order_id=order["order_id"], severity="warning")
                continue
            ready = [v for v in self.vehicles if order["mass_kg"] <= v["capacity_kg"] and self.can_launch(v)]
            candidates = []
            for v in ready:
                route = self._forecast_trip(order, v)
                if route:
                    candidates.append((v, route))
            if not candidates:
                record["plan"] = None
                reason = self._queue_reason(order, ready)
                if reason != record["reason"]:
                    self._event("order_waiting", reason, order_id=order["order_id"], severity="info")
                self._stage(record, "queued", reason)
                continue
            v, route = min(candidates, key=lambda item: (
                item[1]["deliveries"][order["order_id"]],
                item[1]["energy_wh"], self._distance(item[1]), item[0]["uav_id"],
            ))
            remaining = [o for o in ranked[index + 1:] if o["order_id"] not in claimed and o["deadline_s"] > self.time]
            batch, batch_route = self._select_batch(order, v, route, remaining)
            self._commit_dispatch(batch, flows, v, batch_route)
            for item in batch:
                claimed.add(item["order_id"])
                dispatched.append(item["order_id"])
        return dispatched

    def _order(self, order_id):
        order = next((o for o in self.orders if o["order_id"] == order_id), None)
        if order is None:
            raise ValueError("Không tìm thấy đơn trong ca.")
        return order, self.workflow["orders"][order_id]

    def _vehicle(self, uav_id):
        vehicle = next((v for v in self.vehicles if v["uav_id"] == uav_id), None)
        if vehicle is None:
            raise ValueError("Không tìm thấy UAV.")
        return vehicle

    def set_maintenance(self, uav_id, enabled):
        vehicle = self._vehicle(uav_id)
        if not self.parked(vehicle):
            raise ValueError("Chờ UAV quay về bãi trước khi đổi trạng thái bảo trì.")
        self.workflow["fleet"][uav_id]["maintenance"] = enabled
        self._event("fleet_maintenance", "Bắt đầu bảo trì" if enabled else "Đã kết thúc bảo trì",
                    uav_id=uav_id, severity="info")

    def set_priority(self, order_id, priority):
        order, flow = self._order(order_id)
        if order["state"] != "pending" or flow["phase"] not in ("queued", "approval"):
            raise ValueError("Chỉ đổi ưu tiên trước khi UAV nhận nhiệm vụ.")
        if priority not in PRIORITY_RANK:
            raise ValueError("Ưu tiên không hợp lệ.")
        flow["priority"] = priority
        self._event("priority_changed", f"{order_id} · Đổi mức ưu tiên", order_id=order_id, severity="info")

    def cancel(self, order_id):
        order, flow = self._order(order_id)
        if order["state"] != "pending" or flow["phase"] not in ("queued", "approval"):
            raise ValueError("Chỉ hủy đơn chưa điều phối.")
        flow["plan"] = None
        self._stage(flow, "canceled")
        self._event("order_canceled", f"{order_id} · Đã hủy", order_id=order_id, severity="info")

    def record_deliveries(self):
        for order in self.orders:
            ident = order["order_id"]
            flow = self.workflow["orders"][ident]
            if order["state"] == "delivered" and flow["phase"] in ("in_flight", "receipt"):
                flow["receipt"] = {"outcome": "accepted", "condition": "intact",
                                   "time_s": self.time, "arrival_s": order["delivered_at"],
                                   "source": "simulation"}
                self._stage(flow, "confirmed")
                self._event("receipt_recorded", "Ghi biên nhận tự động tại bãi giao",
                            order_id=ident, uav_id=order["assigned_uav"], severity="info")

    def finish_unserved(self, phase, reason):
        for record in self.workflow["orders"].values():
            if record["phase"] in ("queued", "approval"):
                record["plan"] = None
                self._stage(record, phase, reason)

    def has_pending_receipt(self):
        return any(record["phase"] == "receipt" for record in self.workflow["orders"].values())

    def inject(self, kind, uav_id=None, edge=None):
        if kind not in ("weather", "offline", "battery", "obstacle"):
            raise ValueError("Loại sự cố không hợp lệ.")
        if kind in ("offline", "battery"):
            v = self._vehicle(uav_id)
            if kind == "battery" and not self.parked(v):
                raise ValueError("Thử tình huống pin thấp tại bãi để kiểm tra chặn cất cánh.")
        if kind == "obstacle":
            if (not edge or edge[0] not in self.adj or edge[1] not in self.adj[edge[0]]
                    or tuple(sorted(edge)) in self.closed):
                raise ValueError("Chọn một đoạn hành lang đang mở trên tuyến.")
        if self.active_incidents(kind, uav_id) and kind != "obstacle":
            raise ValueError("Sự cố này đang mở.")
        incident = {
            "id": len(self.workflow["incidents"]) + 1, "kind": kind, "uav_id": uav_id,
            "edge": edge if kind == "obstacle" else None, "time_s": self.time,
            "resolved_at": None, "hold": kind == "weather" or (kind == "offline" and not self.idle()),
        }
        self.workflow["incidents"].append(incident)
        if kind == "battery":
            v["energy_wh"] = min(v["energy_wh"], v["reserve_wh"])
            self.states[-len(self.vehicles) + self.vehicles.index(v)]["energy_wh"] = v["energy_wh"]
        if kind == "obstacle":
            self._change_corridor("close_edge", edge)
            blocked = any(v["target"] and v["uav_id"] not in self.reservations for v in self.vehicles)
            incident["hold"] = blocked
            self._event("route_review", "Tạm dừng để kiểm tra tuyến" if blocked else "Đã cập nhật đặt chỗ theo hành lang đang mở",
                        severity="warning")
        self._event("incident_opened", f"Sự cố mô phỏng · {kind}", uav_id=uav_id,
                    severity="warning", payload={"incident_id": incident["id"]})
        return incident["hold"]

    def resolve(self, incident_id):
        incident = next((i for i in self.active_incidents() if i["id"] == incident_id), None)
        if not incident:
            raise ValueError("Sự cố đã đóng hoặc không tồn tại.")
        if incident["kind"] == "obstacle":
            self._change_corridor("open_edge", incident["edge"])
        incident["resolved_at"] = self.time
        self._event("incident_resolved", f"Đã xử lý sự cố #{incident_id}", severity="info")

    def has_hold(self):
        return any(i["hold"] for i in self.active_incidents())

    def _change_corridor(self, kind, edge):
        started = perf_counter()
        self.add_event({"type": kind, "edge": edge})
        self._refresh_reservations()
        self._update_active_routes()
        self.replan_latencies[-1] = (perf_counter() - started) * 1000

    def _update_active_routes(self):
        for v in self.vehicles:
            route = self.reservations.get(v["uav_id"])
            for order in v["cargo"]:
                flow = self.workflow["orders"][order["order_id"]]
                if route and flow["plan"]["edges"] != route["edges"]:
                    flow["plan"] = self._proposal(order, v, route, None)
                    self._event("mission_replanned", f"{order['order_id']} · Đã lập lại tuyến",
                                order_id=order["order_id"], uav_id=v["uav_id"], severity="info")

    def step(self, proposed):
        result = super().step(proposed)
        self.record_deliveries()
        for order in self.orders:
            flow = self.workflow["orders"][order["order_id"]]
            if flow["phase"] in ("to_pickup", "pickup", "in_flight") and self.status in ("failed", "truncated"):
                self._stage(flow, "failed", self.failure_reason or "Ca kết thúc trước khi giao.")
        if self.status in ("failed", "truncated"):
            self.finish_unserved("failed", "Ca kết thúc trước khi được điều phối.")
            if self.status == "failed":
                self._event("flight_failure", self.failure_reason, severity="error")
        return result

    def snapshot(self):
        result = super().snapshot()
        result["workflow"] = deepcopy(self.workflow)
        return result

    def business_metrics(self):
        outcomes = self.workflow["orders"]
        confirmed = [o for o in self.orders if outcomes[o["order_id"]]["phase"] == "confirmed"]
        onboard = sum(float(v["load_kg"] > 0) for v in self.states)
        return {
            "received": len(self.orders), "confirmed": len(confirmed),
            "awaiting_confirmation": sum(o["phase"] == "receipt" for o in outcomes.values()),
            "failed": sum(o["phase"] in ("failed", "expired") for o in outcomes.values()),
            "canceled": sum(o["phase"] == "canceled" for o in outcomes.values()),
            "on_time": sum(o["delivered_at"] <= o["deadline_s"] for o in confirmed),
            "avg_delivery_s": (sum(o["delivered_at"] - o["release_time_s"] for o in confirmed) / len(confirmed)
                               if confirmed else None),
            "loaded_uav_rate": onboard / max(1, len(self.states)),
        }

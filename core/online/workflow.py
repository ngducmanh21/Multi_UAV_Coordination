"""Operational Campus workflow on top of the existing corridor simulator."""

from copy import deepcopy

from .environment import CorridorEnv
from .reservations import itinerary

WORKFLOW_VERSION = 1
PRIORITY_RANK = {"urgent": 0, "important": 1, "normal": 2}
MAX_DIM_CM = (40, 30, 25)


class WorkflowEnv(CorridorEnv):
    def __init__(self, config, previous=None):
        super().__init__(config)
        self.init_workflow(previous)

    def init_workflow(self, previous=None):
        self.workflow = {
            "version": WORKFLOW_VERSION,
            "stock": {
                v["home"]: deepcopy((previous or {}).get("stock", {}).get(v["home"], {}))
                for v in self.vehicles
            },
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
        # A draft never loads cargo. Only approval calls load_trip().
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

    def _stage(self, record, phase, reason=None):
        if record["phase"] != phase or record["reason"] != reason:
            record.update(phase=phase, reason=reason)
            record["history"].append({"time_s": self.time, "phase": phase, "reason": reason})

    def active_incidents(self, kind=None, uav=None):
        return [i for i in self.workflow["incidents"] if i["resolved_at"] is None
                and (kind is None or i["kind"] == kind)
                and (uav is None or i["uav_id"] == uav)]

    def can_launch(self, v):
        uav = v["uav_id"]
        return (self.parked(v) and not self.workflow["fleet"][uav]["maintenance"]
                and not self.has_hold()
                and not self.active_incidents("offline", uav)
                and not self.active_incidents("battery", uav))

    def _quantity(self, home, sku):
        return self.workflow["stock"].get(home, {}).get(sku, {}).get("quantity", 0)

    def _forecast_trip(self, order, v):
        route = itinerary(self, v, [order], self._reservation_paths(v))
        if route and route["finish"] <= self.config["horizon_s"]:
            return route
        return None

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
            "pickup_node": v["home"],
            "edges": route["edges"],
            "estimated_wh": round(route["energy_wh"], 3),
            "distance_m": round(self._distance(route), 1),
            "eta_s": route["deliveries"].get(order["order_id"]),
            "return_s": route["finish"],
            "alternate": alternate,
        }

    def plan_pending(self):
        """Build drafts by priority, deadline and ETA; hold at most one per UAV."""
        flows = self.workflow["orders"]
        pending = (o for o in self.orders if o["state"] == "pending"
                   and flows[o["order_id"]]["phase"] not in ("canceled", "expired"))
        ranked = sorted(pending, key=lambda o: (
            PRIORITY_RANK[flows[o["order_id"]]["priority"]],
            o["deadline_s"], o["release_time_s"],
        ))
        used = set()
        held = {}
        # Drafts stay tentative until the physical reservation is committed.
        for order in ranked:
            record = flows[order["order_id"]]
            if order["deadline_s"] <= self.time:
                record["plan"] = None
                self._stage(record, "expired", "Hết hạn trước khi xuất kho.")
                continue
            eligible = [v for v in self.vehicles
                        if record["pickup_node"] in (None, v["home"])
                        and order["mass_kg"] <= v["capacity_kg"]]
            sku, qty = record["sku"], record["quantity"]
            stocked = [v for v in eligible
                       if self._quantity(v["home"], sku) - held.get((v["home"], sku), 0) >= qty]
            ready = [v for v in stocked if v["uav_id"] not in used and self.can_launch(v)]
            candidates = []
            for v in ready:
                route = self._forecast_trip(order, v)
                if route:
                    candidates.append((v, route))
            if not candidates:
                record["plan"] = None
                reason = ("Thiếu tồn kho tại điểm lấy hàng." if not stocked
                          else "Chờ UAV sẵn sàng hoặc xử lý sự cố." if not ready
                          else "Chưa có tuyến đáp ứng pin, hành lang và hạn giao.")
                self._stage(record, "queued", reason)
                continue
            v, route = min(candidates, key=lambda item: (
                item[1]["deliveries"][order["order_id"]],
                item[1]["energy_wh"], self._distance(item[1]), item[0]["uav_id"],
            ))
            existing = record["plan"]
            if (not existing or existing["uav_id"] != v["uav_id"]
                    or existing["edges"] != route["edges"]):
                record["plan"] = self._proposal(order, v, route, self._alternative(order, v, route))
                self._event("mission_proposed", f"{order['order_id']} · Đề xuất {v['uav_id']}",
                            order_id=order["order_id"], uav_id=v["uav_id"], severity="info")
            else:
                alternate = existing["alternate"]
                if existing["return_s"] != route["finish"] or (
                    alternate and any(tuple(sorted(edge)) in self.closed for edge in alternate["edges"])
                ):
                    existing["alternate"] = self._alternative(order, v, route)
                existing.update(estimated_wh=round(route["energy_wh"], 3),
                                eta_s=route["deliveries"][order["order_id"]], return_s=route["finish"])
            self._stage(record, "approval")
            used.add(v["uav_id"])
            key = (v["home"], sku)
            held[key] = held.get(key, 0) + qty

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

    def approve(self, order_id, plan_id):
        order, flow = self._order(order_id)
        draft = flow["plan"]
        if flow["phase"] != "approval" or not draft or draft["id"] != plan_id:
            raise ValueError("Kế hoạch đã thay đổi. Mở lại đơn để xem đề xuất hiện tại.")
        v = self._vehicle(draft["uav_id"])
        if not self.can_launch(v):
            raise ValueError("UAV hoặc điều kiện khai thác chưa sẵn sàng.")
        stock = self.workflow["stock"][v["home"]].get(flow["sku"])
        if not stock or stock["quantity"] < flow["quantity"]:
            raise ValueError("Tồn kho không đủ.")
        route = self._forecast_trip(order, v)
        if not route or route["edges"] != draft["edges"]:
            raise ValueError("Đường bay đã thay đổi hoặc không còn khả thi. Chọn Lập lại kế hoạch.")
        stock["quantity"] -= flow["quantity"]
        draft.update(eta_s=route["deliveries"][order_id], estimated_wh=round(route["energy_wh"], 3),
                     return_s=route["finish"], alternate=self._alternative(order, v, route))
        self._stage(flow, "approved")
        self.load_trip(v, [order], route)
        self._stage(flow, "in_flight")
        self._event("mission_approved", f"{order_id} · Đã duyệt, đã xuất kho",
                    order_id=order_id, uav_id=v["uav_id"], severity="info")

    def adjust_stock(self, home, sku, name, amount):
        if home not in self.workflow["stock"]:
            raise ValueError("Không tìm thấy kho xuất phát.")
        stock = self.workflow["stock"][home]
        entry = stock.get(sku, {"name": name, "quantity": 0})
        if not entry["name"] or not 0 <= entry["quantity"] + amount <= 100000:
            raise ValueError("Tên hàng hoặc số lượng tồn không hợp lệ.")
        entry["quantity"] += amount
        stock[sku] = entry
        self._event("stock_adjusted", f"{sku} · Điều chỉnh tồn {amount:+d}",
                    severity="info", payload={"warehouse": home, "quantity": amount})
        self.plan_pending()

    def set_maintenance(self, uav_id, enabled):
        vehicle = self._vehicle(uav_id)
        if not self.parked(vehicle):
            raise ValueError("Chờ UAV quay về bãi trước khi đổi trạng thái bảo trì.")
        self.workflow["fleet"][uav_id]["maintenance"] = enabled
        self._event("fleet_maintenance", "Bắt đầu bảo trì" if enabled else "Đã kết thúc bảo trì",
                    uav_id=uav_id, severity="info")
        self.plan_pending()

    def set_priority(self, order_id, priority):
        order, flow = self._order(order_id)
        if order["state"] != "pending" or flow["phase"] not in ("queued", "approval"):
            raise ValueError("Chỉ đổi ưu tiên trước khi duyệt.")
        if priority not in PRIORITY_RANK:
            raise ValueError("Ưu tiên không hợp lệ.")
        flow["priority"] = priority
        self._event("priority_changed", f"{order_id} · Đổi mức ưu tiên", order_id=order_id, severity="info")
        self.plan_pending()

    def cancel(self, order_id):
        order, flow = self._order(order_id)
        if order["state"] != "pending" or flow["phase"] not in ("queued", "approval"):
            raise ValueError("Chỉ hủy đơn chưa xuất kho.")
        flow["plan"] = None
        self._stage(flow, "canceled")
        self._event("order_canceled", f"{order_id} · Đã hủy", order_id=order_id, severity="info")
        self.plan_pending()

    def confirm_receipt(self, order_id, outcome, condition):
        order, flow = self._order(order_id)
        if flow["phase"] != "receipt" or order["state"] != "delivered":
            raise ValueError("Chỉ xác nhận sau khi UAV đặt kiện tại bãi giao.")
        flow["receipt"] = {"outcome": outcome, "condition": condition, "time_s": self.time,
                           "arrival_s": order["delivered_at"]}
        self._stage(flow, "confirmed" if outcome == "accepted" else "failed")
        self._event("receipt_recorded", f"{order_id} · " + ("Đã nhận hàng" if outcome == "accepted" else "Giao nhận thất bại"),
                    order_id=order_id, uav_id=order["assigned_uav"],
                    severity="info" if outcome == "accepted" else "warning")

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
            self.add_event({"type": "close_edge", "edge": edge})
            self._refresh_reservations()
            blocked = any(v["target"] and v["uav_id"] not in self.reservations for v in self.vehicles)
            incident["hold"] = blocked
            self._event("route_review", "Tạm dừng để kiểm tra tuyến" if blocked else "Đã cập nhật đặt chỗ theo hành lang đang mở",
                        severity="warning")
            self._update_active_routes()
        self._event("incident_opened", f"Sự cố mô phỏng · {kind}", uav_id=uav_id,
                    severity="warning", payload={"incident_id": incident["id"]})
        self.plan_pending()
        return incident["hold"]

    def resolve(self, incident_id):
        incident = next((i for i in self.active_incidents() if i["id"] == incident_id), None)
        if not incident:
            raise ValueError("Sự cố đã đóng hoặc không tồn tại.")
        if incident["kind"] == "obstacle":
            self.add_event({"type": "open_edge", "edge": incident["edge"]})
            self._refresh_reservations()
            self._update_active_routes()
        if incident["kind"] == "battery":
            v = self._vehicle(incident["uav_id"])
            if not self.parked(v):
                raise ValueError("Chỉ thay pin khi UAV ở bãi.")
            v["energy_wh"] = v["battery_wh"]
            self.states[-len(self.vehicles) + self.vehicles.index(v)]["energy_wh"] = v["energy_wh"]
        incident["resolved_at"] = self.time
        self._event("incident_resolved", f"Đã xử lý sự cố #{incident_id}", severity="info")
        self.plan_pending()

    def has_hold(self):
        return any(i["hold"] for i in self.active_incidents())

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
        before = {v["uav_id"] for v in self.vehicles if self.parked(v)}
        result = super().step(proposed)
        for order in self.orders:
            flow = self.workflow["orders"][order["order_id"]]
            if order["state"] == "delivered" and flow["phase"] == "in_flight":
                self._stage(flow, "receipt")
                self._event("handoff_ready", f"{order['order_id']} · Chờ xác nhận giao",
                            order_id=order["order_id"], severity="info")
            elif flow["phase"] == "in_flight" and self.status in ("failed", "truncated"):
                self._stage(flow, "failed", self.failure_reason or "Ca kết thúc trước khi giao.")
        if self.status not in ("failed", "truncated", "stopped"):
            returned = any(self.parked(v) and v["uav_id"] not in before for v in self.vehicles)
            expired = any(o["deadline_s"] <= self.time and
                          self.workflow["orders"][o["order_id"]]["phase"] in ("queued", "approval")
                          for o in self.orders)
            if returned or expired:
                self.plan_pending()
        elif self.status in ("failed", "truncated"):
            self.finish_unserved("failed", "Ca kết thúc trước khi xuất kho.")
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

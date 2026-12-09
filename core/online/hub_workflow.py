"""Dispatch simulated lockers with physical pickup and charging at a shared hub."""

import math

from .dispatch import route_cost
from .monitoring import monitor_snapshot, observe_conflicts
from .reservations import itinerary
from .workflow import WorkflowEnv

HUB_WORKFLOW_VERSION = 2


class HubWorkflowEnv(WorkflowEnv):
    def init_workflow(self, previous=None):
        super().init_workflow(previous)
        self.workflow.update(version=HUB_WORKFLOW_VERSION, mode="single_hub")

    def can_launch(self, v):
        # A returning UAV can be redirected after its committed edge finishes.
        ident = v["uav_id"]
        return (v["target"] in (None, v["home"]) and not v["service"] and not v["cargo"]
                and not v.get("collection") and not self.has_hold()
                and not self.workflow["fleet"][ident]["maintenance"]
                and not self.active_incidents("offline", ident)
                and not self.active_incidents("battery", ident))

    def _pickup_node(self, order):
        return self.workflow["orders"][order["order_id"]]["pickup_node"]

    def _forecast_trip(self, order, v, *, reserve=True):
        return itinerary(self, v, [order], self._reservation_paths(v) if reserve else [], start=v["node"],
                         pickup=False, collection=self._pickup_node(order))

    def _collection(self, v):
        return self._order(v["collection"])[0] if v.get("collection") else None

    def _plan_active(self, v):
        order = self._collection(v)
        if order is None:
            return super()._plan_active(v)
        return itinerary(self, v, [order], self._reservation_paths(v), start=v["node"],
                         pickup=False, deadlines=False, collection=self._pickup_node(order))

    def collection_cost(self, v, order, start, pickup, *, deadline=False):
        """Lower-cost feasibility check for intake and each movement mask."""
        speed = v["speed_mps"] * v["slow"]
        distance, ticks = self.route_timing(start, pickup, speed)
        if not math.isfinite(distance) or order["mass_kg"] > v["capacity_kg"]:
            return math.inf
        _, delivery_ticks = self.route_timing(pickup, order["goal"], speed)
        if deadline and self.time + ticks + delivery_ticks + 4 > order["deadline_s"]:
            return math.inf
        remaining = dict(v, energy_wh=v["energy_wh"] - (
            (20 + 0.2 * speed**2) * ticks + 40
        ) / 3600)
        return distance + route_cost(self, remaining, [order], pickup, False)

    def _remaining_route_cost(self, v, start):
        order = self._collection(v)
        if order is None:
            return super()._remaining_route_cost(v, start)
        return self.collection_cost(v, order, start, self._pickup_node(order))

    def _queue_reason(self, order, ready):
        if self.has_hold():
            return "Ca đang giữ vì sự cố mô phỏng."
        if not ready:
            return "Chờ UAV rảnh, đủ điều kiện bảo trì và kết nối."
        if not any(math.isfinite(self.collection_cost(v, order, v["node"], self._pickup_node(order),
                                                       deadline=True)) for v in ready):
            return "Chờ pin hoặc tuyến đáp ứng hạn giao và đường về hub."
        if any(self._forecast_trip(order, v, reserve=False) for v in ready):
            return "Chờ đặt chỗ hành lang hoặc bãi lấy, bãi giao."
        return "Chưa có lịch bay đáp ứng pin dự trữ, hạn giao và hành lang đang mở."

    def _commit_dispatch(self, order, flow, v, route):
        order_id = order["order_id"]
        pickup = self._pickup_node(order)
        flow["plan"] = self._proposal(order, v, route, self._alternative(order, v, route))
        self.reservations[v["uav_id"]] = route
        self._version("locker_dispatch")
        v.update(collection=order_id, collection_version=self.plan_version, target=pickup, charging=False)
        self._stage(flow, "to_pickup")
        if v["edge"] is None and v["node"] == pickup:
            v.update(state="pickup", service=2)
            self._stage(flow, "pickup")
        for trip in reversed(self.trips):
            if trip["uav_id"] == v["uav_id"] and trip["end_time_s"] is None:
                trip["order_ids"].append(order_id)
                break
        else:
            self.trips.append(dict(trip_id=f"trip-{len(self.trips)}", uav_id=v["uav_id"],
                                   start_time_s=self.time, end_time_s=None, order_ids=[order_id]))
        self._event("mission_dispatched", "Tự điều phối và đặt chỗ tuyến bay",
                    order_id=order_id, uav_id=v["uav_id"], severity="info",
                    payload=dict(priority=flow["priority"], pickup_node=pickup, goal=order["goal"],
                                 eta_s=flow["plan"]["eta_s"], energy_wh=flow["plan"]["estimated_wh"]))

    def _flight_state(self, v):
        return "flying" if v.get("collection") else super()._flight_state(v)

    def _arrive(self, v):
        if not v.get("collection"):
            super()._arrive(v)
            return
        v.update(state="pickup", service=2)
        record = self.workflow["orders"][v["collection"]]
        self._stage(record, "pickup", at=self.time + 1)

    def _finish_service(self, v):
        if v["state"] == "pickup" and v.get("collection"):
            order, flow = self._order(v.pop("collection"))
            order.update(state="onboard", assigned_uav=v["uav_id"])
            self.assignments.append(dict(order_id=order["order_id"], uav_id=v["uav_id"],
                                         pickup_node=v["node"], time_s=self.time + 1,
                                         plan_version=v.pop("collection_version")))
            v["cargo"] = [order]
            self._stage(flow, "in_flight", at=self.time + 1)
            self._event("orders_loaded", f"{order['order_id']} · Đã lấy kiện tại điểm hẹn",
                        uav_id=v["uav_id"], order_id=order["order_id"], time_s=self.time + 1)
        super()._finish_service(v)

    def _update_active_routes(self):
        super()._update_active_routes()
        for v in self.vehicles:
            order = self._collection(v)
            route = self.reservations.get(v["uav_id"])
            if order and route:
                flow = self.workflow["orders"][order["order_id"]]
                if route["edges"] != flow["plan"]["edges"]:
                    flow["plan"] = self._proposal(order, v, route, None)
                    self._event("mission_replanned", f"{order['order_id']} · Đã lập lại tuyến lấy kiện",
                                uav_id=v["uav_id"], order_id=order["order_id"], severity="info")

    def can_charge(self, v):
        ident = v["uav_id"]
        return (self.parked(v) and v["energy_wh"] + 1e-8 < v["battery_wh"]
                and not self.workflow["fleet"][ident]["maintenance"]
                and not self.active_incidents("battery", ident))

    def needs_charge(self):
        return any(self.can_charge(v) for v in self.vehicles)

    def snapshot(self):
        state = super().snapshot()
        state["monitor"] = monitor_snapshot(self)
        return state

    def step(self, proposed):
        release = sum(o["state"] == "delivered" for o in self.orders)
        parked = {v["uav_id"] for v in self.vehicles if self.parked(v)}
        had_charging = self.needs_charge()
        rate = self.config["campus"]["operations_hub"]["charge_wh_per_s"]
        for v in self.vehicles:
            was_charging = v.get("charging", False)
            v["charging"] = self.can_charge(v)
            if v["charging"]:
                v["energy_wh"] = min(v["battery_wh"], v["energy_wh"] + rate)
                if not was_charging:
                    self._event("charge_started", "Đang sạc tại hub", uav_id=v["uav_id"])
                if v["energy_wh"] == v["battery_wh"]:
                    v["charging"] = False
                    self._event("charge_complete", "Đã sạc đầy tại hub", uav_id=v["uav_id"],
                                time_s=self.time + 1)
        result = super().step(proposed)
        observe_conflicts(self, result[-1], {v["uav_id"] for v in self.vehicles} - parked)
        pending = list(self.pending_orders())
        if pending and self.status not in ("failed", "truncated", "stopped", "completed") and (
            sum(o["state"] == "delivered" for o in self.orders) != release
            or any(self.parked(v) and v["uav_id"] not in parked for v in self.vehicles)
            or self.time % 15 == 0 or had_charging and not self.needs_charge()
            or any(order["deadline_s"] <= self.time for order in pending)
        ):
            self.dispatch_pending()
        return result

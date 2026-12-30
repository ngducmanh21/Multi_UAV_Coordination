"""Dispatch simulated lockers with physical pickup and charging at a shared hub."""

import math

from .battery_stations import (
    battery_stations_summary,
    complete_swap,
    init_battery_stations,
    maybe_start_field_swap,
    tick_hub_swaps,
    tick_station_chargers,
)
from .dispatch import route_cost
from .monitoring import monitor_snapshot, observe_conflicts
from .pdptw import (
    can_accept_dynamic_insertion,
    evaluate_stops_preliminary,
    pdptw_config,
    pdptw_power_w,
    run_rolling_horizon,
    service_time,
)
from .reservations import itinerary, itinerary_stops
from .workflow import WorkflowEnv

HUB_WORKFLOW_VERSION = 2


class HubWorkflowEnv(WorkflowEnv):
    def init_workflow(self, previous=None):
        super().init_workflow(previous)
        self.workflow.update(
            version=HUB_WORKFLOW_VERSION,
            mode="single_hub",
            dpdptw={"energy_feedback_reroutes": 0, "speed_adjustments": 0, "rolling_cycles": 0},
            battery_stations=init_battery_stations(self, previous),
        )

    def _sync_vehicle_fields(self, v):
        stops = v.get("route_stops") or []
        pending_pickups = [st["order_id"] for st in stops if st["kind"] == "pickup"]
        if pending_pickups:
            v["collection_batch"] = pending_pickups
            v["collection"] = pending_pickups[0]
            v["collection_version"] = v.get("collection_version") or self.plan_version
        else:
            v.pop("collection", None)
            v.pop("collection_batch", None)
            v.pop("collection_version", None)
        if stops:
            v["target"] = stops[0]["node"]
        elif v["cargo"]:
            v["target"] = v["cargo"][0]["goal"]
        elif v["node"] != v["home"] or v["edge"]:
            v["target"] = v["home"]
        else:
            v["target"] = None

    def _step_power(self, v, moving, dz=0.0):
        if v.get("swapping"):
            return 0.0
        cfg = pdptw_config(self)
        if not cfg.get("enabled") and not cfg.get("force_3d_energy"):
            return self.power(v, moving)
        load = sum(o["mass_kg"] for o in v["cargo"])
        if moving and v["edge"]:
            end = self.nodes[v["edge"]["to"]]
            rem = max(1e-8, v["edge"]["remaining"])
            fraction = min(1.0, 1.0 / rem)
            horiz = math.hypot(end[0] - v["position"][0], end[1] - v["position"][1]) * fraction
            return pdptw_power_w(cfg, load, horiz, dz)
        return pdptw_power_w(cfg, load, 0.0, 0.0)

    def can_launch(self, v):
        if pdptw_config(self).get("enabled"):
            return can_accept_dynamic_insertion(self, v)
        # A returning UAV can be redirected after its committed edge finishes.
        ident = v["uav_id"]
        return (v["target"] in (None, v["home"]) and not v["service"] and not v["cargo"]
                and not v.get("swapping")
                and not self._collection_ids(v) and not self.has_hold()
                and not self.workflow["fleet"][ident]["maintenance"]
                and not self.active_incidents("offline", ident)
                and not self.active_incidents("battery", ident))

    def _pickup_node(self, order):
        return self.workflow["orders"][order["order_id"]]["pickup_node"]

    def _forecast_trip(self, orders, v, *, reserve=True):
        batch = orders if isinstance(orders, list) else [orders]
        if pdptw_config(self).get("enabled"):
            stops = []
            for o in batch:
                stops.append({"kind": "pickup", "order_id": o["order_id"], "node": self._pickup_node(o)})
            for o in batch:
                stops.append({"kind": "delivery", "order_id": o["order_id"], "node": o["goal"]})
            orders_by_id = {o["order_id"]: o for o in self.orders}
            for o in batch:
                orders_by_id.setdefault(o["order_id"], o)
            plan, _ = itinerary_stops(
                self,
                v,
                stops,
                self._reservation_paths(v) if reserve else [],
                orders_by_id,
                deadlines=True,
            )
            return plan
        return itinerary(self, v, batch, self._reservation_paths(v) if reserve else [], start=v["node"],
                         pickup=False, collection=self._pickup_node(batch[0]))

    def _collection_ids(self, v):
        if v.get("route_stops"):
            return [st["order_id"] for st in v["route_stops"] if st["kind"] == "pickup"]
        if v.get("collection_batch"):
            return list(v["collection_batch"])
        return [v["collection"]] if v.get("collection") else []

    def _collection_orders(self, v):
        return [self._order(ident)[0] for ident in self._collection_ids(v)]

    def _collection(self, v):
        orders = self._collection_orders(v)
        return orders[0] if orders else None

    def _plan_active(self, v):
        if pdptw_config(self).get("enabled") and v.get("route_stops"):
            orders_by_id = {o["order_id"]: o for o in self.orders}
            plan, _ = itinerary_stops(
                self, v, list(v["route_stops"]), self._reservation_paths(v), orders_by_id, deadlines=False
            )
            return plan
        orders = self._collection_orders(v)
        if not orders:
            return super()._plan_active(v)
        return itinerary(self, v, orders, self._reservation_paths(v), start=v["node"],
                         pickup=False, deadlines=False, collection=self._pickup_node(orders[0]))

    def collection_cost(self, v, orders, start, pickup, *, deadline=False):
        """Lower-cost feasibility check for intake and each movement mask."""
        batch = orders if isinstance(orders, list) else [orders]
        if pdptw_config(self).get("enabled"):
            stops = (
                [{"kind": "pickup", "order_id": o["order_id"], "node": pickup} for o in batch]
                + [{"kind": "delivery", "order_id": o["order_id"], "node": o["goal"]} for o in batch]
            )
            orders_by_id = {o["order_id"]: o for o in self.orders}
            for o in batch:
                orders_by_id.setdefault(o["order_id"], o)
            res = evaluate_stops_preliminary(
                self,
                v,
                stops,
                orders_by_id,
                start,
                self.time,
                v["energy_wh"],
                sum(o["mass_kg"] for o in v["cargo"]),
                deadlines=deadline,
                include_wait_buffer=deadline,
            )
            return res[0] if res is not None else math.inf
        speed = v["speed_mps"] * v["slow"]
        distance, ticks = self.route_timing(start, pickup, speed)
        if not math.isfinite(distance) or sum(o["mass_kg"] for o in batch) > v["capacity_kg"] + 1e-9:
            return math.inf
        if deadline:
            elapsed = ticks + 2
            node = pickup
            for order in batch:
                _, delivery_ticks = self.route_timing(node, order["goal"], speed)
                elapsed += delivery_ticks + 2
                if self.time + elapsed > order["deadline_s"]:
                    return math.inf
                node = order["goal"]
        remaining = dict(v, energy_wh=v["energy_wh"] - (
            (20 + 0.2 * speed**2) * ticks + 40
        ) / 3600)
        return distance + route_cost(self, remaining, batch, pickup, False)

    def _remaining_route_cost(self, v, start):
        if pdptw_config(self).get("enabled") and v.get("route_stops"):
            orders_by_id = {o["order_id"]: o for o in self.orders}
            stops = list(v["route_stops"])
            onboard_ids = tuple(o["order_id"] for o in v["cargo"])
            res = evaluate_stops_preliminary(
                self,
                v,
                stops,
                orders_by_id,
                start,
                self.time,
                v["energy_wh"],
                sum(o["mass_kg"] for o in v["cargo"]),
                onboard_ids=onboard_ids,
                deadlines=False,
                include_wait_buffer=False,
            )
            return res[0] if res is not None else math.inf
        if pdptw_config(self).get("enabled") and not v.get("route_stops"):
            orders_by_id = {o["order_id"]: o for o in self.orders}
            stops = [{"kind": "delivery", "order_id": o["order_id"], "node": o["goal"]} for o in v["cargo"]]
            onboard_ids = tuple(o["order_id"] for o in v["cargo"])
            res = evaluate_stops_preliminary(
                self,
                v,
                stops,
                orders_by_id,
                start,
                self.time,
                v["energy_wh"],
                sum(o["mass_kg"] for o in v["cargo"]),
                onboard_ids=onboard_ids,
                deadlines=False,
                include_wait_buffer=False,
            )
            return res[0] if res is not None else math.inf
        orders = self._collection_orders(v)
        if not orders:
            return super()._remaining_route_cost(v, start)
        return self.collection_cost(v, orders, start, self._pickup_node(orders[0]))

    def _requeue_orphaned_pickups(self):
        active_pickups = {
            ident for v in self.vehicles for ident in self._collection_ids(v)
        }
        requeued = 0
        for order in self.orders:
            oid = order["order_id"]
            if order["state"] == "pending":
                flow = self.workflow["orders"][oid]
                if flow["phase"] in ("to_pickup", "pickup") and oid not in active_pickups:
                    flow["plan"] = None
                    self._stage(flow, "queued", "Chờ điều phối lại sau khi cập nhật lịch.")
                    for trip in self.trips:
                        if trip["end_time_s"] is None and oid in trip["order_ids"]:
                            trip["order_ids"].remove(oid)
                    requeued += 1
        return requeued

    def dispatch_pending(self):
        if pdptw_config(self).get("enabled"):
            self._requeue_orphaned_pickups()
            return run_rolling_horizon(self)
        return super().dispatch_pending()

    def _select_batch(self, order, v, route, remaining):
        """Bundle additional pending orders from the same pickup pad when capacity,
        energy, deadlines, and collision-free reservations all hold."""
        pickup = self._pickup_node(order)
        batch = [order]
        best_route = route
        load = order["mass_kg"]
        for extra in remaining:
            if len(batch) >= 3:
                break
            if self._pickup_node(extra) != pickup:
                continue
            if load + extra["mass_kg"] > v["capacity_kg"] + 1e-9:
                continue
            best_candidate = None
            for pos in range(len(batch) + 1):
                candidate = batch[:pos] + [extra] + batch[pos:]
                cand_route = self._forecast_trip(candidate, v, reserve=True)
                if cand_route is None:
                    continue
                score = (cand_route["finish"], cand_route["energy_wh"])
                if best_candidate is None or score < best_candidate[0]:
                    best_candidate = (score, candidate, cand_route)
            if best_candidate is not None:
                _, batch, best_route = best_candidate
                load += extra["mass_kg"]
        return batch, best_route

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

    def _is_rerouted(self, v, orders, route):
        pickup = self._pickup_node(orders[0])
        shortest = 0.0
        node = v["node"]
        for stop in [pickup] + list(dict.fromkeys(o["goal"] for o in orders)) + [v["home"]]:
            dist, _ = self.route(node, stop)
            if not math.isfinite(dist):
                return False
            shortest += dist
            node = stop
        return self._distance(route) > shortest + 1.0

    def _commit_dispatch(self, orders, flows, v, route):
        batch = orders if isinstance(orders, list) else [orders]
        order_ids = [o["order_id"] for o in batch]
        pickup = self._pickup_node(batch[0])
        rerouted = self._is_rerouted(v, batch, route)
        self.reservations[v["uav_id"]] = route
        self._version("locker_dispatch")
        v.update(collection=order_ids[0], collection_batch=order_ids,
                 collection_version=self.plan_version, target=pickup, charging=False)
        for trip in reversed(self.trips):
            if trip["uav_id"] == v["uav_id"] and trip["end_time_s"] is None:
                trip["order_ids"].extend(order_ids)
                break
        else:
            self.trips.append(dict(trip_id=f"trip-{len(self.trips)}", uav_id=v["uav_id"],
                                   start_time_s=self.time, end_time_s=None, order_ids=list(order_ids)))
        for idx, order in enumerate(batch):
            order_id = order["order_id"]
            flow = flows[order_id]
            alternate = self._alternative(order, v, route) if len(batch) == 1 else None
            flow["plan"] = self._proposal(order, v, route, alternate)
            self._stage(flow, "to_pickup")
            if v["edge"] is None and v["node"] == pickup:
                if idx == 0:
                    v.update(state="pickup", service=2)
                self._stage(flow, "pickup")
            note = (f"Gom {len(batch)} đơn cùng bãi lấy và đặt chỗ tuyến bay"
                    if len(batch) > 1 else "Tự điều phối và đặt chỗ tuyến bay")
            self._event("mission_dispatched", note,
                        order_id=order_id, uav_id=v["uav_id"], severity="info",
                        payload=dict(priority=flow["priority"], pickup_node=pickup, goal=order["goal"],
                                     eta_s=flow["plan"]["eta_s"], energy_wh=flow["plan"]["estimated_wh"],
                                     batch_size=len(batch), rerouted=rerouted))
            if rerouted:
                self._event("mission_replanned", f"{order_id} · Đổi tuyến tránh xung đột hành lang",
                            order_id=order_id, uav_id=v["uav_id"], severity="info")

    def _flight_state(self, v):
        return "flying" if self._collection_ids(v) and not v["cargo"] else super()._flight_state(v)

    def _arrive(self, v):
        stops = v.get("route_stops") or []
        if stops:
            svc = service_time(self)
            first = stops[0]
            if first["kind"] == "pickup":
                v.update(state="pickup", service=svc)
                for st in stops:
                    if st["kind"] == "pickup" and st["node"] == v["node"]:
                        self._stage(self.workflow["orders"][st["order_id"]], "pickup", at=self.time + 1)
                    else:
                        break
            else:
                v.update(state="delivery", service=svc)
            return
        ids = self._collection_ids(v)
        if not ids:
            super()._arrive(v)
            return
        v.update(state="pickup", service=service_time(self))
        for ident in ids:
            self._stage(self.workflow["orders"][ident], "pickup", at=self.time + 1)

    def _finish_service(self, v):
        if v.get("swapping"):
            complete_swap(self, v, emit_charge_complete=False)
            self.reservations.pop(v["uav_id"], None)
            stops = list(v.get("route_stops") or [])
            if stops and stops[0]["node"] == v["node"]:
                svc = service_time(self)
                if stops[0]["kind"] == "pickup":
                    v.update(state="pickup", service=svc)
                    for st in stops:
                        if st["kind"] == "pickup" and st["node"] == v["node"]:
                            self._stage(self.workflow["orders"][st["order_id"]], "pickup", at=self.time + 1)
                        else:
                            break
                else:
                    v.update(state="delivery", service=svc)
                return
            v["state"] = "waiting"
            return

        if v.get("route_stops"):
            stops = list(v["route_stops"])
            if v["state"] == "pickup":
                version = v.get("collection_version") or self.plan_version
                consumed = 0
                for st in stops:
                    if st["kind"] == "pickup" and st["node"] == v["node"]:
                        order, flow = self._order(st["order_id"])
                        order.update(state="onboard", assigned_uav=v["uav_id"])
                        self.assignments.append(dict(
                            order_id=order["order_id"],
                            uav_id=v["uav_id"],
                            pickup_node=v["node"],
                            time_s=self.time + 1,
                            plan_version=version,
                        ))
                        if order not in v["cargo"]:
                            v["cargo"].append(order)
                        self._stage(flow, "in_flight", at=self.time + 1)
                        self._event("orders_loaded", f"{order['order_id']} · Đã lấy kiện tại điểm hẹn",
                                    uav_id=v["uav_id"], order_id=order["order_id"], time_s=self.time + 1)
                        consumed += 1
                    else:
                        break
                stops = stops[consumed:]
            elif v["state"] == "delivery":
                delivered = [o for o in v["cargo"] if o["goal"] == v["node"]]
                delivered_ids = {o["order_id"] for o in delivered}
                for o in delivered:
                    o.update(state="delivered", delivered_at=self.time + 1)
                    self._event("delivered", o["order_id"], uav_id=v["uav_id"], time_s=self.time + 1)
                v["cargo"] = [o for o in v["cargo"] if o not in delivered]
                stops = [
                    st for st in stops
                    if not (st["kind"] == "delivery" and st["order_id"] in delivered_ids)
                ]
            v["route_stops"] = stops
            self._sync_vehicle_fields(v)
            if stops and stops[0]["node"] == v["node"]:
                svc = service_time(self)
                if stops[0]["kind"] == "pickup":
                    v.update(state="pickup", service=svc)
                    for st in stops:
                        if st["kind"] == "pickup" and st["node"] == v["node"]:
                            self._stage(self.workflow["orders"][st["order_id"]], "pickup", at=self.time + 1)
                        else:
                            break
                else:
                    v.update(state="delivery", service=svc)
                return
            if v["node"] != v["home"] and maybe_start_field_swap(self, v):
                return
            v["state"] = "waiting"
            if not stops and not v["cargo"] and v["node"] == v["home"]:
                v.update(target=None, state="idle")
                for trip in reversed(self.trips):
                    if trip["uav_id"] == v["uav_id"] and trip["end_time_s"] is None:
                        trip["end_time_s"] = self.time + 1
                        break
            return

        ids = self._collection_ids(v)
        if v["state"] == "pickup" and ids:
            v.pop("collection", None)
            v.pop("collection_batch", None)
            version = v.pop("collection_version")
            loaded = []
            for ident in ids:
                order, flow = self._order(ident)
                order.update(state="onboard", assigned_uav=v["uav_id"])
                self.assignments.append(dict(order_id=order["order_id"], uav_id=v["uav_id"],
                                             pickup_node=v["node"], time_s=self.time + 1,
                                             plan_version=version))
                loaded.append(order)
                self._stage(flow, "in_flight", at=self.time + 1)
                self._event("orders_loaded", f"{order['order_id']} · Đã lấy kiện tại điểm hẹn",
                            uav_id=v["uav_id"], order_id=order["order_id"], time_s=self.time + 1)
            v["cargo"].extend(loaded)
        super()._finish_service(v)
        if v["node"] != v["home"] and not v["service"] and maybe_start_field_swap(self, v):
            return

    def _update_active_routes(self):
        super()._update_active_routes()
        for v in self.vehicles:
            orders = self._collection_orders(v)
            route = self.reservations.get(v["uav_id"])
            if orders and route:
                for order in orders:
                    flow = self.workflow["orders"][order["order_id"]]
                    if flow.get("plan") and route["edges"] != flow["plan"]["edges"]:
                        flow["plan"] = self._proposal(order, v, route, None)
                        self._event("mission_replanned", f"{order['order_id']} · Đã lập lại tuyến lấy kiện",
                                    uav_id=v["uav_id"], order_id=order["order_id"], severity="info")

    def can_charge(self, v):
        ident = v["uav_id"]
        return (self.parked(v) and not v.get("swapping") and v["energy_wh"] + 1e-8 < v["battery_wh"]
                and not self.workflow["fleet"][ident]["maintenance"]
                and not self.active_incidents("battery", ident))

    def needs_charge(self):
        return any(self.can_charge(v) or v.get("swapping") for v in self.vehicles)

    def snapshot(self):
        state = super().snapshot()
        state["monitor"] = monitor_snapshot(self)
        return state

    def step(self, proposed):
        release = sum(o["state"] == "delivered" for o in self.orders)
        parked = {v["uav_id"] for v in self.vehicles if self.parked(v)}
        had_charging = self.needs_charge()
        was_swapping = {v["uav_id"] for v in self.vehicles if v.get("swapping")}
        tick_station_chargers(self)
        tick_hub_swaps(self)
        result = super().step(proposed)
        for v in self.vehicles:
            if v.get("swapping") and v["service"]:
                v["swap_remaining"] = int(v["service"])
        observe_conflicts(self, result[-1], {v["uav_id"] for v in self.vehicles} - parked)
        if pdptw_config(self).get("enabled"):
            self._requeue_orphaned_pickups()
        swap_finished = any(v["uav_id"] in was_swapping and not v.get("swapping") for v in self.vehicles)
        pending = list(self.pending_orders())
        rolling_h = int(pdptw_config(self).get("rolling_horizon_s", 3))
        has_urgent = any(
            self.workflow["orders"][o["order_id"]]["priority"] == "urgent"
            for o in pending
        )
        cycle = max(1, min(rolling_h, 3) if has_urgent else rolling_h)
        if pending and self.status not in ("failed", "truncated", "stopped", "completed") and (
            sum(o["state"] == "delivered" for o in self.orders) != release
            or any(self.parked(v) and v["uav_id"] not in parked for v in self.vehicles)
            or any(self.can_launch(v) and v["edge"] is None and not self.parked(v) and not v.get("route_stops") for v in self.vehicles)
            or self.time % cycle == 0 or (had_charging and not self.needs_charge()) or swap_finished
            or any(order["deadline_s"] <= self.time for order in pending)
        ):
            self.dispatch_pending()
        return result

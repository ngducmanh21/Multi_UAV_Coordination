"""Live conflict and telemetry observations for the simulated Campus fleet."""

import math

from .battery_stations import battery_stations_summary


def observe_conflicts(env, step, active):
    """Use shield decisions and measured continuous clearance as distinct signals."""
    vehicles = env.vehicles
    limit = env.config["separation_m"]
    observed = {}
    for (i, j), (distance, yielding) in step["conflicts"].items():
        ids = [vehicles[k]["uav_id"] for k in (i, j)]
        who = vehicles[yielding]["uav_id"]
        observed["shield:" + "/".join(ids)] = dict(
            kind="shield", severity="warning", uav_ids=ids,
            message=f"{who} nhường: hành động dự kiến dưới ngưỡng khoảng cách",
            predicted_m=round(distance, 3), limit_m=limit)
    for (i, j), distance in step["clearances"].items():
        ids = [vehicles[k]["uav_id"] for k in (i, j)]
        if distance < limit - 1e-7:
            observed["separation:" + "/".join(ids)] = dict(
                kind="separation", severity="error", uav_ids=ids,
                message="Vi phạm khoảng cách đo trong bước mô phỏng",
                measured_m=round(distance, 3), limit_m=limit)
        elif distance < 1.5 * limit and active.intersection(ids):
            observed["near:" + "/".join(ids)] = dict(
                kind="near", severity="warning", uav_ids=ids,
                message="Hai UAV đang ở gần ngưỡng khoảng cách",
                measured_m=round(distance, 3), limit_m=limit)
    for v, action in zip(vehicles, step["executed"]):
        uid = v["uav_id"]
        plan = env.reservations.get(uid)
        if not v["target"] or v["edge"] or v["service"] or action:
            continue
        if plan:
            waiting = next((segment for segment in plan["segments"]
                            if segment[0] <= env.time - 1 < segment[1] and segment[4] == "waiting"), None)
            if waiting:
                departure = min((int(t) for t, action in plan["actions"].items()
                                 if action and int(t) >= env.time), default=None)
                observed[f"reservation:{uid}"] = dict(
                    kind="reservation", severity="warning", uav_ids=[uid], node=v["node"],
                    message=f"{uid} chờ lượt theo lịch đặt chỗ",
                    wait_until_s=departure)
        elif v["hold_ticks"] >= 3:
            observed[f"route:{uid}"] = dict(
                kind="route", severity="warning", uav_ids=[uid], node=v["node"],
                message=f"{uid} đang chờ tính lại tuyến khả thi")
    _update_alerts(env, observed)


def _update_alerts(env, observed):
    alerts = env.workflow.setdefault("alerts", {})
    for key, observation in observed.items():
        if key not in alerts:
            alerts[key] = dict(observation, first_s=env.time, last_s=env.time, count=1)
            env._event("conflict_opened", observation["message"], severity=observation["severity"],
                       uav_id=observation["uav_ids"][0], payload=dict(observation, key=key))
        else:
            previous = alerts[key]
            previous.update(observation, last_s=env.time, count=previous["count"] + 1)
    for key in list(alerts):
        if key in observed or env.time - alerts[key]["last_s"] < 3:
            continue
        previous = alerts.pop(key)
        env._event("conflict_cleared", "Điều kiện cảnh báo đã hết", severity="info",
                   uav_id=previous["uav_ids"][0], payload=dict(previous, key=key))


def monitor_snapshot(env):
    count = len(env.vehicles)
    charge_rate = env.config["campus"]["operations_hub"]["charge_wh_per_s"]
    fleet = {}
    for index, v in enumerate(env.vehicles):
        uid = v["uav_id"]
        last = env.telemetry[-count + index]
        previous = env.telemetry[-2 * count + index] if len(env.telemetry) >= 2 * count else last
        dx, dy, dz = (last[a] - previous[a] for a in ("x", "y", "z"))
        plan = env.reservations.get(uid)
        next_move = min((int(t) for t, action in plan["actions"].items()
                         if action and int(t) >= env.time), default=None) if plan else None
        orders = [o["order_id"] for o in v["cargo"]]
        batch = v.get("collection_batch") or ([v["collection"]] if v.get("collection") else [])
        for ident in batch:
            if ident not in orders:
                orders.append(ident)
        stops = [
            {"kind": st["kind"], "order_id": st["order_id"], "node": st["node"]}
            for st in v.get("route_stops", [])
        ]
        neighbor = min((other for other in env.vehicles if other is not v),
                       key=lambda other: math.dist(v["position"], other["position"]), default=None)
        fleet[uid] = dict(
            sample_s=last["time_s"], speed_mps=math.hypot(dx, dy), climb_mps=dz,
            heading_deg=math.degrees(math.atan2(dx, dy)) % 360 if math.hypot(dx, dy) > 1e-6 else None,
            order_ids=orders, stops=stops, wait_s=v["hold_ticks"], next_move_s=next_move,
            plan_finish_s=plan["finish"] if plan else None,
            nearest_uav=neighbor["uav_id"] if neighbor else None,
            nearest_m=math.dist(v["position"], neighbor["position"]) if neighbor else None,
            charge_remaining_s=math.ceil(max(0, v["battery_wh"] - v["energy_wh"]) / charge_rate)
            if env.can_charge(v) else None,
        )
    return dict(fleet=fleet, alerts=list(env.workflow.get("alerts", {}).values()),
                separation_limit_m=env.config["separation_m"],
                dpdptw=env.workflow.get("dpdptw"),
                battery_stations=battery_stations_summary(env))

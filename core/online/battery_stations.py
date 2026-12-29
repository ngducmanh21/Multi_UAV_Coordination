"""Distributed battery swap stations at Hub and Campus delivery pads."""

from .pdptw import evaluate_stops_preliminary


def swap_config(env):
    return (env.config.get("campus") or {}).get("battery_swap") or {}


def pack_status(energy_wh, battery_wh, ready_ratio=0.85):
    if battery_wh <= 0:
        return "low"
    ratio = energy_wh / battery_wh
    if ratio >= ready_ratio - 1e-9:
        return "ready"
    if ratio >= 0.30 - 1e-9:
        return "charging"
    return "low"


def init_battery_stations(env, previous=None):
    """Initialize per-station battery inventories in env.workflow."""
    cfg = swap_config(env)
    ready_ratio = float(cfg.get("ready_ratio", 0.85))
    swap_time_s = int(cfg.get("swap_time_s", 10))
    bay_rate = float(cfg.get("bay_charge_wh_per_s", 0.08))
    pack_wh = float(env.vehicles[0]["battery_wh"]) if env.vehicles else 30.0
    defs = (env.config.get("campus") or {}).get("battery_stations") or []
    prev_stations = (previous or {}).get("battery_stations") or {}
    stations = {}
    for spec in defs:
        sid = spec["station_id"]
        cap = int(spec.get("capacity", 4))
        prev = prev_stations.get(sid)
        if prev and isinstance(prev.get("packs"), list) and len(prev["packs"]) == cap:
            packs = [dict(p) for p in prev["packs"]]
            total_swaps = int(prev.get("total_swaps", 0))
            last_swap_s = prev.get("last_swap_s")
        else:
            packs = [
                {
                    "pack_id": f"{sid}-B{idx}",
                    "energy_wh": pack_wh,
                    "battery_wh": pack_wh,
                    "status": pack_status(pack_wh, pack_wh, ready_ratio),
                    "last_uav": None,
                }
                for idx in range(1, cap + 1)
            ]
            total_swaps = 0
            last_swap_s = None
        stations[sid] = {
            "station_id": sid,
            "pad_code": spec["pad_code"],
            "name": spec["name"],
            "role": spec.get("role", "field"),
            "node": spec["node"],
            "nodes": list(spec.get("nodes") or [spec["node"]]),
            "capacity": cap,
            "swap_time_s": swap_time_s,
            "bay_charge_wh_per_s": bay_rate,
            "total_swaps": total_swaps,
            "last_swap_s": last_swap_s,
            "packs": packs,
        }
    return stations


def station_at_node(env, node):
    stations = env.workflow.get("battery_stations") or {}
    for station in stations.values():
        if node == station["node"] or node in station.get("nodes", ()):
            return station
    return None


def best_ready_pack(station, current_wh, *, ready_ratio=0.85, min_gain_wh=2.5):
    best = None
    for idx, pack in enumerate(station.get("packs") or ()):
        b_wh = float(pack["battery_wh"])
        e_wh = float(pack["energy_wh"])
        if e_wh + 1e-9 < ready_ratio * b_wh:
            continue
        if e_wh <= float(current_wh) + float(min_gain_wh) + 1e-9:
            continue
        if best is None or e_wh > best[1]["energy_wh"]:
            best = (idx, pack)
    return best if best is not None else (None, None)


def tick_station_chargers(env):
    """Recharge depleted packs stored inside every battery swap station."""
    cfg = swap_config(env)
    if not cfg.get("enabled"):
        return
    ready_ratio = float(cfg.get("ready_ratio", 0.85))
    stations = env.workflow.get("battery_stations") or {}
    for station in stations.values():
        rate = float(station.get("bay_charge_wh_per_s", cfg.get("bay_charge_wh_per_s", 0.08)))
        for pack in station.get("packs") or ():
            b_wh = float(pack["battery_wh"])
            if pack["energy_wh"] + 1e-9 < b_wh:
                pack["energy_wh"] = round(min(b_wh, pack["energy_wh"] + rate), 4)
            pack["status"] = pack_status(pack["energy_wh"], b_wh, ready_ratio)


def complete_swap(env, v, *, emit_charge_complete=False):
    """Exchange UAV battery with the fullest pack in the assigned swap station."""
    cfg = swap_config(env)
    ready_ratio = float(cfg.get("ready_ratio", 0.85))
    stations = env.workflow.get("battery_stations") or {}
    sid = v.get("swap_station_id")
    station = stations.get(sid) or station_at_node(env, v["node"])
    if station:
        _, pack = best_ready_pack(station, v["energy_wh"], ready_ratio=ready_ratio, min_gain_wh=0.05)
        if pack is None:
            # Fallback to highest-energy pack in the station if it improves current charge.
            candidates = [p for p in station["packs"] if p["energy_wh"] > v["energy_wh"] + 0.05]
            pack = max(candidates, key=lambda p: p["energy_wh"]) if candidates else None
        if pack is not None:
            old_wh = round(max(0.0, float(v["energy_wh"])), 4)
            new_wh = min(float(v["battery_wh"]), float(pack["energy_wh"]))
            v["energy_wh"] = new_wh
            pack["energy_wh"] = old_wh
            pack["last_uav"] = v["uav_id"]
            pack["status"] = pack_status(old_wh, float(pack["battery_wh"]), ready_ratio)
            station["total_swaps"] += 1
            station["last_swap_s"] = env.time + 1
            env._event(
                "battery_swapped",
                f"{v['uav_id']} · Đổi pin tại {station['pad_code']} ({pack['pack_id']}: {old_wh:.1f} → {new_wh:.1f} Wh)",
                uav_id=v["uav_id"],
                time_s=env.time + 1,
                payload={
                    "station_id": station["station_id"],
                    "pad_code": station["pad_code"],
                    "role": station["role"],
                    "pack_id": pack["pack_id"],
                    "old_wh": old_wh,
                    "new_wh": round(new_wh, 4),
                    "swap_time_s": station["swap_time_s"],
                },
            )
            if emit_charge_complete and new_wh >= float(v["battery_wh"]) - 1e-6:
                env._event("charge_complete", "Đã đổi pin đầy tại hub", uav_id=v["uav_id"], time_s=env.time + 1)
    v["swapping"] = False
    v["swap_remaining"] = 0
    v["swap_station_id"] = None


def tick_hub_swaps(env):
    """Process hub battery swaps and trickle-charge fallback for parked hub UAVs."""
    cfg = swap_config(env)
    rate = float(env.config["campus"]["operations_hub"]["charge_wh_per_s"])
    ready_ratio = float(cfg.get("ready_ratio", 0.85))
    hub_trigger = float(cfg.get("hub_trigger_ratio", 0.95))
    swap_time_s = int(cfg.get("swap_time_s", 10))
    enabled = bool(cfg.get("enabled"))

    for v in env.vehicles:
        uid = v["uav_id"]
        if v.get("swapping") and env.parked(v) and v["node"] == v["home"]:
            v["charging"] = False
            v["swap_remaining"] = max(0, int(v.get("swap_remaining", 0)) - 1)
            if v["swap_remaining"] <= 0:
                complete_swap(env, v, emit_charge_complete=True)
            continue

        if not env.can_charge(v):
            if env.parked(v) and v.get("charging"):
                v["charging"] = False
            continue

        station = station_at_node(env, v["node"]) if enabled else None
        if station and v["energy_wh"] <= hub_trigger * v["battery_wh"] + 1e-9:
            _, pack = best_ready_pack(station, v["energy_wh"], ready_ratio=ready_ratio, min_gain_wh=0.5)
            if pack is not None:
                v["swapping"] = True
                v["swap_remaining"] = swap_time_s
                v["swap_station_id"] = station["station_id"]
                v["charging"] = False
                env._event(
                    "battery_swap_started",
                    f"{uid} · Đang đổi pin tại {station['pad_code']} ({swap_time_s} s)",
                    uav_id=uid,
                    payload={
                        "station_id": station["station_id"],
                        "pad_code": station["pad_code"],
                        "role": station["role"],
                        "swap_time_s": swap_time_s,
                    },
                )
                continue

        # Fallback trickle charging when UAV only needs top-off or all hub packs are recharging.
        was_charging = v.get("charging", False)
        v["charging"] = True
        v["energy_wh"] = min(v["battery_wh"], v["energy_wh"] + rate)
        if not was_charging:
            env._event("charge_started", "Đang sạc bổ sung tại hub", uav_id=uid)
        if v["energy_wh"] >= v["battery_wh"] - 1e-8:
            v["energy_wh"] = v["battery_wh"]
            v["charging"] = False
            env._event("charge_complete", "Đã sạc đầy tại hub", uav_id=uid, time_s=env.time + 1)


def maybe_start_field_swap(env, v):
    """Trigger an in-route fast battery swap at a campus pad station if energy is low."""
    cfg = swap_config(env)
    if not cfg.get("enabled") or v.get("swapping"):
        return False
    uid = v["uav_id"]
    if env.active_incidents("battery", uid):
        return False
    station = station_at_node(env, v["node"])
    if not station or station.get("role") != "field":
        return False

    trigger_ratio = float(cfg.get("field_trigger_ratio", 0.65))
    low_battery = v["energy_wh"] <= trigger_ratio * v["battery_wh"] + 1e-9
    needs_energy = low_battery
    if not needs_energy and v.get("route_stops"):
        orders_by_id = {o["order_id"]: o for o in env.orders}
        onboard_ids = tuple(o["order_id"] for o in v["cargo"])
        load = sum(o["mass_kg"] for o in v["cargo"])
        res = evaluate_stops_preliminary(
            env,
            v,
            list(v["route_stops"]),
            orders_by_id,
            v["node"],
            env.time + 1,
            v["energy_wh"],
            load,
            onboard_ids=onboard_ids,
            deadlines=False,
            include_wait_buffer=True,
        )
        if res is None:
            needs_energy = True
    if not needs_energy:
        return False

    ready_ratio = float(cfg.get("ready_ratio", 0.85))
    min_gain_wh = float(cfg.get("min_gain_wh", 2.5))
    _, pack = best_ready_pack(station, v["energy_wh"], ready_ratio=ready_ratio, min_gain_wh=min_gain_wh)
    if pack is None:
        return False

    swap_time_s = int(cfg.get("swap_time_s", 10))
    v["swapping"] = True
    v["swap_remaining"] = swap_time_s
    v["swap_station_id"] = station["station_id"]
    v["service"] = swap_time_s
    v["state"] = "waiting"
    env._event(
        "battery_swap_started",
        f"{uid} · Bắt đầu đổi pin nhanh tại điểm {station['pad_code']} ({swap_time_s} s)",
        uav_id=uid,
        time_s=env.time + 1,
        payload={
            "station_id": station["station_id"],
            "pad_code": station["pad_code"],
            "role": "field",
            "swap_time_s": swap_time_s,
        },
    )
    return True


def battery_stations_summary(env):
    stations = env.workflow.get("battery_stations") or {}
    total_packs = 0
    ready_packs = 0
    charging_packs = 0
    low_packs = 0
    total_swaps = 0
    for st in stations.values():
        total_swaps += int(st.get("total_swaps", 0))
        for pack in st.get("packs") or ():
            total_packs += 1
            st_name = pack.get("status", "ready")
            if st_name == "ready":
                ready_packs += 1
            elif st_name == "charging":
                charging_packs += 1
            else:
                low_packs += 1
    active_swaps = [
        {
            "uav_id": v["uav_id"],
            "station_id": v.get("swap_station_id"),
            "pad_code": (stations.get(v.get("swap_station_id")) or {}).get("pad_code"),
            "remaining_s": int(v.get("swap_remaining", 0)),
        }
        for v in env.vehicles
        if v.get("swapping")
    ]
    return {
        "total_stations": len(stations),
        "total_packs": total_packs,
        "ready_packs": ready_packs,
        "charging_packs": charging_packs,
        "low_packs": low_packs,
        "total_swaps": total_swaps,
        "active_swaps": active_swaps,
    }

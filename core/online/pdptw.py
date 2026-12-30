"""D-PDPTW Bi-Layer Rolling-Horizon coordinator, energy physics, Regret-k, and Pair-ALNS."""

import math
import random
from time import perf_counter


def pdptw_config(env):
    return env.config.get("dpdptw") or (env.config.get("campus") or {}).get("dpdptw") or {}


def service_time(env):
    return int(pdptw_config(env).get("service_time_s", 2))


def pdptw_power_w(cfg, load_kg, horiz_mps=0.0, vert_mps=0.0):
    """Bidirectional payload mass power model: P ~ (m_uav + m_e)^1.5 + vertical climb/descent."""
    total_mass = float(cfg.get("uav_empty_mass_kg", 4.0)) + max(0.0, float(load_kg))
    hover = float(cfg.get("hover_coeff_w", 2.4)) * (total_mass ** 1.5)
    drag = 0.2 * (horiz_mps ** 2)
    vertical = 0.0
    if vert_mps > 1e-6:
        vertical = float(cfg.get("climb_coeff_w", 18.0)) * total_mass * vert_mps
    elif vert_mps < -1e-6:
        vertical = float(cfg.get("descent_coeff_w", 6.0)) * total_mass * abs(vert_mps)
    return hover + drag + vertical


def edge_energy_wh(env, a, b, load_kg, speed_mps):
    dist = env.distance(a, b)
    ticks = env.travel_ticks(dist, speed_mps)
    if ticks <= 0:
        return 0.0
    cfg = pdptw_config(env)
    if not cfg.get("enabled"):
        return (20.0 + 8.0 * load_kg + 0.2 * (speed_mps ** 2)) * ticks / 3600.0
    pa, pb = env.nodes[a], env.nodes[b]
    dz = pb[2] - pa[2]
    dh = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
    return pdptw_power_w(cfg, load_kg, dh / ticks, dz / ticks) * ticks / 3600.0


def _leg_profile(env, start, goal, speed_mps):
    """Cached path summary (dist, ticks, drag_wh_term, vert_term) independent of payload mass."""
    if start == goal:
        return 0.0, 0, 0.0, 0.0
    cfg = pdptw_config(env)
    key = repr(("pdptw-leg", start, goal, round(speed_mps, 4), sorted(env.closed)))
    cached = env.route_cache.get(key)
    if cached is not None:
        return cached
    dist, path = env.route(start, goal)
    if not path:
        result = (math.inf, math.inf, 0.0, 0.0)
        env.route_cache[key] = result
        return result
    climb_c = float(cfg.get("climb_coeff_w", 18.0))
    descent_c = float(cfg.get("descent_coeff_w", 6.0))
    ticks = 0
    drag_term = 0.0
    vert_term = 0.0
    for a, b in zip(path, path[1:]):
        t = env.travel_ticks(env.distance(a, b), speed_mps)
        if t <= 0:
            continue
        ticks += t
        pa, pb = env.nodes[a], env.nodes[b]
        dz = pb[2] - pa[2]
        dh = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
        drag_term += 0.2 * ((dh / t) ** 2) * t
        if dz > 1e-6:
            vert_term += climb_c * dz
        elif dz < -1e-6:
            vert_term += descent_c * abs(dz)
    result = (dist, ticks, drag_term, vert_term)
    env.route_cache[key] = result
    return result


def _leg_energy_from_profile(cfg, profile, load_kg):
    dist, ticks, drag_term, vert_term = profile
    if not math.isfinite(dist) or ticks == 0:
        return 0.0
    if not cfg.get("enabled"):
        return (20.0 + 8.0 * load_kg) * ticks / 3600.0 + drag_term / 3600.0
    total_mass = float(cfg.get("uav_empty_mass_kg", 4.0)) + max(0.0, float(load_kg))
    hover_c = float(cfg.get("hover_coeff_w", 2.4))
    return (hover_c * (total_mass ** 1.5) * ticks + drag_term + total_mass * vert_term) / 3600.0


PRIORITY_LEVEL = {"urgent": 2, "important": 1, "normal": 0}
PRIORITY_LATENCY_WEIGHT = {"urgent": 20.0, "important": 6.0, "normal": 1.0}
UNASSIGNED_PENALTY = {"urgent": 1_000_000.0, "important": 300_000.0, "normal": 100_000.0}
DIFF_UAV_PRIORITY_MARGIN_S = 25.0
SAME_UAV_PRIORITY_MARGIN_S = 1.0
LOWER_LAYER_DIFF_MARGIN_S = 15.0


def evaluate_stops_preliminary(
    env,
    vehicle,
    stops,
    orders_by_id,
    start_node,
    start_time,
    start_energy_wh,
    start_load_kg,
    *,
    onboard_ids=(),
    locked_prefix_len=0,
    deadlines=True,
    include_wait_buffer=True,
):
    """Fast preliminary feasibility & score check for a PDPTW stop chain."""
    cfg = pdptw_config(env)
    svc = service_time(env)
    speed = vehicle["speed_mps"] * vehicle["slow"]
    cap = vehicle["capacity_kg"]
    load = float(start_load_kg)
    if load > cap + 1e-9:
        return None

    # Validate Coupling & Precedence constraints across all stops.
    pickup_idx = {}
    delivery_idx = {}
    for idx, st in enumerate(stops):
        oid = st["order_id"]
        if st["kind"] == "pickup":
            if oid in pickup_idx or oid in onboard_ids:
                return None
            pickup_idx[oid] = idx
        else:
            if oid in delivery_idx:
                return None
            delivery_idx[oid] = idx
    if set(pickup_idx) - set(delivery_idx):
        return None
    for oid, pidx in pickup_idx.items():
        if pidx >= delivery_idx[oid]:
            return None
    for oid in onboard_ids:
        if oid not in delivery_idx:
            return None

    at = float(start_time)
    node = start_node
    energy = 0.0
    total_dist = 0.0
    deliveries = {}
    heavy_weighted = 0.0
    delivery_latency = 0.0
    idx = 0
    while idx < len(stops):
        st = stops[idx]
        pad = st["node"]
        kind = st["kind"]
        group = [st]
        while idx + len(group) < len(stops):
            nxt = stops[idx + len(group)]
            if nxt["node"] == pad and nxt["kind"] == kind:
                group.append(nxt)
            else:
                break
        if node != pad:
            prof = _leg_profile(env, node, pad, speed)
            if not math.isfinite(prof[0]):
                return None
            total_dist += prof[0]
            at += prof[1]
            energy += _leg_energy_from_profile(cfg, prof, load)
            node = pad
        # Hovering during pad service.
        energy += pdptw_power_w(cfg, load, 0.0, 0.0) * svc / 3600.0
        at += svc
        for item in group:
            order = orders_by_id[item["order_id"]]
            if kind == "pickup":
                load += order["mass_kg"]
                if load > cap + 1e-9:
                    return None
            else:
                is_new = item["order_id"] not in onboard_ids and (idx >= locked_prefix_len)
                if deadlines and is_new and at > order["deadline_s"]:
                    return None
                load = max(0.0, load - order["mass_kg"])
                deliveries[item["order_id"]] = at
                prio = env.workflow["orders"].get(item["order_id"], {}).get("priority", "normal")
                delivery_latency += PRIORITY_LATENCY_WEIGHT.get(prio, 1.0) * (at - start_time)
                heavy_weighted += order["mass_kg"] * (at - start_time)
        idx += len(group)

    if node != vehicle["home"]:
        prof = _leg_profile(env, node, vehicle["home"], speed)
        if not math.isfinite(prof[0]):
            return None
        total_dist += prof[0]
        at += prof[1]
        energy += _leg_energy_from_profile(cfg, prof, load)

    wait_budget = env.config.get("planning_wait_budget_s", 0) if (include_wait_buffer and stops) else 0
    wait_buffer = pdptw_power_w(cfg, 0.0, 0.0, 0.0) * wait_budget / 3600.0
    if energy + wait_buffer + vehicle["reserve_wh"] > start_energy_wh + 1e-9:
        return None
    if at > env.config["horizon_s"]:
        return None

    duration = at - start_time
    # Soft inversion penalty if an unlocked delivery of lower priority precedes a different-pad higher-priority delivery.
    flows = env.workflow["orders"]
    inversion_penalty = 0.0
    for i in range(locked_prefix_len, len(stops)):
        st_i = stops[i]
        if st_i["kind"] != "delivery":
            continue
        lvl_i = PRIORITY_LEVEL[flows.get(st_i["order_id"], {}).get("priority", "normal")]
        for j in range(i + 1, len(stops)):
            st_j = stops[j]
            if st_j["kind"] == "delivery" and st_j["node"] != st_i["node"]:
                lvl_j = PRIORITY_LEVEL[flows.get(st_j["order_id"], {}).get("priority", "normal")]
                if lvl_j > lvl_i:
                    inversion_penalty += 5000.0 * (lvl_j - lvl_i)
                    break
    score = 0.3 * duration + 0.05 * total_dist + 2.0 * energy + 1.5 * delivery_latency + 0.002 * heavy_weighted + inversion_penalty
    return score, energy, at, deliveries


def vehicle_commitment(env, v):
    """Return (commit_node, commit_time, commit_energy, locked_stops, unlocked_stops, onboard_ids)."""
    cfg = pdptw_config(env)
    stops = list(v.get("route_stops") or [])
    if not stops and v["cargo"]:
        stops = [{"kind": "delivery", "order_id": o["order_id"], "node": o["goal"]} for o in v["cargo"]]
    onboard_ids = tuple(o["order_id"] for o in v["cargo"])
    load = sum(o["mass_kg"] for o in v["cargo"])
    commit_node = v["node"]
    commit_time = env.time
    commit_energy = v["energy_wh"]
    locked = []
    idx = 0

    if v["edge"]:
        commit_node = v["edge"]["to"]
        ticks = math.ceil(max(0.0, v["edge"]["remaining"] - 1e-8))
        commit_time = env.time + ticks
        pa, pb = v["position"], env.nodes[commit_node]
        dz = pb[2] - pa[2]
        dh = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
        if ticks > 0:
            pw = pdptw_power_w(cfg, load, dh / ticks, dz / ticks) if cfg.get("enabled") else env.power(v, True)
            commit_energy -= pw * ticks / 3600.0
        # Committed arrival at target locks stops at commit_node if target == stops[0]["node"].
        if stops and stops[0]["node"] == commit_node and v["target"] == commit_node:
            kind0 = stops[0]["kind"]
            while idx < len(stops) and stops[idx]["node"] == commit_node and stops[idx]["kind"] == kind0:
                locked.append(stops[idx])
                idx += 1
    elif v["service"]:
        commit_time = env.time + v["service"]
        pw = pdptw_power_w(cfg, load, 0.0, 0.0) if cfg.get("enabled") else (20 + 8 * load)
        commit_energy -= pw * v["service"] / 3600.0
        kind0 = v["state"]
        while idx < len(stops) and stops[idx]["node"] == commit_node and stops[idx]["kind"] == kind0:
            locked.append(stops[idx])
            idx += 1

    unlocked = stops[idx:]
    return commit_node, commit_time, commit_energy, locked, unlocked, onboard_ids


def _commit_eval_state(env, v, orders_by_id):
    """Compute (commit_node, commit_time, commit_energy, post_lock_load, locked, unlocked, onboard_ids)."""
    commit_node, commit_time, commit_energy, locked, unlocked, onboard_ids = vehicle_commitment(env, v)
    cfg = pdptw_config(env)
    svc = service_time(env)
    load = sum(o["mass_kg"] for o in v["cargo"])
    if v["edge"] and locked:
        # UAV is flying into locked stop(s) at commit_node and will spend svc there.
        commit_energy -= pdptw_power_w(cfg, load, 0.0, 0.0) * svc / 3600.0
        commit_time += svc
        for st in locked:
            mass = orders_by_id[st["order_id"]]["mass_kg"]
            load = load + mass if st["kind"] == "pickup" else max(0.0, load - mass)
    elif v["service"] and locked:
        for st in locked:
            mass = orders_by_id[st["order_id"]]["mass_kg"]
            load = load + mass if st["kind"] == "pickup" else max(0.0, load - mass)
    return commit_node, commit_time, commit_energy, load, locked, unlocked, onboard_ids


def _eval_plan_for_vehicle(env, v, full_stops, orders_by_id, commit_info):
    commit_node, commit_time, commit_energy, post_lock_load, locked, _, onboard_ids = commit_info
    tail = full_stops[len(locked):]
    delivered_in_lock = {st["order_id"] for st in locked if st["kind"] == "delivery"}
    picked_in_lock = [st["order_id"] for st in locked if st["kind"] == "pickup"]
    remaining_onboard = tuple(
        [oid for oid in onboard_ids if oid not in delivered_in_lock] + picked_in_lock
    )
    res = evaluate_stops_preliminary(
        env,
        v,
        tail,
        orders_by_id,
        commit_node,
        commit_time,
        commit_energy,
        post_lock_load,
        onboard_ids=remaining_onboard,
        locked_prefix_len=0,
        deadlines=True,
        include_wait_buffer=True,
    )
    return res


def _uav_tier_max_etas(env, v, stops, orders_by_id, commit_info):
    """Return {priority_level: max_eta} for all delivery stops on this vehicle."""
    if not stops:
        return {}
    flows = env.workflow["orders"]
    _, commit_time, _, _, locked, _, _ = commit_info
    tier_max = {}
    for st in locked:
        if st["kind"] == "delivery":
            lvl = PRIORITY_LEVEL[flows.get(st["order_id"], {}).get("priority", "normal")]
            tier_max[lvl] = max(tier_max.get(lvl, -math.inf), float(commit_time))
    res = _eval_plan_for_vehicle(env, v, stops, orders_by_id, commit_info)
    if res is None:
        for st in stops:
            lvl = PRIORITY_LEVEL[flows.get(st["order_id"], {}).get("priority", "normal")]
            tier_max[lvl] = math.inf
        return tier_max
    for oid, eta in res[3].items():
        lvl = PRIORITY_LEVEL[flows.get(oid, {}).get("priority", "normal")]
        tier_max[lvl] = max(tier_max.get(lvl, -math.inf), float(eta))
    return tier_max


def _higher_tier_floors(tier_max_by_uav, uid, new_level):
    """Return (other_uav_max_eta, same_uav_max_eta) across all active tiers > new_level."""
    other_floor = max(
        (eta for (u, lvl), eta in tier_max_by_uav.items() if u != uid and lvl > new_level),
        default=None,
    )
    same_floor = max(
        (eta for (u, lvl), eta in tier_max_by_uav.items() if u == uid and lvl > new_level),
        default=None,
    )
    return other_floor, same_floor


def can_accept_dynamic_insertion(env, v):
    ident = v["uav_id"]
    return (
        not env.has_hold()
        and not v.get("swapping")
        and not env.workflow["fleet"][ident]["maintenance"]
        and not env.active_incidents("offline", ident)
        and not env.active_incidents("battery", ident)
    )


def best_insertion(
    env,
    v,
    current_stops,
    order,
    orders_by_id,
    locked_count,
    commit_info,
    max_stops=6,
    *,
    other_higher_floor=None,
    same_higher_floor=None,
    active_urgent_exists=False,
):
    """Find minimum marginal cost (p_idx, d_idx) insertion of (pickup, delivery) into current_stops."""
    if order["mass_kg"] > v["capacity_kg"] + 1e-9:
        return None
    if len(current_stops) >= max_stops:
        return None
    flows = env.workflow["orders"]
    new_prio = flows[order["order_id"]]["priority"]
    new_level = PRIORITY_LEVEL[new_prio]
    if new_level == 0 and active_urgent_exists and not current_stops:
        return None
    base_res = _eval_plan_for_vehicle(env, v, current_stops, orders_by_id, commit_info)
    base_score = base_res[0] if base_res is not None else 0.0
    higher_prio_etas = (
        {
            oid: eta
            for oid, eta in base_res[3].items()
            if PRIORITY_LEVEL[flows.get(oid, {}).get("priority", "normal")] > new_level
        }
        if base_res is not None and new_level < 2
        else {}
    )
    pickup_node = flows[order["order_id"]]["pickup_node"]
    p_stop = {"kind": "pickup", "order_id": order["order_id"], "node": pickup_node}
    d_stop = {"kind": "delivery", "order_id": order["order_id"], "node": order["goal"]}

    best = None
    n = len(current_stops)
    for p_idx in range(locked_count, n + 1):
        if (
            p_idx < n
            and current_stops[p_idx]["kind"] == "pickup"
            and current_stops[p_idx]["node"] == pickup_node
            and PRIORITY_LEVEL[flows[current_stops[p_idx]["order_id"]]["priority"]] > new_level
        ):
            continue
        with_p = current_stops[:p_idx] + [p_stop] + current_stops[p_idx:]
        for d_idx in range(p_idx + 1, len(with_p) + 1):
            if (
                d_idx < len(with_p)
                and with_p[d_idx]["kind"] == "delivery"
                and with_p[d_idx]["node"] == order["goal"]
                and PRIORITY_LEVEL[flows[with_p[d_idx]["order_id"]]["priority"]] > new_level
            ):
                continue
            # Prevent a lower-priority delivery from preceding or sharing a stop tick ahead of a higher-priority delivery.
            if new_level < 2 and any(
                st["kind"] == "delivery"
                and PRIORITY_LEVEL[flows[st["order_id"]]["priority"]] > new_level
                for st in with_p[d_idx:]
            ):
                continue
            if (
                new_level < 2
                and d_idx > 0
                and with_p[d_idx - 1]["kind"] == "delivery"
                and with_p[d_idx - 1]["node"] == order["goal"]
                and PRIORITY_LEVEL[flows[with_p[d_idx - 1]["order_id"]]["priority"]] > new_level
            ):
                continue
            candidate = with_p[:d_idx] + [d_stop] + with_p[d_idx:]
            res = _eval_plan_for_vehicle(env, v, candidate, orders_by_id, commit_info)
            if res is None:
                continue
            new_eta = res[3][order["order_id"]]
            if other_higher_floor is not None and new_eta <= other_higher_floor + DIFF_UAV_PRIORITY_MARGIN_S:
                continue
            if same_higher_floor is not None and new_eta <= same_higher_floor + SAME_UAV_PRIORITY_MARGIN_S:
                continue
            if higher_prio_etas and any(res[3][h_oid] > h_eta + 1e-6 for h_oid, h_eta in higher_prio_etas.items()):
                continue
            delta = res[0] - base_score
            if best is None or delta < best[0]:
                best = (delta, candidate, res)
    return best


PRIORITY_BONUS = {"urgent": 50000.0, "important": 15000.0, "normal": 0.0}


def _is_order_potentially_feasible(env, order, candidates, forbidden_pairs):
    """Return True if a fresh UAV without stop congestion could physically serve order before deadline."""
    if order["deadline_s"] <= env.time:
        return False
    oid = order["order_id"]
    pickup_node = env.workflow["orders"][oid]["pickup_node"]
    orders_map = {oid: order}
    stops = [
        {"kind": "pickup", "order_id": oid, "node": pickup_node},
        {"kind": "delivery", "order_id": oid, "node": order["goal"]},
    ]
    for v in candidates:
        uid = v["uav_id"]
        if (oid, uid) in forbidden_pairs:
            continue
        if order["mass_kg"] > v["capacity_kg"] + 1e-9:
            continue
        if evaluate_stops_preliminary(
            env,
            v,
            stops,
            orders_map,
            v["home"],
            env.time,
            v["battery_wh"],
            0.0,
            deadlines=True,
            include_wait_buffer=True,
        ) is not None:
            return True
    return False


def regret_k_insert(
    env,
    plans,
    orders_to_insert,
    orders_by_id,
    forbidden_pairs,
    commits,
    k=2,
    deadline_clock=None,
):
    """Iteratively insert orders strictly respecting priority tiers and Regret-k."""
    remaining = list(orders_to_insert)
    flows = env.workflow["orders"]
    vehicles_by_id = {v["uav_id"]: v for v in env.vehicles}
    all_active = [v for v in env.vehicles if can_accept_dynamic_insertion(env, v)]
    eligible = list(all_active)
    max_stops = int(pdptw_config(env).get("max_orders_per_uav", 3)) * 2
    ins_cache = {}
    inserted = []

    tier_max_by_uav = {}
    for v in env.vehicles:
        uid = v["uav_id"]
        for lvl, eta in _uav_tier_max_etas(env, v, plans[uid], orders_by_id, commits[uid]).items():
            tier_max_by_uav[(uid, lvl)] = eta

    for target_level in (2, 1, 0):
        tier_remaining = [
            o for o in remaining if PRIORITY_LEVEL[flows[o["order_id"]]["priority"]] == target_level
        ]
        active_urgent_exists = (
            any(lvl == 2 for (_, lvl) in tier_max_by_uav)
            or any(PRIORITY_LEVEL[flows[o["order_id"]]["priority"]] == 2 for o in remaining)
        )
        while tier_remaining and eligible:
            if deadline_clock is not None and perf_counter() >= deadline_clock:
                break
            best_choice = None
            for order in tier_remaining:
                if deadline_clock is not None and perf_counter() >= deadline_clock:
                    break
                oid = order["order_id"]
                if order["deadline_s"] <= env.time:
                    continue
                options = []
                for v in eligible:
                    uid = v["uav_id"]
                    if (oid, uid) in forbidden_pairs:
                        continue
                    if len(plans[uid]) >= max_stops:
                        continue
                    cache_key = (oid, uid)
                    if cache_key not in ins_cache:
                        locked_count = len(commits[uid][4])
                        other_floor, same_floor = _higher_tier_floors(tier_max_by_uav, uid, target_level)
                        ins_cache[cache_key] = best_insertion(
                            env,
                            v,
                            plans[uid],
                            order,
                            orders_by_id,
                            locked_count,
                            commits[uid],
                            max_stops=max_stops,
                            other_higher_floor=other_floor,
                            same_higher_floor=same_floor,
                            active_urgent_exists=active_urgent_exists,
                        )
                    cand = ins_cache[cache_key]
                    if cand is not None:
                        options.append((cand[0], uid, cand[1]))
                if not options:
                    continue
                if target_level >= 1:
                    idle_options = [opt for opt in options if not plans[opt[1]]]
                    if idle_options:
                        options = idle_options
                options.sort(key=lambda item: (item[0], item[1]))
                if len(options) == 1:
                    regret = 10000.0 - options[0][0]
                else:
                    regret = sum(options[i][0] - options[0][0] for i in range(1, min(k, len(options))))
                slack_boost = max(0.0, 600.0 - (order["deadline_s"] - env.time)) * 0.5
                key = (regret + slack_boost, -options[0][0], -order["deadline_s"])
                if best_choice is None or key > best_choice[0]:
                    best_choice = (key, order, options[0][1], options[0][2])
            if best_choice is None:
                break
            _, chosen_order, chosen_uid, new_stops = best_choice
            plans[chosen_uid] = new_stops
            for ck in [item for item in list(tier_max_by_uav) if item[0] == chosen_uid]:
                del tier_max_by_uav[ck]
            for lvl, eta in _uav_tier_max_etas(
                env, vehicles_by_id[chosen_uid], new_stops, orders_by_id, commits[chosen_uid]
            ).items():
                tier_max_by_uav[(chosen_uid, lvl)] = eta
            tier_remaining.remove(chosen_order)
            remaining.remove(chosen_order)
            inserted.append(chosen_order["order_id"])
            for key in [ck for ck in ins_cache if ck[1] == chosen_uid]:
                del ins_cache[key]
            if len(plans[chosen_uid]) >= max_stops:
                eligible = [v for v in eligible if v["uav_id"] != chosen_uid and len(plans[v["uav_id"]]) < max_stops]
        # Priority Tier Gate: do not fill open UAV capacity with lower-priority orders
        # while a physically feasible higher-priority order is still waiting.
        if target_level >= 1 and any(
            _is_order_potentially_feasible(env, o, all_active, forbidden_pairs) for o in tier_remaining
        ):
            break
    return inserted


def _unlocked_pair_ids(plans, commits):
    pairs = []
    for uid, stops in plans.items():
        locked_count = len(commits[uid][4])
        for st in stops[locked_count:]:
            if st["kind"] == "pickup":
                pairs.append((uid, st["order_id"]))
    return pairs


def _alns_removable_pairs(env, plans, commits):
    flows = env.workflow["orders"]
    return [
        (uid, oid)
        for uid, oid in _unlocked_pair_ids(plans, commits)
        if flows.get(oid, {}).get("priority") == "normal"
    ]


def _remove_pairs(plans, commits, remove_order_ids):
    remove_set = set(remove_order_ids)
    updated = {}
    for uid, stops in plans.items():
        locked_count = len(commits[uid][4])
        head = list(stops[:locked_count])
        tail = [st for st in stops[locked_count:] if st["order_id"] not in remove_set]
        updated[uid] = head + tail
    return updated


def _total_plan_cost(env, plans, orders_by_id, commits, all_candidate_ids):
    assigned = set()
    total = 0.0
    for v in env.vehicles:
        uid = v["uav_id"]
        stops = plans[uid]
        if not stops:
            continue
        res = _eval_plan_for_vehicle(env, v, stops, orders_by_id, commits[uid])
        if res is None:
            return math.inf
        total += res[0]
        for st in stops:
            if st["kind"] == "pickup":
                assigned.add(st["order_id"])
    flows = env.workflow["orders"]
    unassigned_penalty = sum(
        UNASSIGNED_PENALTY[flows.get(oid, {}).get("priority", "normal")]
        for oid in (set(all_candidate_ids) - assigned)
    )
    return unassigned_penalty + total


def pair_alns(
    env,
    plans,
    orders_by_id,
    forbidden_pairs,
    commits,
    candidate_ids,
    budget_s=0.15,
    max_iter=12,
    deadline_clock=None,
):
    """Time-bounded ALNS over unlocked non-urgent (pickup, delivery) pairs."""
    pairs = _alns_removable_pairs(env, plans, commits)
    if len(pairs) < 2:
        return plans
    rng = random.Random(env.config["seed"] * 1000003 + env.time * 37 + env.plan_version)
    started = perf_counter()
    stop_at = started + budget_s
    if deadline_clock is not None:
        stop_at = min(stop_at, deadline_clock)
    current = {uid: list(stops) for uid, stops in plans.items()}
    best = {uid: list(stops) for uid, stops in plans.items()}
    current_cost = best_cost = _total_plan_cost(env, current, orders_by_id, commits, candidate_ids)
    weights = [1.0, 1.0, 1.0]
    k = int(pdptw_config(env).get("regret_k", 2))

    for iteration in range(max_iter):
        if perf_counter() >= stop_at:
            break
        cur_pairs = _alns_removable_pairs(env, current, commits)
        if not cur_pairs:
            break
        op = rng.choices(range(3), weights)[0]
        remove_count = min(len(cur_pairs), max(1, min(3, math.ceil(len(cur_pairs) * 0.4))))
        if op == 0:
            # Random pair removal.
            removed = [oid for _, oid in rng.sample(cur_pairs, remove_count)]
        elif op == 1:
            # Worst-cost pair removal (tightest deadline / longest route contribution).
            scored = sorted(
                cur_pairs,
                key=lambda item: (
                    env.distance(
                        env.workflow["orders"][item[1]]["pickup_node"],
                        orders_by_id[item[1]]["goal"],
                    ),
                    -orders_by_id[item[1]]["deadline_s"],
                ),
                reverse=True,
            )
            removed = [oid for _, oid in scored[:remove_count]]
        else:
            # Shaw relatedness removal based on pickup/delivery spatial proximity.
            _, seed_oid = rng.choice(cur_pairs)
            seed_p = env.workflow["orders"][seed_oid]["pickup_node"]
            seed_d = orders_by_id[seed_oid]["goal"]
            related = sorted(
                cur_pairs,
                key=lambda item: (
                    env.distance(seed_p, env.workflow["orders"][item[1]]["pickup_node"])
                    + env.distance(seed_d, orders_by_id[item[1]]["goal"])
                ),
            )
            removed = [oid for _, oid in related[:remove_count]]

        candidate = _remove_pairs(current, commits, removed)
        reinsert = [orders_by_id[oid] for oid in removed]
        regret_k_insert(env, candidate, reinsert, orders_by_id, forbidden_pairs, commits, k=k, deadline_clock=stop_at)
        cost = _total_plan_cost(env, candidate, orders_by_id, commits, candidate_ids)
        improved = cost < best_cost - 1e-6
        temp = max(1.0, 50.0 * (1.0 - iteration / max(1, max_iter)))
        if cost <= current_cost or (math.isfinite(cost) and rng.random() < math.exp(min(0.0, (current_cost - cost) / temp))):
            current, current_cost = candidate, cost
        if improved:
            best = {uid: list(stops) for uid, stops in candidate.items()}
            best_cost = cost
        weights[op] = 0.8 * weights[op] + 0.2 * (5.0 if improved else 1.0)
    return best


def _base_plans_snapshot(env):
    """Extract each vehicle's current committed stop plan before this planning cycle."""
    plans = {}
    for v in env.vehicles:
        stops = list(v.get("route_stops") or [])
        if not stops and v["cargo"]:
            stops = [{"kind": "delivery", "order_id": o["order_id"], "node": o["goal"]} for o in v["cargo"]]
        plans[v["uav_id"]] = stops
    return plans


def run_rolling_horizon(env):
    """Execute Bi-Layer Rolling-Horizon D-PDPTW scheduling with Energy Feedback."""
    from .reservations import itinerary_stops

    cfg = pdptw_config(env)
    flows = env.workflow["orders"]
    orders_by_id = {o["order_id"]: o for o in env.orders}

    # Expire overdue queued orders before planning.
    for order in list(env.pending_orders()):
        if order["deadline_s"] <= env.time:
            record = flows[order["order_id"]]
            record["plan"] = None
            env._stage(record, "expired", "Hết hạn trước khi được điều phối.")
            env._event("order_expired", "Đơn quá hạn trước khi có chuyến khả thi",
                       order_id=order["order_id"], severity="warning")

    pending = sorted(
        env.pending_orders(),
        key=lambda o: (PRIORITY_LEVEL[flows[o["order_id"]]["priority"]], -o["deadline_s"], -o["release_time_s"]),
        reverse=True,
    )
    if not pending:
        return []

    base_plans = _base_plans_snapshot(env)
    prior_assigned = {
        st["order_id"]: uid
        for uid, stops in base_plans.items()
        for st in stops
        if st["kind"] == "pickup"
    }
    commits = {v["uav_id"]: _commit_eval_state(env, v, orders_by_id) for v in env.vehicles}

    # Preempt unlocked orders queued behind another stop or outranked by higher-priority pending/active orders.
    highest_pending_level = max(
        (PRIORITY_LEVEL[flows[o["order_id"]]["priority"]] for o in pending),
        default=-1,
    )
    highest_active_level = max(
        (
            PRIORITY_LEVEL[flows[o["order_id"]]["priority"]]
            for o in env.orders
            if o["state"] != "delivered" and flows[o["order_id"]]["phase"] not in ("confirmed", "expired", "failed", "canceled")
        ),
        default=-1,
    )
    highest_waiting_or_active = max(highest_pending_level, highest_active_level)
    reoptimized_base = {}
    reinsert_pool = []
    released_ids = set()
    for v in env.vehicles:
        uid = v["uav_id"]
        stops = base_plans[uid]
        locked_count = len(commits[uid][4])
        head = list(stops[:locked_count])
        tail = list(stops[locked_count:])
        if not tail:
            reoptimized_base[uid] = head
            continue
        front_oid = stops[0]["order_id"] if stops else None
        release_here = set()
        for st in tail:
            if st["kind"] == "pickup":
                oid = st["order_id"]
                lvl = PRIORITY_LEVEL[flows[oid]["priority"]]
                if oid != front_oid or lvl < highest_waiting_or_active:
                    release_here.add(oid)
        if release_here:
            released_ids.update(release_here)
            for oid in release_here:
                reinsert_pool.append(orders_by_id[oid])
            reoptimized_base[uid] = head + [st for st in tail if st["order_id"] not in release_here]
        else:
            reoptimized_base[uid] = head + tail

    combined_by_id = {o["order_id"]: o for o in reinsert_pool}
    for o in pending:
        combined_by_id.setdefault(o["order_id"], o)
    combined = sorted(
        combined_by_id.values(),
        key=lambda o: (PRIORITY_LEVEL[flows[o["order_id"]]["priority"]], -o["deadline_s"], -o["release_time_s"]),
        reverse=True,
    )

    started = perf_counter()
    total_budget = float(cfg.get("total_time_budget_s", 1.2))
    upper_budget = float(cfg.get("upper_time_budget_s", 0.25))
    alns_budget = float(cfg.get("alns_time_budget_s", 0.15))
    total_deadline = started + total_budget
    feedback_deadline = started + total_budget * 0.75
    max_window = int(cfg.get("max_window_orders", 16))
    window = combined[:max_window]

    # Orders already kept in unlocked tails cannot be pulled back unless released above.
    unlocked_assigned_ids = {
        st["order_id"]
        for v in env.vehicles
        for st in reoptimized_base[v["uav_id"]][len(commits[v["uav_id"]][4]):]
        if st["kind"] == "pickup"
    }
    candidate_ids = {o["order_id"] for o in window} | unlocked_assigned_ids
    forbidden_pairs = set()
    rejection_reasons = {}
    validated_plans = None
    validated_reservations = None
    feedback_rounds = min(4, len(env.vehicles) + 1)
    dp_stats = env.workflow.setdefault("dpdptw", {"energy_feedback_reroutes": 0, "speed_adjustments": 0, "rolling_cycles": 0})
    dp_stats["rolling_cycles"] += 1

    for round_idx in range(feedback_rounds):
        if round_idx > 0 and perf_counter() >= total_deadline:
            break
        plans = {uid: list(stops) for uid, stops in reoptimized_base.items()}
        regret_k_insert(
            env,
            plans,
            window,
            orders_by_id,
            forbidden_pairs,
            commits,
            k=int(cfg.get("regret_k", 2)),
            deadline_clock=min(total_deadline, perf_counter() + upper_budget),
        )
        upper_solver = str(cfg.get("upper_solver", "alns")).lower()
        if upper_solver == "alns" and perf_counter() < started + 0.4:
            plans = pair_alns(
                env,
                plans,
                orders_by_id,
                forbidden_pairs,
                commits,
                candidate_ids,
                budget_s=alns_budget,
                max_iter=int(cfg.get("alns_iterations", 12)),
                deadline_clock=min(total_deadline, started + 0.4),
            )
        elif upper_solver == "tabu" and perf_counter() < started + 0.4:
            from .metaheuristics import pair_tabu_search

            plans = pair_tabu_search(
                env,
                plans,
                orders_by_id,
                forbidden_pairs,
                commits,
                candidate_ids,
                budget_s=alns_budget,
                max_iter=int(cfg.get("tabu_iterations", 16)),
                tabu_tenure=int(cfg.get("tabu_tenure", 5)),
                deadline_clock=min(total_deadline, started + 0.4),
            )
        elif upper_solver == "ga" and perf_counter() < started + 0.4:
            from .metaheuristics import pair_genetic_algorithm

            plans = pair_genetic_algorithm(
                env,
                plans,
                orders_by_id,
                forbidden_pairs,
                commits,
                candidate_ids,
                budget_s=alns_budget,
                pop_size=int(cfg.get("ga_pop_size", 10)),
                generations=int(cfg.get("ga_generations", 8)),
                mutation_rate=float(cfg.get("ga_mutation_rate", 0.35)),
                deadline_clock=min(total_deadline, started + 0.4),
            )
        elif upper_solver in ("regret2", "none"):
            pass
        elif perf_counter() < started + 0.4:
            raise ValueError(f"Unknown D-PDPTW upper_solver: {upper_solver!r}")

        # Lower Layer: Prioritized Planning + Terminal Resource Locking + Speed Modulation.
        # Strict priority tier order first; within same tier, airborne/committed then longest mission first.
        def uav_priority(v):
            uid = v["uav_id"]
            stops = plans[uid]
            prio_rank = min(
                ({"urgent": 0, "important": 1, "normal": 2}[flows[s["order_id"]]["priority"]] for s in stops),
                default=3,
            )
            tier_etas = _uav_tier_max_etas(env, v, stops, orders_by_id, commits[uid])
            top_lvl = 2 - prio_rank if prio_rank < 3 else -1
            tier_eta = tier_etas.get(top_lvl, 0.0)
            if not math.isfinite(tier_eta):
                tier_eta = 0.0
            earliest = min(
                (orders_by_id[s["order_id"]]["deadline_s"] for s in stops if s["kind"] == "delivery"),
                default=math.inf,
            )
            return (
                prio_rank,
                not bool(v["cargo"] or v["edge"] or v["service"]),
                -tier_eta,
                earliest,
                v["energy_wh"] / max(1e-6, v["battery_wh"]),
                uid,
            )

        ordered_vehicles = sorted(env.vehicles, key=uav_priority)
        accepted_res = {}
        actual_tier_max_by_uav = {}
        terminal_locks = {}
        feedback_triggered = False

        # Parked/idle vehicles without routes still reserve their physical stand coordinates.
        static_obstacles = {}
        for v in env.vehicles:
            uid = v["uav_id"]
            if not plans[uid]:
                static_obstacles[uid] = [
                    (env.time, env.config["horizon_s"] + 1, v["position"], v["position"], "parked")
                ]

        for v_idx, v in enumerate(ordered_vehicles):
            uid = v["uav_id"]
            while plans[uid]:
                stops = plans[uid]
                other_paths = [
                    accepted_res[other["uav_id"]]["segments"]
                    if other["uav_id"] in accepted_res
                    else static_obstacles.get(
                        other["uav_id"],
                        env.reservations[other["uav_id"]]["segments"]
                        if other["uav_id"] in env.reservations
                        else [(env.time, env.time + 2, other["position"], other["position"], "parked")],
                    )
                    for other in env.vehicles
                    if other is not v
                ]
                new_for_uav = {
                    st["order_id"]
                    for st in stops
                    if st["kind"] == "pickup" and prior_assigned.get(st["order_id"]) != uid
                }
                mutable_for_uav = new_for_uav | {
                    st["order_id"]
                    for st in stops[len(commits[uid][4]):]
                    if st["kind"] == "pickup" and st["order_id"] in released_ids
                }
                remaining_uavs = max(1, len(ordered_vehicles) - v_idx)
                now = perf_counter()
                has_urgent_stop = any(flows[st["order_id"]]["priority"] == "urgent" for st in stops)
                min_slice = 0.65 if has_urgent_stop else 0.35
                uav_deadline = now + max(min_slice, (total_deadline - now) / remaining_uavs)
                plan, reason = itinerary_stops(
                    env,
                    v,
                    stops,
                    other_paths,
                    orders_by_id,
                    terminal_locks=terminal_locks,
                    deadlines=True,
                    check_new_deadlines_only=new_for_uav,
                    deadline_clock=uav_deadline,
                )
                if plan is not None:
                    violating = []
                    for oid, eta in plan.get("deliveries", {}).items():
                        if oid not in mutable_for_uav:
                            continue
                        lvl = PRIORITY_LEVEL[flows[oid]["priority"]]
                        if lvl >= 2:
                            continue
                        other_actual = max(
                            (t for (u, l), t in actual_tier_max_by_uav.items() if u != uid and l > lvl),
                            default=None,
                        )
                        same_actual = max(
                            (t for (u, l), t in actual_tier_max_by_uav.items() if u == uid and l > lvl),
                            default=None,
                        )
                        if (
                            (other_actual is not None and eta <= other_actual + LOWER_LAYER_DIFF_MARGIN_S)
                            or (same_actual is not None and eta <= same_actual + 0.5)
                        ):
                            violating.append((lvl, oid))
                    if violating:
                        violating.sort()
                        shed_oid = violating[0][1]
                        forbidden_pairs.add((shed_oid, uid))
                        rejection_reasons.setdefault(shed_oid, "priority_order")
                        plans[uid] = [st for st in stops if st["order_id"] != shed_oid]
                        continue
                    accepted_res[uid] = plan
                    for pad, s_t, e_t in plan.get("terminal_slots", ()):
                        terminal_locks.setdefault(pad, []).append((s_t, e_t))
                    for oid, eta in plan.get("deliveries", {}).items():
                        lvl = PRIORITY_LEVEL[flows[oid]["priority"]]
                        actual_tier_max_by_uav[(uid, lvl)] = max(
                            actual_tier_max_by_uav.get((uid, lvl), -math.inf), float(eta)
                        )
                    break

                # Shed lowest-priority newly inserted or released order first so urgent/important orders stay protected.
                removable = sorted(
                    (
                        st["order_id"]
                        for st in reversed(stops[len(commits[uid][4]):])
                        if st["kind"] == "pickup" and st["order_id"] in mutable_for_uav
                    ),
                    key=lambda oid: PRIORITY_LEVEL[flows[oid]["priority"]],
                )
                if removable:
                    rejected_oid = removable[0]
                    forbidden_pairs.add((rejected_oid, uid))
                    rejection_reasons.setdefault(rejected_oid, reason)
                    if reason == "energy_reserve":
                        dp_stats["energy_feedback_reroutes"] += 1
                        env._event(
                            "energy_feedback",
                            f"{rejected_oid} · Phản hồi năng lượng từ tầng dưới: {uid} không đủ dự phòng pin sau né xung đột, chuyển sang UAV khác",
                            order_id=rejected_oid,
                            uav_id=uid,
                            severity="warning",
                            payload={"reason": reason},
                        )
                    else:
                        env._event(
                            "reservation_feedback",
                            f"{rejected_oid} · Tầng dưới từ chối đặt chỗ trên {uid} ({reason}), trả về tầng trên phân bổ lại",
                            order_id=rejected_oid,
                            uav_id=uid,
                            severity="info",
                            payload={"reason": reason},
                        )
                    if round_idx + 1 < feedback_rounds and perf_counter() < feedback_deadline:
                        feedback_triggered = True
                        break
                    plans[uid] = [st for st in stops if st["order_id"] != rejected_oid]
                    continue

                for oid in mutable_for_uav:
                    forbidden_pairs.add((oid, uid))
                    rejection_reasons.setdefault(oid, reason)
                plans[uid] = list(reoptimized_base[uid])
                if not plans[uid]:
                    break
                if round_idx + 1 < feedback_rounds and perf_counter() < feedback_deadline:
                    feedback_triggered = True
                break
            if feedback_triggered:
                break

        if not feedback_triggered:
            validated_plans = plans
            validated_reservations = accepted_res
            break

    if validated_plans is None:
        return []

    # Commit validated plans & reservations to environment.
    dispatched = []
    any_change = any(validated_plans[v["uav_id"]] != base_plans[v["uav_id"]] for v in env.vehicles)
    if any_change:
        env._version("dpdptw_rolling_horizon")

    for v in env.vehicles:
        uid = v["uav_id"]
        stops = validated_plans[uid]
        old_stops = base_plans[uid]
        if not stops or uid not in validated_reservations:
            if old_stops and not v["cargo"]:
                env.reservations.pop(uid, None)
                v["route_stops"] = []
                env._sync_vehicle_fields(v)
            continue
        plan = validated_reservations[uid]
        env.reservations[uid] = plan
        v["route_stops"] = stops
        v["charging"] = False
        env._sync_vehicle_fields(v)

        newly_added_ids = [
            st["order_id"]
            for st in stops
            if st["kind"] == "pickup" and prior_assigned.get(st["order_id"]) != uid
        ]
        # Clean up any unlocked orders that were reassigned away from their previous UAV.
        for oid in newly_added_ids:
            old_uid = prior_assigned.get(oid)
            if old_uid and old_uid != uid:
                for trip in reversed(env.trips):
                    if trip["uav_id"] == old_uid and trip["end_time_s"] is None and oid in trip["order_ids"]:
                        trip["order_ids"].remove(oid)
                        break
        if newly_added_ids:
            # Also refresh stored plan/ETA for retained orders on this UAV if its stop sequence changed.
            if stops != old_stops:
                for st in stops:
                    if st["kind"] == "pickup" and st["order_id"] not in newly_added_ids:
                        oid_ret = st["order_id"]
                        flows[oid_ret]["plan"] = env._proposal(orders_by_id[oid_ret], v, plan, None)
            # Ensure an active trip record exists and append newly assigned order IDs.
            active_trip = next(
                (t for t in reversed(env.trips) if t["uav_id"] == uid and t["end_time_s"] is None),
                None,
            )
            if active_trip is None:
                env.trips.append(
                    dict(
                        trip_id=f"trip-{len(env.trips)}",
                        uav_id=uid,
                        start_time_s=env.time,
                        end_time_s=None,
                        order_ids=list(newly_added_ids),
                    )
                )
            else:
                for oid in newly_added_ids:
                    if oid not in active_trip["order_ids"]:
                        active_trip["order_ids"].append(oid)

            for oid in newly_added_ids:
                order = orders_by_id[oid]
                flow = flows[oid]
                alternate = (
                    env._alternative(order, v, plan)
                    if len(stops) == 2 and len(newly_added_ids) <= 2 and perf_counter() < total_deadline
                    else None
                )
                flow["plan"] = env._proposal(order, v, plan, alternate)
                env._stage(flow, "to_pickup")
                if v["edge"] is None and v["node"] == flow["pickup_node"] and v["service"] == 0 and stops[0]["order_id"] == oid:
                    v.update(state="pickup", service=service_time(env))
                    env._stage(flow, "pickup")
                old_uid = prior_assigned.get(oid)
                is_dynamic = bool(v["edge"] or v["cargo"] or len(old_stops) > 0 or old_uid)
                if old_uid and old_uid != uid:
                    msg = f"{oid} · Chuyển từ {old_uid} sang {uid} sau tái tối ưu ALNS"
                elif is_dynamic:
                    msg = f"{oid} · Chèn động vào lộ trình {uid} (Regret-k / ALNS)"
                elif sum(s["kind"] == "pickup" for s in stops) > 1:
                    msg = f"Gom {sum(s['kind'] == 'pickup' for s in stops)} đơn theo chuỗi PDPTW"
                else:
                    msg = "Tự điều phối và đặt chỗ tuyến bay"
                env._event(
                    "mission_dispatched",
                    msg,
                    order_id=oid,
                    uav_id=uid,
                    severity="info",
                    payload=dict(
                        priority=flow["priority"],
                        pickup_node=flow["pickup_node"],
                        goal=order["goal"],
                        eta_s=flow["plan"]["eta_s"],
                        energy_wh=flow["plan"]["estimated_wh"],
                        rerouted=plan.get("rerouted", False),
                        speed_adjusted=plan.get("speed_adjusted", False),
                        dynamic_insertion=is_dynamic,
                    ),
                )
                if plan.get("rerouted"):
                    env._event(
                        "mission_replanned",
                        f"{oid} · Đổi tuyến tránh xung đột hành lang",
                        order_id=oid,
                        uav_id=uid,
                        severity="info",
                    )
                if plan.get("speed_adjusted"):
                    dp_stats["speed_adjustments"] += 1
                    env._event(
                        "speed_adjusted",
                        f"{oid} · Điều chỉnh tốc độ bay trên hành lang để giữ giãn cách",
                        order_id=oid,
                        uav_id=uid,
                        severity="info",
                    )
                dispatched.append(oid)

    # Requeue any pending order in to_pickup/pickup that is no longer in any UAV's route_stops.
    active_pickup_ids = {
        st["order_id"]
        for v in env.vehicles
        for st in (v.get("route_stops") or [])
        if st["kind"] == "pickup"
    }
    for order in env.orders:
        oid = order["order_id"]
        if order["state"] == "pending":
            flow = flows[oid]
            if flow["phase"] in ("to_pickup", "pickup") and oid not in active_pickup_ids:
                flow["plan"] = None
                env._stage(flow, "queued", "Chờ điều phối lại sau khi cập nhật lịch.")
                for trip in env.trips:
                    if trip["end_time_s"] is None and oid in trip["order_ids"]:
                        trip["order_ids"].remove(oid)

    # Update queue reasons for remaining pending orders without stalling on large batches.
    dispatched_set = set(dispatched)
    ready_uavs = [v for v in env.vehicles if can_accept_dynamic_insertion(env, v)]
    detailed_queue = len(pending) <= 12
    active_nonterminal = [
        flows[o["order_id"]]["priority"]
        for o in env.orders
        if o["state"] != "delivered" and flows[o["order_id"]]["phase"] not in ("confirmed", "expired", "failed", "canceled")
    ]
    has_undelivered_urgent = "urgent" in active_nonterminal
    has_undelivered_important = "important" in active_nonterminal
    for order in pending:
        oid = order["order_id"]
        if oid in dispatched_set:
            continue
        record = flows[oid]
        if record["phase"] not in ("queued", "approval"):
            continue
        record["plan"] = None
        prio = record["priority"]
        if rejection_reasons.get(oid) == "energy_reserve":
            reason = "Chờ UAV đủ pin dự phòng an toàn (15%) sau khi tính toán tránh xung đột."
        elif prio != "urgent" and (rejection_reasons.get(oid) == "priority_order" or has_undelivered_urgent):
            reason = "Đang ưu tiên giao xong toàn bộ đơn Khẩn cấp trước."
        elif prio == "normal" and (rejection_reasons.get(oid) == "priority_order" or has_undelivered_important):
            reason = "Đang ưu tiên giao xong toàn bộ đơn Quan trọng trước."
        elif detailed_queue:
            reason = env._queue_reason(order, ready_uavs)
        else:
            reason = "Đang xếp hàng chờ cửa sổ điều phối tiếp theo."
        if reason != record["reason"]:
            env._event("order_waiting", reason, order_id=oid, severity="info")
        env._stage(record, "queued", reason)

    return dispatched

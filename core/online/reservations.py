"""Time-expanded corridor planning against explicit space-time reservations.

All times are absolute simulation seconds. Integer edge tails match the engine.
Plans are advisory; the independent joint shield still validates actual actions.
"""

import heapq
import math
from time import perf_counter
from core.coordination.separation import separation


def motion(env, a, b, start, speed):
    duration = env.distance(a, b) / speed
    ticks = env.travel_ticks(env.distance(a, b), speed)
    p, q = env.nodes[a], env.nodes[b]
    whole = ticks - 1
    middle = [x + (y - x) * whole / duration for x, y in zip(p, q)]
    result = [(start + whole, start + ticks, middle, q, "flying")]
    if whole:
        result.insert(0, (start, start + whole, p, middle, "flying"))
    return result


def _committed(parts):
    # Same conservative endpoint hold as the joint shield.
    return list(parts) + [(p[1], p[1] + 21, p[3], p[3], "endpoint")
                          for p in parts if p[4] == "flying"]


def _bounds(segment):
    a, b = segment[2:4]
    return tuple(min(a[k], b[k]) for k in range(3)), tuple(max(a[k], b[k]) for k in range(3))


def _cells(low, high, padding=0):
    for x in range(math.floor((low[0]-padding)/32), math.floor((high[0]+padding)/32)+1):
        for y in range(math.floor((low[1]-padding)/32), math.floor((high[1]+padding)/32)+1):
            yield x, y


class _CampusReservations:
    """Swept XY buckets, then exact time/AABB and continuous narrow phase.

    Built once per candidate leg, reused for every departure delay. Buckets
    include the separation margin; they never substitute for the distance test.
    """
    def __init__(self, paths, required):
        self.required = required
        self.buckets = {}
        for path in paths:
            for segment in _committed(path):
                low, high = _bounds(segment)
                entry = (segment, low, high)
                for cell in _cells(low, high, required+1e-7):
                    self.buckets.setdefault(cell, []).append(entry)

    def safe(self, segments):
        required = self.required
        for segment in _committed(segments):
            low, high = _bounds(segment)
            seen = set()
            for cell in _cells(low, high):
                for entry in self.buckets.get(cell, ()):
                    if id(entry) in seen:
                        continue
                    seen.add(id(entry))
                    other, other_low, other_high = entry
                    if other[0] > segment[1] or other[1] < segment[0]:
                        continue
                    if any(low[k]-other_high[k]>=required or other_low[k]-high[k]>=required for k in range(3)):
                        continue
                    if separation([segment], [other]) < required:
                        return False
        return True


def safe(env, segments, reservations, campus_index=None):
    if not segments:
        return True
    required = env.config["separation_m"] - 1e-7
    if env.config.get("map_id") == "utc-campus":
        return (campus_index or _CampusReservations(reservations, required)).safe(segments)
    for segment in segments:
        lo, hi, a, b, _ = segment
        for path in reservations:
            for other in path:
                if other[0] > hi or other[1] < lo:
                    continue
                c, d = other[2], other[3]
                if any(max(min(a[k], b[k])-max(c[k], d[k]), min(c[k], d[k])-max(a[k], b[k])) >= required for k in range(3)):
                    continue
                if separation([segment], [other]) < required:
                    return False
    return True


def _campus_penalized_route(env, start, goal, penalties):
    """Dijkstra on the campus graph with soft penalties on conflicted edges."""
    blocked = {v["home"] for v in env.vehicles if v["home"] not in (start, goal)}
    distances = {start: 0.0}
    previous = {}
    queue = [(0.0, start)]
    while queue:
        cost, node = heapq.heappop(queue)
        if cost != distances[node]:
            continue
        if node == goal:
            path = [goal]
            while path[-1] != start:
                path.append(previous[path[-1]])
            return path[::-1]
        for nxt in env.adj[node]:
            if nxt in blocked:
                continue
            edge = tuple(sorted((node, nxt)))
            if edge in env.closed:
                continue
            step_cost = env.distance(node, nxt) * penalties.get(edge, 1.0)
            value = cost + step_cost
            if value < distances.get(nxt, math.inf):
                distances[nxt] = value
                previous[nxt] = node
                heapq.heappush(queue, (value, nxt))
    return []


def _campus_try_spatial(env, spatial, start, goal, time, speed, limit, service, reservations, index, max_delay):
    if not spatial:
        return None, math.inf
    for delay in range(max_delay + 1):
        at = time
        path = []
        parts = []
        for _ in range(delay):
            wait = [(at, at + 1, env.nodes[start], env.nodes[start], "waiting")]
            path.append((at, start, start, wait))
            parts.extend(wait)
            at += 1
        for a, b in zip(spatial, spatial[1:]):
            move = motion(env, a, b, at, speed)
            path.append((at, a, b, move))
            parts.extend(move)
            at = move[-1][1]
        if at > limit:
            break
        hold = [(at, at + max(1, service), env.nodes[goal], env.nodes[goal], "service")]
        if safe(env, parts + hold, reservations, campus_index=index):
            return path, at
    return None, math.inf


def _campus_conflict_edges(env, spatial, time, speed, index):
    at = time
    conflicted = set()
    for a, b in zip(spatial, spatial[1:]):
        move = motion(env, a, b, at, speed)
        if not index.safe(move):
            conflicted.add(tuple(sorted((a, b))))
        at = move[-1][1]
    return conflicted


def leg(env, vehicle, start, goal, time, reservations, service=0):
    """Earliest collision-free arrival with WAIT and continuous edge checks."""
    speed = vehicle["speed_mps"] * vehicle["slow"]
    limit = min(env.config["horizon_s"], time + env.config.get("reservation_leg_limit_s", 120))
    lower = (env.campus_lower_ticks(goal,speed)
             if env.config.get("map_id")=="utc-campus" else
             {n: env.route_timing(n, goal, speed)[1] for n in env.nodes})
    if not math.isfinite(lower[start]) or time + lower[start] > limit:
        return None, math.inf
    if any(
        any(
            p[0] <= time and p[1] >= limit and p[2] == p[3] == env.nodes[goal]
            for p in route
        )
        for route in reservations
    ):
        return None, math.inf
    if env.config.get("map_id") == "utc-campus":
        # Try shortest spatial route with zero delay first; if conflicted,
        # compare waiting against penalized alternate corridors/tiers.
        _, spatial = env.route(start, goal)
        if not spatial:
            return None, math.inf
        index = _CampusReservations(reservations, env.config["separation_m"] - 1e-7)
        path, arrival = _campus_try_spatial(
            env, spatial, start, goal, time, speed, limit, service, reservations, index, 0
        )
        if path is not None:
            return path, arrival
        max_delay = min(180, int(limit - time - lower[start]))
        best_path, best_arrival = _campus_try_spatial(
            env, spatial, start, goal, time, speed, limit, service, reservations, index, max_delay
        )
        seen_paths = {tuple(spatial)}
        penalties = {}

        def penalize(candidate_path, conflicted_edges):
            hot_nodes = {n for edge in conflicted_edges for n in edge}
            for edge in conflicted_edges:
                penalties[edge] = 1000.0
            for node in hot_nodes:
                for nxt in env.adj[node]:
                    edge = tuple(sorted((node, nxt)))
                    penalties[edge] = max(penalties.get(edge, 1.0), 50.0)
            for a, b in zip(candidate_path, candidate_path[1:]):
                if abs(env.nodes[a][2] - env.nodes[b][2]) < 1e-7:
                    edge = tuple(sorted((a, b)))
                    penalties.setdefault(edge, 3.0)

        penalize(spatial, _campus_conflict_edges(env, spatial, time, speed, index))
        for _ in range(3):
            if not penalties:
                break
            alt = _campus_penalized_route(env, start, goal, penalties)
            if not alt or tuple(alt) in seen_paths:
                break
            seen_paths.add(tuple(alt))
            alt_ticks = sum(env.travel_ticks(env.distance(a, b), speed) for a, b in zip(alt, alt[1:]))
            cap = min(limit, best_arrival - 1) if math.isfinite(best_arrival) else limit
            alt_max_delay = min(180, int(cap - time - alt_ticks))
            if alt_max_delay >= 0:
                cand_path, cand_arrival = _campus_try_spatial(
                    env, alt, start, goal, time, speed, cap, service, reservations, index, alt_max_delay
                )
                if cand_path is not None and cand_arrival < best_arrival:
                    best_path, best_arrival = cand_path, cand_arrival
                    if cand_path[0][1] != cand_path[0][2]:
                        break
            conflicted_alt = _campus_conflict_edges(env, alt, time, speed, index)
            if not conflicted_alt:
                break
            penalize(alt, conflicted_alt)
        return best_path, best_arrival
    queue = [(time + lower[start], lower[start], time, start, [])]
    seen = set()
    while queue:
        estimate, _, at, node, path = heapq.heappop(queue)
        if estimate > limit:
            break
        if (at, node) in seen:
            continue
        seen.add((at, node))
        if node == goal:
            hold = [
                (at, at + max(1, service), env.nodes[node], env.nodes[node], "service")
            ]
            if safe(env, hold, reservations):
                return path, at
        if at >= limit:
            continue
        for nxt in [node] + env.adj[node]:
            if nxt != node and any(
                v["home"] == nxt and v["uav_id"] != vehicle["uav_id"]
                for v in env.vehicles
            ):
                continue
            if nxt != node and tuple(sorted((node, nxt))) in env.closed:
                continue
            segments = (
                [(at, at + 1, env.nodes[node], env.nodes[node], "waiting")]
                if nxt == node
                else motion(env, node, nxt, at, speed)
            )
            end = segments[-1][1]
            if (
                end + lower[nxt] <= limit
                and (end, nxt) not in seen
                and safe(env, segments, reservations)
            ):
                heapq.heappush(
                    queue,
                    (
                        end + lower[nxt],
                        lower[nxt],
                        end,
                        nxt,
                        path + [(at, node, nxt, segments)],
                    ),
                )
    return None, math.inf


def itinerary(
    env, vehicle, orders, reservations, start=None, pickup=True, deadlines=True,
    collection=None,
):
    node = start or vehicle["home"]
    at = env.time
    parcel_mass = sum(o["mass_kg"] for o in orders)
    if parcel_mass > vehicle["capacity_kg"] + 1e-9:
        return None
    load = 0.0 if collection is not None else parcel_mass
    energy = 0.0
    segments, actions, deliveries, edges = [], {}, {}, []
    if not pickup:
        if vehicle["edge"]:
            forecast = env._forecast(vehicle, 0)
            prefix = forecast[:-1]
            segments.extend(
                [(env.time + a, env.time + b, p, q, k) for a, b, p, q, k in prefix]
            )
            at += prefix[-1][1]
            energy += env.power(vehicle, True) * prefix[-1][1] / 3600
            node = vehicle["edge"]["to"]
        elif vehicle["service"] and vehicle["state"] == "pickup" and collection is None:
            at += vehicle["service"]
            segments.append((env.time, at, env.nodes[node], env.nodes[node], "pickup"))
            energy += (20 + 8 * load) * vehicle["service"] / 3600
        if not safe(env, segments, reservations):
            return None
    if pickup:
        segments.append((at, at + 2, env.nodes[node], env.nodes[node], "pickup"))
        if not safe(env, segments, reservations):
            return None
        energy += (20 + 8 * load) * 2 / 3600
        at += 2
    def travel(goal, service):
        nonlocal node, at, energy
        path, arrival = leg(env, vehicle, node, goal, at, reservations, service)
        if path is None:
            return False
        for depart, a, b, parts in path:
            duration = parts[-1][1] - depart
            moving = a != b
            speed = vehicle["speed_mps"] * vehicle["slow"] if moving else 0
            if moving:
                edges.append([a, b])
            if moving or a != vehicle["home"]:
                energy += (20 + 8 * load + 0.2 * speed**2) * duration / 3600
            actions[str(depart)] = 0 if not moving else env.adj[a].index(b) + 1
            segments.extend(parts)
        node, at = goal, arrival
        return True

    if collection is not None:
        handling = vehicle["service"] if vehicle["state"] == "pickup" else 2
        if not travel(collection, handling):
            return None
        segments.append((at, at + handling, env.nodes[node], env.nodes[node], "pickup"))
        energy += 20 * handling / 3600
        load = parcel_mass
        at += handling
    goals = list(dict.fromkeys(o["goal"] for o in orders)) + [vehicle["home"]]
    for index, goal in enumerate(goals):
        final = index == len(goals) - 1
        if not travel(goal, 0 if final else 2):
            return None
        if not final:
            delivered = [o for o in orders if o["goal"] == goal]
            at += 2
            if deadlines and any(at > o["deadline_s"] for o in delivered):
                return None
            segments.append((at - 2, at, env.nodes[node], env.nodes[node], "delivery"))
            energy += (20 + 8 * load) * 2 / 3600
            load -= sum(o["mass_kg"] for o in delivered)
            deliveries.update({o["order_id"]: at for o in delivered})
    segments.append(
        (
            at,
            max(at + 1, env.config["horizon_s"] + 1),
            env.nodes[node],
            env.nodes[node],
            "parked",
        )
    )
    if not safe(env, segments[-1:], reservations):
        return None
    buffer = (
        (20 + 8 * sum(o["mass_kg"] for o in orders))
        * env.config.get("planning_wait_budget_s", 0)
        / 3600
        if pickup or collection is not None and deadlines
        else 0
    )
    if energy + buffer + vehicle["reserve_wh"] > vehicle["energy_wh"] + 1e-9:
        return None
    return dict(
        segments=segments,
        actions=actions,
        energy_wh=energy,
        finish=at,
        deliveries=deliveries,
        edges=edges,
    )


def _terminal_free(terminal_locks, node, start_s, end_s):
    if not terminal_locks or end_s <= start_s:
        return True
    for lock_start, lock_end in terminal_locks.get(node, ()):
        if start_s < lock_end and end_s > lock_start:
            return False
    return True


def _campus_directed_route(env, start, goal, extra_penalties=None):
    """Dijkstra on the campus graph with directed altitude-tier bias and penalties."""
    blocked = {v["home"] for v in env.vehicles if v["home"] not in (start, goal)}
    dp_cfg = env.config.get("dpdptw") or (env.config.get("campus") or {}).get("dpdptw") or {}
    tier_bias = bool(dp_cfg.get("directional_tier_bias", False))
    penalties = extra_penalties or {}
    distances = {start: 0.0}
    previous = {}
    queue = [(0.0, start)]
    while queue:
        cost, node = heapq.heappop(queue)
        if cost != distances[node]:
            continue
        if node == goal:
            path = [goal]
            while path[-1] != start:
                path.append(previous[path[-1]])
            return path[::-1]
        pa = env.nodes[node]
        for nxt in env.adj[node]:
            if nxt in blocked:
                continue
            edge = tuple(sorted((node, nxt)))
            if edge in env.closed:
                continue
            pb = env.nodes[nxt]
            factor = penalties.get(edge, 1.0)
            if tier_bias and abs(pa[2] - pb[2]) < 1e-7:
                delta_xy = (pb[0] - pa[0]) + (pb[1] - pa[1])
                if pa[2] < 50.0 and delta_xy < -1e-6:
                    factor *= 1.35
                elif 50.0 <= pa[2] < 85.0 and delta_xy > 1e-6:
                    factor *= 1.35
                elif pa[2] >= 85.0:
                    factor *= 1.05
            value = cost + env.distance(node, nxt) * factor
            if value < distances.get(nxt, math.inf):
                distances[nxt] = value
                previous[nxt] = node
                heapq.heappush(queue, (value, nxt))
    return []


def _campus_try_path(
    env,
    spatial,
    start,
    goal,
    time,
    speed,
    limit,
    service,
    reservations,
    index,
    max_delay,
    terminal_locks=None,
):
    if not spatial:
        return None, math.inf
    for delay in range(max_delay + 1):
        at = time
        path = []
        parts = []
        for _ in range(delay):
            wait = [(at, at + 1, env.nodes[start], env.nodes[start], "waiting")]
            path.append((at, start, start, wait))
            parts.extend(wait)
            at += 1
        for a, b in zip(spatial, spatial[1:]):
            move = motion(env, a, b, at, speed)
            path.append((at, a, b, move))
            parts.extend(move)
            at = move[-1][1]
        if at > limit:
            break
        if service > 0 and not _terminal_free(terminal_locks, goal, at, at + service):
            continue
        hold = [(at, at + max(1, service), env.nodes[goal], env.nodes[goal], "service")]
        if safe(env, parts + hold, reservations, campus_index=index):
            return path, at
    return None, math.inf


def leg_with_speed(
    env,
    vehicle,
    start,
    goal,
    time,
    reservations,
    service=0,
    terminal_locks=None,
    deadline_clock=None,
):
    """Earliest collision-free leg supporting speed modulation, tier routing, and terminal locks."""
    base_speed = vehicle["speed_mps"] * vehicle["slow"]
    dp_cfg = env.config.get("dpdptw") or (env.config.get("campus") or {}).get("dpdptw") or {}
    speed_factors = list(dp_cfg.get("speed_factors", [1.0]))
    if 1.0 not in speed_factors:
        speed_factors.insert(0, 1.0)
    limit = min(env.config["horizon_s"], time + env.config.get("reservation_leg_limit_s", 120))
    if start == goal:
        if service <= 0:
            return [], time, base_speed, False, False
        if vehicle["edge"] and not _terminal_free(terminal_locks, goal, time, time + service):
            return None, math.inf, base_speed, False, False
        max_wait = 0 if vehicle["edge"] else min(120, max(0, int(limit - time - service)))
        for delay in range(max_wait + 1):
            at = time + delay
            if not _terminal_free(terminal_locks, goal, at, at + service):
                continue
            parts = [
                (t, t + 1, env.nodes[start], env.nodes[start], "waiting")
                for t in range(time, at)
            ]
            hold = [(at, at + service, env.nodes[goal], env.nodes[goal], "service")]
            if safe(env, parts + hold, reservations):
                wait_path = [(t, start, start, [seg]) for t, seg in zip(range(time, at), parts)]
                return wait_path, at, base_speed, False, False
        return None, math.inf, base_speed, False, False

    if env.config.get("map_id") != "utc-campus":
        path, arrival = leg(env, vehicle, start, goal, time, reservations, service)
        return path, arrival, base_speed, False, False

    lower = env.campus_lower_ticks(goal, base_speed)
    if not math.isfinite(lower[start]) or time + lower[start] > limit:
        return None, math.inf, base_speed, False, False
    if any(
        any(
            p[0] <= time and p[1] >= limit and p[2] == p[3] == env.nodes[goal]
            for p in route
        )
        for route in reservations
    ):
        return None, math.inf, base_speed, False, False

    spatial = _campus_directed_route(env, start, goal)
    if not spatial:
        return None, math.inf, base_speed, False, False
    index = _CampusReservations(reservations, env.config["separation_m"] - 1e-7)

    # Fast-path: nominal max speed with zero delay.
    path0, arr0 = _campus_try_path(
        env, spatial, start, goal, time, base_speed, limit, service, reservations, index, 0, terminal_locks
    )
    if path0 is not None:
        return path0, arr0, base_speed, False, False

    best = (math.inf, None, base_speed, False, False)

    def consider(cand_path, cand_arr, cand_speed, is_rerouted, is_slowed):
        nonlocal best
        if cand_path is not None and cand_arr < best[0]:
            best = (cand_arr, cand_path, cand_speed, is_rerouted, is_slowed)

    # 1. Try speed modulation along the nominal directed route before halting at node.
    for factor in speed_factors[1:]:
        spd = max(0.5, base_speed * float(factor))
        cap = min(limit, best[0] - 1) if math.isfinite(best[0]) else limit
        cand_path, cand_arr = _campus_try_path(
            env, spatial, start, goal, time, spd, cap, service, reservations, index, 0, terminal_locks
        )
        consider(cand_path, cand_arr, spd, False, True)

    # 2. Try departure delay on nominal route if needed.
    cap = min(limit, best[0] - 1) if math.isfinite(best[0]) else limit
    max_delay = min(90, int(cap - time - lower[start]))
    if max_delay >= 0 and (deadline_clock is None or perf_counter() < deadline_clock):
        cand_path, cand_arr = _campus_try_path(
            env, spatial, start, goal, time, base_speed, cap, service, reservations, index, max_delay, terminal_locks
        )
        consider(cand_path, cand_arr, base_speed, False, False)

    # 3. Try penalized alternate corridors / altitude tiers.
    seen_paths = {tuple(spatial)}
    penalties = {}

    def penalize(candidate_path, conflicted_edges):
        hot_nodes = {n for edge in conflicted_edges for n in edge}
        for edge in conflicted_edges:
            penalties[edge] = 1000.0
        for node in hot_nodes:
            for nxt in env.adj[node]:
                edge = tuple(sorted((node, nxt)))
                penalties[edge] = max(penalties.get(edge, 1.0), 50.0)
        for a, b in zip(candidate_path, candidate_path[1:]):
            if abs(env.nodes[a][2] - env.nodes[b][2]) < 1e-7:
                edge = tuple(sorted((a, b)))
                penalties.setdefault(edge, 3.0)

    if deadline_clock is None or perf_counter() < deadline_clock:
        penalize(spatial, _campus_conflict_edges(env, spatial, time, base_speed, index))
    alt_factors = [1.0] if len(speed_factors) <= 1 else [1.0, speed_factors[-1]]
    for _ in range(2):
        if deadline_clock is not None and perf_counter() >= deadline_clock:
            break
        if not penalties:
            break
        alt = _campus_directed_route(env, start, goal, penalties)
        if not alt or tuple(alt) in seen_paths:
            break
        seen_paths.add(tuple(alt))
        found_immediate = False
        for factor in alt_factors:
            spd = max(0.5, base_speed * float(factor))
            alt_ticks = sum(env.travel_ticks(env.distance(a, b), spd) for a, b in zip(alt, alt[1:]))
            cap = min(limit, best[0] - 1) if math.isfinite(best[0]) else limit
            alt_max_delay = min(45, int(cap - time - alt_ticks)) if factor == 1.0 else 0
            if alt_max_delay >= 0:
                cand_path, cand_arr = _campus_try_path(
                    env, alt, start, goal, time, spd, cap, service, reservations, index, alt_max_delay, terminal_locks
                )
                consider(cand_path, cand_arr, spd, True, factor < 1.0 - 1e-6)
                if cand_path is not None and cand_path[0][1] != cand_path[0][2]:
                    found_immediate = True
        if found_immediate:
            break
        conflicted_alt = _campus_conflict_edges(env, alt, time, base_speed, index)
        if not conflicted_alt:
            break
        penalize(alt, conflicted_alt)

    arr, path, spd, rerouted, slowed = best
    if path is None:
        return None, math.inf, base_speed, False, False
    return path, arr, spd, rerouted, slowed


def itinerary_stops(
    env,
    vehicle,
    stops,
    reservations,
    orders_by_id,
    *,
    terminal_locks=None,
    deadlines=True,
    check_new_deadlines_only=None,
    deadline_clock=None,
):
    """Plan a full collision-free D-PDPTW itinerary across an arbitrary pickup/delivery stop chain.

    Returns (plan_dict, None) on success or (None, failure_reason) on rejection.
    """
    from .pdptw import edge_energy_wh, pdptw_config, pdptw_power_w, service_time

    cfg = pdptw_config(env)
    svc_ticks = service_time(env)
    initial_load = sum(o["mass_kg"] for o in vehicle["cargo"])
    if initial_load > vehicle["capacity_kg"] + 1e-9:
        return None, "capacity"

    def _build(start_delay=0):
        node = vehicle["node"]
        at = env.time
        load = initial_load
        energy = 0.0
        segments, actions, speeds, deliveries, edges, terminal_slots = [], {}, {}, {}, [], []
        rerouted_any = False
        slowed_any = False
        idx = 0

        if start_delay > 0:
            segments.append((at, at + start_delay, env.nodes[node], env.nodes[node], "waiting"))
            if not safe(env, segments, reservations):
                return None, "corridor_conflict"
            for tick in range(at, at + start_delay):
                actions[str(tick)] = 0
            at += start_delay
        elif vehicle["edge"]:
            forecast = env._forecast(vehicle, 0)
            prefix = forecast[:-1]
            for a, b, p, q, k in prefix:
                segments.append((env.time + a, env.time + b, p, q, k))
                dur = b - a
                if dur > 0:
                    dz = q[2] - p[2]
                    dh = math.hypot(q[0] - p[0], q[1] - p[1])
                    if cfg.get("enabled"):
                        pw = pdptw_power_w(cfg, load, dh / dur, dz / dur)
                    else:
                        pw = env.power(vehicle, True)
                    energy += pw * dur / 3600.0
            at += prefix[-1][1]
            node = vehicle["edge"]["to"]
            if not safe(env, segments, reservations):
                return None, "corridor_conflict"
        elif vehicle["service"]:
            rem = vehicle["service"]
            kind_seg = vehicle["state"] if vehicle["state"] in ("pickup", "delivery") else "service"
            segments.append((env.time, env.time + rem, env.nodes[node], env.nodes[node], kind_seg))
            terminal_slots.append((node, env.time, env.time + rem))
            if not safe(env, segments, reservations):
                return None, "corridor_conflict"
            if cfg.get("enabled"):
                energy += pdptw_power_w(cfg, load, 0.0, 0.0) * rem / 3600.0
            else:
                energy += (20 + 8 * load) * rem / 3600.0
            at += rem
            while idx < len(stops) and stops[idx]["node"] == node and stops[idx]["kind"] == vehicle["state"]:
                st = stops[idx]
                order = orders_by_id[st["order_id"]]
                if st["kind"] == "pickup":
                    load += order["mass_kg"]
                    if load > vehicle["capacity_kg"] + 1e-9:
                        return None, "capacity"
                else:
                    load = max(0.0, load - order["mass_kg"])
                    deliveries[st["order_id"]] = at
                idx += 1

        def travel(goal, svc):
            nonlocal node, at, energy, rerouted_any, slowed_any
            path, arrival, leg_speed, rerouted, slowed = leg_with_speed(
                env, vehicle, node, goal, at, reservations, svc, terminal_locks=terminal_locks, deadline_clock=deadline_clock
            )
            if path is None:
                return False
            rerouted_any = rerouted_any or rerouted
            slowed_any = slowed_any or slowed
            for depart, a, b, parts in path:
                duration = parts[-1][1] - depart
                moving = a != b
                if moving:
                    edges.append([a, b])
                    speeds[str(depart)] = leg_speed
                    energy += edge_energy_wh(env, a, b, load, leg_speed)
                elif a != vehicle["home"]:
                    if cfg.get("enabled"):
                        energy += pdptw_power_w(cfg, load, 0.0, 0.0) * duration / 3600.0
                    else:
                        energy += (20 + 8 * load) * duration / 3600.0
                actions[str(depart)] = 0 if not moving else env.adj[a].index(b) + 1
                segments.extend(parts)
            node, at = goal, arrival
            return True

        # Group consecutive stops sharing the same pad and kind (e.g. batched pickups or drops at one pad).
        while idx < len(stops):
            stop = stops[idx]
            pad = stop["node"]
            kind = stop["kind"]
            group = [stop]
            while idx + len(group) < len(stops):
                nxt_stop = stops[idx + len(group)]
                if nxt_stop["node"] == pad and nxt_stop["kind"] == kind:
                    group.append(nxt_stop)
                else:
                    break
            if not travel(pad, svc_ticks):
                return None, "corridor_conflict"
            if not _terminal_free(terminal_locks, pad, at, at + svc_ticks):
                return None, "corridor_conflict"
            segments.append((at, at + svc_ticks, env.nodes[pad], env.nodes[pad], kind))
            if not safe(env, segments[-1:], reservations):
                return None, "corridor_conflict"
            terminal_slots.append((pad, at, at + svc_ticks))
            if cfg.get("enabled"):
                energy += pdptw_power_w(cfg, load, 0.0, 0.0) * svc_ticks / 3600.0
            else:
                energy += (20 + 8 * load) * svc_ticks / 3600.0
            at += svc_ticks
            for st in group:
                order = orders_by_id[st["order_id"]]
                if kind == "pickup":
                    load += order["mass_kg"]
                    if load > vehicle["capacity_kg"] + 1e-9:
                        return None, "capacity"
                else:
                    enforce = deadlines and (
                        check_new_deadlines_only is None or st["order_id"] in check_new_deadlines_only
                    )
                    if enforce and at > order["deadline_s"]:
                        return None, "deadline"
                    load = max(0.0, load - order["mass_kg"])
                    deliveries[st["order_id"]] = at
            idx += len(group)

        if not travel(vehicle["home"], 0):
            return None, "corridor_conflict"
        segments.append(
            (
                at,
                max(at + 1, env.config["horizon_s"] + 1),
                env.nodes[node],
                env.nodes[node],
                "parked",
            )
        )
        if not safe(env, segments[-1:], reservations):
            return None, "corridor_conflict"

        wait_budget = env.config.get("planning_wait_budget_s", 0)
        if cfg.get("enabled"):
            wait_power = pdptw_power_w(cfg, 0.0, 0.0, 0.0)
        else:
            wait_power = 20.0
        buffer = wait_power * wait_budget / 3600.0 if stops else 0.0
        if energy + buffer + vehicle["reserve_wh"] > vehicle["energy_wh"] + 1e-9:
            return None, "energy_reserve"

        return dict(
            segments=segments,
            actions=actions,
            speeds=speeds,
            energy_wh=energy,
            finish=at,
            deliveries=deliveries,
            edges=edges,
            terminal_slots=terminal_slots,
            rerouted=rerouted_any,
            speed_adjusted=slowed_any,
        ), None

    plan, reason = _build(0)
    if (
        plan is None
        and reason == "corridor_conflict"
        and not vehicle["edge"]
        and not vehicle["service"]
        and vehicle["node"] == vehicle["home"]
        and len(stops) <= 6
    ):
        for delay in (15, 30, 60):
            if deadline_clock is not None and perf_counter() >= deadline_clock:
                break
            plan, reason = _build(delay)
            if plan is not None:
                return plan, None
    return plan, reason

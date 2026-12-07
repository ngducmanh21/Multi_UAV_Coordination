"""Time-expanded corridor planning against explicit space-time reservations.

All times are absolute simulation seconds. Integer edge tails match the engine.
Plans are advisory; the independent joint shield still validates actual actions.
"""

import heapq
import math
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


def safe(env, segments, reservations):
    if not segments:
        return True
    required = env.config["separation_m"] - 1e-7
    for segment in segments:
        lo, hi, a, b, _ = segment
        for path in reservations:
            for other in path:
                if other[0] > hi or other[1] < lo:
                    continue
                c, d = other[2], other[3]
                # Broad phase: separated swept AABBs cannot collide. Narrow
                # phase remains the shared continuous-distance calculation.
                if any(
                    max(
                        min(a[k], b[k]) - max(c[k], d[k]),
                        min(c[k], d[k]) - max(a[k], b[k]),
                    )
                    >= required
                    for k in range(3)
                ):
                    continue
                if separation([segment], [other]) < required:
                    return False
    return True


def leg(env, vehicle, start, goal, time, reservations, service=0):
    """Earliest collision-free arrival with WAIT and continuous edge checks."""
    speed = vehicle["speed_mps"] * vehicle["slow"]
    limit = min(env.config["horizon_s"], time + 120)
    lower = {n: env.route_timing(n, goal, speed)[1] for n in env.nodes}
    if not math.isfinite(lower[start]):
        return None, math.inf
    if any(
        any(
            p[0] <= time and p[1] >= limit and p[2] == p[3] == env.nodes[goal]
            for p in route
        )
        for route in reservations
    ):
        return None, math.inf
    queue = [(time + lower[start], lower[start], time, start, [])]
    seen = set()
    while queue:
        _, _, at, node, path = heapq.heappop(queue)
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
                end <= limit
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
    env, vehicle, orders, reservations, start=None, pickup=True, deadlines=True
):
    node = start or vehicle["home"]
    at = env.time
    load = sum(o["mass_kg"] for o in orders)
    if load > vehicle["capacity_kg"] + 1e-9:
        return None
    energy = 0.0
    segments, actions, deliveries = [], {}, {}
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
        elif vehicle["service"] and vehicle["state"] == "pickup":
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
    goals = list(dict.fromkeys(o["goal"] for o in orders)) + [vehicle["home"]]
    for index, goal in enumerate(goals):
        final = index == len(goals) - 1
        path, arrival = leg(
            env, vehicle, node, goal, at, reservations, 0 if final else 2
        )
        if path is None:
            return None
        for depart, a, b, parts in path:
            duration = parts[-1][1] - depart
            moving = a != b
            speed = vehicle["speed_mps"] * vehicle["slow"] if moving else 0
            if moving or a != vehicle["home"]:
                energy += (20 + 8 * load + 0.2 * speed**2) * duration / 3600
            actions[str(depart)] = 0 if not moving else env.adj[a].index(b) + 1
            segments.extend(parts)
        node, at = goal, arrival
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
        if pickup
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
    )

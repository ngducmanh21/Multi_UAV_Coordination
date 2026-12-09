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


def _committed(parts):
    # Same conservative endpoint hold as the joint shield.
    return list(parts) + [(p[1], p[1]+21, p[3], p[3], "endpoint")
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
        # Try a spatial route with a reserved departure delay first. Every
        # motion and waiting interval still passes the continuous check.
        _, spatial = env.route(start, goal)
        index = _CampusReservations(reservations, env.config["separation_m"]-1e-7)
        for delay in range(min(180, int(limit-time-lower[start]))+1):
            at=time;path=[];parts=[]
            for _ in range(delay):
                wait=[(at,at+1,env.nodes[start],env.nodes[start],"waiting")]
                path.append((at,start,start,wait));parts.extend(wait);at+=1
            for a,b in zip(spatial,spatial[1:]):
                move=motion(env,a,b,at,speed)
                path.append((at,a,b,move));parts.extend(move);at=move[-1][1]
            if spatial and at<=limit and safe(env,parts+[(at,at+max(1,service),env.nodes[goal],env.nodes[goal],"service")],reservations,campus_index=index):
                return path,at
        # Defer dispatch/replanning when no reserved departure fits. Avoid
        # unbounded time-expanded search on the 2,045-node campus graph.
        return None, math.inf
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

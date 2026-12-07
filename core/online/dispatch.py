"""Seeded adaptive large-neighborhood search over uncollected orders only."""

import math
import random


def route_cost(env, vehicle, orders, start=None, hard_deadlines=True):
    load = sum(o["mass_kg"] for o in orders)
    if load > vehicle["capacity_kg"] + 1e-9:
        return math.inf
    node = start or vehicle["home"]
    # Reordering cargo already aboard must not charge another warehouse pickup.
    elapsed = 2.0 if start is None else 0.0
    energy, length = (20 + 8 * load) * elapsed / 3600, 0.0
    speed = vehicle["speed_mps"] * vehicle["slow"]
    visited = set()
    for order in orders:
        if order["goal"] in visited:
            continue
        visited.add(order["goal"])
        delivered = [o for o in orders if o["goal"] == order["goal"]]
        leg, duration = env.route_timing(node, order["goal"], speed)
        elapsed += duration + 2
        energy += (20 + 8 * load + 0.2 * speed**2) * duration / 3600
        energy += (20 + 8 * load) * 2 / 3600
        if hard_deadlines and any(
            env.time + elapsed > o["deadline_s"] for o in delivered
        ):
            return math.inf
        length += leg
        load -= sum(o["mass_kg"] for o in delivered)
        node = order["goal"]
    back, duration = env.route_timing(node, vehicle["home"], speed)
    energy += (20 + 0.2 * speed**2) * duration / 3600
    buffer = (
        (20 + 8 * sum(o["mass_kg"] for o in orders))
        * env.config.get("planning_wait_budget_s", 0)
        / 3600
        if start is None
        else 0
    )
    if (
        not math.isfinite(energy)
        or energy + buffer + vehicle["reserve_wh"] > vehicle["energy_wh"]
    ):
        return math.inf
    return length + back


def allocate(env, vehicles, pending, iterations=48):
    """Destroy/repair with adaptive operator weights and annealed acceptance.

    Search never changes parcels already aboard; all routes are checked at every
    insertion. Best score is retained, so ALNS cannot degrade its greedy seed.
    """
    rng = random.Random(env.config["seed"] * 1000003 + env.time * 37 + env.plan_version)
    lookup = {o["order_id"]: o for o in pending}

    def cost(routes):
        assigned = sum(map(len, routes))
        return (len(pending) - assigned) * 10000 + sum(
            route_cost(env, v, [lookup[k] for k in route]) if route else 0
            for v, route in zip(vehicles, routes)
        )

    def repair(routes, queue):
        for key in queue:
            choices = []
            for i, (v, route) in enumerate(zip(vehicles, routes)):
                before = route_cost(env, v, [lookup[k] for k in route]) if route else 0
                for j in range(len(route) + 1):
                    candidate = route[:j] + [key] + route[j:]
                    after = route_cost(env, v, [lookup[k] for k in candidate])
                    if math.isfinite(after):
                        choices.append((after - before, i, j))
            if choices:
                _, i, j = min(choices)
                routes[i].insert(j, key)
        return routes

    queue = sorted(lookup, key=lambda k: (lookup[k]["deadline_s"], k))
    current = repair([[] for _ in vehicles], queue)
    best = [r[:] for r in current]
    current_cost = best_cost = cost(current)
    weights = [1.0, 1.0]
    for iteration in range(iterations):
        operator = rng.choices(range(2), weights)[0]
        candidate = [r[:] for r in current]
        assigned = [k for r in candidate for k in r]
        if not assigned:
            break
        count = max(1, math.ceil(len(assigned) * 0.35))
        removed = (
            rng.sample(assigned, min(count, len(assigned)))
            if operator == 0
            else sorted(assigned, key=lambda k: lookup[k]["deadline_s"], reverse=True)[
                :count
            ]
        )
        candidate = [[k for k in r if k not in removed] for r in candidate]
        remaining = [k for k in queue if not any(k in r for r in candidate)]
        rng.shuffle(remaining)
        candidate = repair(candidate, remaining)
        value = cost(candidate)
        improvement = value < best_cost
        temperature = max(1.0, 100 * (1 - iteration / max(1, iterations)))
        if value <= current_cost or rng.random() < math.exp(
            min(0.0, (current_cost - value) / temperature)
        ):
            current, current_cost = candidate, value
        if improvement:
            best, best_cost = [r[:] for r in candidate], value
        weights[operator] = 0.8 * weights[operator] + 0.2 * (5 if improvement else 1)
    return {v["uav_id"]: [lookup[k] for k in route] for v, route in zip(vehicles, best)}


def reorder_onboard(env):
    """Improve only delivery order at a decision node; never move cargo ownership."""
    changes = 0
    for v in env.vehicles:
        if v["edge"] or v["service"] or len(v["cargo"]) < 2:
            continue
        current = v["cargo"]
        best = route_cost(env, v, current, v["node"], False)
        for i in range(len(current)):
            for j in range(i + 1, len(current)):
                candidate = current[:]
                candidate[i], candidate[j] = candidate[j], candidate[i]
                score = route_cost(env, v, candidate, v["node"], False)
                if score < best:
                    current, best = candidate, score
        if current != v["cargo"]:
            v.update(cargo=current, target=current[0]["goal"])
            changes += 1
    return changes

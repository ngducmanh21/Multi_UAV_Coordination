"""Additional upper-layer metaheuristics (Tabu Search & Genetic Algorithm) for D-PDPTW.

Both solvers operate strictly on unlocked ``normal`` (pickup, delivery) pairs so
that committed prefixes, strict priority tier ordering, coupling/precedence,
capacity, deadline, and 3D energy reserve constraints remain identical to
``pair_alns``.
"""

import math
import random
from time import perf_counter


def _best_insertion_for_vehicle(
    env,
    v,
    current_stops,
    order,
    orders_by_id,
    commits,
    max_stops,
    tier_max_by_uav,
    active_urgent_exists,
):
    from .pdptw import best_insertion, _higher_tier_floors

    uid = v["uav_id"]
    if len(current_stops) >= max_stops:
        return None
    locked_count = len(commits[uid][4])
    level = 0  # mutable pairs are strictly "normal"
    other_floor, same_floor = _higher_tier_floors(tier_max_by_uav, uid, level)
    return best_insertion(
        env,
        v,
        current_stops,
        order,
        orders_by_id,
        locked_count,
        commits[uid],
        max_stops=max_stops,
        other_higher_floor=other_floor,
        same_higher_floor=same_floor,
        active_urgent_exists=active_urgent_exists,
    )


def _compute_tier_floors(env, plans, orders_by_id, commits):
    from .pdptw import _uav_tier_max_etas

    tier_max_by_uav = {}
    for v in env.vehicles:
        uid = v["uav_id"]
        for lvl, eta in _uav_tier_max_etas(env, v, plans[uid], orders_by_id, commits[uid]).items():
            tier_max_by_uav[(uid, lvl)] = eta
    return tier_max_by_uav


def _refresh_tier_floors(env, tier_max_by_uav, v, stops, orders_by_id, commits):
    from .pdptw import _uav_tier_max_etas

    uid = v["uav_id"]
    for ck in [k for k in list(tier_max_by_uav) if k[0] == uid]:
        del tier_max_by_uav[ck]
    for lvl, eta in _uav_tier_max_etas(env, v, stops, orders_by_id, commits[uid]).items():
        tier_max_by_uav[(uid, lvl)] = eta


def _active_urgent(env, plans, candidate_ids):
    flows = env.workflow["orders"]
    for oid in candidate_ids:
        if flows.get(oid, {}).get("priority") == "urgent":
            return True
    for stops in plans.values():
        for st in stops:
            if flows.get(st["order_id"], {}).get("priority") == "urgent":
                return True
    return False


def _clone_plans(plans):
    return {uid: list(stops) for uid, stops in plans.items()}


def _insert_with_preference(
    env,
    plans,
    order_ids,
    preferred_uav,
    orders_by_id,
    forbidden_pairs,
    commits,
    rng,
    deadline_clock=None,
    randomize=False,
):
    from .pdptw import can_accept_dynamic_insertion, pdptw_config

    vehicles_by_id = {v["uav_id"]: v for v in env.vehicles}
    eligible = [v for v in env.vehicles if can_accept_dynamic_insertion(env, v)]
    max_stops = int(pdptw_config(env).get("max_orders_per_uav", 3)) * 2
    tier_max_by_uav = _compute_tier_floors(env, plans, orders_by_id, commits)
    urgent_exists = _active_urgent(env, plans, order_ids)

    for oid in order_ids:
        if deadline_clock is not None and perf_counter() >= deadline_clock:
            break
        order = orders_by_id.get(oid)
        if order is None or order["deadline_s"] <= env.time:
            continue
        pref = preferred_uav.get(oid)
        cand_list = list(eligible)
        if pref in vehicles_by_id and vehicles_by_id[pref] in cand_list:
            cand_list.remove(vehicles_by_id[pref])
            cand_list.insert(0, vehicles_by_id[pref])
        elif randomize:
            rng.shuffle(cand_list)

        options = []
        for v in cand_list:
            uid = v["uav_id"]
            if (oid, uid) in forbidden_pairs:
                continue
            cand = _best_insertion_for_vehicle(
                env, v, plans[uid], order, orders_by_id, commits, max_stops, tier_max_by_uav, urgent_exists
            )
            if cand is not None:
                # Slight bonus if placed on preferred parent UAV for crossover inheritance.
                bonus = -0.5 if (pref == uid) else 0.0
                options.append((cand[0] + bonus, uid, cand[1]))
        if not options:
            continue
        options.sort(key=lambda item: (item[0], item[1]))
        if randomize and len(options) > 1 and rng.random() < 0.35:
            _, chosen_uid, new_stops = options[1]
        else:
            _, chosen_uid, new_stops = options[0]
        plans[chosen_uid] = new_stops
        _refresh_tier_floors(env, tier_max_by_uav, vehicles_by_id[chosen_uid], new_stops, orders_by_id, commits)


def pair_tabu_search(
    env,
    plans,
    orders_by_id,
    forbidden_pairs,
    commits,
    candidate_ids,
    budget_s=0.15,
    max_iter=16,
    tabu_tenure=5,
    deadline_clock=None,
):
    """Time-bounded Tabu Search over unlocked non-urgent (pickup, delivery) pairs.

    Explores two neighborhoods per iteration:
      1. Relocate: move a pair to another UAV (or re-sequence on same UAV).
      2. Swap: exchange two pairs between distinct UAVs.
    Uses an aspiration criterion (accept tabu move if it strictly beats global best).
    """
    from .pdptw import (
        _alns_removable_pairs,
        _remove_pairs,
        _total_plan_cost,
        can_accept_dynamic_insertion,
        pdptw_config,
    )

    pairs = _alns_removable_pairs(env, plans, commits)
    if len(pairs) < 2:
        return plans

    rng = random.Random(env.config["seed"] * 1000033 + env.time * 53 + env.plan_version)
    started = perf_counter()
    stop_at = started + budget_s
    if deadline_clock is not None:
        stop_at = min(stop_at, deadline_clock)

    vehicles_by_id = {v["uav_id"]: v for v in env.vehicles}
    eligible = [v for v in env.vehicles if can_accept_dynamic_insertion(env, v)]
    max_stops = int(pdptw_config(env).get("max_orders_per_uav", 3)) * 2

    current = _clone_plans(plans)
    best = _clone_plans(plans)
    current_cost = best_cost = _total_plan_cost(env, current, orders_by_id, commits, candidate_ids)
    tabu_until = {}  # move_key -> iteration when tabu expires

    for iteration in range(max_iter):
        if perf_counter() >= stop_at:
            break
        cur_pairs = _alns_removable_pairs(env, current, commits)
        if not cur_pairs:
            break

        best_move = None  # (cost, is_tabu, move_key, cand_plans)
        urgent_exists = _active_urgent(env, current, candidate_ids)

        # Sample a bounded set of relocate moves.
        reloc_samples = rng.sample(cur_pairs, min(len(cur_pairs), 5))
        for src_uid, oid in reloc_samples:
            if perf_counter() >= stop_at:
                break
            order = orders_by_id[oid]
            stripped = _remove_pairs(current, commits, [oid])
            tier_floors = _compute_tier_floors(env, stripped, orders_by_id, commits)
            for dst_v in eligible:
                dst_uid = dst_v["uav_id"]
                if (oid, dst_uid) in forbidden_pairs:
                    continue
                ins = _best_insertion_for_vehicle(
                    env, dst_v, stripped[dst_uid], order, orders_by_id, commits, max_stops, tier_floors, urgent_exists
                )
                if ins is None:
                    continue
                cand = _clone_plans(stripped)
                cand[dst_uid] = ins[1]
                if dst_uid == src_uid and cand[dst_uid] == current[src_uid]:
                    continue
                cost = _total_plan_cost(env, cand, orders_by_id, commits, candidate_ids)
                if not math.isfinite(cost):
                    continue
                move_key = ("reloc", oid, dst_uid)
                is_tabu = tabu_until.get(move_key, -1) > iteration
                if is_tabu and cost >= best_cost - 1e-6:
                    continue
                if best_move is None or cost < best_move[0]:
                    best_move = (cost, ("reloc", oid, src_uid), cand)

        # Sample a bounded set of inter-UAV swap moves.
        cross_pairs = [(u, o) for u, o in cur_pairs]
        swap_trials = min(4, len(cross_pairs))
        for _ in range(swap_trials):
            if perf_counter() >= stop_at or len(cross_pairs) < 2:
                break
            (u1, o1), (u2, o2) = rng.sample(cross_pairs, 2)
            if u1 == u2:
                continue
            if (o1, u2) in forbidden_pairs or (o2, u1) in forbidden_pairs:
                continue
            stripped = _remove_pairs(current, commits, [o1, o2])
            tier_floors = _compute_tier_floors(env, stripped, orders_by_id, commits)
            ins1 = _best_insertion_for_vehicle(
                env, vehicles_by_id[u2], stripped[u2], orders_by_id[o1], orders_by_id, commits, max_stops, tier_floors, urgent_exists
            )
            if ins1 is None:
                continue
            cand = _clone_plans(stripped)
            cand[u2] = ins1[1]
            _refresh_tier_floors(env, tier_floors, vehicles_by_id[u2], cand[u2], orders_by_id, commits)
            ins2 = _best_insertion_for_vehicle(
                env, vehicles_by_id[u1], cand[u1], orders_by_id[o2], orders_by_id, commits, max_stops, tier_floors, urgent_exists
            )
            if ins2 is None:
                continue
            cand[u1] = ins2[1]
            cost = _total_plan_cost(env, cand, orders_by_id, commits, candidate_ids)
            if not math.isfinite(cost):
                continue
            move_key = ("swap", min(o1, o2), max(o1, o2))
            is_tabu = tabu_until.get(move_key, -1) > iteration
            if is_tabu and cost >= best_cost - 1e-6:
                continue
            if best_move is None or cost < best_move[0]:
                best_move = (cost, move_key, cand)

        if best_move is None:
            break
        move_cost, tabu_key, cand_plans = best_move
        current = cand_plans
        current_cost = move_cost
        tabu_until[tabu_key] = iteration + tabu_tenure
        if current_cost < best_cost - 1e-6:
            best = _clone_plans(current)
            best_cost = current_cost

    return best


def pair_genetic_algorithm(
    env,
    plans,
    orders_by_id,
    forbidden_pairs,
    commits,
    candidate_ids,
    budget_s=0.15,
    pop_size=10,
    generations=8,
    mutation_rate=0.35,
    deadline_clock=None,
):
    """Time-bounded Genetic Algorithm over unlocked non-urgent (pickup, delivery) pairs.

    Uses feasibility-preserving route-pair inheritance crossover, tournament selection,
    relocate/swap mutation, and single-individual elitism.
    """
    from .pdptw import _alns_removable_pairs, _remove_pairs, _total_plan_cost

    base_pairs = _alns_removable_pairs(env, plans, commits)
    if len(base_pairs) < 2:
        return plans

    rng = random.Random(env.config["seed"] * 1000081 + env.time * 71 + env.plan_version)
    started = perf_counter()
    stop_at = started + budget_s
    if deadline_clock is not None:
        stop_at = min(stop_at, deadline_clock)

    mutable_ids = [oid for _, oid in base_pairs]
    # Also include any unassigned normal orders in candidate_ids? Keep strictly
    # scoped to the currently removable unlocked normal pairs for fair comparison.

    def pair_owner_map(pl):
        return {
            st["order_id"]: uid
            for uid, stops in pl.items()
            for st in stops[len(commits[uid][4]):]
            if st["kind"] == "pickup" and st["order_id"] in mutable_ids
        }

    def evaluate(pl):
        cost = _total_plan_cost(env, pl, orders_by_id, commits, candidate_ids)
        return cost

    # Build initial population seeded with the Regret-2 solution.
    population = [(evaluate(plans), _clone_plans(plans))]
    for _ in range(max(1, pop_size - 1)):
        if perf_counter() >= stop_at:
            break
        remove_k = min(len(mutable_ids), max(1, math.ceil(len(mutable_ids) * rng.uniform(0.35, 0.75))))
        removed = rng.sample(mutable_ids, remove_k)
        ind = _remove_pairs(plans, commits, removed)
        order_seq = list(removed)
        rng.shuffle(order_seq)
        _insert_with_preference(
            env, ind, order_seq, {}, orders_by_id, forbidden_pairs, commits, rng, deadline_clock=stop_at, randomize=True
        )
        c = evaluate(ind)
        if math.isfinite(c):
            population.append((c, ind))

    if len(population) < 2:
        return plans

    population.sort(key=lambda item: item[0])
    best_cost, best_plan = population[0][0], _clone_plans(population[0][1])

    def tournament():
        a, b = rng.sample(population, 2)
        return a[1] if a[0] <= b[0] else b[1]

    def crossover(pa, pb):
        # Inherit half of the mutable pairs from parent A (preserving positions),
        # then insert the remaining pairs using parent B's UAV assignment preference.
        owner_b = pair_owner_map(pb)
        keep_n = max(1, len(mutable_ids) // 2)
        keep_ids = set(rng.sample(mutable_ids, keep_n))
        drop_ids = [oid for oid in mutable_ids if oid not in keep_ids]
        child = _remove_pairs(pa, commits, drop_ids)
        rng.shuffle(drop_ids)
        _insert_with_preference(
            env, child, drop_ids, owner_b, orders_by_id, forbidden_pairs, commits, rng, deadline_clock=stop_at, randomize=False
        )
        return child

    def mutate(child):
        cur_pairs = _alns_removable_pairs(env, child, commits)
        if not cur_pairs:
            return child
        k = min(len(cur_pairs), rng.choice((1, 2)))
        removed = [oid for _, oid in rng.sample(cur_pairs, k)]
        mutated = _remove_pairs(child, commits, removed)
        rng.shuffle(removed)
        _insert_with_preference(
            env, mutated, removed, {}, orders_by_id, forbidden_pairs, commits, rng, deadline_clock=stop_at, randomize=True
        )
        return mutated

    for _ in range(generations):
        if perf_counter() >= stop_at:
            break
        # Elitism: preserve the single best plan unchanged.
        next_pop = [(best_cost, _clone_plans(best_plan))]
        while len(next_pop) < pop_size and perf_counter() < stop_at:
            pa = tournament()
            pb = tournament()
            child = crossover(pa, pb)
            if rng.random() < mutation_rate:
                child = mutate(child)
            c = evaluate(child)
            if math.isfinite(c):
                next_pop.append((c, child))
                if c < best_cost - 1e-6:
                    best_cost, best_plan = c, _clone_plans(child)
        next_pop.sort(key=lambda item: item[0])
        population = next_pop[:pop_size]

    return best_plan

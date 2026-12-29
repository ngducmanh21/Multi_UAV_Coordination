"""Deterministic, discrete-decision corridor simulator with continuous separation.

Actions: 0 WAIT, 1..4 sorted adjacent node slots. In-flight motion is committed.
Warehouse has four separate pads. Cargo can only be loaded at the assigned pad.
This is a research testbed, not a flight dynamics model.
"""

import copy
import heapq
import math
import random
import time
from itertools import combinations

from core.coordination.separation import separation

ENGINE_VERSION = "corridor-4"

OBS_VERSION = "corridor-local-v2"
OBS_SIZE = 40
ACTION_SIZE = 5


def scenario(
    seed=1, uavs=4, orders=12, horizon=240, map_id="grid", dispatcher="greedy"
):
    if uavs not in (2, 4, 8):
        raise ValueError("Scenario supports 2, 4 or 8 UAVs")
    if map_id not in ("grid", "detour", "utc-campus") or dispatcher not in ("greedy", "alns"):
        raise ValueError("Unknown map or dispatcher")
    if not 1 <= orders <= 50 or not 1 <= horizon <= 3600:
        raise ValueError("Invalid order count or horizon")
    if map_id == "utc-campus":
        from .campus import campus_scenario
        return campus_scenario(seed,uavs,orders,horizon,dispatcher)
    rng = random.Random(seed)
    nodes = {
        str(y * 4 + x): [40.0 * x, 40.0 * y, 30.0] for y in range(4) for x in range(4)
    }
    edges = [
        [str(i), str(j)]
        for i in range(16)
        for j in range(i + 1, 16)
        if (j == i + 1 and i // 4 == j // 4) or j == i + 4
    ]
    pads = (
        ["0", "3", "12", "15"]
        if uavs <= 4
        else ["0", "3", "12", "15", "1", "2", "13", "14"]
    )
    homes = pads[:uavs]
    destinations = [n for n in nodes if n not in pads]
    if map_id == "detour":
        edges.remove(["5", "6"])
        edges.remove(["9", "10"])
    return {
        "schema_version": "3.0",
        "scenario_id": f"grid-{seed}",
        "seed": seed,
        "engine_version": ENGINE_VERSION,
        "map_id": map_id,
        "dispatcher": dispatcher,
        "deadlock_window_s": 30,
        "planning_wait_budget_s": 30,
        "max_active_uavs": min(uavs, max(1, (len(nodes) - len(homes)) // 2)),
        "reward": {
            "delivery": 5.0,
            "progress": 0.1,
            "wait": 0.02,
            "energy": 1.0,
            "late": 0.01,
            "failure": 10.0,
            "deadlock": 1.0,
        },
        "nodes": nodes,
        "edges": edges,
        "separation_m": 6.0,
        "horizon_s": horizon,
        "origin": {"lon_lat_height": [105.803, 21.028, 0]},
        "fleet": [
            {
                "uav_id": f"UAV-{i + 1:02}",
                "home": home,
                "capacity_kg": 3.0,
                "battery_wh": 2.0,
                "reserve_wh": 0.1,
                "speed_mps": 10.0,
            }
            for i, home in enumerate(homes)
        ],
        "orders": [
            {
                "order_id": f"ORD-{i + 1:03}",
                "goal": rng.choice(destinations),
                "mass_kg": rng.choice([0.5, 1.0, 1.5]),
                "release_time_s": 0 if i < orders // 2 else rng.randint(15, 50),
                "deadline_s": 120 + i * 4,
            }
            for i in range(orders)
        ],
    }


class CorridorEnv:
    def __init__(self, config=None):
        self.config = copy.deepcopy(config or scenario())
        self.reset()

    def reset(self):
        c = self.config
        if c["schema_version"] != "3.0" or not 0 < c["separation_m"] < 40:
            raise ValueError("Invalid online scenario")
        self.time = 0
        self.sequence = 0
        self.plan_version = 0
        self.closed = set()
        self.route_cache = {}
        self.status = "ready"
        self.failure_reason = None
        self.nodes = c["nodes"]
        self.adj = {n: [] for n in self.nodes}
        for a, b in c["edges"]:
            self.adj[a].append(b)
            self.adj[b].append(a)
        self.adj = {n: sorted(v, key=int) for n, v in self.adj.items()}
        self.action_size = c.get("action_size", ACTION_SIZE)
        if any(len(v) >= self.action_size for v in self.adj.values()):
            raise ValueError("Action layout supports at most four edges per node")
        self.vehicles = [
            dict(
                v,
                node=v["home"],
                position=list(self.nodes[v["home"]]),
                energy_wh=v["battery_wh"],
                cargo=[],
                target=None,
                edge=None,
                service=0,
                state="idle",
                slow=1.0,
                hold_ticks=0,
                recent_nodes=[],
            )
            for v in c["fleet"]
        ]
        self.orders = [
            dict(o, state="pending", assigned_uav=None, delivered_at=None)
            for o in c["orders"]
        ]
        self.events, self.decisions, self.telemetry, self.states, self.assignments = (
            [],
            [],
            [],
            [],
            [],
        )
        self.trips, self.plan_versions = [], []
        self.minimum_separation = None
        self.violations = self.interventions = self.action_count = 0
        self.wait_s = self.energy_used = 0.0
        self.deadlocks = self.stall_s = 0
        self.replan_latencies = []
        self.replan_pending = False
        self.reservations = {}
        self._record()
        return self.observe()

    def distance(self, a, b):
        return math.dist(self.nodes[a], self.nodes[b])

    @staticmethod
    def travel_ticks(distance, speed):
        """Each committed edge occupies whole simulation steps, including its tail."""
        return math.ceil(max(0.0, distance / speed - 1e-8))

    def route_timing(self, start, goal, speed):
        distance, path = self.route(start, goal)
        if not path:
            return math.inf, math.inf
        return distance, sum(
            self.travel_ticks(self.distance(a, b), speed)
            for a, b in zip(path, path[1:])
        )

    def campus_lower_ticks(self, goal, speed):
        key=repr(('campus-ticks',goal,speed,sorted(self.closed)))
        if key not in self.route_cache:
            costs={goal:0};queue=[(0,goal)]
            while queue:
                cost,node=heapq.heappop(queue)
                if costs[node]!=cost:continue
                for nxt in self.adj[node]:
                    if tuple(sorted((node,nxt))) in self.closed:continue
                    value=cost+self.travel_ticks(self.distance(node,nxt),speed)
                    if value<costs.get(nxt,math.inf):
                        costs[nxt]=value;heapq.heappush(queue,(value,nxt))
            self.route_cache[key]={n:costs.get(n,math.inf) for n in self.nodes}
        return self.route_cache[key]

    def route(self, start, goal, blocked=()):
        # A private warehouse pad is an endpoint, never a transit corridor.
        blocked = set(blocked) | {
            v["home"] for v in self.vehicles if v["home"] not in (start, goal)
        }
        key = repr((start, goal, sorted(blocked), sorted(self.closed)))
        if self.config.get('map_id') == 'utc-campus':
            reverse_key = repr(('campus-goal',goal,sorted(blocked),sorted(self.closed)))
            if reverse_key not in self.route_cache:
                distances={goal:0.0};next_hop={};queue=[(0.0,goal)]
                while queue:
                    cost,node=heapq.heappop(queue)
                    if cost!=distances[node]:continue
                    for nxt in self.adj[node]:
                        if nxt in blocked or tuple(sorted((node,nxt))) in self.closed:continue
                        value=cost+self.distance(node,nxt)
                        if value<distances.get(nxt,math.inf):
                            distances[nxt]=value;next_hop[nxt]=node
                            heapq.heappush(queue,(value,nxt))
                self.route_cache[reverse_key]=(distances,next_hop)
            distances,next_hop=self.route_cache[reverse_key]
            if start not in distances:return math.inf,[]
            path=[start]
            while path[-1]!=goal:path.append(next_hop[path[-1]])
            return distances[start],path
        if key in self.route_cache:
            return self.route_cache[key]
        q = [(0.0, start, [])]
        visited = set()
        while q:
            d, n, path = heapq.heappop(q)
            if n == goal:
                result = (d, path + [n])
                self.route_cache[key] = result
                return result
            if n in visited:
                continue
            visited.add(n)
            for nxt in self.adj[n]:
                if tuple(sorted((n, nxt))) not in self.closed and (
                    nxt not in blocked or nxt == goal
                ):
                    heapq.heappush(q, (d + self.distance(n, nxt), nxt, path + [n]))
        return math.inf, []

    @staticmethod
    def power(v, moving=False):
        load = sum(o["mass_kg"] for o in v["cargo"])
        speed = (
            v["edge"].get("speed_mps", v["speed_mps"] * v["slow"])
            if moving and v["edge"]
            else v["speed_mps"] * v["slow"] if moving else 0
        )
        return 20 + 8 * load + 0.2 * speed**2  # W; deliberately approximate

    def _event(self, kind, message, **fields):
        event = dict(
            event_id=f"event-{len(self.events)}",
            time_s=self.time,
            event_type=kind,
            message=message,
        )
        event.update(fields)
        self.events.append(event)

    def _version(self, reason):
        self.plan_version += 1
        self.plan_versions.append(
            dict(plan_version=self.plan_version, time_s=self.time, reason=reason)
        )

    def _reservation_paths(self, vehicle):
        paths = []
        for other in self.vehicles:
            if other is vehicle:
                continue
            plan = self.reservations.get(other["uav_id"])
            if plan:
                paths.append(plan["segments"])
            else:
                paths.append(
                    [
                        (self.time + a, self.time + b, p, q, kind)
                        for a, b, p, q, kind in self._forecast(
                            other, 0, self.config["horizon_s"] + 1
                        )
                    ]
                )
        return paths

    def _refresh_reservations(self):
        from core.simulation.trajectory import position

        # Keep a valid committed schedule. A policy deviation or external event
        # invalidates it explicitly; never assume an unexecuted policy action.
        for v in self.vehicles:
            plan = self.reservations.get(v["uav_id"])
            if plan:
                pieces = [p for p in plan["segments"] if p[0] <= self.time <= p[1]]
                if (
                    not pieces
                    or min(
                        math.dist(position(p, self.time), v["position"]) for p in pieces
                    )
                    > 1e-6
                ):
                    self.reservations.pop(v["uav_id"], None)
        for v in sorted(
            self.vehicles, key=lambda v: (bool(v["cargo"]), v["energy_wh"], v["uav_id"])
        ):
            if v["target"] and v["uav_id"] not in self.reservations:
                plan = self._plan_active(v)
                if plan:
                    self.reservations[v["uav_id"]] = plan

    def _plan_active(self, v):
        from .reservations import itinerary

        return itinerary(self, v, v["cargo"], self._reservation_paths(v),
                         start=v["node"], pickup=False, deadlines=False)

    def _dispatch(self):
        start_clock = time.perf_counter()
        planned = None
        active = sum(
            bool(v["target"] or v["edge"] or v["service"] or v["cargo"])
            for v in self.vehicles
        )
        slots = max(0, self.config.get("max_active_uavs", len(self.vehicles)) - active)
        available = [
            v
            for v in self.vehicles
            if not v["edge"]
            and not v["service"]
            and not v["cargo"]
            and v["node"] == v["home"]
            and not v["target"]
        ]
        trip_counts = {
            v["uav_id"]: sum(t["uav_id"] == v["uav_id"] for t in self.trips)
            for v in available
        }
        available.sort(
            key=lambda v: (trip_counts[v["uav_id"]], -v["energy_wh"], v["uav_id"])
        )
        if self.config.get("dispatcher") == "alns":
            from .dispatch import allocate, reorder_onboard

            pending = [
                o
                for o in self.orders
                if o["state"] == "pending" and o["release_time_s"] <= self.time
            ]
            planned = (
                allocate(self, available, pending) if available and pending else {}
            )
            if self.replan_pending and reorder_onboard(self):
                self.reservations.clear()
                self._version("onboard_order_replanned")
            self.replan_pending = (
                any(v["edge"] and len(v["cargo"]) > 1 for v in self.vehicles)
                if self.replan_pending
                else False
            )
        assignments_before = len(self.assignments)
        admitted = 0
        for v in available:
            if admitted >= slots:
                break
            if v["edge"] or v["service"] or v["cargo"] or v["node"] != v["home"]:
                continue
            pending = [
                o
                for o in self.orders
                if o["state"] == "pending" and o["release_time_s"] <= self.time
            ]
            pending.sort(
                key=lambda o: (
                    self.route(v["home"], o["goal"])[0],
                    o["deadline_s"],
                    o["order_id"],
                )
            )
            from .dispatch import route_cost

            selected = []
            for o in pending:
                if math.isfinite(route_cost(self, v, selected + [o])):
                    selected.append(o)
            if planned is not None:
                selected = planned.get(v["uav_id"], [])
            from .reservations import itinerary

            plan = None
            while selected:
                plan = itinerary(self, v, selected, self._reservation_paths(v))
                if plan:
                    break
                selected = selected[:-1]
            if selected:
                admitted += 1
                self.load_trip(v, selected, plan)
        if len(self.assignments) != assignments_before:
            self.replan_latencies.append((time.perf_counter() - start_clock) * 1000)

    def load_trip(self, v, selected, plan):
        """Commit a reserved trip at the aircraft's warehouse pad."""
        self.reservations[v["uav_id"]] = plan
        self._version("warehouse_dispatch")
        for o in selected:
            o.update(state="onboard", assigned_uav=v["uav_id"])
            self.assignments.append(
                dict(
                    order_id=o["order_id"],
                    uav_id=v["uav_id"],
                    pickup_node=v["home"],
                    time_s=self.time,
                    plan_version=self.plan_version,
                )
            )
        v.update(
            cargo=selected,
            service=2,
            state="pickup",
            target=selected[0]["goal"],
        )
        self.trips.append(
            dict(
                trip_id=f"trip-{len(self.trips)}",
                uav_id=v["uav_id"],
                start_time_s=self.time,
                end_time_s=None,
                order_ids=[o["order_id"] for o in selected],
            )
        )
        self._event(
            "orders_loaded", "Cargo loaded at warehouse pad", uav_id=v["uav_id"]
        )

    def prepare(self):
        if self.status not in ("completed", "truncated", "failed", "stopped"):
            self._refresh_reservations()
            self._dispatch()
        return self.observe()

    def _action_speed(self, v, action):
        base = v["speed_mps"] * v["slow"]
        if not action or v["edge"]:
            return base
        plan = self.reservations.get(v["uav_id"])
        planned = plan.get("speeds", {}).get(str(self.time)) if plan else None
        if planned is not None and 0 < planned <= base + 1e-9:
            return float(planned)
        return base

    def _step_power(self, v, moving, dz=0.0):
        return self.power(v, moving)

    def masks(self):
        masks = []
        for v in self.vehicles:
            mask = [True] + [False] * (self.action_size-1)
            if not v["edge"] and not v["service"] and v["target"] is not None:
                for slot, nxt in enumerate(self.adj[v["node"]], 1):
                    speed = self._action_speed(v, slot)
                    duration = self.travel_ticks(self.distance(v["node"], nxt), speed)
                    remaining = dict(
                        v,
                        energy_wh=v["energy_wh"]
                        - self.power(v, True) * duration / 3600,
                    )
                    mask[slot] = (
                        tuple(sorted((v["node"], nxt))) not in self.closed
                        and not any(
                            other["home"] == nxt and other is not v
                            for other in self.vehicles
                        )
                        and math.isfinite(self._remaining_route_cost(remaining, nxt))
                    )
            masks.append(mask)
        return masks

    def _remaining_route_cost(self, v, start):
        from .dispatch import route_cost

        return route_cost(self, v, v["cargo"], start, False)

    def observe(self):
        masks = self.masks()
        rows = []
        for v, mask in zip(self.vehicles, masks):
            pos = v["position"]
            goal = self.nodes[v["target"]] if v["target"] else pos
            deadline = min(
                (o["deadline_s"] for o in v["cargo"]), default=self.time + 120
            )
            row = [
                pos[0] / 120,
                pos[1] / 120,
                (goal[0] - pos[0]) / 120,
                (goal[1] - pos[1]) / 120,
                v["energy_wh"] / v["battery_wh"],
                sum(o["mass_kg"] for o in v["cargo"]) / v["capacity_kg"],
                max(-1, min(1, (deadline - self.time) / 120)),
                float(v["edge"] is not None),
                v["service"] / 2,
                float(v["target"] is not None),
                v["slow"],
                self.time / self.config["horizon_s"],
            ]
            for slot in range(1, 5):
                if slot <= len(self.adj[v["node"]]):
                    nxt = self.adj[v["node"]][slot - 1]
                    p = self.nodes[nxt]
                    d = self.route(nxt, v["target"])[0] if v["target"] else 0
                    row.extend(
                        [
                            (p[0] - pos[0]) / 120,
                            (p[1] - pos[1]) / 120,
                            min(d / 240, 2),
                            float(mask[slot]),
                            self.distance(v["node"], nxt) / 120,
                            1,
                        ]
                    )
                else:
                    row.extend([0] * 6)
            velocity = [0.0, 0.0, 0.0]
            if v["edge"]:
                end = self.nodes[v["edge"]["to"]]
                velocity = [(b - a) / v["edge"]["remaining"] for a, b in zip(pos, end)]
            row.extend([component / 10 for component in velocity] + [pos[2] / 30])
            rows.append(row)
        neighbors = [
            [math.dist(a["position"], b["position"]) <= 80 for b in self.vehicles]
            for a in self.vehicles
        ]
        return dict(
            observation=rows,
            action_mask=masks,
            neighbors=neighbors,
            observation_version=OBS_VERSION,
        )

    def heuristic(self):
        # Joint beam search lets two blocked aircraft vacate one another's
        # corridors together. Treating every other UAV as permanently stationary
        # makes such escape moves impossible and can strand returning aircraft.
        masks = self.masks()
        options, forecasts = [], []
        for v, mask in zip(self.vehicles, masks):
            plan = self.reservations.get(v["uav_id"])
            preferred = plan["actions"].get(str(self.time), 0) if plan else None
            choices = []
            for action, allowed in enumerate(mask):
                if not allowed:
                    continue
                if action:
                    nxt = self.adj[v["node"]][action - 1]
                    distance = self.route(nxt, v["target"])[0]
                    cost = distance + self.distance(v["node"], nxt)
                    cost += 30 * v.get("recent_nodes", []).count(nxt)
                else:
                    cost = self.route(v["node"], v["target"])[0] if v["target"] else 0
                    if v["target"] and not v["service"] and not v["edge"]:
                        cost += 5 + 15 * min(v.get("hold_ticks", 0), 12)
                if preferred is not None and action != preferred:
                    cost += 10000
                if math.isfinite(cost):
                    choices.append((cost, action))
            if not choices:
                choices = [(0, 0)]
            options.append(sorted(choices))
            forecasts.append({a: self._forecast(v, a) for _, a in choices})
        compatible = {}

        def valid(i, a, j, b):
            key = (i, a, j, b)
            if key not in compatible:
                compatible[key] = (
                    separation(forecasts[i][a], forecasts[j][b])
                    >= self.config["separation_m"] - 1e-7
                )
            return compatible[key]

        beam = [(0, [])]
        for i, choices in enumerate(options):
            candidates = []
            for score, actions in beam:
                for cost, action in choices:
                    if all(
                        valid(i, action, j, previous)
                        for j, previous in enumerate(actions)
                    ):
                        candidates.append((score + cost, actions + [action]))
            beam = heapq.nsmallest(64, candidates)
            if not beam:
                # WAIT may still be overridden by existing committed motion;
                # step() remains authoritative and reports any impossibility.
                return [0] * len(self.vehicles)
        return beam[0][1]

    def _forecast(self, v, action, horizon=20):
        edge = v["edge"]
        if edge:
            end, remaining = self.nodes[edge["to"]], edge["remaining"]
        elif action:
            end = self.nodes[self.adj[v["node"]][action - 1]]
            remaining = self.distance(v["node"], self.adj[v["node"]][action - 1]) / (
                self._action_speed(v, action)
            )
        else:
            return [(0, horizon, v["position"], v["position"], "waiting")]
        # The final fractional edge duration still consumes a whole step.
        # Match step() exactly, rather than predicting an early arrival.
        ticks = math.ceil(max(0.0, remaining - 1e-8))
        whole = max(0, ticks - 1)
        middle = [a + (b - a) * whole / remaining for a, b in zip(v["position"], end)]
        segments = []
        if whole:
            segments.append((0, whole, v["position"], middle, "flying"))
        segments.append((whole, ticks, middle, end, "flying"))
        segments.append((ticks, max(horizon, ticks) + 1, end, end, "waiting"))
        return segments

    def _flight_state(self, v):
        return "flying" if v["cargo"] else "returning"

    def _arrive(self, v):
        if v["cargo"]:
            v.update(service=2, state="delivery")
            return
        v.update(target=None, state="idle")
        for trip in reversed(self.trips):
            if trip["uav_id"] == v["uav_id"] and trip["end_time_s"] is None:
                trip["end_time_s"] = self.time + 1
                break

    def _finish_service(self, v):
        if v["state"] == "delivery":
            delivered = [o for o in v["cargo"] if o["goal"] == v["node"]]
            for o in delivered:
                o.update(state="delivered", delivered_at=self.time + 1)
                self._event("delivered", o["order_id"], uav_id=v["uav_id"], time_s=self.time + 1)
            v["cargo"] = [o for o in v["cargo"] if o not in delivered]
        v["target"] = v["cargo"][0]["goal"] if v["cargo"] else v["home"]
        v["state"] = "waiting"

    def step(self, proposed):
        if self.status in ("completed", "truncated", "failed", "stopped"):
            raise ValueError("Episode has ended")
        if len(proposed) != len(self.vehicles):
            raise ValueError("One action required per UAV")
        masks = self.masks()
        if any(type(a) is not int or not 0 <= a < self.action_size for a in proposed):
            raise ValueError("Invalid action")
        executed = [a if mask[a] else 0 for a, mask in zip(proposed, masks)]
        reasons = [
            None if a == b else "action_mask" for a, b in zip(proposed, executed)
        ]
        interventions = {}
        # Conservatively reserve full committed edge and its endpoint. Recheck
        # after WAIT replacements: rejecting one action can invalidate another.
        for _ in range(len(executed) + 1):
            changed = False
            for i, j in combinations(range(len(executed)), 2):
                forecast = separation(self._forecast(self.vehicles[i], executed[i]),
                                      self._forecast(self.vehicles[j], executed[j]))
                if forecast < self.config["separation_m"] - 1e-7:
                    candidates = [
                        k
                        for k in (i, j)
                        if executed[k] and not self.vehicles[k]["edge"]
                    ]
                    if candidates:
                        k = max(
                            candidates, key=lambda k: (k - self.time) % len(executed)
                        )
                        executed[k] = 0
                        reasons[k] = "joint_reservation"
                        interventions[(i, j)] = (forecast, k)
                        changed = True
            if not changed:
                break
        old = [list(v["position"]) for v in self.vehicles]
        delivered_before = sum(o["state"] == "delivered" for o in self.orders)
        energy_before, wait_before = self.energy_used, self.wait_s
        progress = 0.0
        for i, (v, action) in enumerate(zip(self.vehicles, executed)):
            self.action_count += 1
            self.interventions += proposed[i] != action
            self.decisions.append(
                dict(
                    time_s=self.time,
                    uav_id=v["uav_id"],
                    proposed_action=proposed[i],
                    executed_action=action,
                    intervention_reason=reasons[i],
                    plan_version=self.plan_version,
                )
            )
            target = self.nodes[v["target"]] if v["target"] else v["position"]
            before = math.dist(v["position"], target)
            if action and not v["edge"]:
                nxt = self.adj[v["node"]][action - 1]
                speed = self._action_speed(v, action)
                v["edge"] = {
                    "to": nxt,
                    "speed_mps": speed,
                    "remaining": self.distance(v["node"], nxt) / speed,
                }
            moving = v["edge"] is not None
            docked = not moving and not v["service"] and v["node"] == v["home"]
            dz = 0.0
            if moving:
                edge = v["edge"]
                end = self.nodes[edge["to"]]
                fraction = min(1, 1 / edge["remaining"])
                dz = (end[2] - v["position"][2]) * fraction
            cost = (
                self._step_power(v, moving, dz) / 3600
                if not docked and (moving or v["service"] or v["target"])
                else 0
            )
            v["energy_wh"] -= cost
            self.energy_used += cost
            if moving:
                edge = v["edge"]
                end = self.nodes[edge["to"]]
                fraction = min(1, 1 / edge["remaining"])
                v["position"] = [
                    a + (b - a) * fraction for a, b in zip(v["position"], end)
                ]
                edge["remaining"] -= 1
                v["state"] = self._flight_state(v)
                if edge["remaining"] <= 1e-8:
                    v["recent_nodes"] = (v.get("recent_nodes", []) + [v["node"]])[-6:]
                    v["node"] = edge["to"]
                    v["edge"] = None
                    if v["node"] == v["target"]:
                        self._arrive(v)
            elif v["service"]:
                v["service"] -= 1
                if not v["service"]:
                    self._finish_service(v)
            elif v["target"]:
                v["state"] = "waiting"
                self.wait_s += 1
            v["hold_ticks"] = (
                v.get("hold_ticks", 0) + 1
                if v["target"] and not moving and not v["service"]
                else 0
            )
            progress += (before - math.dist(v["position"], target)) / 40
        self.time += 1
        self.sequence += 1
        active = any(v["target"] for v in self.vehicles)
        moved = any(
            math.dist(p, v["position"]) > 1e-8 for p, v in zip(old, self.vehicles)
        )
        servicing = any(v["service"] for v in self.vehicles)
        self.stall_s = self.stall_s + 1 if active and not moved and not servicing else 0
        deadlock = self.stall_s == self.config.get("deadlock_window_s", 30)
        if deadlock:
            self.deadlocks += 1
            self._event("deadlock", "No fleet motion or service for configured window")
        clearances = {}
        for i, j in combinations(range(len(old)), 2):
            d = separation(
                [(0, 1, old[i], self.vehicles[i]["position"], "flying")],
                [(0, 1, old[j], self.vehicles[j]["position"], "flying")],
            )
            clearances[(i, j)] = d
            self.minimum_separation = min(
                d,
                (
                    self.minimum_separation
                    if self.minimum_separation is not None
                    else math.inf
                ),
            )
            if d < self.config["separation_m"] - 1e-7:
                self.violations += 1
        terminated = (
            deadlock
            or self.violations > 0
            or any(v["energy_wh"] < 0 for v in self.vehicles)
        )
        if terminated:
            self.status = "failed"
            self.failure_reason = (
                "deadlock"
                if deadlock
                else "separation_violation" if self.violations else "energy_exhausted"
            )
        elif all(o["state"] == "delivered" for o in self.orders) and all(
            v["node"] == v["home"] and not v["edge"] for v in self.vehicles
        ):
            self.status = "completed"
            terminated = True
        else:
            self.status = "running"
        truncated = not terminated and self.time >= self.config["horizon_s"]
        if truncated:
            self.status = "truncated"
        delivered = (
            sum(o["state"] == "delivered" for o in self.orders) - delivered_before
        )
        late = sum(
            o["state"] != "delivered" and o["deadline_s"] < self.time
            for o in self.orders
        )
        weights = self.config.get("reward", {})
        reward = (
            weights.get("delivery", 5) * delivered
            + weights.get("progress", 0.1) * progress
            - weights.get("wait", 0.02) * (self.wait_s - wait_before)
            - weights.get("energy", 1) * (self.energy_used - energy_before)
            - weights.get("late", 0.01) * late
            - (weights.get("failure", 10) if self.status == "failed" else 0)
            - weights.get("deadlock", 1) * deadlock
        )
        self._record()
        return (
            self.observe(),
            reward,
            terminated,
            truncated,
            {"executed": executed, "reasons": reasons, "conflicts": interventions,
             "clearances": clearances},
        )

    def add_event(self, event):
        if self.status in ("completed", "truncated", "failed", "stopped"):
            raise ValueError("Episode has ended")
        start_clock = time.perf_counter()
        kind = event["type"]
        if kind == "close_edge":
            a, b = event["edge"]
            if a not in self.adj or b not in self.adj[a]:
                raise ValueError("Unknown corridor")
            self.closed.add(tuple(sorted((a, b))))  # committed aircraft may exit
        elif kind == "open_edge":
            a, b = event["edge"]
            if a not in self.adj or b not in self.adj[a]:
                raise ValueError("Unknown corridor")
            self.closed.discard(tuple(sorted(event["edge"])))
        elif kind == "slow_uav":
            v = next((v for v in self.vehicles if v["uav_id"] == event["uav_id"]), None)
            if not v or not 0.25 <= event["factor"] <= 1:
                raise ValueError("Unknown UAV or invalid speed factor")
            v["slow"] = float(event["factor"])  # applies to subsequent edges
        elif kind == "new_order":
            o = dict(event["order"])
            if (
                o["goal"] not in self.nodes
                or (self.config.get("campus") and o["goal"] not in {p["node"] for p in self.config["campus"]["pads"]})
                or any(v["home"] == o["goal"] for v in self.vehicles)
                or not isinstance(o["order_id"], str)
                or not o["order_id"]
                or not 0 < o["mass_kg"] <= 3
                or not math.isfinite(o["deadline_s"])
                or o["deadline_s"] <= self.time
                or any(x["order_id"] == o["order_id"] for x in self.orders)
            ):
                raise ValueError("Invalid order")
            o.update(
                release_time_s=self.time,
                state="pending",
                assigned_uav=None,
                delivered_at=None,
            )
            self.orders.append(o)
        else:
            raise ValueError("Unknown event type")
        self.reservations.clear()
        self._version(kind)
        self.sequence += 1
        self._event(kind, "External simulation event", payload=event)
        self.replan_pending = True
        if self.config.get("dispatcher") == "alns":
            from .dispatch import reorder_onboard

            if reorder_onboard(self):
                self._version("event_onboard_replan")
        self.replan_latencies.append((time.perf_counter() - start_clock) * 1000)

    def _record(self):
        mapping = {"idle": "waiting", "returning": "flying"}
        for v in self.vehicles:
            x, y, z = v["position"]
            self.telemetry.append(
                dict(
                    uav_id=v["uav_id"],
                    time_s=self.time,
                    x=x,
                    y=y,
                    z=z,
                    status=mapping.get(v["state"], v["state"]),
                )
            )
            self.states.append(
                dict(
                    uav_id=v["uav_id"],
                    time_s=self.time,
                    energy_wh=v["energy_wh"],
                    load_kg=sum(o["mass_kg"] for o in v["cargo"]),
                    cargo=[o["order_id"] for o in v["cargo"]],
                    state=v["state"],
                )
            )

    def metrics(self):
        delivered = [o for o in self.orders if o["state"] == "delivered"]
        return dict(
            delivered=len(delivered),
            total_orders=len(self.orders),
            completion_rate=len(delivered) / max(1, len(self.orders)),
            on_time_rate=sum(o["delivered_at"] <= o["deadline_s"] for o in delivered)
            / max(1, len(self.orders)),
            energy_wh=self.energy_used,
            wait_s=self.wait_s,
            elapsed_s=self.time,
            makespan_s=self.time if self.status == "completed" else None,
            minimum_separation_m=self.minimum_separation,
            separation_violation_steps=self.violations,
            intervention_rate=self.interventions / max(1, self.action_count),
            unserved=len(self.orders) - len(delivered),
            deadlock_count=self.deadlocks,
            replan_ms_mean=sum(self.replan_latencies)
            / max(1, len(self.replan_latencies)),
            replan_ms_max=max(self.replan_latencies, default=0),
        )

    def snapshot(self):
        return copy.deepcopy(
            dict(
                schema_version="3.0",
                sequence=self.sequence,
                sim_time=self.time,
                plan_version=self.plan_version,
                status=self.status,
                failure_reason=self.failure_reason,
                vehicles=self.vehicles,
                orders=self.orders,
                closed_edges=list(self.closed),
                metrics=self.metrics(),
                events=self.events[-20:],
                policy_decisions=self.decisions[-len(self.vehicles) :],
            )
        )

"""Piecewise-linear trajectories; separation is checked continuously, not by samples."""
import math
from .planner import shortest_path


def position(segment, t):
    t0, t1, a, b, _ = segment
    f = (t-t0)/(t1-t0)
    return [x+(y-x)*f for x, y in zip(a, b)]


def separation(left, right):
    best = math.inf
    for a in left:
        for b in right:
            lo, hi = max(a[0], b[0]), min(a[1], b[1])
            if lo > hi:
                continue
            pa, pb = position(a, lo), position(b, lo)
            delta = [x-y for x, y in zip(pa, pb)]
            velocity = [(a[3][i]-a[2][i])/(a[1]-a[0]) -
                        (b[3][i]-b[2][i])/(b[1]-b[0]) for i in range(3)]
            vv = sum(v*v for v in velocity)
            dt = max(0, min(hi-lo, -sum(d*v for d,v in zip(delta,velocity))/vv)) if vv else 0
            best = min(best, math.sqrt(sum((d+v*dt)**2 for d,v in zip(delta,velocity))))
    return best


def trajectory(route, departure, speed, pickup, delivery):
    segments = []
    t = 0.0
    for duration, status in [(departure, 'waiting'), (pickup, 'pickup')]:
        if duration:
            segments.append((t, t+duration, route[0], route[0], status))
            t += duration
    for a, b in zip(route, route[1:]):
        duration = math.dist(a,b)/speed
        if duration:
            segments.append((t,t+duration,a,b,'flying'))
            t += duration
    if delivery:
        segments.append((t,t+delivery,route[-1],route[-1],'delivery'))
    return segments


def simulate(scene):
    plans = []
    rules = scene['rules']
    for mission in sorted(scene['missions'], key=lambda m: (-m['priority'],m['uav_id'])):
        route = shortest_path(scene, mission['start'], mission['goal'])
        for delay in range(rules['max_delay_s']+1):
            segments = trajectory(route, delay, mission['speed_mps'], rules['pickup_s'], rules['delivery_s'])
            if all(separation(segments,p['segments']) >= rules['separation_m'] for p in plans):
                plans.append({'uav_id':mission['uav_id'], 'delay_s':delay, 'segments':segments})
                break
        else:
            raise ValueError(f"Cannot safely schedule {mission['uav_id']} within delay budget")
    return plans


def telemetry(plans, run_id, step):
    rows = []
    for plan in plans:
        segments = plan['segments']
        end = segments[-1][1]
        # Include exact state transitions as well as the regular sample clock.
        times = {i*step for i in range(math.floor(end/step)+1)}
        times.update(s[0] for s in segments)
        times.add(end)
        for t in sorted(times):
            segment = next((s for s in segments if s[0] <= t < s[1]), segments[-1])
            p = position(segment,t)
            rows.append(dict(run_id=run_id,uav_id=plan['uav_id'],time_s=t,
                             x=p[0],y=p[1],z=p[2],status='completed' if t == end else segment[4]))
    return sorted(rows,key=lambda r:(r['time_s'],r['uav_id']))

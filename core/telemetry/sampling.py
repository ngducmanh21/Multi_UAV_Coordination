import math
from ..simulation.trajectory import position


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

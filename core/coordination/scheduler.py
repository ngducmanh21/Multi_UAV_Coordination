from ..planning.routes import shortest_path
from ..simulation.trajectory import trajectory
from .separation import separation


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

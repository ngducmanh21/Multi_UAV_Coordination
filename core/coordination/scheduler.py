from ..planning.routes import shortest_path
from ..simulation.trajectory import trajectory
from .separation import separation
from ..contracts import normalize_scenario
from ..validation.scenario import validate


class SchedulingError(ValueError):
    """No feasible schedule found by this baseline; not a proof of infeasibility."""


def simulate(scene):
    validate(scene)
    scene = normalize_scenario(scene)
    plans = []
    rules = scene['rules']
    for mission in sorted(scene['missions'], key=lambda m: (-m['priority'],m['uav_id'])):
        try:
            node_ids = shortest_path(scene, mission['start'], mission['goal'], return_node_ids=True)
        except ValueError as error:
            raise SchedulingError(str(error)) from error
        route = [scene['nodes'][node] for node in node_ids]
        for delay in range(rules['max_delay_s']+1):
            segments = trajectory(route, mission['release_time_s']+delay, mission['speed_mps'], mission['pickup_duration_s'], mission['delivery_duration_s'])
            if mission['deadline_s'] is not None and segments[-1][1] > mission['deadline_s']:
                break
            if all(separation(segments,p['segments']) >= rules['separation_m'] for p in plans):
                plans.append({'uav_id':mission['uav_id'], 'delay_s':delay, 'segments':segments, 'route_node_ids':node_ids})
                break
        if not plans or plans[-1]['uav_id'] != mission['uav_id']:
            raise SchedulingError(f"Baseline found no schedule for {mission['uav_id']} within delay/deadline constraints")
    return plans

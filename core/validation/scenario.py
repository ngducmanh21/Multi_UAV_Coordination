import math
from ..contracts import normalize_scenario


def validate(s):
    s = normalize_scenario(s)
    def number(x, positive=False):
        if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or (positive and x <= 0):
            raise ValueError('Expected finite number' + (' > 0' if positive else ''))
    if s.get('schema_version') != '1.0' or s.get('coordinate_frame') != 'ENU':
        raise ValueError('Expected schema 1.0 and local ENU coordinates')
    for point in list(s['nodes'].values()) + [s['origin']['lon_lat_height']]:
        if len(point) != 3:
            raise ValueError('Coordinates require 3 numbers')
        for x in point:
            number(x)
    lon,lat,_ = s['origin']['lon_lat_height']
    if not -180 <= lon <= 180 or not -90 <= lat <= 90:
        raise ValueError('Invalid WGS84 origin')
    for a,b in s['edges']:
        if a not in s['nodes'] or b not in s['nodes'] or a == b:
            raise ValueError('Invalid corridor edge')
        if math.dist(s['nodes'][a],s['nodes'][b]) == 0:
            raise ValueError('Corridor edge must have nonzero length')
    for box in s['obstacles']:
        for key in ['min','max']:
            if len(box[key]) != 3:
                raise ValueError('Invalid obstacle')
            for x in box[key]: number(x)
        if any(a >= b for a,b in zip(box['min'],box['max'])):
            raise ValueError('Obstacle min must be below max')
    for key in ['separation_m','obstacle_clearance_m','pickup_s','delivery_s','sample_step_s']:
        number(s['rules'][key],True)
    delay = s['rules']['max_delay_s']
    if type(delay) is not int or not 0 <= delay <= 3600:
        raise ValueError('max_delay_s must be integer 0..3600')
    ids = set()
    mission_ids = set()
    if not isinstance(s['scenario_id'], str) or not s['scenario_id']:
        raise ValueError('scenario_id must be nonempty')
    if any(n not in s['nodes'] for n in s['node_metadata']):
        raise ValueError('Node metadata references missing node')
    if not s['missions']: raise ValueError('At least one mission required')
    for m in s['missions']:
        if not isinstance(m['uav_id'],str) or not m['uav_id'] or m['uav_id'] in ids:
            raise ValueError('UAV IDs must be nonempty and unique')
        ids.add(m['uav_id'])
        if not isinstance(m['mission_id'],str) or not m['mission_id'] or m['mission_id'] in mission_ids:
            raise ValueError('Mission IDs must be nonempty and unique')
        mission_ids.add(m['mission_id'])
        number(m['release_time_s'])
        if m['release_time_s'] < 0: raise ValueError('release_time_s must be nonnegative')
        if m['deadline_s'] is not None:
            number(m['deadline_s'])
            if m['deadline_s'] < m['release_time_s']: raise ValueError('Deadline precedes release')
        number(m['pickup_duration_s'],True)
        number(m['delivery_duration_s'],True)
        if m['start'] not in s['nodes'] or m['goal'] not in s['nodes'] or m['start'] == m['goal']:
            raise ValueError('Invalid start/goal')
        number(m['speed_mps'],True)
        number(m['priority'])

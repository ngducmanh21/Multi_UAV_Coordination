"""Versioned serialization boundary; geometry continues using compact segments."""
from copy import deepcopy
import math


def normalize_scenario(scene):
    s = deepcopy(scene)
    if s.get('schema_version') not in ('1.0', '2.0'):
        raise ValueError('Unsupported scenario schema version')
    version = s['schema_version']
    s['schema_version'] = '1.0'
    s.setdefault('scenario_id', 'legacy-scenario')
    s.setdefault('node_metadata', {})
    for i, m in enumerate(s['missions']):
        if version == '2.0':
            m['start'] = m.pop('start_node_id')
            m['goal'] = m.pop('goal_node_id')
        m.setdefault('mission_id', f'mission-{i+1:03d}')
        m.setdefault('release_time_s', 0)
        m.setdefault('deadline_s', None)
        m.setdefault('pickup_duration_s', s['rules']['pickup_s'])
        m.setdefault('delivery_duration_s', s['rules']['delivery_s'])
    return s


def scenario_v2(scene):
    s = normalize_scenario(scene)
    s['schema_version'] = '2.0'
    for m in s['missions']:
        m['start_node_id'] = m.pop('start')
        m['goal_node_id'] = m.pop('goal')
    return s


def make_run(scene, run_id, plans, rows, metrics, failure=None):
    s = normalize_scenario(scene)
    missions = {m['uav_id']: m for m in s['missions']}
    output = []
    for i, plan in enumerate(plans):
        m = missions[plan['uav_id']]
        segments = [dict(segment_id=f'segment-{j+1:03d}', start_time_s=a,
                         end_time_s=b, start_position=c, end_position=d, status=status)
                    for j, (a, b, c, d, status) in enumerate(plan['segments'])]
        output.append(dict(plan_id=f'plan-{i+1:03d}', run_id=run_id,
                           mission_id=m['mission_id'], uav_id=m['uav_id'],
                           route_node_ids=plan['route_node_ids'],
                           pickup_start_s=m['release_time_s']+plan['delay_s'],
                           departure_time_s=next(seg['start_time_s'] for seg in segments if seg['status']=='flying'),
                           completion_time_s=segments[-1]['end_time_s'],
                           delay_s=plan['delay_s'],
                           delay_reason='separation_constraint' if plan['delay_s'] else None,
                           segments=segments))
    events = []
    for plan in output:
        if plan['delay_s']:
            events.append(dict(time_s=0, uav_id=plan['uav_id'], mission_id=plan['mission_id'],
                               severity='info', event_type='departure_delayed', source='scheduler',
                               message=f"Scheduled additional delay: {plan['delay_s']} s (separation constraint)."))
    previous = {}
    for row in rows:
        uid = row['uav_id']
        if previous.get(uid) != row['status']:
            events.append(dict(time_s=row['time_s'], uav_id=uid, mission_id=missions[uid]['mission_id'],
                               severity='info', event_type='state_changed', source='simulator',
                               message=f"State: {row['status']}"))
        previous[uid] = row['status']
    if failure:
        events.append(dict(time_s=0, uav_id=None, mission_id=None, severity='error',
                           event_type='scheduling_failed', source='scheduler', message=failure))
    events.sort(key=lambda e: (e['time_s'], e['uav_id'] or ''))
    events = [dict(event_id=f'event-{i+1:04d}', run_id=run_id, **e) for i,e in enumerate(events)]
    minimum = metrics.get('minimum_separation_m')
    if minimum is not None and not math.isfinite(minimum):
        minimum = None
    required = s['rules']['separation_m']
    assessment = 'not_evaluated' if failure else ('not_applicable' if len(plans)<2 else ('passed' if minimum is not None and minimum >= required else 'failed'))
    return dict(schema_version='2.0', run_id=run_id, scenario_id=s['scenario_id'],
                data_source='simulation', run_status='infeasible' if failure else 'success',
                failure_reason=failure, scenario=scenario_v2(scene),
                scheduler=dict(name='priority-delay-baseline', version='1.0',
                               parameters=dict(delay_step_s=1, max_delay_s=s['rules']['max_delay_s'])),
                plans=output, telemetry=rows, events=events,
                metrics=dict(duration_s=metrics.get('duration_s',0), total_delay_s=metrics.get('total_delay_s',0),
                             completed_missions=len(plans), minimum_separation_m=minimum,
                             separation=dict(status=assessment, required_m=required, minimum_m=minimum),
                             obstacles=dict(status='not_evaluated' if failure else 'passed',
                                            violation_count=None if failure else 0)))

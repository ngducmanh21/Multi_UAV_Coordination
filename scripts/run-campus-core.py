"""Produce a real multi-UAV campus replay from the reservation simulator."""
import sys,json,time
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from core.online.environment import CorridorEnv,scenario,OBS_VERSION
from core.online.contracts import validate_export
env=CorridorEnv(scenario(seed=21,uavs=4,orders=8,horizon=1200,map_id='utc-campus'))
start=time.perf_counter()
while env.status not in ('completed','failed','truncated'):
    env.prepare();env.step(env.heuristic())
    if env.time%50==0:print(env.time,env.metrics(),flush=True)
run_id='utc-campus-reservation-21';policy={'name':'heuristic','checkpoint_sha256':None}
data=dict(schema_version='3.0',run_id=run_id,source='online_simulation',
 snapshot=dict(env.snapshot(),run_id=run_id,control_state='ended',policy=policy,scenario=env.config),
 config=env.config,telemetry=[dict(r,run_id=run_id) for r in env.telemetry],vehicle_state=env.states,
 policy_decisions=[dict(r,observation_version=OBS_VERSION,policy_version='reservation-beam-v1') for r in env.decisions],
 events=env.events,assignments=env.assignments,trips=env.trips,plan_versions=env.plan_versions,
 metrics=env.metrics(),run_metadata={'campus_sha256':env.config['campus']['sha256'],'runtime_s':time.perf_counter()-start})
validate_export(data)
(root/'web/data/campus-example.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
print('CAMPUS_RESULT',env.status,json.dumps(env.metrics()),'seconds',time.perf_counter()-start,flush=True)
if env.status!='completed' or env.violations:raise RuntimeError('Campus acceptance failed')

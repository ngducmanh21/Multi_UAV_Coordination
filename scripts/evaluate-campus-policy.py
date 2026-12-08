"""Evaluate a frozen campus checkpoint and export a predetermined learned replay."""
import argparse,hashlib,json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import torch
from core.online.learning import load_policy,infer
from core.online.environment import scenario
from core.online.campus_learning import CampusEnv,CAMPUS_OBS_VERSION,CAMPUS_V2_VERSION
from core.online.history_features import environment_for_observation
from core.online.contracts import validate_export
from core.online.events import training_events
p=argparse.ArgumentParser()
p.add_argument('--checkpoint',required=True);p.add_argument('--seeds',default='40001,40002,40003')
p.add_argument('--uavs',type=int,default=4);p.add_argument('--orders',type=int,default=8);p.add_argument('--horizon',type=int,default=1200)
p.add_argument('--output',required=True);p.add_argument('--replay');p.add_argument('--dynamic',action='store_true')
a=p.parse_args();torch.set_num_threads(1)
model,checkpoint=load_policy(a.checkpoint);sha=hashlib.sha256(Path(a.checkpoint).read_bytes()).hexdigest()
seeds=[int(s) for s in a.seeds.split(',')]
policy_name='campus-gnn-mappo-v2' if model.observation_version==CAMPUS_V2_VERSION else 'campus-gnn-mappo'
report={'checkpoint_sha256':sha,'campus_sha256':model.campus_sha256,'seeds':seeds,'rows':[],'note':'Fixed held-out seeds; all outcomes retained. CPU evaluation.'}
report['evaluation_source_sha256']={name:hashlib.sha256((Path('core/online')/name).read_bytes()).hexdigest() for name in ('environment.py','reservations.py','learning.py','campus_learning.py')}
for seed in seeds:
    for name in ('heuristic',policy_name):
        env=environment_for_observation(scenario(seed=seed,uavs=a.uavs,orders=a.orders,horizon=a.horizon,map_id='utc-campus'),model.observation_version)
        events=dict(training_events(env.config)) if a.dynamic else {}
        started=time.perf_counter()
        while env.status not in ('completed','failed','truncated'):
            if env.time in events:env.add_event(events[env.time])
            obs=env.prepare();actions=env.heuristic() if name=='heuristic' else infer(model,obs)
            env.step(actions)
            if env.time%100==0:print(json.dumps({'progress':name,'seed':seed,'sim_time':env.time,'wall_s':time.perf_counter()-started}),flush=True)
        row=dict(policy=name,seed=seed,status=env.status,failure_reason=env.failure_reason,dynamic=a.dynamic,wall_s=time.perf_counter()-started,**env.metrics())
        report['rows'].append(row);print(json.dumps(row),flush=True)
        Path(a.output).parent.mkdir(parents=True,exist_ok=True);Path(a.output).write_text(json.dumps(report,indent=2),encoding='utf-8')
        if a.replay and seed==seeds[0] and name==policy_name:
            run_id=f'campus-learned-{seed}';policy={'name':name,'checkpoint_sha256':sha,'observation_version':model.observation_version}
            data=dict(schema_version='3.0',run_id=run_id,source='online_simulation',config=env.config,
              snapshot=dict(env.snapshot(),run_id=run_id,scenario=env.config,control_state='ended',policy=policy),
              telemetry=[dict(r,run_id=run_id) for r in env.telemetry],vehicle_state=env.states,
              policy_decisions=[dict(r,observation_version=model.observation_version,policy_version=sha) for r in env.decisions],
              events=env.events,assignments=env.assignments,trips=env.trips,plan_versions=env.plan_versions,metrics=env.metrics(),
              run_metadata={'checkpoint_sha256':sha,'campus_sha256':model.campus_sha256,'training_env_steps':checkpoint['env_steps'],'evaluation_seed':seed})
            from core.online.campus import edge_clear
            graph=env.config["campus"];previous={};checked=0
            for r in env.telemetry:
                point=[r[k] for k in ("x","y","z")]
                if r["uav_id"] in previous:
                    if not edge_clear(graph,previous[r["uav_id"]],point):raise ValueError("Learned telemetry intersects campus geometry")
                    checked+=1
                previous[r["uav_id"]]=point
            data["run_metadata"]["geometry_checked_segments"]=checked
            data["run_metadata"]["geometry_violations"]=0
            validate_export(data);Path(a.replay).write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')

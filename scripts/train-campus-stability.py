"""Corrective DAgger fine-tuning of a MAPPO campus actor; no teacher at inference."""
import argparse, hashlib, json, random, sys, time, copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import torch
from core.online.learning import load_policy, infer, tensors, evaluate
from core.online.campus_learning import CampusEnvV2, extend_campus_policy, CAMPUS_V2_VERSION
from core.online.environment import scenario
from core.online.events import training_events


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--checkpoint', default='models/campus-gnn-mappo.pt')
    p.add_argument('--output', required=True)
    p.add_argument('--rounds', type=int, default=3)
    p.add_argument('--episodes', type=int, default=6)
    p.add_argument('--epochs', type=int, default=25)
    p.add_argument('--validation-count', type=int, default=4)
    p.add_argument('--seed', type=int, default=9100000)
    p.add_argument('--learning-rate', type=float, default=0.0005)
    args=p.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(1);torch.manual_seed(args.seed);rng=random.Random(args.seed)
    model, parent=load_policy(args.checkpoint)
    if model.observation_version != CAMPUS_V2_VERSION:model=extend_campus_policy(model)
    optimizer=torch.optim.Adam(model.parameters(),lr=args.learning_rate)
    validation=list(range(11001,11001+args.validation_count))
    source={name:hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in ['scripts/train-campus-stability.py','core/online/campus_learning.py','core/online/learning.py','core/online/reservations.py','core/online/environment.py','core/online/events.py']}
    provenance=dict(method='DAgger corrective imitation after MAPPO',arguments=vars(args),parent_sha256=hashlib.sha256(Path(args.checkpoint).read_bytes()).hexdigest(),validation_seeds=validation,test_seeds=list(range(61001,61006))+list(range(62001,62006)),retired_test_seeds=[40001,40002,40003,50001,50002],source_sha256=source,note='Teacher labels and joint teacher mixture only during training; evaluation is pure neural actor + shared shield. No test-driven selection.')
    (out/'protocol.json').write_text(json.dumps(provenance,indent=2),encoding='utf-8')
    (out/'source').mkdir()
    for name in source:(out/'source'/Path(name).name).write_bytes(Path(name).read_bytes())
    dataset=[];steps=0;best=(-1,-1,-1);started=time.perf_counter()
    for round_id in range(1,args.rounds+1):
        model.eval()
        for episode in range(args.episodes):
            seed=args.seed+round_id*100+episode
            env=CampusEnvV2(scenario(seed=seed,uavs=4,orders=8,horizon=1200,map_id='utc-campus'))
            events=dict(training_events(env.config)) if episode%2 else {}
            teacher_probability=max(0.25,0.95-0.2*(round_id-1))
            while env.status not in ('completed','failed','truncated'):
                if env.time in events:env.add_event(events[env.time])
                observation=env.prepare();expert=env.heuristic();values=tensors(observation)
                active=values[1].sum(-1)>1
                if active.any():dataset.append((*values,torch.tensor([expert]),active))
                actions=expert if rng.random()<teacher_probability else infer(model,observation)
                env.step(actions);steps+=1
            print(json.dumps(dict(round=round_id,episode=episode,seed=seed,status=env.status,delivered=env.metrics()['delivered'],samples=len(dataset),steps=steps)),flush=True)
        model.train()
        for epoch in range(args.epochs):
            rng.shuffle(dataset)
            for start in range(0,len(dataset),64):
                obs,masks,neighbors,actions,active=[torch.cat([b[i] for b in dataset[start:start+64]]) for i in range(5)]
                dist,_=model(obs,masks,neighbors)
                loss=-dist.log_prob(actions)[active].mean()
                optimizer.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),0.5);optimizer.step()
        model.eval();rows=[]
        for dynamic in (False,True):
            for seed in validation:
                row=evaluate(model,[seed],orders=8,dynamic=dynamic,uavs=4,map_id='utc-campus',horizon=1200)[0]
                rows.append(row);print(json.dumps(dict(validation_round=round_id,**row)),flush=True)
        score=(sum(r['status']=='completed' for r in rows),sum(r['completion_rate'] for r in rows),-sum(r['wait_s'] for r in rows))
        meta=dict(parent['training_config'],observation_version=CAMPUS_V2_VERSION,source_sha256=source)
        ck=dict(parent,state_dict=model.state_dict(),spec=model.spec,observation_version=CAMPUS_V2_VERSION,training_config=meta,torch_rng=torch.get_rng_state(),python_rng=random.getstate(),corrective_training=dict(provenance,round=round_id,env_steps=steps,decision_frames=len(dataset),epochs_per_round=args.epochs),corrective_optimizer=optimizer.state_dict(),validation_score=list(score))
        torch.save(ck,out/'last.pt')
        if score>best:
            best=score;torch.save(ck,out/'best.pt');(out/'best-validation.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
        entry=dict(round=round_id,score=list(score),loss=float(loss.detach()),steps=steps,samples=len(dataset),wall_s=time.perf_counter()-started)
        with (out/'progress.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(entry)+'\n')
        print(json.dumps(entry),flush=True)
        if score[0]==len(rows) and all(r['separation_violation_steps']==0 for r in rows):break

if __name__=='__main__':main()

import argparse
import json
from pathlib import Path
from ..coordination.scheduler import simulate
from ..telemetry.sampling import telemetry
from ..telemetry.export import write_csv
from ..validation.scenario import validate
from ..evaluation.metrics import summarize


def main():
    parser = argparse.ArgumentParser(description='Run an offline multi-UAV scenario')
    parser.add_argument('--scenario',default='scenarios/examples/small-campus.json')
    parser.add_argument('--run-id',default='demo-001')
    args = parser.parse_args()
    if not args.run_id or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in args.run_id):
        parser.error('run-id must contain only ASCII letters, digits, - or _')
    scene = json.loads(Path(args.scenario).read_text())
    validate(scene)
    plans = simulate(scene)
    rows = telemetry(plans,args.run_id,scene['rules']['sample_step_s'])
    target = Path('runs')/args.run_id
    target.mkdir(parents=True,exist_ok=False)
    write_csv(target/'telemetry.csv', rows)
    result = {'run_id':args.run_id,'scenario':scene,'plans':plans,'telemetry':rows,
              'metrics': summarize(plans, rows)}
    payload = json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)
    (target/'run.json').write_text(payload)
    Path('web/run.json').write_text(payload)
    print(f'{target}: {len(rows)} rows; {result["metrics"]}')

if __name__ == '__main__':
    main()

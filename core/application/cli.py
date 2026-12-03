import argparse
import json
from pathlib import Path
from ..coordination.scheduler import simulate, SchedulingError
from ..telemetry.sampling import telemetry
from ..telemetry.export import write_csv
from ..validation.scenario import validate
from ..evaluation.metrics import summarize
from ..contracts import make_run


def main():
    parser = argparse.ArgumentParser(description='Run an offline multi-UAV scenario')
    parser.add_argument('--scenario',default='scenarios/examples/small-campus.json')
    parser.add_argument('--run-id',default='demo-001')
    args = parser.parse_args()
    if not args.run_id or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in args.run_id):
        parser.error('run-id must contain only ASCII letters, digits, - or _')
    scene = json.loads(Path(args.scenario).read_text(encoding='utf-8'))
    validate(scene)
    target = Path('runs')/args.run_id
    target.mkdir(parents=True,exist_ok=False)
    failure = None
    try:
        plans = simulate(scene)
    except SchedulingError as error:
        plans = []
        failure = str(error)
    rows = telemetry(plans,args.run_id,scene['rules']['sample_step_s'])
    write_csv(target/'telemetry.csv', rows)
    result = make_run(scene,args.run_id,plans,rows,summarize(plans,rows) if plans else {},failure)
    payload = json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)
    (target/'run.json').write_text(payload,encoding='utf-8')
    Path('web/run.json').write_text(payload,encoding='utf-8')
    print(f'{target}: {len(rows)} rows; {result["metrics"]}')
    if failure:
        raise SystemExit(2)

if __name__ == '__main__':
    main()

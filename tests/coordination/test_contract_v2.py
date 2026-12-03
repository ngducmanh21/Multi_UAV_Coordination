import json
import unittest
from pathlib import Path
from copy import deepcopy
from core.contracts import scenario_v2, make_run
from core.validation.scenario import validate
from core.coordination.scheduler import simulate, SchedulingError
from core.telemetry.sampling import telemetry
from core.evaluation.metrics import summarize
import os
import tempfile
from unittest.mock import patch
from core.application.cli import main


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.scene = scenario_v2(json.loads(Path('scenarios/examples/small-campus.json').read_text(encoding='utf-8')))

    def test_release_service_deadline_and_serialization(self):
        self.scene['missions'] = self.scene['missions'][:1]
        m = self.scene['missions'][0]
        m.update(release_time_s=10, pickup_duration_s=4, delivery_duration_s=6, deadline_s=60)
        validate(self.scene)
        plans = simulate(self.scene)
        rows = telemetry(plans,'test',1)
        run = make_run(self.scene,'test',plans,rows,summarize(plans,rows))
        p = run['plans'][0]
        self.assertEqual((p['pickup_start_s'],p['departure_time_s'],p['completion_time_s']),(10,14,60))
        self.assertEqual(p['delay_s'],0)
        self.assertEqual(run['metrics']['separation']['status'],'not_applicable')
        self.assertEqual(len([r for r in rows if r['status']=='completed']),1)
        self.assertEqual(p['route_node_ids'],['west','center','east'])
        m['deadline_s']=59
        with self.assertRaises(SchedulingError): simulate(self.scene)

    def test_invalid_references_and_duplicate_mission(self):
        for field,value in [('release_time_s',-1),('deadline_s',-1),('start_node_id','unknown')]:
            scene=deepcopy(self.scene);scene['missions'][0][field]=value
            with self.assertRaises(ValueError):validate(scene)
        self.scene['missions'][1]['mission_id']=self.scene['missions'][0]['mission_id']
        with self.assertRaises(ValueError):validate(self.scene)

    def test_failure_contract_has_no_fake_trajectories(self):
        run=make_run(self.scene,'failed',[],[],{},'No schedule within budget')
        self.assertEqual(run['run_status'],'infeasible')
        self.assertEqual(run['metrics']['separation']['status'],'not_evaluated')
        self.assertEqual(run['events'][0]['severity'],'error')
        self.assertEqual(run['telemetry'],[])

    def test_cli_failure_writes_header_and_report_and_exits_nonzero(self):
        scene=deepcopy(self.scene)
        scene['rules']['max_delay_s']=0
        cwd=Path.cwd()
        with tempfile.TemporaryDirectory() as folder:
            try:
                os.chdir(folder)
                Path('web').mkdir()
                Path('scenario.json').write_text(json.dumps(scene),encoding='utf-8')
                with patch('sys.argv',['core','--scenario','scenario.json','--run-id','failure-test']):
                    with self.assertRaises(SystemExit) as result: main()
                self.assertEqual(result.exception.code,2)
                report=json.loads(Path('runs/failure-test/run.json').read_text(encoding='utf-8'))
                self.assertEqual(report['run_status'],'infeasible')
                self.assertEqual(Path('runs/failure-test/telemetry.csv').read_text().strip(),'run_id,uav_id,time_s,x,y,z,status')
            finally:
                os.chdir(cwd)

    def test_v1_and_v2_produce_identical_geometry(self):
        legacy=json.loads(Path('scenarios/examples/small-campus.json').read_text(encoding='utf-8'))
        self.assertEqual(simulate(legacy),simulate(scenario_v2(legacy)))

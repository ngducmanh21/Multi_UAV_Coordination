import json
import unittest
from pathlib import Path
from core.geometry.obstacles import intersects
from core.planning.routes import shortest_path
from core.coordination.separation import separation
from core.coordination.scheduler import simulate
from core.telemetry.sampling import telemetry
from core.validation.scenario import validate

class TelemetryTests(unittest.TestCase):
    def setUp(self):
        self.scene=json.loads(Path('scenarios/examples/small-campus.json').read_text())

    def test_states_and_unique_rows(self):
        rows=telemetry(simulate(self.scene),'test',1)
        self.assertEqual(len(rows),len({(r['uav_id'],r['time_s']) for r in rows}))
        self.assertEqual({r['status'] for r in rows},{'waiting','pickup','flying','delivery','completed'})


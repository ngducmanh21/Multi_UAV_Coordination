import json
import unittest
from pathlib import Path
from core.geometry.obstacles import intersects
from core.planning.routes import shortest_path
from core.coordination.separation import separation
from core.coordination.scheduler import simulate
from core.telemetry.sampling import telemetry
from core.validation.scenario import validate

class PlanningTests(unittest.TestCase):
    def setUp(self):
        self.scene=json.loads(Path('scenarios/examples/small-campus.json').read_text())

    def test_obstacle_blocks_route(self):
        self.scene['obstacles'].append({'min':[-2,-2,0],'max':[2,2,50]})
        with self.assertRaises(ValueError): shortest_path(self.scene,'west','east')


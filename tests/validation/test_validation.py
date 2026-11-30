import json
import unittest
from pathlib import Path
from core.geometry.obstacles import intersects
from core.planning.routes import shortest_path
from core.coordination.separation import separation
from core.coordination.scheduler import simulate
from core.telemetry.sampling import telemetry
from core.validation.scenario import validate

class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.scene=json.loads(Path('scenarios/examples/small-campus.json').read_text())

    def test_reject_nan(self):
        self.scene['missions'][0]['speed_mps']=float('nan')
        with self.assertRaises(ValueError): validate(self.scene)


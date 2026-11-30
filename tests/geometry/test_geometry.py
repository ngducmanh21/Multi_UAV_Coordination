import json
import unittest
from pathlib import Path
from core.geometry.obstacles import intersects
from core.planning.routes import shortest_path
from core.coordination.separation import separation
from core.coordination.scheduler import simulate
from core.telemetry.sampling import telemetry
from core.validation.scenario import validate

class GeometryTests(unittest.TestCase):
    def setUp(self):
        self.scene=json.loads(Path('scenarios/examples/small-campus.json').read_text())

    def test_contact_is_collision(self):
        self.assertTrue(intersects([-2,1,0],[2,1,0],{'min':[-1,-1,-1],'max':[1,1,1]}))


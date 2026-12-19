import json
import tempfile
import unittest
from pathlib import Path

from chief_of_staff.config import load
from chief_of_staff.analysis import diagnose

ROOT = Path(__file__).resolve().parents[1]


class Distribution(unittest.TestCase):
    def test_license_and_notices_travel_with_plugin(self):
        for name in ("LICENSE","NOTICE"):
            self.assertEqual((ROOT/name).read_bytes(), (ROOT/"chief_of_staff"/name).read_bytes())

    def test_invalid_funnels(self):
        cfg=load(ROOT/"examples"/"pilot.json")
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"config.json"
            for invalid in [[],["readers"],["checks","checks"],["checks","undefined"],["checks",{}]]:
                cfg["projects"]["tutorial"]["funnel"]=invalid
                path.write_text(json.dumps(cfg))
                with self.assertRaises(ValueError):
                    load(path)

    def test_no_funnel_assumption(self):
        project=load(ROOT/"examples"/"pilot.json")["projects"]["tutorial"]
        del project["funnel"]
        sample=dict(source=project["source"],at=1,metrics={"readers":10,"starters":5})
        view=dict(as_of=1,stale=False,failed=[],missing=[],severe=[])
        self.assertNotIn("largest_count_drop",diagnose(project,[sample],view))

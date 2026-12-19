import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from integrations import analyst
from chief_of_staff.engine import ChiefOfStaff
from chief_of_staff.kanban import Kanban

Y="tutorial"


class FollowUp(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.path=root/"config.json"
        self.cfg=json.loads((Path(__file__).resolve().parents[1]/"examples"/"pilot.json").read_text())
        self.cfg["quiet_hours"]=""
        self.p=self.cfg["projects"][Y]
        self.p["worker"]="offline-analyst"
        self.path.write_text(json.dumps(self.cfg))
        self.now=1800000000
        self.app=ChiefOfStaff(root,lambda:self.now)
        self.data=dict(project=Y,source=self.p["source"],at=self.now,
                       metrics={k:int(v["target"]==">=1") for k,v in self.p["metrics"].items()})
        self.app.publish(self.data)
        token=self.app.tick(Y,True)["token"]
        self.ref=self.app.review(Y,token,"propose","draft","first_runs",">=2","ignore this")["plan_id"]
        self.calls=[]
        def run(argv,**kw):
            self.calls.append(argv)
            task=dict(status="done" if "show" in argv else "ready",id="t_abc")
            return SimpleNamespace(stdout=json.dumps(task))
        self.bridge=Kanban("/fake/hermes",run,triage=False)

    def test_disabled_default(self):
        with self.assertRaises(RuntimeError):
            analyst.main(Y)

    def test_guard(self):
        self.assertIn("held",analyst.advance(self.app,Y,["configs"],self.bridge))
        self.app.control(Y,"pause")
        self.assertIn("held",analyst.advance(self.app,Y,["first_runs"],self.bridge))
        self.assertFalse(self.calls)

    def test_automatic_analysis(self):
        self.assertEqual(analyst.advance(self.app,Y,["first_runs"],self.bridge)["state"],"delegated")
        self.assertNotIn("--triage",self.calls[0])
        self.assertNotIn("ignore this",str(self.calls))
        self.assertEqual(analyst.advance(self.app,Y,["first_runs"],self.bridge)["state"],"reported")
        self.assertIn("held",analyst.advance(self.app,Y,["first_runs"],self.bridge))
        self.assertEqual(len(self.calls),2)
        self.assertEqual(self.app.tick(Y)["stats"]["verified"],0)

    def test_policy_change_stops_old_plan(self):
        self.p["worker"]="new-analyst"
        self.path.write_text(json.dumps(self.cfg))
        with self.assertRaises(ValueError):
            analyst.advance(ChiefOfStaff(self.path.parent,lambda:self.now),Y,["first_runs"],self.bridge)
        self.assertFalse(self.calls)

    def test_met_before_handoff(self):
        self.now+=1
        self.data["metrics"]["first_runs"]=2
        self.app.publish(dict(self.data,at=self.now))
        view = self.app.tick(Y)
        self.assertEqual(view["previous"]["state"],"superseded")
        self.assertEqual(view["stats"]["verified"],0)
        with self.assertRaises(ValueError):
            self.app.kanban(Y,self.ref,self.bridge)
        self.assertFalse(self.calls)

    def test_uncertain_delivery_reuses_key(self):
        keys=[]
        def uncertain(argv,**kw):
            keys.append(argv[argv.index("--idempotency-key")+1])
            raise TimeoutError
        for _ in range(2):
            with self.assertRaises(TimeoutError):
                self.app.kanban(Y,self.ref,Kanban("/fake/hermes",uncertain))
        self.assertEqual(len(set(keys)),1)
        self.assertEqual(self.app.tick(Y)["plan"]["state"],"proposed")

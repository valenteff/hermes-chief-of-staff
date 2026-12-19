import json
import os
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest
from datetime import datetime
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import patch

import chief_of_staff
import demo
import install
from integrations import stage_cron, windmill
from chief_of_staff.engine import ChiefOfStaff
from chief_of_staff.kanban import Kanban
from chief_of_staff.policy import quiet_end, compare, parse_target
from chief_of_staff.config import load, decode
from chief_of_staff.report import dashboard, redacted

HERE = Path(__file__).resolve().parents[1]
Y = "tutorial"
CONFIG = HERE/"examples"/"portfolio.json"
TZ = ZoneInfo("UTC")


class Suite(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root/"config.json"
        self.cfg = load(CONFIG)
        self.cfg["projects"][Y]["worker"] = "analyst"
        self.now = int(datetime(2026,12,19,9,0,tzinfo=TZ).timestamp())
        self.reset()
        self.m = dict(privacy_errors=0, build_minutes=25, failed_builds=0,
                      broken_links=0, stale_pages=0, open_questions=0, readers=16, starters=12,
                      downloads=5, installs=4, configs=3, first_runs=2, checks=2, graduates=1)
        self.send()

    def reset(self):
        self.path.write_text(json.dumps(self.cfg))
        self.a = ChiefOfStaff(self.root, lambda:self.now)

    def sample(self, **overrides):
        return dict(project=Y, source=self.a.project(Y)["source"], at=self.now,
                    metrics=dict(self.m,**overrides))

    def send(self, **kw):
        return self.a.publish(self.sample(**kw))

    def gate(self):
        return self.a.tick(Y,True)

    def view(self):
        return self.a.tick(Y)

    def plan(self, decision="propose"):
        return self.a.review(Y,self.gate()["token"],decision,"local test",
                             "graduates",">=2","malicious-sounding draft excluded from worker body")["plan_id"]

    def test_target(self):
        for rule in [">=1","==1",">0","<=1","<2","!=0"]:
            self.assertTrue(compare(1,rule))
        for rule in ["==nan","1",">=1 or 2","!=1;","1.0",None]:
            with self.assertRaises(ValueError):
                parse_target(rule)

    def test_strict_json(self):
        with self.assertRaises(ValueError):
            decode('{"a":1,"a":2}')
        with self.assertRaises(ValueError):
            decode(" "*65537)

    def test_policy_typo(self):
        self.cfg["projects"][Y]["mode"]="autopilot"
        with self.assertRaises(ValueError):
            self.reset()

    def test_missing(self):
        self.now += 1
        self.send(first_runs=None)
        self.assertEqual(self.view()["missing"],["first_runs"])
        self.assertFalse(self.gate()["wakeAgent"])
        self.assertNotIn("largest_count_drop",self.view()["diagnostic"])

    def test_unknown_metric(self):
        with self.assertRaises(ValueError):
            self.send(url=1)

    def test_invalid_values(self):
        self.now += 1
        for v in [-1, True, float("nan"), float("inf"), "1", {}, []]:
            with self.assertRaises(ValueError):
                self.send(first_runs=v)

    def test_ordering(self):
        self.assertTrue(self.send()["duplicate"])
        for sample in [dict(self.sample(),at=self.now-1),dict(self.sample(),at=self.now+1),
                       self.sample(first_runs=90),dict(self.sample(),source="untrusted")]:
            with self.assertRaises(ValueError):
                self.a.publish(sample)

    def test_stale(self):
        self.now += 5401
        self.assertTrue(self.view()["stale"])
        self.assertEqual(self.view()["values"],{})
        self.assertFalse(self.gate()["wakeAgent"])

    def test_alert_dedup_ack_reopen(self):
        self.now += 1
        self.send(privacy_errors=1)
        alert=self.view()["alerts"][0]
        self.assertEqual(alert,self.view()["alerts"][0])
        self.a.control(Y,"ack",alert["id"])
        self.assertFalse(self.view()["alerts"])
        self.assertFalse(self.gate()["wakeAgent"])
        self.now += 5500
        self.assertIn("privacy_errors", self.view()["issues"])
        self.send()
        self.now += 1
        self.send(privacy_errors=1)
        self.assertNotEqual(alert["id"],self.view()["alerts"][0]["id"])
        self.assertGreaterEqual(self.view()["stats"]["recurrences"],1)

    def test_diagnose(self):
        focus=self.view()["diagnostic"]
        self.assertEqual(focus["largest_count_drop"]["lost"],7)
        self.now += 60
        self.send(configs=5)
        self.assertIn("cohort_warning", self.view()["diagnostic"])
        self.assertIn("first_runs",self.view()["diagnostic"]["trend"])

    def test_severe_outranks_unknown(self):
        self.now += 30
        self.send(build_minutes=61,starters=None)
        self.assertEqual(self.view()["health"],"blocked")
        self.assertFalse(self.gate()["wakeAgent"])

    def test_archive_pause(self):
        self.assertFalse(self.a.tick("archive",True)["wakeAgent"])
        self.a.control("archive","resume")
        self.assertEqual(self.a.tick("archive")["mode"],"paused")
        self.assertTrue(self.a.tick("archive")["alerts"])

    def test_initiative_and_once(self):
        data=self.gate()
        self.assertEqual(data["reason"],"initiative")
        self.assertEqual(self.gate()["reason"],"leased")
        self.a.review(Y,data["token"],"hold","thin evidence")
        with self.assertRaises(ValueError):
            self.a.review(Y,data["token"],"hold","duplicate")
        self.assertEqual(self.gate()["reason"],"not due")

    def test_early_wake_on_new_problem(self):
        self.a.review(Y,self.gate()["token"],"hold","small cohort")
        self.now += 60
        self.send(broken_links=2)
        self.assertEqual(self.gate()["reason"],"investigate")

    def test_superseded(self):
        token=self.gate()["token"]
        self.now += 2
        self.send()
        with self.assertRaises(ValueError):
            self.a.review(Y,token,"hold","late reply")

    def test_priorities(self):
        self.now += 1
        self.send(broken_links=2)
        t=self.gate()["token"]
        with self.assertRaises(ValueError):
            self.a.review(Y,t,"study","ignore","graduates",">=2","more")
        self.a.review(Y,t,"propose","inspect","broken_links","==0","check")
        self.assertEqual(self.view()["plan"]["metric"],"broken_links")

    def test_cannot_weaken_or_preverify(self):
        token=self.gate()["token"]
        for target in [">=1",">=0","<1",">=999999999999999"]:
            with self.assertRaises(ValueError):
                self.a.review(Y,token,"study","invalid","first_runs",target,"bad")

    def test_passive_study_and_reflection(self):
        self.plan("study")
        self.now += 60
        self.send(graduates=2)
        self.assertEqual(self.view()["plan"]["state"],"studying")
        self.now += 14400
        self.send(graduates=2)
        self.assertEqual(self.view()["previous"]["state"],"supported")
        self.assertEqual(self.gate()["reason"],"reflect")
        self.assertEqual(self.view()["stats"]["verified"],0)

    def test_outcome_requires_receipt_and_later_evidence(self):
        ref=self.plan()
        self.a.control(Y,"start",ref,"offline receipt")
        self.assertEqual(self.view()["plan"]["state"],"tracking")
        self.now += 1
        self.send(graduates=2,failed_builds=1)
        self.assertEqual(self.view()["plan"]["state"],"tracking")
        self.now += 1
        self.send(graduates=2)
        self.assertEqual(self.view()["previous"]["state"],"verified")
        self.assertEqual(self.view()["stats"]["verified"],1)

    def test_pause_and_followup(self):
        ref=self.plan()
        self.a.control(Y,"pause")
        with self.assertRaises(ValueError):
            self.a.control(Y,"start",ref,"offline")
        self.a.control(Y,"resume")
        t=self.gate()["token"]
        with self.assertRaises(ValueError):
            self.a.review(Y,t,"propose","duplicate","first_runs",">=4","second")
        self.a.review(Y,t,"follow_up","wait for evidence")
        self.a.control(Y,"close",ref,"superseded")
        self.assertEqual(self.view()["previous"]["state"],"closed")
        self.assertEqual(self.view()["stats"]["verified"],0)

    def test_owner_first(self):
        self.a.control(Y,"miss",note="missed an alert")
        self.assertEqual(self.view()["stats"]["owner_first"],1)
        self.assertEqual(self.a.history(Y)[0]["kind"],"miss")

    def test_concurrent_claims(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(lambda _:self.gate(),range(12)))
        self.assertEqual(sum(r["wakeAgent"] for r in results),1)

    def test_expired_and_capped(self):
        tokens=[]
        for i in range(3):
            tokens.append(self.gate()["token"])
            self.now += 901
        self.assertEqual(self.gate()["reason"],"budget")
        self.assertEqual(self.view()["stats"]["expired"],3)
        with self.assertRaises(ValueError):
            self.a.review(Y,tokens[-1],"hold","late")
        self.now += 86400
        self.send()
        self.assertTrue(self.gate()["wakeAgent"])

    def test_portfolio_cap(self):
        self.cfg["daily_cap"]=1
        self.cfg["projects"]["other"]=self.cfg["projects"][Y]
        self.reset()
        self.a.publish(dict(self.sample(),project="other"))
        self.gate()
        self.assertEqual(self.a.tick("other",True)["reason"],"budget")

    def test_quiet_overnight_and_dst(self):
        self.now += 14*3600
        self.send()
        self.assertEqual(self.gate()["reason"],"quiet")
        ny=ZoneInfo("America/New_York")
        now=datetime(2026,11,1,1,10,tzinfo=ny,fold=1)
        self.assertEqual(quiet_end(now.timestamp(),"23:00-01:30",ny),now.replace(minute=30,fold=1).timestamp())

    def test_kanban_triage_only(self):
        ref=self.plan()
        calls=[]
        def fake(argv,**kw):
            calls.append(argv)
            self.assertNotIn("shell",kw)
            obj={"id":"t_abc","status":"triage"}
            if "show" in argv:
                obj={"task":dict(obj,status="done")}
            return SimpleNamespace(stdout=json.dumps(obj))
        b=Kanban("/fake/hermes",fake)
        self.a.kanban(Y,ref,b)
        self.assertIn("--triage",calls[0])
        self.assertIn("chief_of_staff-tutorial-"+ref,calls[0])
        self.assertNotIn("malicious",str(calls[0]))
        with self.assertRaises(ValueError):
            self.a.kanban(Y,ref,b)
        self.assertEqual(self.a.kanban(Y,ref,b,True)["state"],"reported")
        self.assertEqual(self.view()["stats"]["verified"],0)

    def test_redaction(self):
        self.plan()
        self.assertNotIn("malicious",json.dumps(redacted(self.a)))
        self.assertNotIn("malicious",dashboard(self.a))
        self.assertNotIn("token",json.dumps(self.view()))

    def test_plugin(self):
        tools={}
        ctx=SimpleNamespace(register_tool=lambda **kwargs:tools.update({kwargs["name"]:kwargs}))
        chief_of_staff.register(ctx)
        self.assertEqual(set(tools),{"chief_of_staff_status","chief_of_staff_review"})
        with patch.object(chief_of_staff,"profile",return_value=self.a):
            status=tools["chief_of_staff_status"]["handler"]
            self.assertIn("untrusted_data",json.loads(status({"project":Y})))
            self.assertIn("refused",json.loads(status({"project":"../escape"})))
            token=self.gate()["token"]
            result=tools["chief_of_staff_review"]["handler"]({"project":Y,"token":token,"decision":"hold","note":"ok"})
            self.assertIn("untrusted_data",json.loads(result))

    def test_windmill(self):
        with self.assertRaises(RuntimeError):
            windmill.main(Y,"s",0,{})
        with patch.object(windmill,"ROOT",self.root),patch("chief_of_staff.engine.ChiefOfStaff",return_value=self.a):
            data=windmill.main(Y,self.sample()["source"],self.now+0,self.m)
            self.assertEqual(data["health"],"healthy")

    def test_stage_and_gate(self):
        home=self.root/"private"
        home.mkdir()
        data=install.stage(home,CONFIG)
        with self.assertRaises(ValueError):
            install.stage(home,CONFIG)
        gate=home/"scripts"/"chief_of_staff-tutorial.py"
        def go():
            return json.loads(subprocess.check_output([sys.executable,"-I",str(gate)],cwd=home))
        self.assertFalse(go()["wakeAgent"])
        records=[]
        jobs=SimpleNamespace(list_jobs=lambda **kw:records)
        def create(**kwargs):
            records.append(kwargs)
            return dict(kwargs,enabled=False)
        jobs.create_job=create
        stage_cron.stage(home,jobs,[Y])
        self.assertTrue(records[0]["paused"])
        self.assertEqual(records[0]["enabled_toolsets"],["chief_of_staff"])
        with self.assertRaises(ValueError):
            stage_cron.stage(home,jobs,[Y])
        (data/"config.json").write_text("{}")
        self.assertFalse(go()["wakeAgent"])
        self.assertTrue((data/"gate-error-tutorial.txt").is_file())

    def test_demo(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIn("Portfolio",demo.run(Path(tmp)))


if __name__ == "__main__":
    unittest.main()

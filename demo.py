"""Deterministic rehearsal. No Hermes host or credentials required."""
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime
from zoneinfo import ZoneInfo
from chief_of_staff.engine import ChiefOfStaff
from chief_of_staff.report import dashboard

BASE = Path(__file__).resolve().parent


def run(root):
    shutil.copyfile(BASE/"examples"/"portfolio.json", root/"config.json")
    now = int(datetime(2026,12,19,9,0,tzinfo=ZoneInfo("UTC")).timestamp())
    app = ChiefOfStaff(root, lambda:now)
    cohort = dict(privacy_errors=0, build_minutes=25, failed_builds=0,
                 broken_links=0, stale_pages=0, open_questions=0, readers=16, starters=12,
                 downloads=5, installs=4, configs=3, first_runs=2, checks=2, graduates=1)
    def publish(name, values):
        return app.publish(dict(project=name, source=app.project(name)["source"], at=now, metrics=values))
    def review(decision, note, **kwargs):
        gate = app.tick("tutorial", True)
        assert gate["wakeAgent"]
        print("Review", gate["reason"], "→", decision, "·", note)
        return app.review("tutorial",gate["token"],decision,note,**kwargs)

    print("HERMES CHIEF OF STAFF   /   OFFLINE DEMO   /   synthetic data and scripted decisions")
    publish("tutorial",cohort)
    review("study", "One of two readers who passed the self-test finished the tutorial. Wait one interval before changing the final exercise.",
           metric="graduates", target=">=2", action="Count tutorial completions at the next review.")
    print("Repeat wake:", app.tick("tutorial",True)["reason"])
    now += 14400
    publish("tutorial",cohort)
    print("Prediction:",app.tick("tutorial")["previous"]["state"])
    plan = review("propose", "The last step still loses one reader. Replay the example from a clean directory.",
                  metric="graduates", target=">=2", action="Add an example of the expected output to a local copy of the last step.")
    app.control("tutorial","start",plan["plan_id"],"Simulated operator receipt for fixture check")
    print("Operator receipt alone:",app.tick("tutorial")["plan"]["state"])
    now += 300
    publish("tutorial",dict(cohort,graduates=2))
    print("New evidence:",app.tick("tutorial")["previous"]["state"])
    publish("archive",dict(unexpected_runs=0,unexpected_writes=0,backup_bytes=0,restore_verified=0,
                       backup_age_hours=2,source_online=1,free_disk_pct=42))
    publish("mirror",dict(invalid_signatures=0,checksum_errors=0,sync_failures=0,
                           missing_indexes=None,outdated_nodes=0))
    for row in app.portfolio():
        print(row["project"],"·",row["mode"],"·",row["health"],"·",
              ", ".join(row["failed"]+row["missing"]) or "all targets met")
    return dashboard(app)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--html",type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        html = run(Path(folder))
        if args.html:
            with args.html.open("x",encoding="utf8") as f:
                f.write(html.replace("Local snapshot","SYNTHETIC DEMO"))

"""Run with Hermes' Python in the chosen profile. Creates paused jobs only."""
import argparse
import json
import os
from pathlib import Path
import sys


def stage(home, jobs, names):
    from chief_of_staff.engine import ChiefOfStaff
    app = ChiefOfStaff(home / "plugin-data" / "chief_of_staff")
    prompt = (home / "plugins" / "chief_of_staff" / "PROMPT.txt").read_text(encoding="utf8")
    previous = jobs.list_jobs(include_disabled=True)
    plans = []
    for name in dict.fromkeys(names):
        app.project(name)
        script = f"chief_of_staff-{name}.py"
        label = f"Hermes Chief of Staff / {name}"
        path = home / "scripts" / script
        if not path.is_file() or path.is_symlink():
            raise ValueError("missing gate or invalid path")
        if any(j.get("name") == label or Path(j.get("script") or "").name == script for j in previous):
            raise ValueError(f"{label} already present, inspect existing jobs")
        plans.append(dict(name=label, prompt=prompt, schedule="every 15m",
                          script=script, deliver="local", failure_deliver="local",
                          enabled_toolsets=["chief_of_staff"], catch_up=False,
                          paused=True, paused_reason="ChiefOfStaff sandbox validation pending"))
    for options in plans:
        job = jobs.create_job(**options)
        print(json.dumps({k:job.get(k) for k in ("name","id","state","enabled_toolsets","deliver")}))
        if (job.get("enabled") is not False or job.get("enabled_toolsets") != ["chief_of_staff"]
                or job.get("deliver") != "local"):
            raise RuntimeError("unexpected job settings, inspect before continuing")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--home", required=True, type=Path)
    parser.add_argument("projects", nargs="+")
    args = parser.parse_args()
    home = args.home.expanduser().resolve()
    if not home.is_dir() or not (home / "plugins" / "chief_of_staff").is_dir():
        raise SystemExit("stage the ChiefOfStaff directory plugin first")
    os.environ["HERMES_HOME"] = str(home)
    from hermes_constants import get_hermes_home
    from cron import jobs
    if get_hermes_home().resolve() != home or Path(jobs.CRON_DIR).resolve() != home / "cron":
        raise SystemExit("Hermes profile mismatch")
    sys.path.insert(0, str(home / "plugins"))
    stage(home, jobs, args.projects)

"""Optional Windmill follow-up step. Do not enable before worker isolation tests.
All routing decisions are pinned in this trusted file, never supplied by a caller.
"""
import os
from pathlib import Path

ROOT = None
HERMES = None
# Example only: {"tutorial": ("offline-analyst", ("downloads","graduates"))}
ALLOW = {}


def main(project: str) -> dict:
    if project not in ALLOW or not ROOT or not HERMES:
        raise RuntimeError("automatic analysis disabled")
    from chief_of_staff.engine import ChiefOfStaff
    from chief_of_staff.kanban import Kanban
    app = ChiefOfStaff(ROOT)
    worker, allowed = ALLOW[project]
    if (not Path(ROOT).is_absolute() or not os.environ.get("HERMES_HOME")
            or (Path(os.environ["HERMES_HOME"])/"plugin-data"/"chief_of_staff").resolve()!=Path(ROOT).resolve()
            or app.project(project)["worker"] != worker):
        raise RuntimeError("profile or analyst mismatch")
    return advance(app, project, allowed, Kanban(HERMES, triage=False))


def advance(app, project, allowed, bridge):
    row = app.tick(project)
    plan = row["plan"]
    if row["mode"] != "manage" or row["health"] in ("blocked","unknown"):
        return {"held":"mode or evidence"}
    if not plan or plan["metric"] not in allowed:
        return {"held":"no eligible analysis"}
    if plan["state"] == "delegated":
        return app.kanban(project, plan["id"], bridge, sync=True)
    if plan["state"] != "proposed":
        return {"held":"no new handoff"}
    return app.kanban(project, plan["id"], bridge)

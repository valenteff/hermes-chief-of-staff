"""Windmill Python step for a trusted worker with access to the local ChiefOfStaff package.
Bind ROOT at deployment. Do not expose it as a flow argument. No HTTP listener.
"""
from pathlib import Path

ROOT = None


def main(project: str, source: str, observed_at: int, metrics: dict) -> dict:
    if ROOT is None:
        raise RuntimeError("ChiefOfStaff integration is unconfigured")
    from chief_of_staff.engine import ChiefOfStaff
    root = Path(ROOT)
    if not root.is_absolute():
        raise RuntimeError("expected a fixed absolute path")
    app = ChiefOfStaff(root)
    app.publish({"project":project, "source":source, "at":observed_at, "metrics":metrics})
    row = app.tick(project)
    return {"project":project, "owner":row["owner"], "health":row["health"],
            "observed_at":row["as_of"], "alerts":row["alerts"]}

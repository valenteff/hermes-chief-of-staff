"""Operator CLI or opt-in analyst adapter only. No shell or model-supplied arguments."""
import json
import re
import subprocess
from pathlib import Path
from .config import require

STATES = {"triage", "todo", "ready", "running", "blocked", "review", "done", "archived"}


class Kanban:
    def __init__(self, executable, run=subprocess.run, *, triage=True):
        self.triage = triage
        require(Path(executable).is_absolute(), "pass an absolute Hermes executable")
        self.executable, self.run = str(executable), run

    def call(self, *args):
        result = self.run([self.executable, "kanban", *args, "--json"],
                          check=True, capture_output=True, text=True, timeout=30)
        data = json.loads(result.stdout)
        require(isinstance(data, dict), "unexpected Kanban result")
        task = data.get("task", data)
        require(isinstance(task, dict) and re.fullmatch("[A-Za-z0-9_-]{1,90}", task.get("id", ""))
                and task.get("status") in STATES, "invalid task response")
        return task["id"], task["status"]

    def create(self, project, ref, worker, body):
        return self.call("create", f"Hermes Chief of Staff / {project} / {ref[:8]}",
                         "--assignee", worker, "--body", body,
                         "--idempotency-key", f"chief_of_staff-{project}-{ref}", *(["--triage"] if self.triage else []))

    def status(self, task):
        returned, status = self.call("show", task)
        require(returned == task, "wrong task returned")
        return status

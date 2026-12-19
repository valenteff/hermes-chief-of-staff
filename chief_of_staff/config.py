"""Strict local policy, no executable conditions or model-supplied paths."""
import json
import re
from pathlib import Path

from .policy import parse_target, quiet_end, zone


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def slug(value):
    require(isinstance(value, str) and re.fullmatch('[a-z][a-z0-9_-]{0,47}', value),
            "expected a lower-case identifier")
    return value


def line(value, size=400):
    require(isinstance(value, str) and 0 < len(value.strip()) <= size and
            value.isprintable(), "expected a short, non-empty line")
    return value.strip()


def keys(obj, fields):
    require(isinstance(obj, dict) and set(obj) == set(fields.split()), "expected fields " + fields)


def decode(raw):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "duplicate JSON field")
        return obj
    require(len(raw) <= 65536, "input too large")
    return json.loads(raw, object_pairs_hook=unique)


def load(path):
    cfg = decode(Path(path).read_bytes())
    keys(cfg, "timezone quiet_hours daily_cap projects")
    zone(line(cfg["timezone"]))
    require(isinstance(cfg["quiet_hours"], str), "expected quiet_hours string")
    quiet_end(1700000000, cfg["quiet_hours"], cfg["timezone"])
    require(isinstance(cfg["projects"], dict) and 1 <= len(cfg["projects"]) <= 64, "bad project list")
    bounds(cfg, "daily_cap", 0, 100)
    for name, project in cfg["projects"].items():
        slug(name)
        fields = "mission owner mode source ttl_minutes review_minutes daily_cap metrics worker"
        keys(project, fields + (" funnel" if isinstance(project,dict) and "funnel" in project else ""))
        line(project["mission"], 900)
        slug(project["owner"])
        slug(project["source"])
        if project["worker"] is not None:
            slug(project["worker"])
        require(project["mode"] in ("observe", "paused", "manage"), "invalid mode")
        bounds(project, "ttl_minutes", 1, 43200)
        bounds(project, "review_minutes", 15, 10080)
        bounds(project, "daily_cap", 0, 20)
        metrics = project["metrics"]
        require(isinstance(metrics, dict) and 0 < len(metrics) <= 64, "bad metrics")
        if "funnel" in project:
            steps = project["funnel"]
            require(isinstance(steps, list) and 2 <= len(steps) <= len(metrics)
                    and all(isinstance(k, str) and k in metrics for k in steps)
                    and len(set(steps)) == len(steps), "invalid funnel stages")
        for metric, rule in metrics.items():
            slug(metric)
            keys(rule, "target priority check")
            parse_target(rule["target"])
            require(rule["priority"] in ("critical", "high", "routine", "growth"), "bad priority")
            line(rule["check"])
    return cfg


def bounds(obj, key, lo, hi):
    v = obj[key]
    require(type(v) is int and lo <= v <= hi, f"{key} must be an integer in {lo}..{hi}")

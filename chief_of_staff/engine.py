"""Profile-local decision ledger. No network, process launches, or model APIs."""
import json
import secrets
import sqlite3
import time
from contextlib import contextmanager, closing
from pathlib import Path

from .analysis import diagnose
from .config import require, keys, slug, line, load
from .policy import compare, quiet_end, local_day, parse_target

SEVERITIES = ("critical", "high", "routine", "growth")
LEASE = 900


def uid():
    return secrets.token_hex(12)


def number(value):
    return type(value) in (int, float) and 0 <= value <= 10**12


def initial():
    return dict(samples=[], issues={}, runs=[], next_review=0, lease=None,
                last_review=None, plan=None, previous=None, mode=None,
                seen=[], stats=dict(reviews=0, proposals=0, verified=0, owner_first=0,
                                    alerts=0, recovered=0, recurrences=0, expired=0))


def check_sample(data, p, name, now):
    keys(data, "project source at metrics")
    require(data["project"] == name and data["source"] == p["source"], "wrong evidence source")
    require(type(data["at"]) is int and 0 < data["at"] <= now, "invalid or future timestamp")
    metrics = data["metrics"]
    require(isinstance(metrics, dict) and metrics.keys() <= p["metrics"].keys(), "unexpected metrics")
    require(all(v is None or number(v) for v in metrics.values()), "use nonnegative numbers or null")


def assess(s, p, now):
    sample = s["samples"][-1] if s["samples"] else {}
    age = now - sample.get("at", 0)
    stale = (not sample or sample["source"] != p["source"]
             or age > p["ttl_minutes"] * 60 or age < 0)
    failed, missing, differences = [], [], {}
    for k, rule in p["metrics"].items():
        v = sample.get("metrics", {}).get(k)
        if stale or v is None:
            missing.append(k)
        else:
            if not compare(v, rule["target"]):
                failed.append(k)
            if len(s["samples"]) > 1:
                prev = s["samples"][-2]
                old = prev["metrics"].get(k)
                if old is not None and prev["source"] == p["source"]:
                    differences[k] = round(v - old, 6)
    failed.sort(key=lambda k: SEVERITIES.index(p["metrics"][k]["priority"]))
    severe = [k for k in failed if p["metrics"][k]["priority"] in SEVERITIES[:2]]
    return dict(as_of=sample.get("at"), missing=missing, failed=failed,
                severe=severe, stale=stale, delta=differences,
                health="blocked" if severe else "unknown" if missing else
                "attention" if failed else "healthy")


class ChiefOfStaff:
    def __init__(self, root, clock=time.time):
        self.root = Path(root)
        self.cfg = load(self.root / "config.json")
        self.clock = clock

    def project(self, name):
        require(slug(name) in self.cfg["projects"], "unknown project")
        return self.cfg["projects"][name]

    @contextmanager
    def transaction(self, name):
        p = self.project(name)
        with closing(sqlite3.connect(self.root / "ledger.sqlite3", timeout=10)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS state(project TEXT PRIMARY KEY, body TEXT)")
            db.execute("""CREATE TABLE IF NOT EXISTS log(
                seq INTEGER PRIMARY KEY, project TEXT, at INTEGER, kind TEXT, data TEXT)""")
            db.execute("CREATE INDEX IF NOT EXISTS events ON log(project, seq)")
            row = db.execute("SELECT body FROM state WHERE project=?", (name,)).fetchone()
            s = json.loads(row[0]) if row else initial()
            now = int(self.clock())

            def event(kind, **fields):
                db.execute("INSERT INTO log(project,at,kind,data) VALUES(?,?,?,?)",
                           (name, now, kind, json.dumps(fields)))

            yield db, p, s, now, event
            db.execute("INSERT OR REPLACE INTO state VALUES(?,?)", (name, json.dumps(s)))

    def publish(self, data):
        require(isinstance(data, dict), "expected object")
        name = data.get("project")
        with self.transaction(name) as (_, p, s, now, event):
            check_sample(data, p, name, now)
            if s["samples"]:
                last = s["samples"][-1]
                require(data == last or last["at"] < data["at"], "old or conflicting sample")
                if last == data:
                    return {"duplicate": True}
            s["samples"] = (s["samples"] + [data])[-48:]
            event("sample", observed=data["at"])
            return self.update(p, s, now, event)

    def update(self, p, s, now, event):
        a = assess(s, p, now)
        issues = s["issues"]
        mode = s["mode"] or p["mode"]
        active = {k: p["metrics"][k]["priority"] for k in a["failed"]}
        if a["missing"]:
            active["@evidence"] = "high"
        for key in list(issues):
            if key in active and issues[key]["priority"] == active[key]:
                continue
            if key in a["missing"] and key != "@evidence":
                continue  # missing data cannot clear a real incident
            old = issues.pop(key)
            event("cleared", metric=key, id=old["id"], seconds=now-old["since"])
            s["stats"]["recovered"] += 1
            s["stats"]["last_recovery_seconds"] = now - old["since"]
            s["next_review"] = 0
        for k, level in active.items():
            if k in issues:
                continue
            item = dict(id=uid(), priority=level, since=now, acknowledged=False,
                        check=p["metrics"][k]["check"] if k in p["metrics"] else
                        "Restore fresh measurements and confirm source coverage.")
            issues[k] = item
            event("opened", metric=k, **item)
            if k in s["seen"]:
                s["stats"]["recurrences"] += 1
            else:
                s["seen"].append(k)
            if level in SEVERITIES[:2]:
                s["stats"]["alerts"] += 1
            s["next_review"] = 0

        plan = s["plan"]
        if (plan and plan["state"] in ("proposed", "reported") and mode == "manage"
                and not a["missing"] and not a["severe"] and p == plan["policy"]
                and a["as_of"] > plan["evidence"]
                and compare(s["samples"][-1]["metrics"][plan["metric"]], plan["target"])):
            plan.update(state="superseded", reason="Goal met without a tracked intervention")
            event("superseded", ref=plan["id"])
            s["previous"], s["plan"] = plan, None
            s["next_review"] = 0
            s["lease"] = None
        if (plan and plan["state"] in ("tracking", "studying") and mode == "manage"
                and not a["missing"] and not a["severe"]):
            k = plan["metric"]
            if k in p["metrics"] and plan["policy"] == p and a["as_of"] > plan["started"]:
                observed = s["samples"][-1]["metrics"][k]
                hit = compare(observed, plan["target"])
                study = plan["state"] == "studying"
                if study and a["as_of"] >= plan["deadline"]:
                    result = "supported" if hit else "missed"
                    plan.update(state=result, observed=observed, measured_at=a["as_of"])
                    event(result, **plan)
                    s["previous"], s["plan"] = plan, None
                    s["next_review"] = 0
                elif hit and not study:
                    plan.update(state="verified", observed=observed, measured_at=a["as_of"])
                    event("verified", **plan)
                    s["previous"], s["plan"] = plan, None
                    s["stats"]["verified"] += 1
                    s["stats"]["last_verification_seconds"] = a["as_of"] - plan["started"]
                    s["next_review"] = 0
        if s["lease"] and (now >= s["lease"]["expires"] or
                           s["lease"]["sample"] != a["as_of"] or s["lease"]["policy"] != p):
            event("expired", reason=s["lease"]["reason"])
            s["stats"]["expired"] += 1
            s["lease"] = None
        if mode != "manage" or a["missing"] or a["severe"]:
            s["lease"] = None
        return a

    def view(self, name, p, s, a, now):
        def brief(plan):
            return {k: v for k, v in plan.items() if k != "policy"} if plan else None
        alerts = [dict(metric=k, **v) for k, v in s["issues"].items()
                  if v["priority"] in SEVERITIES[:2] and not v["acknowledged"]]
        alerts.sort(key=lambda item: SEVERITIES.index(item["priority"]))
        day = local_day(now, self.cfg["timezone"])
        return dict(project=name, owner=p["owner"], mode=s["mode"] or p["mode"],
                    mission=p["mission"], **a, rules=p["metrics"],
                    diagnostic=diagnose(p, s["samples"], a),
                    values={} if a["stale"] else s["samples"][-1]["metrics"],
                    issues=s["issues"], alerts=alerts, next_review=s["next_review"],
                    plan=brief(s["plan"]), previous=brief(s["previous"]),
                    last_review=s["last_review"], stats=s["stats"],
                    wakes_today=s["runs"].count(day), blind_spot=s.get("blind_spot"),
                    pending_review=bool(s["lease"]))

    def tick(self, name, gate=False):
        with self.transaction(name) as (db, p, s, now, event):
            a = self.update(p, s, now, event)
            view = self.view(name, p, s, a, now)
            if not gate:
                return view
            def hold(reason):
                return {"wakeAgent": False, "reason": reason}
            if view["mode"] != "manage":
                return hold(view["mode"])
            if a["missing"] or a["severe"]:
                return hold(a["health"])
            if s["lease"]:
                return hold("leased")
            if now < s["next_review"]:
                return hold("not due")
            tz = self.cfg["timezone"]
            if quiet_end(now, self.cfg["quiet_hours"], tz):
                return hold("quiet")
            day = local_day(now, tz)
            used = view["wakes_today"]
            # Cross-project budget and reservation share the same writer lock.
            total = used + sum(json.loads(r[0])["runs"].count(day) for r in
                               db.execute("SELECT body FROM state WHERE project<>?", (name,)))
            if used >= p["daily_cap"] or total >= self.cfg["daily_cap"]:
                return hold("budget")
            reason = ("follow_up" if s["plan"] else "investigate" if a["failed"] else
                      "reflect" if s["previous"] and not s["next_review"] else "initiative")
            token = uid()
            s["runs"] = [day] * (used + 1)
            s["lease"] = dict(token=token, expires=now+LEASE, policy=p,
                              sample=a["as_of"], reason=reason)
            event("wake", reason=reason)
            return dict(wakeAgent=True, token=token, reason=reason, context=view)

    def review(self, project, token, decision, note, metric="", target="", action=""):
        with self.transaction(project) as (_, p, s, now, event):
            a = self.update(p, s, now, event)
            lease = s["lease"]
            require(lease and lease["token"] == token and lease["policy"] == p
                    and lease["sample"] == a["as_of"], "no matching fresh review lease")
            require(decision in ("hold", "propose", "study", "follow_up"), "unknown decision")
            note = line(note, 700)
            if decision in ("propose", "study"):
                require(not s["plan"] and metric in p["metrics"], "one open plan per project")
                rule = p["metrics"][metric]
                require(rule["priority"] in ("growth", "routine"), "protected metric")
                if a["failed"]:
                    require(metric == a["failed"][0], "address top unmet objective first")
                target = line(target, 48)
                op, num = parse_target(target)
                base_op, base_num = parse_target(rule["target"])
                require(target == rule["target"] or
                        (op == base_op and ((op in (">=", ">") and num > base_num)
                                           or (op in ("<=", "<") and num < base_num))),
                        "use configured target or a stricter one")
                baseline = s["samples"][-1]["metrics"][metric]
                require(0 <= num <= 10**12 and not compare(baseline, target), "target already met or invalid")
                s["plan"] = dict(id=uid(), state="proposed", metric=metric, target=target,
                                 baseline=baseline, action=line(action, 500), why=note,
                                 created=now, policy=p, evidence=a["as_of"])
                if decision == "study":
                    s["plan"].update(state="studying", started=now,
                                     deadline=now + p["review_minutes"] * 60)
                event(s["plan"]["state"], **s["plan"])
                s["stats"]["proposals"] += 1
            elif decision == "follow_up":
                require(s["plan"], "no open plan")
                s["plan"]["follow_up"] = note
            else:
                require(not s["plan"], "use follow_up for an open plan")
            s["last_review"] = dict(at=now, decision=decision, note=note)
            s["stats"]["reviews"] += 1
            s["stats"]["last_review_lag_seconds"] = now - (lease["expires"] - LEASE)
            s["next_review"] = now + p["review_minutes"] * 60
            s["lease"] = None
            event("review", **s["last_review"])
            return dict(saved=decision, next_review=s["next_review"],
                        plan_id=s["plan"]["id"] if s["plan"] else None)

    def control(self, name, command, ref="", note=""):
        """Operator-only operations, deliberately unavailable to model tools."""
        with self.transaction(name) as (_, p, s, now, event):
            a = self.update(p, s, now, event)
            if command in ("pause", "resume"):
                s["mode"] = "paused" if command == "pause" else None
                s["next_review"] = 0
            elif command == "ack":
                issue = next((v for v in s["issues"].values() if v["id"] == ref), None)
                require(issue, "unknown issue")
                issue["acknowledged"] = True
            elif command == "miss":
                s["blind_spot"] = dict(at=now, note=line(note))
                s["stats"]["owner_first"] += 1
                s["next_review"] = 0
            elif command in ("start", "close"):
                plan = s["plan"]
                require(plan and plan["id"] == ref, "wrong plan")
                line(note)
                if command == "start":
                    actionable(p, s, a, plan)
                    require(plan["state"] in ("proposed", "reported"), "cannot start")
                    plan.update(state="tracking", started=now, proof=note,
                                baseline=s["samples"][-1]["metrics"][plan["metric"]])
                else:
                    plan.update(state="closed", reason=note)
                    s["previous"], s["plan"] = plan, None
                s["next_review"] = 0
            else:
                raise ValueError("unknown operation")
            s["lease"] = None
            event(command, ref=ref, note=note)
            return dict(saved=command, project=name)

    def kanban(self, name, ref, bridge, sync=False):
        """Serialize handoffs. Use stable upstream idempotency on uncertain replies."""
        with self.transaction(name) as (_, p, s, now, event):
            a = self.update(p, s, now, event)
            plan = s["plan"]
            require(plan and ref == plan["id"], "unknown plan")
            if sync:
                require("task" in plan and plan["state"] == "delegated", "no pending delegation")
                status = bridge.status(plan["task"])
                if status != plan["task_status"]:
                    event("task_status", task=plan["task"], status=status)
                    s["next_review"] = 0
                    s["lease"] = None
                plan["task_status"] = status
                if status == "done":
                    plan["state"] = "reported"
                elif status == "archived":
                    plan.update(state="closed", reason="Worker task archived without confirmation")
                    s["previous"], s["plan"] = plan, None
            else:
                actionable(p, s, a, plan)
                require(p["worker"] and plan["state"] == "proposed", "dispatch disabled or already sent")
                k = plan["metric"]
                body = (f"Read-only analysis for {name}. Metric {k}, recorded baseline "
                        f"{plan['baseline']}, target {plan['target']}. "
                        f"{p['metrics'][k]['check']} Return evidence, uncertainty, "
                        "one reversible next step and a verification method. Use only approved "
                        "offline data. No external actions, messaging or changes.")
                task, status = bridge.create(name, ref, p["worker"], body)
                plan.update(state="reported" if status=="done" else "delegated", task=task, task_status=status)
                s["lease"] = None
                event("delegated", task=task, ref=ref)
            return dict(task=plan["task"], status=plan["task_status"], state=plan["state"])

    def history(self, name):
        with self.transaction(name) as (db, *_):
            return [dict(seq=n, at=t, kind=k, data=json.loads(v)) for n,t,k,v in db.execute(
                "SELECT seq,at,kind,data FROM log WHERE project=? ORDER BY seq DESC LIMIT 100", (name,))]

    def portfolio(self):
        views = [self.tick(name) for name in self.cfg["projects"]]
        views.sort(key=lambda v: ("critical" not in [i["priority"] for i in v["issues"].values()],
                                  not bool(v["alerts"]), v["next_review"]))
        return views


def actionable(p, s, a, plan):
    require((s["mode"] or p["mode"]) == "manage" and p == plan["policy"], "paused or policy changed")
    require(not a["missing"] and not a["severe"], "unsafe or unknown")
    k = plan["metric"]
    current = s["samples"][-1]["metrics"][k]
    require(not compare(current, plan["target"]), "target already met, reassess")
    require(not a["failed"] or a["failed"][0] == k, "priority changed")

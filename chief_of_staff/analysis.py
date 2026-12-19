"""Local, bounded diagnostics. Never infer a missing measurement or causal effect."""
from .policy import compare


def diagnose(p, samples, assessment):
    fresh = assessment["as_of"]
    if assessment["stale"]:
        return {"focus": "restore_evidence", "checks": [], "trend": {}}
    history = [s for s in samples if s["source"] == p["source"] and
               0 <= fresh - s["at"] <= 7*86400]
    trend = {}
    for metric, rule in p["metrics"].items():
        series = []
        for sample in reversed(history):
            value = sample["metrics"].get(metric)
            if value is None:
                break
            series.append(value)
        if len(series) < 2:
            continue
        streak = 0
        for value in series:
            if compare(value, rule["target"]):
                break
            streak += 1
        trend[metric] = {"observations":len(series), "consecutive_misses":streak,
                         "min":min(series), "max":max(series)}
    failed = assessment["failed"]
    focus = (assessment["severe"][0] if assessment["severe"] else
             "restore_evidence" if assessment["missing"] else failed[0] if failed else "initiative")
    result = {"focus":focus, "trend":trend,
              "checks":[p["metrics"][k]["check"] for k in failed[:3]]}
    funnel = p.get("funnel", [])
    values = history[-1]["metrics"]
    if funnel:
        stages = []
        for before, after in zip(funnel, funnel[1:]):
            left, right = values.get(before), values.get(after)
            if left is None or right is None or right > left:
                result["cohort_warning"] = "Verify nested cohort counts before interpreting losses."
                return result
            if left:
                stages.append(dict(before=before, after=after, count=left,
                                   lost=left-right, retained_pct=round(100*right/left,1)))
        if stages:
            worst = max(stages, key=lambda step:step["lost"])
            if worst["lost"]:
                result["largest_count_drop"] = worst
    return result

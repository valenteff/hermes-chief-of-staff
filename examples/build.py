"""Regenerate the pilot charters from compact definitions."""
import json
from pathlib import Path


def project(owner, mission, mode, ttl, review, cap, lines):
    metrics = {}
    for row in lines.strip().splitlines():
        k, target, priority, check = row.split(" ", 3)
        metrics[k] = dict(target=target, priority=priority, check=check)
    return dict(owner=owner, mission=mission, mode=mode, ttl_minutes=ttl, review_minutes=review,
                daily_cap=cap, worker=None, source=owner+"-aggregate", metrics=metrics)


cfg = dict(timezone="UTC", quiet_hours="21:00-07:00", daily_cap=6, projects={
    "tutorial": project("docs-team",
        "Help more readers finish the sample tutorial. Use one synthetic cohort. "
        "Propose one reversible documentation experiment. Never modify a live website.",
        "manage", 90, 240, 3, """
privacy_errors ==0 critical Check whether anonymization checks passed.
build_minutes <=60 high Inspect build timings against the example budget.
failed_builds ==0 high Trace the first failed documentation build.
broken_links ==0 routine Check the first broken reference in the local fixtures.
stale_pages ==0 routine Compare generated examples against their source versions.
open_questions ==0 routine Identify repeated unanswered questions in the sample.
readers >=1 growth Check whether sample sessions reached the documentation.
starters >=1 growth Count sessions beginning the tutorial.
downloads >=1 growth Inspect the download step in a disposable workspace.
installs >=1 growth Check whether installation instructions match the fixture.
configs >=1 growth Check the first configuration example.
first_runs >=1 growth Review the first command and its expected output.
checks >=1 growth Examine the self-test instructions.
graduates >=1 growth Reproduce the final exercise with the local example.
"""),
    "archive": project("storage-team",
        "Keep the migration paused and confirm that archived data can be restored.",
        "paused", 60, 360, 0, """
unexpected_runs ==0 critical Confirm migration remains paused.
unexpected_writes ==0 critical Review write counters on the read-only archive.
backup_bytes >0 critical Check backup size and checksum evidence.
restore_verified ==1 high Inspect the latest restore test.
backup_age_hours <=24 high Compare the timestamp to the backup schedule.
source_online ==1 high Confirm source availability.
free_disk_pct >=15 routine Review storage usage.
"""),
    "mirror": project("infra-team",
        "Observe package mirror health without publishing or modifying packages.",
        "observe", 30, 120, 0, """
invalid_signatures ==0 critical Inspect the verification report.
checksum_errors ==0 critical Compare package digests.
sync_failures ==0 high Check the last replication attempt.
missing_indexes ==0 high Check index coverage.
outdated_nodes ==0 high Inspect node freshness.
""")
})
cfg["projects"]["tutorial"]["funnel"] = [
    "readers","starters","downloads","installs","configs","first_runs","checks","graduates"
]
folder = Path(__file__).parent
for file, names in [("portfolio", list(cfg["projects"])), ("pilot", ["tutorial"])]:
    result = dict(cfg, projects={k:cfg["projects"][k] for k in names})
    (folder / (file+".json")).write_text(json.dumps(result, indent=2, ensure_ascii=False)+"\n", encoding="utf8")

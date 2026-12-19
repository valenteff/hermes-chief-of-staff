# Observations and decisions

## Local input

Use a trusted producer to send a complete sample as UTF-8 JSON to the local CLI. The example below is for the disposable PROFILE and ROOT in [setup](SETUP.md). It writes synthetic evidence, so keep it out of real profiles.

```sh
python3 -m chief_of_staff --root "$ROOT" publish <<JSON
{
  "project": "tutorial",
  "source": "docs-team-aggregate",
  "at": $(date +%s),
  "metrics": {
    "privacy_errors": 0, "build_minutes": 25, "failed_builds": 0,
    "broken_links": 0, "stale_pages": 0, "open_questions": 0,
    "readers": 16, "starters": 12, "downloads": 5, "installs": 4,
    "configs": 3, "first_runs": 2, "checks": 2, "graduates": 1
  }
}
JSON
python3 -m chief_of_staff --root "$ROOT" status tutorial
```

Use the true observation time, in integer Unix seconds. A sample must match the configured project and source. Measurements are nonnegative finite numbers up to 10^12 or null. Missing data stays unknown. Replaying the identical latest sample is safe. Unexpected fields, old observations, future dates and conflicting same-second samples are rejected.

The optional funnel field lists unique metric names in order. Use nested counts from a single cohort and measurement window. Missing or increasing counts suppress the drop estimate. The largest drop in absolute count is a starting point for investigation. Skip this field entirely for unrelated measurements.

## Reviews

In manage mode, a successful gate reserves a 15-minute lease and one daily admission. A new observation supersedes a pending review. Send aggregates at a cadence that gives the manager enough time to finish. Per-project and ledger-wide limits are checked within one SQLite write transaction. Quiet hours apply to model reviews. High and critical incidents hold new work and remain visible to the alerts command.

A review can hold, study a prediction, propose a change or follow up on an open plan. Priority order is critical, high, routine and growth. Ties follow configuration order. A study compares the prediction with the first qualifying observation at or after one review period. A proposal needs an operator receipt to start tracking a change. A sample that already meets the goal before tracking starts supersedes an unexecuted proposal. A later passing sample can verify a tracked goal only under the same policy with fresh complete data and no serious incident.

Acknowledging an exception suppresses repeated reporting. It does not resolve the underlying problem. A recurrence receives a new ID. Consumers should deduplicate by incident ID and acknowledge only after durable acceptance. Keep separate detection for missed feeds, scheduler failures and inaccessible ledgers.

## Optional integrations

- The Windmill adapter in integrations/windmill.py runs on a trusted worker with the package importable and ROOT bound to the private data directory. Restrict producer identities and keep one local ledger per trust boundary. Use an authenticated transport for remote observations. Do not share SQLite over a network filesystem.
- The CLI delegate command calls a configured Hermes binary with a stable idempotency key and requests a triage card. Check board settings because automated triage can initiate work. The task uses the configured check and goal. Sync imports only the task ID and status. Check the board before retrying an uncertain response.
- integrations/analyst.py is disabled by default. To authorize bounded autonomous investigation, bind ROOT, HERMES and the worker and metric allowlist in a separate private deployment. Set the same worker in policy before opening plans. Match HERMES_HOME to ROOT and restrict worker capabilities independently. This adapter can create dispatchable cards, consume model budget and check status on subsequent calls. Use one assignment path per plan.
- The JSON export uses schema chief_of_staff.1. It omits review tokens and model prose but includes internal metrics, project labels and configured check text. Keep both JSON and HTML private.

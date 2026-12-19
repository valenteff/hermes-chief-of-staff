# Setup and operation

Use the extracted directory as the working directory. Commands assume macOS or Linux and Python 3.10+ with zone data. Treat the profile, installed plugin, script directory, configuration, upstream worker and aggregate producer as trusted. Keep all paths private and on one local disk.

## 1. Offline first

Run the demo and tests in the README. To inspect the installed Hermes APIs, run the following with the Python interpreter from your existing Hermes environment in a disposable development checkout.

```sh
python3 integrations/check_hermes.py
```

The probe uses a temporary home, imports Hermes modules, parses the manifest, imports the plugin and checks API signatures with simulated registration. It creates no real jobs. A missing module means the interpreter lacks the expected Hermes installation or that version uses different APIs. Investigate before staging a job.

## 2. Rehearse staging

```sh
PROFILE="$(mktemp -d)"
export HERMES_HOME="$PROFILE"
python3 install.py --home "$PROFILE"
ROOT="$PROFILE/plugin-data/chief_of_staff"
python3 -m chief_of_staff --root "$ROOT" check
python3 "$PROFILE/scripts/chief_of_staff-tutorial.py"
```

With no feed the last line should report wakeAgent false and unknown. That is expected. The installer copies the directory plugin, private config and per-project cron scripts. It refuses existing destinations. It does not enable the plugin or create schedules. For a three-project rehearsal add `--config examples/portfolio.json` at initial installation in a different empty profile. Use a fresh terminal when done so the temporary HERMES_HOME is no longer exported.

For an isolated end-to-end exercise use the existing local sandbox with provider, transport and external writes blocked. Never pipe the synthetic demo into an active profile.

## 3. Connect the profile deliberately

Choose an isolated manager profile. Repeat staging there only after rehearsal. Set PROFILE, HERMES_HOME and ROOT for that same directory. Use separate profiles for separate trust boundaries. Keep a single writer group for each project. An owner label is descriptive and does not route Hermes turns to another profile. A single profile can read every project in its own ledger. For separate managers install one config per home and merge redacted exports in a private reporting workflow.

1. Verify the project policy and worker settings. Supply aggregate evidence through a trusted local producer. See CONTRACTS.md.
2. In the intended profile, run `hermes plugins enable chief_of_staff`. Inspect `hermes plugins list`. Verify that only the desired profile is selected and that both tools register. Reload the intended isolated gateway if required by the local version.
3. Use the Hermes Python interpreter for the command below. This writes one **paused** job using Hermes' Python API. Do this once and check existing jobs before any retry.

```sh
python3 integrations/stage_cron.py --home "$PROFILE" tutorial
hermes cron list
```

4. Confirm local delivery, local failure delivery, 15-minute schedule, no catch-up and the chief_of_staff-only toolset. Check the actual effective tools with a fake provider. Disable unrelated hosts, hooks, skills, terminal, messaging, file and network capabilities. Prompt text alone cannot isolate a worker. Grant no secrets to this profile during rehearsal.
5. After the sandbox passes and scheduled model use is authorized, resume the specific job with `hermes cron resume JOB_ID`. A working Hermes scheduler is required. A real model may incur charges. A manual cron run can execute immediately. Never use it as a dry run.
6. At the next eligible gate inspect the saved review and the next review time. Skipped gates should not invoke the model. Inspect potential gate exceptions in the data directory under gate-error-PROJECT.txt. This marker records the last caught failure type and persists until manually cleared. Monitor script failures and absence of expected reviews independently.

With the starter pilot, reviews are due every four hours with a cap of three admitted wakes per UTC day and a quiet window from 21:00 through 06:59. Six wakes across this ledger is the global limit. The gate reserves a slot even if the model fails. It limits admissions, not tokens, worker calls or costs. The worker schedule and model spend need separate controls. Running the CLI gate command consumes a slot if eligible.

## 4. Operate from the extracted directory

```sh
python3 -m chief_of_staff --root "$ROOT" status tutorial
python3 -m chief_of_staff --root "$ROOT" history tutorial
python3 -m chief_of_staff --root "$ROOT" portfolio
python3 -m chief_of_staff --root "$ROOT" alerts
python3 -m chief_of_staff --root "$ROOT" export
python3 -m chief_of_staff --root "$ROOT" html > "$ROOT/portfolio.html"
python3 -m chief_of_staff --root "$ROOT" miss tutorial "A reader found a dead link before the monitor did. Check relative links."
python3 -m chief_of_staff --root "$ROOT" pause tutorial
python3 -m chief_of_staff --root "$ROOT" resume tutorial
```

Status and export refresh the derived incident ledger. They do not claim model turns. Replace the identifiers below with actual IDs from status. These operations are reserved for the operator or trusted workflow.

```sh
python3 -m chief_of_staff --root "$ROOT" ack tutorial ISSUE_ID
python3 -m chief_of_staff --root "$ROOT" delegate tutorial PLAN_ID --hermes "$(command -v hermes)"
python3 -m chief_of_staff --root "$ROOT" sync tutorial PLAN_ID --hermes "$(command -v hermes)"
python3 -m chief_of_staff --root "$ROOT" start tutorial PLAN_ID "Approved change applied under internal receipt T-142"
python3 -m chief_of_staff --root "$ROOT" close tutorial PLAN_ID "Closed without credit because cohort definitions changed"
```

These commands illustrate independent paths. The starter worker is disabled. Delegation is optional. Start records an intervention already performed by an authorized system. Close abandons an open plan. Acknowledgment silences an incident until recovery and recurrence. Resume restores the configured mode and cannot override a paused configuration.

## 5. Stop and roll back

Pause the individual cron job with `hermes cron pause JOB_ID` and stop the corresponding optional Windmill steps. Pause the project. Inspect outstanding cards and independently stop active workers if necessary. Disabling Hermes Chief of Staff cannot revoke another process's work. Disable with `hermes plugins disable chief_of_staff` and reload that profile. Confirm the scheduler no longer calls the gate. Remove only jobs with the IDs recorded during staging. With writers stopped, archive the entire private plugin-data/chief_of_staff directory, including SQLite sidecars. Remove only the installed plugins/chief_of_staff directory and corresponding scripts/chief_of_staff-PROJECT.py files after confirming ownership. Do not delete shared profiles, boards or operational data.

The ledger retains the last 48 samples per project, active state, last review and an append-only event history. History displays the last 100 records. Back up locally, limit file access and set a retention policy. No encryption or external telemetry is built into Hermes Chief of Staff. The selected model provider may receive gate context. Never submit customer details, secrets, infrastructure URLs or raw worker text.

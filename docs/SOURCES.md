# Provenance and test scope

Hermes Chief of Staff is an independent Apache-2.0 Hermes extension. See chief_of_staff/LICENSE and chief_of_staff/NOTICE. The two upstream plugins are not runtime dependencies. No fork or second plugin installation is required.

- HeartBeat 2 inspired scheduled initiative, quiet hours and wake budgets. The quiet window, daylight-saving handling and day functions were adapted in chief_of_staff/policy.py.
- Hermes Project Stewardship informed evidence-based objective checks and durable follow-through. Hermes Chief of Staff adapts the numeric comparison grammar in chief_of_staff/policy.py. No command evaluator is exposed.
- Hermes supplies the actual plugin and scheduler host. The plugin API, gate, CLI and job creation code were inspected for interface compatibility. The local host probe relies on internal Python modules that may change between versions.

## Files inspected

Links track upstream main. The hashes identify individual source blobs at inspection time, not repository revisions.

- [heartbeat2/schedule.py](https://github.com/electricsheephq/heartbeat2/blob/main/heartbeat2/schedule.py) · `dd78a1201ed12f095bac592163e24a10df84c7d5`
- [src/hermes_project_stewardship/objectives/evaluators.py](https://github.com/Sahil-SS9/hermes-project-stewardship/blob/main/src/hermes_project_stewardship/objectives/evaluators.py) · `539d14d1ee7b143000d58fd2304100e063f66356`
- [hermes_cli/plugins_manifest.py](https://github.com/NousResearch/hermes-agent/blob/main/hermes_cli/plugins_manifest.py) · `3ac966d3664bf2f72f876192fdc262fad55bca32`
- [hermes_cli/plugins_loader.py](https://github.com/NousResearch/hermes-agent/blob/main/hermes_cli/plugins_loader.py) · `8276d2272ea1a2496a5b876fdc13df30918044e4`
- [hermes_cli/plugins_context.py](https://github.com/NousResearch/hermes-agent/blob/main/hermes_cli/plugins_context.py) · `b5dbcd6cda0b6e518fc5473892278013bd5099fc`
- [hermes_cli/kanban.py](https://github.com/NousResearch/hermes-agent/blob/main/hermes_cli/kanban.py) · `3630d12dd0b5fcb9705bb50d6cadee6c845edc20`
- [cron/jobs.py](https://github.com/NousResearch/hermes-agent/blob/main/cron/jobs.py) · `dfba126a901a1c73bd1634b33d0970a586dcecad`
- [cron/scheduler_prompt.py](https://github.com/NousResearch/hermes-agent/blob/main/cron/scheduler_prompt.py) · `191eeac542e6c7f94141fe71c6dce2e066d2ad61`

## Verification boundary

The offline suite uses Python's standard library, temporary SQLite state, fake time, synthetic measurements, a simulated tool registry, fake cron records and a fake Kanban process. The generated gate is also executed as a separate isolated Python process. An additional development check exercised Hermes' source-level manifest parser, directory module loader and wake gate parser with host dependencies stubbed, plus cron argument binding. That harness is separate from the shipped suite. Use integrations/check_hermes.py for a local host check.

No live Hermes gateway, model provider, Windmill installation, dashboard backend, actual worker board, messaging service, exchange, production repo or macOS machine was used. Test this on your installed version before any operational rollout.

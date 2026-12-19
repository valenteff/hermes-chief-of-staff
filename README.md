# Hermes Chief of Staff

An independent plugin for [Hermes Agent](https://github.com/NousResearch/hermes-agent) that reviews project goals between conversations and checks whether the work actually helped.

**Experimental · Python 3.10+ · SQLite · Apache-2.0**

Imagine a getting-started tutorial. Two readers pass the self-test, but only one finishes the final exercise. The manager can predict whether the second reader will finish by the next review. If that prediction fails, it can propose a change to the exercise. Once a maintainer records the change, a later measurement determines whether the goal was met.

## Try it offline

Run these commands from the repository root. The demo uses scripted decisions, synthetic measurements and a temporary ledger. It needs no API key, Hermes installation or network connection.

```sh
python3 demo.py
python3 -m unittest discover -s tests -v
```

Open [the sample dashboard](examples/demo.html) locally or generate a new one with `python3 demo.py --html preview.html`.

## What it does

| Situation | Behavior |
|---|---|
| A routine objective slips | Brings the next review forward and identifies the first unmet goal. |
| Every target passes | Lets the manager propose a worthwhile improvement, test a prediction or decide to wait. |
| A worker reports completion | Records the report separately from the measured outcome. |
| Data is incomplete or stale | Preserves open incidents and blocks new reviews and assignments. |
| A project is paused | Continues monitoring without starting new work. |

Hermes cron supplies scheduled turns. A Python gate checks freshness, priorities, quiet hours and daily limits before requesting a model. Each project has one open plan at a time. The default installation sends no messages and creates no active jobs.

## Connect your own project

1. Start with [the single-project example](examples/pilot.json). Choose an owner, mission, observable targets and an evidence source.
2. Follow [setup and rollback](docs/SETUP.md) to stage the plugin in a disposable Hermes profile. Use the host compatibility probe before enabling scheduled reviews.
3. Feed the ledger [aggregate observations](docs/CONTRACTS.md). The optional Windmill and Kanban adapters require local configuration and separate worker controls.
4. Verify that your model sees only `chief_of_staff_status` and `chief_of_staff_review`. Inspect the effective host permissions before enabling any job.

The demo demonstrates the local engine. Live provider behavior, Hermes compatibility and operational isolation depend on your deployment. A target passing after a change does not establish causality.

## Contributing and license

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md). Licensed under [Apache-2.0](LICENSE). Adapted portions of HeartBeat 2 and Hermes Project Stewardship are documented in [NOTICE](NOTICE) and [sources](docs/SOURCES.md). This independent community project is unaffiliated with Nous Research.

"""Stage files only. No plugin activation, cron mutation or network calls."""
import argparse
import os
from pathlib import Path
import shutil
from chief_of_staff.config import load, require

HERE = Path(__file__).resolve().parent

GATE = '''# Generated ChiefOfStaff gate. Path is derived from this profile's scripts directory.
import json
import sys
from pathlib import Path

try:
    home = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(home / "plugins"))
    from chief_of_staff.engine import ChiefOfStaff
    app = ChiefOfStaff(home / "plugin-data" / "chief_of_staff")
    result = app.tick(PROJECT_NAME, gate=True)
    print(json.dumps(result, separators=(",", ":"), allow_nan=False))
except Exception as exc:
    print(json.dumps({"wakeAgent":False, "reason":"gate error"}))
    # A failing script can trigger a model-assisted diagnostic. Always close the gate.
    try:
        (Path(__file__).resolve().parents[1] / "plugin-data" / "chief_of_staff" /
         "gate-error-PROJECT_TAG.txt").write_text(type(exc).__name__, encoding="utf8")
    except Exception:
        pass
'''


def stage(home, config):
    home = Path(home).expanduser().resolve()
    require(home.is_dir(), "supply an existing profile directory")
    cfg = load(config)
    plugin = home / "plugins" / "chief_of_staff"
    data = home / "plugin-data" / "chief_of_staff"
    scripts = home / "scripts"
    gates = {scripts / ("chief_of_staff-" + name + ".py"): name for name in cfg["projects"]}
    for parent in (plugin.parent, data.parent, scripts):
        require(not parent.is_symlink(), "refusing a symlinked parent")
        if parent.exists():
            require(parent.is_dir(), "expected directory")
    for dest in (plugin, data, *gates):
        require(not os.path.lexists(dest), f"already exists, refusing to overwrite {dest}")
    data.mkdir(parents=True, mode=0o700)
    shutil.copyfile(config, data / "config.json")
    scripts.mkdir(exist_ok=True, mode=0o700)
    for path, name in gates.items():
        with path.open("x", encoding="utf8") as stream:
            stream.write(GATE.replace("PROJECT_NAME", repr(name)).replace("PROJECT_TAG", name))
    plugin.parent.mkdir(exist_ok=True, mode=0o700)
    shutil.copytree(HERE / "chief_of_staff", plugin, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--home", required=True)
    parser.add_argument("--config", default=HERE / "examples" / "pilot.json", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    print("Staged. No config.yaml or schedule changes.", stage(args.home, args.config))

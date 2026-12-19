"""Host API compatibility probe. Run from a disposable environment with Hermes importable."""
import inspect
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import types


def main():
    with TemporaryDirectory() as tmp:
        home = Path(tmp).resolve()
        os.environ["HERMES_HOME"]=str(home)
        from hermes_constants import get_hermes_home
        from hermes_cli.plugins_manifest import parse_manifest_file
        from hermes_cli.plugins_loader import PluginLoaderMixin
        from hermes_cli.plugins_context import PluginContext
        from cron.scheduler_prompt import _parse_wake_gate
        from cron import jobs
        if get_hermes_home().resolve()!=home:
            raise RuntimeError("profile mismatch")
        bundle=Path(__file__).resolve().parents[1]
        sys.path.insert(0,str(bundle))
        from install import stage
        from integrations.stage_cron import stage as stage_jobs
        stage(home,bundle/"examples"/"pilot.json")
        folder=home/"plugins"/"chief_of_staff"
        manifest=parse_manifest_file(folder/"plugin.yaml",folder,"user","")
        if not manifest or manifest.name!="chief_of_staff":
            raise RuntimeError("manifest refused")
        mod=PluginLoaderMixin._load_directory_module(object(),manifest,module_name="hermes_plugins.chief_of_staff")
        tools={}
        def register_tool(**kwargs):
            inspect.signature(PluginContext.register_tool).bind(None,**kwargs)
            tools[kwargs["name"]]=kwargs["handler"]
        mod.register(types.SimpleNamespace(register_tool=register_tool))
        if set(tools)!=set(manifest.provides_tools):
            raise RuntimeError("tool declaration mismatch")
        if _parse_wake_gate('{"wakeAgent":false}'):
            raise RuntimeError("gate incompatible")
        def check_job(**kwargs):
            inspect.signature(jobs.create_job).bind(**kwargs)
            return dict(kwargs,id="dry-run",state="paused",enabled=False)
        stage_jobs(home,types.SimpleNamespace(list_jobs=lambda **kw:[],create_job=check_job),["tutorial"])
        print("Host signatures, manifest, directory import and wake parser OK. No job created.")


if __name__=="__main__":
    main()

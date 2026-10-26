import importlib.util, pathlib, sys, types
ROOT = pathlib.Path(__file__).resolve().parents[1]
def load_report(path):
    name = "nsh_" + str(abs(hash(str(path))))
    pkg = types.ModuleType(name); pkg.__path__ = []; sys.modules[name] = pkg
    for mod, p in (("flow", ROOT / "environment/app/netsens/flow.py"), ("report", pathlib.Path(path))):
        spec = importlib.util.spec_from_file_location(f"{name}.{mod}", p)
        mm = importlib.util.module_from_spec(spec); sys.modules[f"{name}.{mod}"] = mm; spec.loader.exec_module(mm)
    return sys.modules[f"{name}.report"].report

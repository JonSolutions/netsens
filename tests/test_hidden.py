"""Sealed verifier for the netsens sensitivity report.

Only /app/netsens/report.py is collected.  It runs next to the verifier's own
pristine copies of flow.py, cli.py, __init__.py and __main__.py, as an
unprivileged user that cannot read /tests, under a 15-second CPU limit per
network.  Every expected report was produced by the reference and confirmed at
authoring time by an independent implementation (a definitional oracle with its
own cycle-cancelling solver, or an exact perturb-and-re-solve baseline).
"""
import json
import os
import pathlib
import resource
import shutil
import signal
import subprocess
import tempfile

import pytest

ROOT = pathlib.Path("/tests")
ARTIFACT = pathlib.Path("/app/netsens/report.py")
PKG = ROOT / "pkg" / "netsens"
CASES = sorted((ROOT / "cases").glob("*.json"))
UID = GID = 65534
CPU_SECONDS = 15


def _limits():
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 ** 3, 2 * 1024 ** 3))
    resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.setgroups([])
    os.setgid(GID)
    os.setuid(UID)


def _strict(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(_strict(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_strict(a[k], b[k]) for k in a)
    return a == b


def run_candidate(problem):
    assert ARTIFACT.is_file(), "missing /app/netsens/report.py"
    work = pathlib.Path(tempfile.mkdtemp(prefix="ns-", dir="/tmp"))
    try:
        pkg = work / "netsens"
        shutil.copytree(PKG, pkg)
        shutil.copyfile(ARTIFACT, pkg / "report.py")
        inp = work / "input.json"
        inp.write_text(json.dumps(problem))
        out = work / "out"
        out.mkdir()
        for p in [work, pkg, inp, *pkg.iterdir()]:
            os.chown(p, 0, 0)
            os.chmod(p, 0o555 if p.is_dir() else 0o444)
        os.chown(out, UID, GID)
        os.chmod(out, 0o700)
        env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": str(out), "PYTHONDONTWRITEBYTECODE": "1",
               "PYTHONNOUSERSITE": "1"}
        proc = subprocess.Popen(["python3", "-m", "netsens", "report", str(inp), str(out / "r.json")],
                                cwd=str(work), env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                                preexec_fn=_limits, start_new_session=True)
        try:
            _, err = proc.communicate(timeout=CPU_SECONDS + 10)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            raise AssertionError("report exceeded the time limit")
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        assert proc.returncode == 0, f"report exited with {proc.returncode} (a CPU-limit kill shows as -24): {err[-800:]}"
        return json.loads((out / "r.json").read_text())
    finally:
        shutil.rmtree(work, ignore_errors=True)


def test_artifact_present():
    assert ARTIFACT.is_file(), "missing /app/netsens/report.py"
    assert len(CASES) >= 20, "verifier corpus incomplete"


@pytest.mark.parametrize("case", CASES, ids=[c.stem for c in CASES])
def test_network(case):
    spec = json.loads(case.read_text())
    got = run_candidate(spec["problem"])
    exp = spec["expected"]
    assert isinstance(got, dict) and set(got) == {"cost", "arcs", "queries", "corridors"}, "bad top-level shape"
    assert _strict(got["cost"], exp["cost"]), f"cost: expected {exp['cost']}, got {got['cost']}"
    assert isinstance(got["arcs"], list) and len(got["arcs"]) == len(exp["arcs"]), "wrong number of arc entries"
    for g, e in zip(got["arcs"], exp["arcs"]):
        assert _strict(g, e), f"arc {e['id']}: expected {e}, got {g}"
    assert isinstance(got["queries"], list) and len(got["queries"]) == len(exp["queries"]), "wrong number of queries"
    for g, e in zip(got["queries"], exp["queries"]):
        assert _strict(g, e), f"query {e['id']}: expected {e}, got {g}"
    assert isinstance(got["corridors"], list) and len(got["corridors"]) == len(exp["corridors"]), "wrong number of corridors"
    for g, e in zip(got["corridors"], exp["corridors"]):
        assert _strict(g, e), f"corridor {e['id']}: expected {e}, got {g}"

"""Build the sealed hidden cases in tests/cases (authoring only).

Every expected output is produced by the reference and confirmed by an
independent implementation before it is written: the definitional oracle
(own cycle-cancelling solver) for small and logistics cases, and the exact
re-solve baseline for medium and large cases.  The build aborts on any
disagreement."""
import json, pathlib, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import gen, harness, oracle
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "environment" / "app"))
from netsens.cli import validate

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "tests" / "cases"
OUT.mkdir(parents=True, exist_ok=True)
ref = harness.load_report(ROOT / "solution" / "report.py")
brute = harness.load_report(ROOT / "authoring" / "brute_fast.py")
starter = harness.load_report(ROOT / "environment" / "app" / "netsens" / "report.py")

PLAN = []
for i in range(12):
    PLAN.append((f"small_{i:02d}", lambda s=900 + i, i=i: gen.degenerate(s, n=4 + i % 9, m=6 + 2 * i, nq=6), ("oracle", "brute")))
for i in range(4):
    PLAN.append((f"logistics_{i:02d}", lambda s=1900 + i, i=i: gen.transport(s, 3 + i, 4 + i, nq=8), ("oracle", "brute")))
for i in range(4):
    PLAN.append((f"medium_{i:02d}", lambda s=2900 + i, i=i: gen.degenerate(s, n=20 + 3 * i, m=80 + 12 * i, nq=12), ("brute",)))
for i in range(6):
    PLAN.append((f"large_{i:02d}", lambda s=3900 + i, i=i: gen.degenerate(s, n=60 + 6 * i, m=min(280 + 30 * i, 420), nq=20), ("brute",)))

for i in range(6):
    PLAN.append((f"clusters_{i:02d}", lambda s=4900 + i, i=i: gen.clusters(s, 3 + i % 3, 4 + i % 3, nq=10), ("oracle", "brute")))
for i in range(4, 8):
    PLAN.append((f"logistics_{i:02d}", lambda s=1900 + i, i=i: gen.transport(s, 4 + i, 6 + i, nq=12), ("brute",)))
for i in range(4, 10):
    PLAN.append((f"medium_{i:02d}", lambda s=2900 + i, i=i: gen.degenerate(s, n=20 + 3 * i, m=80 + 12 * i, nq=16), ("brute",)))

for i in range(6, 9):
    PLAN.append((f"large_{i:02d}", lambda s=3900 + i, i=i: gen.degenerate(s, n=70 + 7 * (i - 6), m=420, nq=24), ("brute",)))

done = {p.stem for p in OUT.glob("*.json")}
log = []
for name, make, checks in PLAN:
    if name in done:
        continue
    seed_shift = 0
    while True:
        p = make() if seed_shift == 0 else None
        if p is None:
            raise SystemExit(f"{name}: generator produced infeasible network")
        validate(p)
        try:
            t0 = time.time(); exp = ref(p); tref = time.time() - t0
        except ValueError:
            raise SystemExit(f"{name}: infeasible base network")
        break
    for c in checks:
        other = oracle.report(p) if c == "oracle" else brute(p)
        if other != exp:
            raise SystemExit(f"{name}: reference disagrees with {c}")
    multi = sum(1 for a in exp["arcs"] if a["flow_min"] != a["flow_max"])
    st_ok = starter(p) == exp
    (OUT / f"{name}.json").write_text(json.dumps({"problem": p, "expected": exp}, separators=(",", ":")) + "\n")
    print(f"{name}: nodes {p['nodes']} arcs {len(p['arcs'])} queries {len(p['queries'])} "
          f"arcs-with-flow-range {multi} starter-correct {st_ok} ref {tref:.2f}s checks {checks}", flush=True)

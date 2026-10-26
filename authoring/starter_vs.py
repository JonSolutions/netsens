import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import gen, harness
R = pathlib.Path(__file__).resolve().parents[1]
ref = harness.load_report(R / "solution/report.py")
st = harness.load_report(R / "environment/app/netsens/report.py")
for kind in ("generic", "degenerate"):
    same = tot = 0
    for seed in range(300):
        p = getattr(gen, kind)(seed, n=5 + seed % 6, m=8 + seed % 10)
        try: a = ref(p)
        except ValueError: continue
        tot += 1; same += (st(p) == a)
    print(f"{kind:10s}: starter agrees with reference on {same}/{tot}")

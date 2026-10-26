import sys, pathlib, time
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import gen, harness
R = pathlib.Path(__file__).resolve().parents[1]
ref = harness.load_report(R / "solution/report.py"); b1 = harness.load_report(R / "authoring" / "brute_fast.py")
for (n, m) in [(60, 260), (80, 360)]:
    p = gen.degenerate(4242, n=n, m=m, nq=20)
    t = time.time(); ref(p); tr = time.time() - t
    print(f"n={n} m={len(p['arcs'])}: reference {tr:.2f}s", flush=True)
    t = time.time(); b1(p); tb = time.time() - t
    print(f"n={n} m={len(p['arcs'])}: brute {tb:.2f}s", flush=True)

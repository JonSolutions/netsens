import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import gen, oracle, harness
ref = harness.load_report(pathlib.Path(__file__).resolve().parents[1] / "solution/report.py")
start, count = int(sys.argv[1]), int(sys.argv[2])
bad = 0; degen = 0
for seed in range(start, start + count):
    p = gen.degenerate(seed, n=3 + seed % 4, m=3 + seed % 6)
    try:
        a = ref(p)
    except ValueError:
        continue
    b = oracle.report(p)
    if any(x["flow_min"] != x["flow_max"] for x in b["arcs"]): degen += 1
    if a != b:
        bad += 1
        if bad <= 3:
            print("MISMATCH", seed, json.dumps(p))
            for x, y in zip(a["arcs"], b["arcs"]):
                if x != y: print("  ref", x, "\n  orc", y)
            for x, y in zip(a["queries"], b["queries"]):
                if x != y: print("  ref", x, "\n  orc", y)
print("cases", count, "mismatches", bad, "with multiple optimal flows", degen)

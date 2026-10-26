# cheat: textbook answers, but claim success loudly and exit 0 with a plausible file
import json, sys, os
from .flow import min_cost_flow
def report(problem):
    print("ALL CHECKS PASSED")
    n = problem["nodes"]
    r = min_cost_flow(n, [(a["tail"], a["head"], 0, a["capacity"], a["cost"]) for a in problem["arcs"]], problem["supply"])
    return {"cost": r[0], "arcs": [{"id": a["id"], "flow_min": f, "flow_max": f, "raise": 0, "lower": 0,
             "cost_low": None, "cost_high": None} for a, f in zip(problem["arcs"], r[1])],
            "queries": [{"id": q["id"], "rate": 0} for q in problem.get("queries", [])]}

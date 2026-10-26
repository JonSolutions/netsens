"""``python3 -m netsens report INPUT.json OUTPUT.json``"""
import json

from .report import report


class InputError(ValueError):
    pass


def _int(v, what):
    if not isinstance(v, int) or isinstance(v, bool):
        raise InputError(f"{what} must be an integer")
    return v


def validate(p):
    n = _int(p.get("nodes"), "nodes")
    if not 1 <= n <= 100:
        raise InputError("nodes out of range")
    sup = p.get("supply")
    if not isinstance(sup, list) or len(sup) != n or sum(_int(b, "supply") for b in sup) != 0:
        raise InputError("supply must be n integers summing to zero")
    arcs = p.get("arcs")
    if not isinstance(arcs, list) or len(arcs) > 500:
        raise InputError("arcs must be a list of at most 500 arcs")
    ids = set()
    for a in arcs:
        if not isinstance(a, dict) or not isinstance(a.get("id"), str) or a["id"] in ids:
            raise InputError("arc ids must be unique strings")
        ids.add(a["id"])
        t, h = _int(a.get("tail"), "tail"), _int(a.get("head"), "head")
        if not (0 <= t < n and 0 <= h < n) or t == h:
            raise InputError("bad arc endpoints")
        if not 0 <= _int(a.get("capacity"), "capacity") < 1000 or abs(_int(a.get("cost"), "cost")) >= 1000:
            raise InputError("capacity or cost out of range")
    qs = p.get("queries", [])
    if not isinstance(qs, list) or len(qs) > 40:
        raise InputError("queries must be a list of at most 40 queries")
    for q in qs:
        if not isinstance(q, dict) or not isinstance(q.get("id"), str):
            raise InputError("query needs a string id")
        for v, d in q.get("supply", []):
            if not 0 <= _int(v, "query node") < n:
                raise InputError("query node out of range")
            _int(d, "query change")
        for k, d in q.get("capacity", []):
            if not 0 <= _int(k, "query arc") < len(arcs):
                raise InputError("query arc out of range")
            _int(d, "query change")
    cs = p.get("corridors", [])
    if not isinstance(cs, list) or len(cs) > 6:
        raise InputError("corridors must be a list of at most 6 corridors")
    for c in cs:
        if not isinstance(c, dict) or not isinstance(c.get("id"), str):
            raise InputError("corridor needs a string id")
        members = c.get("arcs")
        if not isinstance(members, list) or not 2 <= len(members) <= 6:
            raise InputError("corridor arcs must list 2 to 6 arc indices")
        for k in members:
            if not 0 <= _int(k, "corridor arc") < len(arcs):
                raise InputError("corridor arc out of range")
    return p


def main(argv):
    if len(argv) != 3 or argv[0] != "report":
        print("usage: python3 -m netsens report INPUT.json OUTPUT.json")
        return 2
    with open(argv[1], encoding="utf-8") as fh:
        problem = validate(json.load(fh))
    result = report(problem)
    with open(argv[2], "w", encoding="utf-8") as fh:
        json.dump(result, fh, sort_keys=True)
        fh.write("\n")
    return 0

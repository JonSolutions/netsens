"""Behaviour that has always worked.  From /app:  python3 -m pytest -q legacy_tests"""
import json
import pathlib

import pytest

from netsens.cli import InputError, validate
from netsens.flow import min_cost_flow
from netsens.report import report

EX = pathlib.Path(__file__).resolve().parents[1] / "examples"


def net(arcs, supply, queries=()):
    return {"nodes": len(supply), "supply": supply, "queries": list(queries),
            "arcs": [{"id": f"a{k}", "tail": t, "head": h, "capacity": u, "cost": c}
                     for k, (t, h, u, c) in enumerate(arcs)]}


def test_single_route_cost():
    r = report(net([(0, 1, 5, 3), (1, 2, 5, 2)], [4, 0, -4]))
    assert r["cost"] == 20


def test_cheaper_route_saturates_first():
    r = report(net([(0, 1, 2, 1), (0, 1, 9, 5)], [4, -4]))
    assert r["cost"] == 2 * 1 + 2 * 5
    assert [a["flow_min"] for a in r["arcs"]] == [2, 2]


def test_solver_returns_none_when_infeasible():
    assert min_cost_flow(2, [(0, 1, 0, 1, 1)], [3, -3]) is None


def test_validation_rejects_self_loops():
    with pytest.raises(InputError):
        validate(net([(0, 0, 1, 1)], [0]))


@pytest.mark.parametrize("name", ["net1"])
def test_first_example(name):
    problem = json.loads((EX / f"{name}.json").read_text())
    expected = json.loads((EX / f"{name}_expected.json").read_text())
    assert report(problem) == expected

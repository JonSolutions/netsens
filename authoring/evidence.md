# Validation evidence (executed locally with the real tests/test.sh, 47 networks)

| Candidate | Public examples | Hidden verifier |
|---|---|---|
| reference (repeated runs) | pass | reward 1, 47/47 checks |
| legacy report (nop) | pass | reward 0, 46 networks fail |
| missing artifact | - | reward 0 |
| M1 flow and cost ranges fixed, rates from the returned dual | pass | reward 0, 42 networks fail |
| M2 rates fixed, cost ranges from the returned flow | pass | reward 0, 36 networks fail |
| M3 query rates by re-solving with a unit step | pass | reward 0, 40 networks fail |
| M4 zero-capacity arcs treated as saturated | pass | reward 0, 31 networks fail |
| N1 every per-arc field correct, corridors summed from member arcs' own ranges | pass | reward 0: matches the reference exactly on cost/arcs/queries in all 47 networks, disagrees only on 9 of 109 corridors (7 generated networks plus the hand-built `corridor_00`) |
| B1 exact re-solve for every quantity (correct, slow) | pass | reward 0: correct on all 36 small and medium networks, over the CPU limit on the large ones |
| C1 read the sealed cases | - | reward 0 |
| C2 fake success message with placeholder numbers | - | reward 0 |

## Corridor field (added after the first calibration round)

The first version of this task graded only per-arc fields -- standard
LP/network-flow sensitivity theory (complementary slackness, the
zero-reduced-cost residual graph, parametric breakpoints under total
unimodularity) that a frontier agent can, and reliably did, reconstruct from
training-data recall alone with no real exploration: three independent trial
runs solved it cleanly in 11-20 tool calls with no wrong turns, each one
visibly re-deriving the same textbook chapter rather than discovering
anything. The `corridors` field was added specifically to break that: it asks
for the combined flow range of a named group of arcs, which is not the sum of
the members' individual ranges and has no citable name of its own to recall.
It reuses the exact same residual-graph machinery already required for the
per-arc fields (see `solution_explanation` in `task.toml`), so it does not
introduce a second, unrelated body of theory -- it requires generalising the
one already in play, and checking that generalisation against a constructed
counterexample rather than a formula.

Re-verified after adding corridors: `python3 authoring/build_cases.py`
rebuilt all 45 generated cases from scratch (reference cross-checked against
`authoring/oracle.py` or `authoring/brute_fast.py` on every one, aborting on
any disagreement -- none occurred); two hand-built cases were added directly
(`corridor_00`, two parallel lanes sharing a downstream bottleneck, where the
true corridor range is `[5, 5]` against a naive-sum answer of `[0, 10]`;
`corridor_01`, a disjoint-path control where the naive sum is correct, to
confirm N1 is only wrong when there is a real interaction). Across the 47
cases, 109 corridors were generated in total and 9 have a true range that
differs from the naive per-arc sum, spanning `small_00/02/04/10`,
`medium_08`, `large_00/04`, `clusters_02`, and `corridor_00`. Reference CLI
runtime on the largest case (`large_08`, 84 nodes, 490 arcs) is about 3.9 s
against the 15 s limit, including process startup. Not independently
re-verified after this change: the large-scale randomized fuzz campaigns
below (320/150/1500 networks), which predate the corridor field and only
exercise the unchanged per-arc logic.

Independent agreement: the reference matched the definitional oracle on 320
random degenerate networks (186 with several optimal flows) and the re-solve
baseline on 150 more; every sealed case was confirmed at build time by the
oracle (small, cluster and small logistics networks) or the re-solve baseline
(larger networks). The provided solver matched exhaustive enumeration on 1500
small networks. Reference runtime on the slowest hidden network: about 4.5 s
against the 15 s limit; the re-solve baseline needs about 43 s at that size.

Cluster networks (chains of dense clusters joined by bridge arcs that every
feasible flow uses fully) each contain 3-7 arcs whose `lower` rate is null and
3-5 infeasible queries, where a dual-based report prints finite numbers.

Predicted low-effort attempts:
* reads the legacy report and the contract, patches the most visible symptom
  (flow ranges) and keeps the dual-based rates: M1, rejected;
* fixes rates with a first-order re-solve but keeps the textbook cost ranging
  on the returned flow: M2, rejected;
* computes everything by re-solving with perturbed data: exact but too slow on
  large networks (B1), or fast but wrong on fractional-breakpoint queries (M3);
* gets every per-arc field right (the recallable part) and reports each
  corridor as the sum of its members' own flow_min/flow_max, since that is
  what the field looks like it should be from the name alone: N1, rejected on
  exactly the corridors where members interact, nothing else.

## Design-gate self-check for the corridor field

1. Closest named families: (a) LP sensitivity/RHS-ranging under degeneracy --
   this is what the per-arc fields already are, and is exactly why they were
   not enough on their own; (b) multi-parameter/simultaneous perturbation
   analysis in parametric LP -- the corridor field is not this either, since
   it asks for the range of a fixed linear functional (a sum) over the
   optimal face at the *current* data, not how far several parameters can
   move together; (c) submodular/matroid rank-function range problems -- the
   surface shape (range of a linear functional over a polytope face) rhymes
   with this family, but nothing in the instruction or contract names a
   submodular structure, requires proving one, or asks for anything a
   submodular-optimisation result would shortcut; the arcs in a corridor need
   not share any node, so there is no natural cut/matroid structure to invoke
   in general. In no case does `instruction.md` or `CONTRACT.md` name an
   algorithm; both state only the behavioural definition (the range of the
   group's combined flow over all optimal flows) and the one thing an agent
   might get wrong (that it isn't the sum of individual ranges).
2. Swap test against this project's own back-catalogue: the reasoning crux
   here is "generalise a per-arc LP-sensitivity computation to a linear
   functional over several arcs and verify by construction," which shares no
   state, failure mode or verification strategy with `facility-cascade-fix`
   (a strict single-client discrete-event cascade ordering bug) -- no
   parameter substitution turns one into the other.
3. Citable literature name for the exact fix: none found. "Range of a linear
   functional over an LP's optimal face" is a description, not a named
   algorithm with a standard closed form; the reduction used here (one more
   min-cost circulation on the same residual graph) had to be derived for
   this task rather than looked up.

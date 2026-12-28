# HANDOFF — Incremental Certificate Revalidation v0

## Branch / commits

- **Branch:** `research/pcs-incremental-revalidation-v0`
- **Draft PR:** https://github.com/Tommaso-R-Marena/proof-carrying-science/pull/217
- **Tip:** recorded in `results/HEAD_COMMIT.txt` (do not chase SHA in this file)
- **Worktree:** `/home/ubuntu/worktrees/pcs-incremental-revalidation-v0`
- **Base main:** `bc78660b5fac857fce3873eb6cda0445d1903da1`
- **Exclusive path:** `research/incremental_certificate_revalidation_v0/` only

## Completed

- [x] Overlap audit; exclusive namespace; draft PR #217
- [x] Substantive `IncrementalAccept` + `incremental_implies_fresh` (non-vacuous)
- [x] **GC-II:** assumption audit (logical vs operational); evidence-bound LocalCheck
- [x] **GC-II:** `Algorithm.lean` — `computeChanges` complete, `runIncremental`, `incremental_run_sound`
- [x] **GC-II:** Python `compute_changes` / atomic ValidState commit; evidence/atomic tests
- [x] New-graph invalidation; assumption-removal counterexamples
- [x] Cheap-ops slowdown preserved; synthetic expensive-check speedups labeled
- [x] PRIOR_ART survey draft; baseline/progress docs

## Proven theorems (Lean)

`logical_implies_fresh`, `incremental_implies_fresh`, `reuse_entry_checks` (evidence-bound),
`computeChanges_complete`, `runIncremental_changes_complete`, `incremental_run_sound`,
`affectedClosure_step_sound`, invalidation sound/complete, `affected_least`,
`new_edge_requires_new_graph_invalidation`, eligibility/non-escalation families,
`executableAcceptImpliesLeanFresh`. No sorry/admit/custom axioms.

## Implemented but unproved

- **`runIncremental` itself is not proved sound.** Despite its name, `incremental_run_sound`
  never mentions `runIncremental`; it restates `logical_implies_fresh`. `runIncremental` checks
  only the length of `topo`, and a missing dependency defaults to 0, so `accepted = true` does
  not imply fresh validity. The missing step is `accepted ⇒ LogicalAccept`, which first needs a
  check that `topo` is a dependency-ordered permutation of the graph's nodes.
- Python affected-closure ≡ Lean `Affected` (differentially tested)
- Full Python⇒Lean refinement
- Any performance advantage on real Lean checking (the Lean baseline uses `native_decide`)

## Tests

- pytest: 22 passed (core, differential, adversarial, assumption, evidence/atomic)
- `lake build` green

## CI

- Research/portability checks green
- `source-policy` / `verified-public-integration` fail on sealed census (**expected**; do not weaken)

## Next highest-value objectives

1. Bridge `runIncremental` ok ⇒ `LogicalAccept`
2. Real Lean 4.28.0 proof-check benchmarks
3. Independent arithmetic reference (no shared registry)
4. Multistep history; novelty vs PRIOR_ART
5. Independent human review

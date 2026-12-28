# Reconciliation of the PCS pull requests open on 28 December 2026

Prepared by Claude at the owner's request: "go through all of the open PRs on both my PCS and PCS
website repos and reconcile, improve, and close everything". **No independent person has reviewed it.**
It records where each file came from. It does not show that the research is correct, and it gives
nothing production authority.

## What was merged

| Pull requests | Content | Changed during review |
| --- | --- | --- |
| #199 to #203, #207 | Proof-JEPA, Safety-JEPA, scientific intake, understanding, semantics and review | the review page no longer calls a calculation "reproduced" when it disagrees with the study's own predictions; a replay weakness is documented in `scientific_understanding_v2/KNOWN_ISSUES.md` |
| #204, #205 | delegated action gate, effect finality | **fixed:** a reviewer named in the delegation chain could approve its own action |
| #208, #210 | EvidenceKernel v16 to v28 | states that witness signatures do not cover outcomes, and what `CONDITIONALLY_VERIFIED` means |
| #209 | Writ authority proofs | **fixed:** four of 20 Lean files did not compile and both workflows were invalid; one checker now compiles all 20 and audits their axioms |
| #211 | claim extraction with language models | **fixed:** models that may cost money are refused unless explicitly allowed |
| #212, #216 | ClaimCheck v1, v1.1 and assurance | imported as files, see below; "real discrepancies" in named papers is now "apparent, unadjudicated mismatches" |
| #217 | incremental revalidation | **fixed:** trusted reuse could survive a changed constant; says that `runIncremental` itself is not proved sound |
| #218 | reasoning certificates | **fixed:** an object could state two authorities; non-boolean flags; unbounded work |
| #219 | causal reasoning | **fixed:** a value for do(X=1) was accepted for a claim about do(X=0); the theorems that certificates cite no longer rely on `native_decide`; a withdrawn 100% score is marked |
| #220 | assurance mirage, evolving gate | overclaims corrected; benchmark licences added; replay refuses missing flags |
| #221 | recursive autoformalization | an invalid comparison is marked withdrawn; 24 informal proofs without a licence and a module that could not be imported were left out |
| #226, #229, #230, #231 | GitHub Action updates | checked against the publishers' tags |

New workflows call no model and use no secret. All of them except `pcs-claimcheck-v1.yml`, which has to
report on every pull request, run only while the repository is public.
`pcs-research-sidecars-20261228.yml` runs the packages that came without CI.

## ClaimCheck was imported without its history

On 24 November 2026 the owner decided to withhold 22 recorded model responses. They were still in the
branch history of #212 and #216, so those two were imported as files. No commit that contains a withheld
response is reachable from `main` or from the retained source branch, and the check below enforces that.
The original branches are unchanged and still contain them.

## How the source is bound

- `RECONCILIATION_V23.json` lists every tracked file with its hash and mode. It keeps V22's 72 records
  unchanged and adds 21 pull requests plus the two file imports. A file that a pull request had and
  `main` does not have is listed with the reason.
- `research/integration_v2/reconcile.py` holds the manifest's digest. In the required check it now runs
  first and isolated, before any other repository code (change G2, reviewed on #212).
- The branch `archive/source-intake-20261228` keeps the original commits. **Do not delete it.** In
  November this was a tag; the tool used today could not push tags, and the check pins the exact commit
  either way. `scripts/check_reconciled_prs.py` names that commit. `pcs/` and `formal/` are identical to
  `main` before this change.
- **Any later change to a tracked file needs a new manifest.** That is the existing design.

## A withdrawn Rust package

While the checks ran on 28 December, crates.io withdrew `serde` 1.0.229, the version locked by the
`certiforge` component. The full gate then failed for any change, because three checks built a small Rust
program offline and let cargo choose versions afresh. `verify_runtime_checked_boundary.py`,
`verify_runtime_output_boundary_v3.py` and `runtime_differential.py` now start from the component's own
`Cargo.lock`, so they test exactly the versions the component uses. What they check, and the counts they
require, are the same. The manifests in `research/runtime-checked-boundary-v2` and
`research/runtime-refinement-v3` are dated records and still name the earlier script bytes.
`certiforge` itself should move to a newer `serde` when it is next updated.

## Limits

AI review only. Most original pull requests were drafts marked "do not merge"; the owner asked for them
to be reconciled and closed. The three slow proof-search loop suites in
`lean_recursive_autoformalization_v1` pass when given time: 19 tests in about 36 minutes on a two-core
machine. They do not run in CI. The publication terms of the Aristotle output in
`claimcheck_assurance_v1/c/aristotle` were not checked. Nothing here was deployed as a service. Results
marked development, exploratory or withdrawn stay so.

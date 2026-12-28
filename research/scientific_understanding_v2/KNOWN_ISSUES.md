# Known issues

Recorded on 28 December 2026 during review. The Python files in this directory are frozen: `research/scientific_review_v4/tests/test_stack_integrity.py` compares them with commit `26a8adda`, and retained packets are bound to their hashes. The issues are therefore documented here and not changed in place.

## Replay accepts a packet whose check lost its `interpretation_id`

`replay()` in `pipeline.py` restores `interpretation_id` on a recomputed check only if the stored check still has that field. Someone who can rewrite a whole packet can delete the field from a `REFUTED` check, regenerate `review.html`, and update the hashes. Replay then returns `REPLAYED`, but the page no longer lists the check under "Contradicted by a check". This was reproduced with a small SBML project containing a unit mismatch.

- **Consequence:** replay without a pinned manifest does not prove that the page shows every contradiction.
- **What protects you:** pass `expected_manifest_sha256`, with a digest you obtained separately. The altered packet is then rejected.
- `scientific_semantics_v3` builds on this replay and probably inherits the problem; that was read in the code, not tested.

## An empty manifest digest is treated as no digest

`replay()` in `scientific_semantics_v3/pipeline.py` compares the digest only when the argument is not empty, so `expected_manifest_sha256=""` skips the check. Pass a real 64-character digest.

## Redistributed source text

Some retained BioModels metadata and SBML notes contain complete article abstracts, and `fixtures/upstream` in `scientific_intake_v1` contains two copied policy pages (RCSB and wwPDB). The CC0 statement for the data does not clearly cover those texts. They are kept only as evidence of what was read.

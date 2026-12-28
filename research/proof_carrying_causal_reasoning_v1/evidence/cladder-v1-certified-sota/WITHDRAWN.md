# Withdrawn

The 100% score in this folder is not a result. The solver used generator metadata and, for many
questions, the ground truth itself. The score measures agreement with the benchmark's generator and
cannot be compared with language models.

The files are kept unchanged as a record, so two of their fields are wrong:

- `PROVENANCE.json` says `reads_gold_answer: false`. The solver filled in missing effects from the
  ground truth 948 times.
- `cladder_certified_eval.json` says `beats_published_llm_sota_overall: true`. That comparison is
  withdrawn.

See `../../BLIND_EVALUATION.md` for the analysis.

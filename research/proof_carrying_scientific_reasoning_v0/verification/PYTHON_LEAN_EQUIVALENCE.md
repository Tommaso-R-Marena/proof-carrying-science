# The Lean model of the Python checker

**Correspondence with the Python code is tested, not proved.** Every theorem below is about
Lean definitions. `checkCertificatePy` is not derived from the Python source: it is *defined* as
`checkSurface`, so `checkCertificatePy = checkSurface` holds by definition. The differential
tests compare the real Python checker with the Lean checker on finite inputs.

Known differences in what is modelled:

- The Python checker also accepts `authority` as an older name for `declared_authority` (never
  both at once). The Lean JSON model has no such name.
- The Python checker refuses formulas of more than 65,536 nodes. The Lean model limits depth only.

## Proved about the Lean model (kernel-checked)

| Link | Theorem |
|---|---|
| Lean model of the Python entry point = surface model (by definition) | `checkCertificatePy = checkSurface` |
| Surface → core | `checkSurface_implies_checkCertificate` |
| Core ↔ surface (bounded, non-empty) | `checkSurface_iff_checkCertificate` |
| Accept → Derives / Entails4 / ¬mathEstablished | `checkSurface_sound`, `*_entails4`, `*_mathEstablished_false` |
| Derives ↔ core certificate | `derives_iff_core_certificate` |
| Classical vs Entails4 | `classical_entails_atom99_demoΓ` / `not_entails4_atom99_demoΓ` |
| Finding F (Hyp) | `hyp_mathVerified_not_established` |
| Meet lock | `meet_truth_table` + shared `meet_tables.py` |
| JSON object graph → surface | `checkJsonCert_sound`, `checkCertificateJson` |
| Unknown keys / deep formulas | `checkJsonCert_rejects_*` |
| No mathEstablished w/o attestation | `no_math_established_without_attestation` |

## Irreducible boundary

- Python source code → the Lean model of it (tested on finite inputs)
- Byte-string `json.loads` / CPython / OS I/O → typed `JsonCertificate` AST

Catalog: `EQUIVALENCE_BREAKS.md`.

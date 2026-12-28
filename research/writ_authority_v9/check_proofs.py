"""Compile every Writ proof file with Lean 4.28.0 and audit the axioms it uses.

Fails if a file is missing from ORDER, does not compile, uses `sorry`, or depends on
any axiom outside Lean's three standard ones (this also catches `native_decide`).
"""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

FORMAL = Path(__file__).resolve().parent / "formal"
# Each file comes after the files it imports.
ORDER = ("Authority Provenance DestinationAttestation EffectLifecycle AnchoredExecution AttestedProduct "
         "TripleSafety LiveRetention Witness TraceExample SyntheticGatewayReceipt ProvenanceExample DualBoundary "
         "GeneratedProvenanceReceipt SignedGatewayReceipt SignedEffectReceipt DestinationReceiptExample "
         "LiveRetentionExample ReceiverClaim ClaimLinkedReadback").split()
AUDIT = """import Lean
import {module}
open Lean
#eval show CoreM Unit from do
  let env ← getEnv
  let some index := env.getModuleIdx? `{module} | throwError "module not loaded"
  let names := env.header.moduleData[index.toNat]!.constNames
  for name in names do
    for used in (← collectAxioms name) do
      unless [``propext, ``Classical.choice, ``Quot.sound].contains used do
        throwError "{{name}} depends on {{used}}"
  IO.println s!"{{names.size}}"
"""


def lean(*args, path):
    run = subprocess.run(["lean", *map(str, args)], capture_output=True, text=True, timeout=300,
                         env={**os.environ, "LEAN_PATH": str(path)})
    return run.returncode, run.stdout + run.stderr


def main():
    present = sorted(p.stem for p in FORMAL.glob("*.lean"))
    if present != sorted(ORDER):
        print("Proof file list differs:", sorted(set(present) ^ set(ORDER)))
        return 1
    code, version = lean("--version", path="")
    if code or "version 4.28.0" not in version:
        print("Lean 4.28.0 required, found:", version.strip())
        return 1
    with tempfile.TemporaryDirectory(prefix="writ-proofs-") as folder:
        folder = Path(folder)
        for module in ORDER:
            code, output = lean("-o", folder / f"{module}.olean", FORMAL / f"{module}.lean", path=folder)
            if code or "declaration uses 'sorry'" in output or "declaration uses `sorry`" in output:
                print(f"FAIL {module}\n{output}")
                return 1
            audit = folder / "Audit.lean"
            audit.write_text(AUDIT.format(module=module), encoding="utf-8")
            code, output = lean(audit, path=folder)
            if code:
                print(f"FAIL axioms {module}\n{output}")
                return 1
            print(f"ok {module}: {output.strip()} declarations, standard axioms only")
    print(f"All {len(ORDER)} proof files compile.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Check the frozen PR census and reviewed byte/mode bindings without regenerating them.

The checked-in program and manifest are trusted review configuration. This does
not prove semantic equivalence, external validation, or immutable host storage.
Historical preservation gates remain unchanged and retain their original scope.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = "docs/integration/2026-12-28/RECONCILIATION_V23.json"
MANIFEST_SHA256 = '3796040f7919659ad1e05f710aa676069414bc158b5443d5a4027532669de3f8'
API = "https://api.github.com/repos/Tommaso-R-Marena/proof-carrying-science/pulls?state=open&per_page=100"
# Exact reviewed source references for reconciling the held research branch.
# This adds a source rollback check; it does not release PR117 or grant authority.
PR117_RESEARCH_HEAD = "db1cacf5c750ee108c9d946f5ee0839a53be25f6"
PR117_PROTECTED_HEAD = "42bc851288b44cc72150e5251a19ec259b943e1f"
PR117_CONFLICT_PATHS = frozenset({
    ".github/workflows/pcs-proof-gated-research.yml",
    "formal/PCS/V2/ProofGatedArtifacts.lean",
    "formal/PCS/V2/ProofGatedAudit.lean",
    "formal/PCS/V2/ProofGatedInference.lean",
})
# One exact test-only successor: Linux /proc may raise ESRCH after child exit.
# The original V20 manifest/evidence stays frozen. Neither authority code nor
# arbitrary replacements are admitted by this narrowly pinned repair.
RECEIVER_CLEANUP_TEST = "research/scientific_receiver_v1/tests/test_host.py"
RECEIVER_CLEANUP_OLD = "46916b52b9bfa2443a71ea106fd8fe891c626a1df5318eb347a65b6e1aa25a8a"
RECEIVER_CLEANUP_NEW = "1952bd78f5f9a787a5fd1617e45dd2c75fe9d4188e87535e017e2e72317b4aba"

# V23 successors. V22's 72 PR records stay byte-identical, so a file that they classify and that changed on
# 2026-12-28 is listed here with its exact earlier and current bytes. Nothing else may replace a recorded source.
# <successors>
REVIEWED_SUCCESSORS = {
    ".github/workflows/model-assurance-studio-research.yml": (
        "6a0d30e14ea2fb082bd1d97e766b441fb2182ad1a4ec0f93cad1a36f39fd41a8",
        "97b26e64acd1417be8aa1495ffa4742d9b206a2f026e9dd58efcf3992129b3fd"),
    ".github/workflows/pcs-ci.yml": (
        "1cd4b0a2b2672c75e36451545d5f9daa71a1e58f0b895eac6376aef639734f40",
        "97298eb4c34414e4174cc0ff8c75c2b0714588c1871730b1a3fa2449fd52e0db"),
    ".github/workflows/pcs-flux-detective-v1.yml": (
        "faf3c46b2b09039d709f9707483aa8d6b0ddc89c0899a5ec3817181f7aef262e",
        "3581e5f3d4d54288f041cd528e87e1bde02fd9db3c11d20aaf60ee9d9ea57b04"),
    ".github/workflows/pcs-promotion.yml": (
        "69ce0b8da774aae1cd4469695bd875137fe19fb85e14cba2196c932a5500dbc9",
        "32b898dfbf66854ecdf855dbe2210f2b6237e0feed8acbfd721320b895305acb"),
    ".github/workflows/pcs-public-codeql.yml": (
        "390234a253f5667cd0a697a9d37dec5074f2c9d513d01d108ef1014f1fc8a1de",
        "a87ceb8cdbd60eb7805bfffc487a220edb36d85bef9fdaba7da4eb359fe10d7b"),
    ".github/workflows/pcs-public-full-verification.yml": (
        "bb920a828812bcf3db3df4620b883a2595294db9dd9e64d11d4a0dc6b52567cf",
        "b5f88c2b31be1936af3d639ec167a74ef578a7f1504ca378a98a15d5e70add35"),
    ".github/workflows/pcs-reconciled-source.yml": (
        "96d58f334b19a475d69c67c89ec11bb7fa6300ec407d19e840880a5ceee24d4d",
        "cab5dcda0b75f19094dcdb2b0baadcd5ae0c827b74adc31819113bc65aada4c1"),
    ".github/workflows/pcs-required-self-hosted.yml": (
        "90e37efe5630f5c7a8c82e25ab9c2fe82d4f0a183b92d9dbd651656ff1a628ea",
        "78ead317abdcb0e885ac6de67c408cd7fda7d78c350e763789b1e2184839473d"),
    ".github/workflows/pcs-submission.yml": (
        "40fa8fec5ad97252c8704db1e81076731be4567172c4402ddfd79f3c3848ff4f",
        "e36cde13f46e0cdbc2e67b94fc351767f80ae40558a4bbbe0d4306050e9324e0"),
    ".github/workflows/v06-normalized-set.yml": (
        "bb3c7ddb40ab4cbbfd0037f77bddd66b7f79c87a05bd9e2e3f795a31113c3aff",
        "45685eb0c4813919dadfa9a9b222692dbb99929e2c3a648db65a4f8dbed7761a"),
    "NOTICE": (
        "046cb5bfb66accc7a64c69b7b2447ceb73f09af957f95dcfa33ec9ae2b827158",
        "ff5e2b08ac3b15a6fc327a7feaf9d80db4b8d4f16ba7a38e33509bb263f74856"),
    "research/README.md": (
        "35ec86b7f1c7e48cd46533770119edad1295dfb187e18eef78fdd41d569fb2a9",
        "c88f102245ecdae053edebbe6a0505abc1e04796bea2901173674c48d2817d9e"),
    "research/integration_v1/source_gate.py": (
        "0760cdfd6473b8ffc7220146ec76555152b684895da2b15dc15a55017a6bf58e",
        "2347dbe1e5eae9396dd4608d71e007380b8fca93d6abd7e073b5436c613fe9b9"),
    "research/integration_v2/README.md": (
        "a201f76d486fa29b5e2f97914bba2dd78c2c74f4df3a4afef2fcf5eb4f0ad3ea",
        "f09eb1773b6d8dfb29b9868c745c0173abe4222e7e1f17cd4a4f847220107f3c"),
    "research/model_assurance_studio_v1/tests/test_cross_repository_reconciliation_v14.py": (
        "8c6b5c28708dcba97bb38fc5c5191de953ee31a061097d3c6d247934e9a18109",
        "918be6bc13d5be006cb853bd82d792085f9f773154b6c48d79033515f49dd1c1"),
    "scripts/audit_current_readmes.py": (
        "9e51c1c27bd2ab65a3ef95a0438a4a74c1d79181a68191795bf7dfd346a79255",
        "2f6181e4809132ecd4e4d18091af6443e21b1bbaaa6851836245b004052ee4bb"),
    "scripts/check_reconciled_prs.py": (
        "59c9e8fd2b430fe0b1a29a0ba6c9da3063ace5c204ff199183a4111872f81191",
        "35035c6a9b7ec0b322f186bf2ed1a177c6b26b50e40b1c66695f7bd3a19e3537"),
    "scripts/runtime_differential.py": (
        "1e78bc91e0da05586ff72c1a2be6dc0c772da884cb9fe2624fe6b78b23eece06",
        "1898847cbe7b51e64672da3845c5cb2965aafbcd4bc9cd9df78258f01065e195"),
    "scripts/test_reconciled_prs.py": (
        "d80be6425b6d5a87a2c8dc9b91d052badc17cef444ba6bd319077652a078af42",
        "64619ae6972575421a3ce2271ffb2aa612d2d3cbf5f020d01a9342b29394ae89"),
    "scripts/verify_runtime_checked_boundary.py": (
        "2c2e5eaa0420f9a8eaecce30d0c833baf124bb35edb1ce56c840bc60854bdde4",
        "b9fa1c6a4d055b16c6fd84a4c148808138fb1f605d4766cf134fab90cf5f782e"),
    "scripts/verify_runtime_output_boundary_v3.py": (
        "e5ce6abd213da540f1335b5cd9507feda80a802d4ffda768201546665939a351",
        "6b2b08c325c6e57cf5b1d79e16175a06295de2a5ca7937463cc2975f0edeed52"),
}
# </successors>

# PRs reconciled on 2026-12-28 with their original commits, and the two imported as files only: PR212 and PR216
# carry commits with model responses that the owner withheld, so no retained history may reach their heads.
PRS_20261228 = frozenset({199, 200, 201, 202, 203, 204, 205, 207, 208, 209, 210, 211,
                          217, 218, 219, 220, 221, 226, 229, 230, 231})
TREE_ONLY_PRS = frozenset({212, 216})
# Exact action updates from PR229, PR230 and PR231, checked against the publishers' tags.
ACTION_PINS_20261228 = {
    "leanprover/lean-action@fe408643ea7367d8c0404a8be3975bb145f5fb64":
        "leanprover/lean-action@841eaf6e2f0625d0822542fb7d8c2ebde453927c",
    "actions/setup-node@949feb2413d6458794dcd2491c4babbbce0c15c1":
        "actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce",
    "actions/setup-node@820762786026740c76f36085b0efc47a31fe5020":
        "actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce",
    "9b3254085494b55a0f7c4c2b3d2d52cc712ce370": "536ab0cf61cdc964bbc218ac93b5274e7c297b2c",
}

# G2 (reviewed on PR212): in source-policy the gate runs first, before any repository code, in Python's
# isolated mode through this launcher, so that no file a pull request adds can run before the tree is checked.
SOURCE_POLICY_WORKFLOW = ".github/workflows/pcs-public-full-verification.yml"
ISOLATED_GATE_LAUNCHER = """import os, runpy, sys, tempfile
# Refuse unless isolated (-I), not writing bytecode (-B) and reading cached bytecode only from a new, empty
# directory (-X pycache_prefix): without that, cached bytecode beside the gate's sources could replace them.
prefix = sys.pycache_prefix
if not (sys.flags.isolated and sys.flags.dont_write_bytecode and prefix and os.path.isdir(prefix) and not os.listdir(prefix)):
    sys.exit("source contract refused before the gate ran: not isolated, or no new empty bytecode directory")
root = sys.argv.pop(1)
gate = os.path.join(root, "research", "integration_v2")
# Only the gate's reviewed sources may run before it has checked the tree. A compiled module or a package
# beside them would be imported in their place, so refuse it; __pycache__ is never read (-X pycache_prefix).
unexpected = sorted(n for n in os.listdir(gate) if not n.endswith(".py") and n not in ("README.md", "__pycache__"))
if unexpected:
    sys.exit("source contract refused before the gate ran: %s beside the gate's sources" % unexpected)
# One new directory on the import path, holding only research/integration_v2 (a link to the gate's sources):
# no other file of the repository can be imported, so none can replace a module the gate imports.
view = tempfile.mkdtemp()
os.mkdir(os.path.join(view, "research"))
os.symlink(gate, os.path.join(view, "research", "integration_v2"))
sys.path.append(view)
runpy.run_module("research.integration_v2.reconcile", run_name="__main__", alter_sys=True)
"""
ISOLATED_GATE_STEP = ("      - name: Exact reviewed combined-source contract\n"
                      "        shell: bash\n"
                      "        run: |\n"
                      "          " + 'python -I -B -X pycache_prefix="$(mktemp -d)" - "$PWD" --require-committed <<\'PY\'\n'
                      + "".join("          " + line for line in ISOLATED_GATE_LAUNCHER.splitlines(True))
                      + "          PY\n")

WORKFLOW_PREDECESSOR_TREE = "1fdf12112394c1ad7438e2add4460fba8fd34da0"


def _json(raw):
    def unique(pairs):
        result = {}
        for name, value in pairs:
            if name in result:
                raise ValueError("duplicate JSON key")
            result[name] = value
        return result
    return json.loads(raw, object_pairs_hook=unique)


def _path(name):
    if (type(name) is not str or not name or "\\" in name or "\0" in name
            or PurePosixPath(name).is_absolute()
            or any(part in {"", ".", ".."} for part in name.split("/"))):
        raise ValueError("unsafe source path")
    return name


def _git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root, stderr=subprocess.PIPE)


def _identity(root, name):
    path = root
    for part in _path(name).split("/"):
        path /= part
        if path.is_symlink():
            raise ValueError("symlink source or source parent")
    info = path.stat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("regular source required")
    return {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "mode": "100755" if info.st_mode & 0o111 else "100644"}


def _current_expected(name, recorded):
    """Bind the exact reviewed successors without changing historical classifications."""
    if name in REVIEWED_SUCCESSORS:
        old, new = REVIEWED_SUCCESSORS[name]
        if recorded not in ({"sha256": old, "mode": "100644"}, {"sha256": new, "mode": "100644"}):
            raise ValueError("reviewed successor predecessor identity differs: " + name)
        return {"sha256": new, "mode": "100644"}
    if name != RECEIVER_CLEANUP_TEST:
        return recorded
    if recorded != {"sha256": RECEIVER_CLEANUP_OLD, "mode": "100644"}:
        raise ValueError("receiver cleanup repair predecessor identity differs")
    return {"sha256": RECEIVER_CLEANUP_NEW, "mode": "100644"}


def _historical_identities(root, prs):
    """Read immutable object IDs in one batch, avoiding thousands of processes."""
    trees, wanted = {}, {}
    for pr in prs:
        head = pr["head"]
        if not re.fullmatch("[0-9a-f]{40}", head):
            raise ValueError("exact commit identity required")
        if head not in trees:
            tree = {}
            for row in _git(root, "ls-tree", "-rz", head).split(b"\0"):
                if row:
                    meta, path = row.split(b"\t", 1)
                    mode, kind, oid = meta.decode().split()
                    tree[path.decode()] = mode, kind, oid
            trees[head] = tree
        for item in pr["files"]:
            name = _path(item["path"])
            mode, kind, oid = trees[head][name]
            if kind != "blob" or mode not in {"100644", "100755"}:
                raise ValueError("historical regular source required")
            wanted[head, name] = mode, oid
    objects = sorted({oid for mode, oid in wanted.values()})
    process = subprocess.run(["git", "cat-file", "--batch"], cwd=root,
                             input=("\n".join(objects) + "\n").encode(),
                             capture_output=True, check=True)
    stream, hashes = io.BytesIO(process.stdout), {}
    for oid in objects:
        header = stream.readline().decode().strip().split()
        if len(header) != 3 or header[:2] != [oid, "blob"]:
            raise ValueError("historical Git object unavailable")
        size = int(header[2])
        raw = stream.read(size)
        if len(raw) != size or stream.read(1) != b"\n":
            raise ValueError("incomplete historical Git object")
        hashes[oid] = hashlib.sha256(raw).hexdigest()
    if stream.read(1):
        raise ValueError("unexpected historical Git output")
    return {key: {"mode": mode, "sha256": hashes[oid]} for key, (mode, oid) in wanted.items()}


def _unbound(manifest, number, source, item, tracked):
    """PR files with no reviewed counterpart here: left out for a stated reason, or one of the gate's controls."""
    if manifest["format"] != "pcs-source-reconciliation-v23" or number not in PRS_20261228 | TREE_ONLY_PRS:
        raise ValueError("only a 2026-12-28 PR may record an omitted source")
    if set(item) != {"path", "historical", "relation", "reason"} or type(item["reason"]) is not str or not item["reason"].strip():
        raise ValueError("omitted source requires exactly one stated reason")
    if item["relation"] == "NOT_INCLUDED" and source in tracked:
        raise ValueError("source recorded as omitted is present: " + source)
    if item["relation"] == "INTEGRATION_CONTROL" and (source not in manifest["control_paths"] or source not in tracked):
        raise ValueError("source recorded as a control is not one: " + source)


def _tree_only(root, manifest, tracked):
    """PR212 and PR216 were imported as files. Their heads are recorded but deliberately not reachable."""
    records = manifest["tree_only_imports"]
    if [r["number"] for r in records] != sorted(TREE_ONLY_PRS):
        raise ValueError("tree-only import census differs")
    counts = Counter()
    for record in records:
        if set(record) != {"number", "title", "head", "base", "reason", "files"} or not record["reason"]:
            raise ValueError("tree-only import record differs")
        if not all(re.fullmatch("[0-9a-f]{40}", record[k]) for k in ("head", "base")):
            raise ValueError("exact commit identities required")
        if len({item["path"] for item in record["files"]}) != len(record["files"]) or not record["files"]:
            raise ValueError("tree-only import has duplicate or no files")
        for item in record["files"]:
            name = _path(item["path"])
            if item["relation"] in {"NOT_INCLUDED", "INTEGRATION_CONTROL"}:
                _unbound(manifest, record["number"], name, item, tracked)
            else:
                if name not in tracked or _identity(root, name) != _current_expected(name, item["candidate"]):
                    raise ValueError("tree-only source identity differs: " + name)
                if (item["historical"] == item["candidate"]) != (item["relation"] == "EXACT"):
                    raise ValueError("source equality classification differs")
            counts[item["relation"]] += 1
    return dict(counts)


def _verify(root, manifest):
    """Internal checker; the CLI accepts only the compiled-in manifest digest."""
    if manifest["format"] not in {"pcs-source-reconciliation-v12", "pcs-source-reconciliation-v13", "pcs-source-reconciliation-v14", "pcs-source-reconciliation-v15", "pcs-source-reconciliation-v16", "pcs-source-reconciliation-v17", "pcs-source-reconciliation-v18", "pcs-source-reconciliation-v19", "pcs-source-reconciliation-v20", "pcs-source-reconciliation-v21", "pcs-source-reconciliation-v22", "pcs-source-reconciliation-v23"}:
        raise ValueError("unsupported reconciliation")
    prs = manifest["prs"]
    numbers = [p["number"] for p in prs]
    current = manifest["format"] == "pcs-source-reconciliation-v23"
    expected_count = 72 + len(PRS_20261228) if current else 72 if manifest["format"] in {"pcs-source-reconciliation-v21", "pcs-source-reconciliation-v22"} else 70
    if len(numbers) != len(set(numbers)) or len(prs) != expected_count:
        raise ValueError("incomplete or duplicate PR census")
    if current and {n for n in numbers if n >= 199} != PRS_20261228:
        raise ValueError("2026-12-28 PR census differs")
    if [p["number"] for p in prs if p["disposition"] == "HELD"] != [117]:
        raise ValueError("explicit PR117 hold must remain")
    counts = Counter()
    tracked = set(_git(root, "ls-files", "-z").decode().split("\0"))
    historical_identities = _historical_identities(root, prs)
    differences = {}
    for pr in prs:
        if not all(re.fullmatch("[0-9a-f]{40}", pr[k]) for k in ("head", "base")):
            raise ValueError("exact commit identities required")
        pair = pr["base"], pr["head"]
        if pair not in differences:
            differences[pair] = set(_git(root, "diff", "--name-only", pair[0] + "..." + pair[1]).decode().splitlines())
        expected = differences[pair]
        entries = pr["files"]
        if {f["path"] for f in entries} != expected or len(entries) != len(expected):
            raise ValueError(f"PR{pr['number']} changed-path census differs")
        if pr["disposition"] == "REVIEWED_ADAPTATION" and not pr["review"]:
            raise ValueError("adaptation has no explicit review")
        for item in entries:
            source = _path(item["path"])
            if historical_identities[pr["head"], source] != item["historical"]:
                raise ValueError("historical source identity differs")
            if item["relation"] in {"NOT_INCLUDED", "INTEGRATION_CONTROL"}:
                _unbound(manifest, pr["number"], source, item, tracked)
                counts[item["relation"]] += 1
                continue
            target = _path(item["location"])
            if target not in tracked or _identity(root, target) != _current_expected(target, item["candidate"]):
                raise ValueError(f"reviewed source identity differs: {target}")
            equal = item["historical"] == item["candidate"]
            if equal != (item["relation"] == "EXACT"):
                raise ValueError("source equality classification differs")
            if not equal and pr["disposition"] not in {"REVIEWED_ADAPTATION", "HELD"}:
                raise ValueError("unreviewed adaptation")
            counts[item["relation"]] += 1
    imports = _tree_only(root, manifest, tracked) if current else {}
    return {"format": "pcs-source-reconciliation-check-v23", "source_review_complete": True,
            "tree_only_imports": imports,
            "prs_checked": len(prs), "source_bindings_checked": sum(counts.values()),
            "relations": dict(counts), "dispositions": dict(Counter(p["disposition"] for p in prs)),
            "held_prs": [117], "release_ready": False, "pcs_authority": False,
            "semantic_equivalence_proved": False, "hosted_qualification": "NOT_ESTABLISHED_BY_THIS_CHECK"}


def _snapshot(root, manifest):
    """Pin the whole combined source tree, not just files touched by old PRs.

    Control sources are trusted checked-in configuration (as are workflow and
    verifier programs generally). They must be regular files identical to HEAD.
    No claim of protection against a host able to replace Git/programs is made.
    """
    controls = set(manifest["control_paths"])
    expected_controls = {
        MANIFEST, "research/integration_v2/__init__.py", "research/integration_v2/reconcile.py",
        "research/integration_v2/boundary.py", "research/integration_v2/test_reconcile.py",
    }
    if controls != expected_controls:
        raise ValueError("source control configuration allowlist differs")
    tracked = set(_git(root, "ls-files", "-z").decode().split("\0")) - {""}
    if tracked != set(manifest["snapshot"]) | controls:
        raise ValueError("combined tracked file census differs")
    for name, identity in manifest["snapshot"].items():
        if _identity(root, name) != _current_expected(name, identity):
            raise ValueError("combined source bytes or mode differ: " + name)
    for name in controls:
        _identity(root, name)


def workflow_successor(raw, *, update_python=False, update_codeql=False, pytest_context=False, combined_source=False, transport_dependencies=False, update_lean_action=False, action_pins_20261228=False):
    """Only fixed dependency, source-contract and bootstrap transformations may vary."""
    from .boundary import PROFILES
    text = raw.decode("utf-8")
    if update_python:
        text = text.replace("actions/setup-python@5fda3b95a4ea91299a34e894583c3862153e4b97",
                        "actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0")
    if update_codeql:
        text = text.replace("6f2ac81f5cd81fe351a197ba0b00d91d03cd2aee",
                        "9b3254085494b55a0f7c4c2b3d2d52cc712ce370")
    if update_lean_action:
        text = text.replace("leanprover/lean-action@24581d74d674803a25a81b10b059c5c0cdd344c6",
                            "leanprover/lean-action@fe408643ea7367d8c0404a8be3975bb145f5fb64")
    if action_pins_20261228:
        for old_pin, new_pin in ACTION_PINS_20261228.items():
            text = text.replace(old_pin, new_pin)
    def boundary(match):
        if match[1] not in PROFILES:
            raise ValueError("unknown predecessor preservation profile")
        return "python -m research.integration_v2.boundary " + match[1]
    text = re.sub(r"python -m (research\.[A-Za-z0-9_.]+\.preservation)\b", boundary, text)
    if pytest_context:
        text = text.replace("python -m pytest ", "python -m pytest -p research.integration_v2.pytest_phase_context ")
    if combined_source:
        needle = "      - name: Audit revision, repository governance, and Python source\n"
        if text.count(needle) != 1:
            raise ValueError("exact public CI source-step insertion point required")
        text = text.replace(needle, ISOLATED_GATE_STEP + needle)
    if transport_dependencies:
        needle = "          bash scripts/core_ci_cloudflare.sh\n"
        if text.count(needle) != 1:
            raise ValueError("exact full-core dependency insertion point required")
        text = text.replace(needle, "          source scripts/activate_lean_428.sh\n"
                            "          lake exe cache get\n"
                            "          PCS_REQUIRE_TRANSPORT_KERNEL=1 PCS_REQUIRE_TRANSPORT_TRACE_KERNEL=1 bash scripts/core_ci_cloudflare.sh\n")
    return text.encode()


def _workflows(root, manifest):
    if manifest["workflow_predecessor_tree"] != WORKFLOW_PREDECESSOR_TREE:
        raise ValueError("workflow predecessor identity differs")
    for name, expected in manifest["workflow_adaptations"].items():
        if not name.startswith(".github/workflows/") or not name.endswith(".yml"):
            raise ValueError("unexpected workflow source")
        preserved = "docs/integration/2026-10-28/predecessor/workflows/" + name.rsplit("/", 1)[1]
        old = (root / preserved).read_bytes()
        if hashlib.sha256(old).hexdigest() != expected:
            raise ValueError("preserved predecessor workflow differs")
        contextual = name in {".github/workflows/pcs-" + profile + "-v1.yml" for profile in
                              ("local-weights", "causal-firewall", "relational-release", "compositional-disclosure")}
        allowed = {workflow_successor(old, update_python=p, update_codeql=c, pytest_context=t, combined_source=extra, transport_dependencies=deps, update_lean_action=lean_update, action_pins_20261228=pins)
                   for lean_update in (False, True) for pins in (False, True)
                   for p in (False, True) for c in (False, True)
                   for t in ((False, True) if contextual else (False,))
                   for extra in ((False, True) if name == ".github/workflows/pcs-public-full-verification.yml" else (False,))
                   for deps in ((False, True) if name == ".github/workflows/pcs-public-full-verification.yml" else (False,))}
        if (root / _path(name)).read_bytes() not in allowed:
            raise ValueError("workflow changes outside explicit source/pin replacements: " + name)


def _pr117_family(name):
    return (name.startswith("research/proof-gated-self-improvement-v1/")
            or (name.startswith("formal/PCS/V2/ProofGated") and name.endswith(".lean"))
            or name in PR117_CONFLICT_PATHS)


def _pr117_resolution(root, *, protected=PR117_PROTECTED_HEAD, research=PR117_RESEARCH_HEAD):
    """Reject stale conflict choices using real Git objects and the active files.

    The CLI fixes both refs above. Tests use real disposable Git histories, not
    mathematical/verifier verdicts. Existing full-tree and workflow checks still
    run; no historical receipt, manifest digest or source exception is changed.
    """
    if not all(re.fullmatch("[0-9a-f]{40}", ref) for ref in (protected, research)):
        raise ValueError("PR117 exact reference identities required")
    base = _git(root, "merge-base", protected, research).decode().strip()
    original = set(_git(root, "diff", "--name-only", base + "..." + research).decode().splitlines())
    if len(original) != 25:
        raise ValueError("PR117 original changed-path census differs")
    names = set(_git(root, "ls-tree", "-rz", "--name-only", protected).decode().split("\0")) - {""}
    family = original | {name for name in names if _pr117_family(name)}
    if not family <= names:
        raise ValueError("PR117 source missing from protected reference")
    tracked = set(_git(root, "ls-files", "-z").decode().split("\0")) - {""}
    if {name for name in tracked if _pr117_family(name)} != {name for name in names if _pr117_family(name)}:
        raise ValueError("PR117 proof/research family census differs")
    identities = _historical_identities(root, [
        dict(head=protected, files=[dict(path=name) for name in sorted(family)]),
        dict(head=research, files=[dict(path=name) for name in sorted(original)]),
    ])
    successors = {name for name in original
                  if identities[protected, name] != identities[research, name]}
    if successors != PR117_CONFLICT_PATHS:
        raise ValueError("PR117 reviewed successor census differs")
    for name in sorted(family):
        if name not in tracked or _identity(root, name) != identities[protected, name]:
            raise ValueError("PR117 protected source rollback or substitution: " + name)
    ancestor = subprocess.run(["git", "merge-base", "--is-ancestor", protected, "HEAD"],
                              cwd=root, capture_output=True)
    if ancestor.returncode != 0:
        raise ValueError("PR117 integration must retain protected main ancestry")
    legacy = subprocess.run(["git", "merge-base", "--is-ancestor", research, "HEAD"],
                            cwd=root, capture_output=True)
    if legacy.returncode not in {0, 1}:
        raise ValueError("PR117 research ancestry cannot be checked")
    return dict(protected_reference=protected, original_research_reference=research,
                original_paths_checked=len(original), unchanged_original_paths=21,
                reviewed_successors=sorted(successors), proof_family_files_checked=len(family),
                protected_main_ancestry=True, original_research_ancestry=legacy.returncode == 0,
                release_ready=False, pcs_authority=False,
                scope="EXACT_PROTECTED_SOURCE_PRESERVATION_NOT_SEMANTIC_OR_HOST_SECURITY_PROOF")


def check(*, require_committed=False, live=False):
    raw = (ROOT / MANIFEST).read_bytes()
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA256:
        raise ValueError("reconciliation manifest differs from fixed reviewed digest")
    manifest = _json(raw)
    if manifest["format"] != "pcs-source-reconciliation-v23":
        raise ValueError("current combined admission requires explicit V23 format")
    result = _verify(ROOT, manifest)
    _snapshot(ROOT, manifest)
    _workflows(ROOT, manifest)
    pr117 = _pr117_resolution(ROOT)
    if require_committed:
        if _git(ROOT, "diff", "--name-only", "HEAD").strip():
            raise ValueError("committed source required; staged/working changes remain")
        if _git(ROOT, "show", "HEAD:" + MANIFEST) != raw:
            raise ValueError("manifest must match committed HEAD")
        for name in manifest["control_paths"]:
            if _git(ROOT, "show", "HEAD:" + name) != (ROOT / name).read_bytes():
                raise ValueError("control source must match committed HEAD")
    if live:
        request = urllib.request.Request(API, headers={"User-Agent": "PCS-source-reconciliation"})
        with urllib.request.urlopen(request, timeout=30) as response:
            actual = _json(response.read(8 * 1024 * 1024 + 1))
            if response.headers.get("Link") and 'rel="next"' in response.headers["Link"]:
                raise ValueError("PR pagination exceeds frozen census")
        if {p["number"]: p["head"]["sha"] for p in actual} != {p["number"]: p["head"] for p in manifest["prs"] + manifest["tree_only_imports"] if p["number"] >= 199}:
            raise ValueError("live PR census changed; a new explicit review is required")
    return dict(result, committed_source_required=require_committed, live_heads_checked=live,
                manifest_sha256=MANIFEST_SHA256, whole_tree_files_checked=len(manifest["snapshot"]),
                pr117_integration=pr117,
                relations_scope="V23_LINEAR_INTEGRATION_WITH_IMMUTABLE_V22_V21_AND_V20_PREDECESSORS",
                reviewed_test_successor=dict(path=RECEIVER_CLEANUP_TEST,
                    old_sha256=RECEIVER_CLEANUP_OLD, new_sha256=RECEIVER_CLEANUP_NEW,
                    mode="100644", authority_code_changed=False,
                    reason="Accept ENOENT or ESRCH when a real child exits during /proc read"))


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--require-committed", action="store_true")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(check(require_committed=args.require_committed, live=args.live), indent=2))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        print(json.dumps({"source_review_complete": False, "release_ready": False,
                          "pcs_authority": False, "error": str(exc)}))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

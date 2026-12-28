"""Source-control tests using real disposable Git fixtures, never verifier verdicts."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess

import pytest

from . import reconcile as gate


@pytest.fixture
def fixture(tmp_path):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path)
    git("init", "-q")
    git("-c", "user.name=PCS fixture", "-c", "user.email=fixture@example.invalid",
        "commit", "--allow-empty", "-qm", "Empty source-control fixture")
    base = git("rev-parse", "HEAD").decode().strip()
    source = tmp_path / "src/module.py"
    source.parent.mkdir()
    source.write_text("value = 1\n")
    git("add", ".")
    git("-c", "user.name=PCS fixture", "-c", "user.email=fixture@example.invalid",
        "commit", "-qm", "Source-control test fixture; no implementation commit")
    head = git("rev-parse", "HEAD").decode().strip()
    identity = gate._identity(tmp_path, "src/module.py")
    prs = [dict(number=n, head=head, base=base,
                disposition="HELD" if n == 117 else "EXACT_SOURCE_COVERAGE", review="",
                files=[dict(path="src/module.py", location="src/module.py",
                            historical=identity, candidate=identity, relation="EXACT")])
           for n in [*range(1, 70), 117]]
    return tmp_path, dict(format="pcs-source-reconciliation-v12", prs=prs)


def test_real_git_bindings_do_not_confer_release_or_semantic_authority(fixture):
    root, manifest = fixture
    result = gate._verify(root, manifest)
    assert result["source_review_complete"] is True
    assert result["source_bindings_checked"] == 70
    assert result["held_prs"] == [117]
    assert result["release_ready"] is result["pcs_authority"] is result["semantic_equivalence_proved"] is False


@pytest.mark.parametrize("attack", ["missing_pr", "duplicate_pr", "missing_file", "duplicate_file",
    "historical_hash", "historical_mode", "changed_source", "source_mode", "symlink",
    "parent_symlink", "escape_path", "false_equality", "unreviewed_change", "empty_review", "erase_hold"])
def test_inventory_and_source_substitutions_fail_closed(fixture, attack):
    root, value = fixture
    value = copy.deepcopy(value)
    pr = value["prs"][0]
    item = pr["files"][0]
    source = root / "src/module.py"
    if attack == "missing_pr":
        value["prs"].pop(0)
    elif attack == "duplicate_pr":
        value["prs"][1]["number"] = pr["number"]
    elif attack == "missing_file":
        pr["files"] = []
    elif attack == "duplicate_file":
        pr["files"].append(copy.deepcopy(item))
    elif attack in {"historical_hash", "historical_mode"}:
        item["historical"]["sha256" if attack.endswith("hash") else "mode"] = "0" * 64
    elif attack == "changed_source":
        source.write_text("value = 2\n")
    elif attack == "source_mode":
        source.chmod(0o755)
    elif attack == "symlink":
        alternate = root / "alternate.py"
        alternate.write_bytes(source.read_bytes())
        source.unlink()
        source.symlink_to(alternate)
    elif attack == "parent_symlink":
        (root / "src").rename(root / "alternate")
        (root / "src").symlink_to(root / "alternate", target_is_directory=True)
    elif attack == "escape_path":
        item["location"] = "src/../src/module.py"
    elif attack == "false_equality":
        item["relation"] = "REVIEWED_CHANGE"
    elif attack == "unreviewed_change":
        source.write_text("value = 2\n")
        item["candidate"] = gate._identity(root, "src/module.py")
        item["relation"] = "REVIEWED_CHANGE"
    elif attack == "empty_review":
        pr["disposition"] = "REVIEWED_ADAPTATION"
    elif attack == "erase_hold":
        value["prs"][-1]["disposition"] = "EXACT_SOURCE_COVERAGE"
    with pytest.raises(ValueError):
        gate._verify(root, value)


def test_manifest_cannot_self_authorize_changed_sources(fixture, monkeypatch):
    root, value = fixture
    path = root / gate.MANIFEST
    path.parent.mkdir(parents=True)
    raw = json.dumps(value).encode()
    path.write_bytes(raw)
    monkeypatch.setattr(gate, "ROOT", root)
    monkeypatch.setattr(gate, "MANIFEST_SHA256", hashlib.sha256(raw).hexdigest())
    (root / "src/module.py").write_text("value = 2\n")
    for pr in value["prs"]:
        pr["files"][0]["candidate"] = gate._identity(root, "src/module.py")
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError, match="fixed reviewed digest"):
        gate.check()


def test_duplicate_json_keys_refused():
    with pytest.raises(ValueError, match="duplicate"):
        gate._json('{"prs":[],"prs":[117]}')


def test_receiver_cleanup_successor_changes_only_the_observed_proc_exit_race():
    name = gate.RECEIVER_CLEANUP_TEST
    original = gate._git(gate.ROOT, "show", gate.PR117_PROTECTED_HEAD + ":" + name)
    needle = b"            except FileNotFoundError:\n                return\n"
    replacement = (b"            except (FileNotFoundError, ProcessLookupError):\n"
                   b"                # Linux reports ENOENT or ESRCH if the child exits during the read.\n"
                   b"                return\n")
    assert original.count(needle) == 1
    current = (gate.ROOT / name).read_bytes()
    assert current == original.replace(needle, replacement)
    assert hashlib.sha256(original).hexdigest() == gate.RECEIVER_CLEANUP_OLD
    assert hashlib.sha256(current).hexdigest() == gate.RECEIVER_CLEANUP_NEW


@pytest.mark.parametrize("attack", ["old_bytes", "different_bytes", "executable", "symlink"])
def test_receiver_test_successor_rejects_stale_or_substituted_sources(tmp_path, attack):
    name = gate.RECEIVER_CLEANUP_TEST
    path = tmp_path / name
    path.parent.mkdir(parents=True)
    raw = (gate.ROOT / name).read_bytes()
    path.write_bytes(raw)
    expected = gate._current_expected(name, {"sha256": gate.RECEIVER_CLEANUP_OLD, "mode": "100644"})
    assert gate._identity(tmp_path, name) == expected
    if attack == "old_bytes":
        path.write_bytes(gate._git(gate.ROOT, "show", gate.PR117_PROTECTED_HEAD + ":" + name))
    elif attack == "different_bytes":
        path.write_bytes(raw + b"\n# Unreviewed change\n")
    elif attack == "executable":
        path.chmod(0o755)
    elif attack == "symlink":
        other = tmp_path / "other.py"
        other.write_bytes(raw)
        path.unlink()
        path.symlink_to(other)
        with pytest.raises(ValueError, match="symlink"):
            gate._identity(tmp_path, name)
        return
    assert gate._identity(tmp_path, name) != expected


@pytest.mark.parametrize("recorded", [
    {"sha256": "0" * 64, "mode": "100644"},
    {"sha256": gate.RECEIVER_CLEANUP_OLD, "mode": "100755"},
])
def test_receiver_test_successor_requires_exact_original_identity(recorded):
    with pytest.raises(ValueError, match="predecessor"):
        gate._current_expected(gate.RECEIVER_CLEANUP_TEST, recorded)


def test_test_only_successor_does_not_rebind_authority_or_other_source():
    recorded = {"sha256": "0" * 64, "mode": "100644"}
    for name in ("research/scientific_receiver_v1/host.py", "formal/PCS/V2/ProofGatedArtifacts.lean"):
        assert gate._current_expected(name, recorded) == recorded


def test_workflow_transformation_preserves_commands_and_job_bodies():
    old = (b"jobs:\n  actual:\n    run: |\n"
           b"      python -m research.progress_supervisor_v1.preservation\n"
           b"      PCS_REQUIRE_PROVER=1 python -m pytest -q tests\n")
    assert gate.workflow_successor(old) == old.replace(
        b"python -m research.progress_supervisor_v1.preservation",
        b"python -m research.integration_v2.boundary research.progress_supervisor_v1.preservation")


def test_unknown_phase_profile_cannot_be_substituted():
    with pytest.raises(ValueError, match="unknown predecessor"):
        gate.workflow_successor(b"python -m research.unreviewed.preservation\n")


@pytest.mark.parametrize("profile", ["local_weights_v1", "causal_firewall_v1",
                                     "relational_release_v1", "compositional_disclosure_v1"])
def test_original_phase_guards_run_on_their_exact_existing_commit(profile):
    from .phase_contracts import PHASES, historical
    result = historical(profile)
    assert result["passed"] and result["previous_files_preserved"] == PHASES[profile][1]
    assert result["evaluated_commit"] == PHASES[profile][0]
    assert result["production_authority"] is False
    assert result["scope"] == "ORIGINAL_COMMITTED_GIT_TREES_NOT_COMBINED_WORKING_TREE"


def test_unknown_historical_phase_is_refused():
    from .phase_contracts import historical
    with pytest.raises(ValueError, match="unknown historical"):
        historical("unreviewed_source")


def test_context_plugin_does_not_handle_normal_runtime_tests():
    from .pytest_phase_context import pytest_pyfunc_call
    class Normal:
        nodeid = "research/local_weights_v1/test_local.py::test_known_official_weight_revisions_are_fixed_and_fully_sized"
    assert pytest_pyfunc_call(Normal()) is None


def test_context_plugin_refuses_arbitrary_test_execution():
    from .pytest_phase_context import run_original_test
    with pytest.raises(ValueError, match="four fixed"):
        run_original_test("untrusted.py::test_invented")


@pytest.mark.parametrize("node", [
    "research/local_weights_v1/test_local.py::test_predecessor_sources_and_modes_are_unchanged",
    "research/causal_firewall_v1/test_capture.py::test_predecessor_sources_and_modes_are_preserved",
    "research/relational_release_v1/test_release.py::test_predecessor_blobs_preserved",
    "research/compositional_disclosure_v1/test_ledger.py::test_predecessor_blobs_preserved",
])
def test_source_bound_test_files_remain_exact_original_bytes(node):
    from .pytest_phase_context import NODES
    from .phase_contracts import PHASES
    commit = PHASES[NODES[node]][0]
    name = node.split("::", 1)[0]
    assert (gate.ROOT / name).read_bytes() == gate._git(gate.ROOT, "show", commit + ":" + name)


@pytest.mark.parametrize("attack", ["drop_test", "add_verdict", "remove_required_flag"])
def test_workflow_successor_cannot_hide_other_job_changes(tmp_path, attack):
    name = ".github/workflows/example.yml"
    old = b"run: PCS_REQUIRE_PROVER=1 python -m pytest -q tests\n"
    preserved = tmp_path / "docs/integration/2026-10-28/predecessor/workflows/example.yml"
    preserved.parent.mkdir(parents=True)
    preserved.write_bytes(old)
    target = tmp_path / name
    target.parent.mkdir(parents=True)
    target.write_bytes({"drop_test": b"run: true\n",
                        "add_verdict": old + b"run: echo ACCEPT\n",
                        "remove_required_flag": old.replace(b"PCS_REQUIRE_PROVER=1 ", b"")}[attack])
    manifest = dict(workflow_predecessor_tree=gate.WORKFLOW_PREDECESSOR_TREE,
                    workflow_adaptations={name: hashlib.sha256(old).hexdigest()})
    with pytest.raises(ValueError, match="outside explicit"):
        gate._workflows(tmp_path, manifest)


def test_full_core_dependency_bootstrap_retains_every_original_command():
    old=(gate.ROOT/'docs/integration/2026-10-28/predecessor/workflows/pcs-public-full-verification.yml').read_bytes()
    current=gate.workflow_successor(old,transport_dependencies=True)
    bootstrap=(b'          source scripts/activate_lean_428.sh\n'
               b'          lake exe cache get\n'
               b'          PCS_REQUIRE_TRANSPORT_KERNEL=1 PCS_REQUIRE_TRANSPORT_TRACE_KERNEL=1 bash scripts/core_ci_cloudflare.sh\n')
    assert current.count(bootstrap)==1
    assert current.replace(bootstrap,b'          bash scripts/core_ci_cloudflare.sh\n')==old


@pytest.mark.parametrize('copies',[0,2])
def test_full_core_dependency_bootstrap_refuses_ambiguous_insertion(copies):
    old=b'          bash scripts/core_ci_cloudflare.sh\n'*copies
    with pytest.raises(ValueError,match='exact full-core dependency'):
        gate.workflow_successor(old,transport_dependencies=True)


@pytest.mark.parametrize('attack',['drop_core','fake_verdict','remove_required_flag'])
def test_dependency_bootstrap_cannot_authorize_other_full_gate_changes(tmp_path,attack):
    name='.github/workflows/pcs-public-full-verification.yml'
    old=(gate.ROOT/'docs/integration/2026-10-28/predecessor/workflows/pcs-public-full-verification.yml').read_bytes()
    current=gate.workflow_successor(old,transport_dependencies=True)
    altered={'drop_core':current.replace(b'bash scripts/core_ci_cloudflare.sh',b'true'),
             'fake_verdict':current+b'run: echo ACCEPT\n',
             'remove_required_flag':current.replace(b'PCS_REQUIRE_TRANSPORT_TRACE_KERNEL=1 ',b'')}[attack]
    preserved=tmp_path/'docs/integration/2026-10-28/predecessor/workflows/pcs-public-full-verification.yml'
    preserved.parent.mkdir(parents=True);preserved.write_bytes(old)
    target=tmp_path/name;target.parent.mkdir(parents=True);target.write_bytes(altered)
    manifest=dict(workflow_predecessor_tree=gate.WORKFLOW_PREDECESSOR_TREE,
                  workflow_adaptations={name:hashlib.sha256(old).hexdigest()})
    with pytest.raises(ValueError,match='outside explicit'):
        gate._workflows(tmp_path,manifest)


@pytest.mark.parametrize("path", ["/absolute", "../escape", "src//file", "src/./file", "a\\b", "a\0b"])
def test_ambiguous_paths_refused(path):
    with pytest.raises(ValueError):
        gate._path(path)


@pytest.fixture
def pr117_history(tmp_path):
    """Real Git add/add history. These are source fixtures, never Lean verdicts."""
    def git(*args):
        return subprocess.check_output([
            "git", "-c", "user.name=PCS source fixture",
            "-c", "user.email=fixture@example.invalid", *args], cwd=tmp_path)
    git("init", "-q")
    git("commit", "--allow-empty", "-qm", "Empty source fixture")
    base = git("rev-parse", "HEAD").decode().strip()
    paths = sorted(gate.PR117_CONFLICT_PATHS) + [
        f"research/proof-gated-self-improvement-v1/source_{i}.py" for i in range(21)]
    git("checkout", "-qb", "research")
    for name in paths:
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"original source fixture\n")
    git("add", ".")
    git("commit", "-qm", "Historical research source fixture")
    research = git("rev-parse", "HEAD").decode().strip()
    git("checkout", "-qb", "protected", base)
    for name in paths:
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"reviewed successor fixture\n" if name in gate.PR117_CONFLICT_PATHS
                      else b"original source fixture\n")
    codec = tmp_path / "formal/PCS/V2/ProofGatedCodec.lean"
    codec.write_bytes(b"additional protected source fixture; not a Lean proof\n")
    git("add", ".")
    git("commit", "-qm", "Protected source fixture")
    protected = git("rev-parse", "HEAD").decode().strip()
    tree = git("rev-parse", "HEAD^{tree}").decode().strip()
    merged = git("commit-tree", tree, "-p", research, "-p", protected,
                 "-m", "Resolved source fixture; no verifier result").decode().strip()
    git("checkout", "-q", "--detach", merged)
    return tmp_path, dict(protected=protected, research=research), git


def test_pr117_resolution_preserves_reviewed_bytes_and_both_histories(pr117_history):
    root, refs, _ = pr117_history
    r = gate._pr117_resolution(root, **refs)
    assert r["original_paths_checked"] == 25
    assert r["unchanged_original_paths"] == 21
    assert set(r["reviewed_successors"]) == gate.PR117_CONFLICT_PATHS
    assert r["proof_family_files_checked"] == 26
    assert r["protected_main_ancestry"] and r["original_research_ancestry"]
    assert r["pcs_authority"] is r["release_ready"] is False


@pytest.mark.parametrize("name", sorted(gate.PR117_CONFLICT_PATHS))
def test_each_old_conflict_side_is_rejected_even_if_it_previously_passed(pr117_history, name):
    root, refs, git = pr117_history
    (root / name).write_bytes(git("show", refs["research"] + ":" + name))
    with pytest.raises(ValueError, match="rollback or substitution"):
        gate._pr117_resolution(root, **refs)


@pytest.mark.parametrize("attack", ["missing", "mode", "symlink", "extra_module"])
def test_pr117_deleted_replaced_and_unreviewed_sources_fail_closed(pr117_history, attack):
    root, refs, git = pr117_history
    source = root / "formal/PCS/V2/ProofGatedCodec.lean"
    if attack == "missing":
        source.unlink()
    elif attack == "mode":
        source.chmod(0o755)
    elif attack == "symlink":
        original = root / "unchanged-contents.txt"
        original.write_bytes(source.read_bytes())
        source.unlink()
        source.symlink_to(original)
    else:
        extra = root / "formal/PCS/V2/ProofGatedUnreviewed.lean"
        extra.write_text("unreviewed source fixture\n")
        git("add", str(extra.relative_to(root)))
    with pytest.raises((ValueError, OSError)):
        gate._pr117_resolution(root, **refs)


def test_identical_source_without_protected_main_ancestry_is_insufficient(pr117_history):
    root, refs, git = pr117_history
    tree = git("rev-parse", "HEAD^{tree}").decode().strip()
    detached = git("commit-tree", tree, "-p", refs["research"],
                   "-m", "Copied files without protected ancestry").decode().strip()
    git("checkout", "-q", "--detach", detached)
    with pytest.raises(ValueError, match="retain protected main ancestry"):
        gate._pr117_resolution(root, **refs)


def test_original_main_does_not_claim_that_the_held_branch_was_merged(pr117_history):
    root, refs, git = pr117_history
    git("checkout", "-q", "--detach", refs["protected"])
    r = gate._pr117_resolution(root, **refs)
    assert r["protected_main_ancestry"] and not r["original_research_ancestry"]
    assert r["release_ready"] is False


@pytest.mark.parametrize("ref", ["main", "0" * 39, "HEAD^{tree}", "../unreviewed"])
def test_pr117_references_cannot_be_selected_by_ambiguous_names(pr117_history, ref):
    root, refs, _ = pr117_history
    with pytest.raises(ValueError, match="exact reference"):
        gate._pr117_resolution(root, protected=ref, research=refs["research"])


def test_actual_pr117_source_family_retains_the_protected_versions():
    r = gate._pr117_resolution(gate.ROOT)
    assert r["original_paths_checked"] == 25
    assert len(r["reviewed_successors"]) == 4
    assert r["proof_family_files_checked"] > 25
    assert r["release_ready"] is r["pcs_authority"] is False


def test_v21_preserves_frozen_v20_and_protected_proofs_with_exact_dependency_successor():
    old_path="docs/integration/2026-10-29/RECONCILIATION_V20.json"
    old=(gate.ROOT/old_path).read_bytes()
    assert hashlib.sha256(old).hexdigest()=="30d74b87c9bedb598af2cd6ab0c5d9014a99fe50cd6382bc6baf76663c380833"
    assert old==gate._git(gate.ROOT,"show",gate.PR117_PROTECTED_HEAD+":"+old_path)
    manifest=gate._json((gate.ROOT/gate.MANIFEST).read_bytes())
    assert hashlib.sha256((gate.ROOT/gate.MANIFEST).read_bytes()).hexdigest()==gate.MANIFEST_SHA256
    assert len(manifest["prs"])==93 and {p["number"] for p in manifest["prs"] if p["number"]>=196}=={196,197}|gate.PRS_20261228
    for name in [*manifest["workflow_adaptations"],
                 "formal/PCS/V2/ProofGatedArtifacts.lean",
                 "formal/PCS/V2/ProofGatedAudit.lean",
                 "formal/PCS/V2/ProofGatedInference.lean"]:
        previous=gate._git(gate.ROOT,"show",gate.PR117_PROTECTED_HEAD+":"+name)
        expected=previous.replace(b"leanprover/lean-action@24581d74d674803a25a81b10b059c5c0cdd344c6",b"leanprover/lean-action@fe408643ea7367d8c0404a8be3975bb145f5fb64") if name.startswith(".github/") else previous
        if name.startswith(".github/"):
            for old_pin,new_pin in gate.ACTION_PINS_20261228.items():expected=expected.replace(old_pin.encode(),new_pin.encode())
        if name==gate.SOURCE_POLICY_WORKFLOW:   # G2: the gate step moves first and runs isolated; nothing else changes
            step=b"      - name: Exact reviewed combined-source contract\n        run: python -m research.integration_v2.reconcile --require-committed\n"
            first=b"      - name: Audit revision, repository governance, and Python source\n"
            assert expected.count(step)==1 and expected.count(first)==1
            expected=expected.replace(step,b"").replace(first,gate.ISOLATED_GATE_STEP.encode()+first)
        assert (gate.ROOT/name).read_bytes()==expected


def test_lean_action_successor_retains_required_workflow_commands():
    raw=b"uses: leanprover/lean-action@24581d74d674803a25a81b10b059c5c0cdd344c6\nrun: PCS_REQUIRE_PROVER=1 python -m pytest -q tests\n"
    current=gate.workflow_successor(raw,update_lean_action=True)
    assert current==raw.replace(b"24581d74d674803a25a81b10b059c5c0cdd344c6",b"fe408643ea7367d8c0404a8be3975bb145f5fb64")


def test_v21_unknown_added_source_is_not_admitted(fixture):
    root,m=fixture
    m["format"]="pcs-source-reconciliation-v21"
    for number in [196,197]:
        pr=copy.deepcopy(m["prs"][0]);pr["number"]=number;m["prs"].append(pr)
    assert gate._verify(root,m)["prs_checked"]==72
    m["prs"][-1]["files"][0]["historical"]["sha256"]="0"*64
    with pytest.raises(ValueError):gate._verify(root,m)


V22='docs/integration/2026-11-05/RECONCILIATION_V22.json'
V22_SHA256='28cc42a65a20f1d7697833d8a6ecca0f8cb37ac787f9eaeeb7ffc3686d26ce83'


def test_v22_keeps_the_fully_qualified_v21_intake_manifest_unchanged():
    raw=(gate.ROOT/'docs/integration/2026-11-05/RECONCILIATION_V21.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest()=='7fbd145fbf737ab0b2f1ef653a13ff26920e956137942dad67bfdb8c48566bde'
    current=gate._json((gate.ROOT/V22).read_bytes())
    assert current['format']=='pcs-source-reconciliation-v22'
    assert current['predecessor_manifest']==dict(commit='0b521f39af99f5856b69dfcc25bc274ec9dc804a',path='docs/integration/2026-11-05/RECONCILIATION_V21.json',sha256=hashlib.sha256(raw).hexdigest())


def test_v23_keeps_v22_and_every_earlier_pr_record_unchanged():
    raw=(gate.ROOT/V22).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==V22_SHA256
    assert raw==gate._git(gate.ROOT,"show","bc78660b5fac857fce3873eb6cda0445d1903da1:"+V22)
    v22,current=gate._json(raw),gate._json((gate.ROOT/gate.MANIFEST).read_bytes())
    assert current['format']=='pcs-source-reconciliation-v23'
    assert current['predecessor_manifest']==dict(commit='bc78660b5fac857fce3873eb6cda0445d1903da1',path=V22,sha256=V22_SHA256)
    assert current['prs'][:72]==v22['prs'] and {p['number'] for p in current['prs'][72:]}==gate.PRS_20261228
    assert current['workflow_adaptations']==v22['workflow_adaptations']
    assert current['control_paths']==sorted((set(v22['control_paths'])-{V22})|{gate.MANIFEST})
    assert current['snapshot'][V22]==dict(sha256=V22_SHA256,mode='100644')
    assert not set(v22['snapshot'])-set(current['snapshot'])
    # Only the named successors change an earlier file, and none of them is production or formal source.
    changed={n for n,identity in v22['snapshot'].items() if current['snapshot'][n]!=identity}
    assert changed==set(gate.REVIEWED_SUCCESSORS)
    assert not [n for n in changed if n.startswith(('pcs/','formal/'))]
    assert not [n for n in set(current['snapshot'])-set(v22['snapshot']) if n.startswith(('pcs/','formal/'))]
    assert current['release_ready'] is current['pcs_authority'] is False


def test_v23_successors_bind_the_exact_protected_and_current_bytes():
    for name,(old,new) in gate.REVIEWED_SUCCESSORS.items():
        assert hashlib.sha256(gate._git(gate.ROOT,"show","bc78660b5fac857fce3873eb6cda0445d1903da1:"+name)).hexdigest()==old
        assert gate._identity(gate.ROOT,name)=={"sha256":new,"mode":"100644"}
        for recorded in ({"sha256":"0"*64,"mode":"100644"},{"sha256":old,"mode":"100755"}):
            with pytest.raises(ValueError,match="predecessor"):
                gate._current_expected(name,recorded)


@pytest.fixture
def current_fixture(fixture):
    """V23 shape over the same disposable Git repository."""
    root,m=fixture
    m=copy.deepcopy(m);m["format"]="pcs-source-reconciliation-v23"
    template=m["prs"][0]
    for number in [196,197,*sorted(gate.PRS_20261228)]:
        m["prs"].append(dict(copy.deepcopy(template),number=number))
    m["control_paths"]=["src/module.py"]
    m["tree_only_imports"]=[dict(number=n,title="t",head="1"*40,base="2"*40,reason="withheld history",
                                 files=copy.deepcopy([{k:v for k,v in template["files"][0].items() if k!="location"}]))
                            for n in sorted(gate.TREE_ONLY_PRS)]
    return root,m


def test_v23_records_omitted_files_and_tree_only_imports(current_fixture):
    root,m=current_fixture
    result=gate._verify(root,m)
    assert result["prs_checked"]==93 and result["tree_only_imports"]=={"EXACT":2}
    item=m["prs"][-1]["files"][0]
    m["prs"][-1]["files"][0]=dict(path=item["path"],historical=item["historical"],relation="INTEGRATION_CONTROL",reason="gate source")
    assert gate._verify(root,m)["relations"]["INTEGRATION_CONTROL"]==1


@pytest.mark.parametrize("attack",["missing_pr","unknown_pr","old_pr_omission","omitted_but_present","no_reason","extra_field",
    "not_a_control","tree_only_missing","tree_only_changed","tree_only_false_equality","tree_only_duplicate","tree_only_no_reason"])
def test_v23_omissions_and_imports_fail_closed(current_fixture,attack):
    root,m=current_fixture
    last,imported=m["prs"][-1],m["tree_only_imports"][0]
    item=last["files"][0]
    omitted=dict(path=item["path"],historical=item["historical"],relation="NOT_INCLUDED",reason="left out")
    if attack=="missing_pr":m["prs"].pop()
    elif attack=="unknown_pr":last["number"]=999
    elif attack=="old_pr_omission":m["prs"][0]["files"][0]=dict(omitted,relation="INTEGRATION_CONTROL")
    elif attack=="omitted_but_present":last["files"][0]=omitted
    elif attack=="no_reason":last["files"][0]=dict(omitted,relation="INTEGRATION_CONTROL",reason=" ")
    elif attack=="extra_field":last["files"][0]=dict(omitted,relation="INTEGRATION_CONTROL",candidate=item["candidate"])
    elif attack=="not_a_control":
        m["control_paths"]=[];last["files"][0]=dict(omitted,relation="INTEGRATION_CONTROL")
    elif attack=="tree_only_missing":m["tree_only_imports"].pop()
    elif attack=="tree_only_changed":imported["files"][0]["candidate"]={"sha256":"0"*64,"mode":"100644"}
    elif attack=="tree_only_false_equality":imported["files"][0]["relation"]="REVIEWED_CHANGE"
    elif attack=="tree_only_duplicate":imported["files"].append(copy.deepcopy(imported["files"][0]))
    elif attack=="tree_only_no_reason":imported["reason"]=""
    with pytest.raises(ValueError):
        gate._verify(root,m)


def test_v23_withheld_history_is_not_reachable():
    """Neither imported head, nor any commit that added a withheld response, is an ancestor of this source."""
    heads=[r["head"] for r in gate._json((gate.ROOT/gate.MANIFEST).read_bytes())["tree_only_imports"]]
    for sha in [*heads,"f17649caba19eb9ccdffc6346b2c7fc01af7d893","dbe31d72c39704d91421563bb46863ec836c84b3","87900a17fc051a34ecce72f0d4f6e72d7999597f"]:
        assert subprocess.run(["git","merge-base","--is-ancestor",sha,"HEAD"],cwd=gate.ROOT,capture_output=True).returncode!=0


def test_g2_source_policy_runs_the_gate_first_through_the_isolated_launcher():
    """Nothing but checkout and setup-python runs before the gate, and no other step calls it un-isolated."""
    text=(gate.ROOT/gate.SOURCE_POLICY_WORKFLOW).read_text()
    job=text.split("\n  source-policy:\n",1)[1].split("\n  core-full-gate:\n",1)[0]
    assert job.count(gate.ISOLATED_GATE_STEP)==1
    before=job[:job.index(gate.ISOLATED_GATE_STEP)]
    assert before.count("\n      - ")==2 and "actions/checkout@" in before and "actions/setup-python@" in before and "run:" not in before
    assert "python -m research.integration_v2.reconcile" not in text


def test_g2_launcher_runs_only_the_gate_sources(tmp_path):
    """The launcher on a stand-in gate: files planted where `python -m` would import them never run; the exit code passes through."""
    import sys
    pkg = tmp_path / "research" / "integration_v2"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("")
    (pkg / "reconcile.py").write_text("import json, sys\nprint(json.dumps(sys.argv[1:]))\nraise SystemExit(7)\n")
    marker = tmp_path / "MARKER"
    for planted in ("json.py", "research.py", "nt.py", "research/__init__.py"):
        (tmp_path / planted).write_text("open(%r, 'a').write(%r)\n" % (str(marker), planted))

    def launch(*flags):
        return subprocess.run([sys.executable, *flags, "-", str(tmp_path), "--require-committed"],
                              input=gate.ISOLATED_GATE_LAUNCHER, capture_output=True, text=True)

    def fresh():                      # a new, empty bytecode directory for each run, as mktemp -d gives in CI
        cache = tmp_path / ("cache%d" % len(list(tmp_path.glob("cache*"))))
        cache.mkdir()
        return "pycache_prefix=" + str(cache)
    run = launch("-I", "-B", "-X", fresh())
    assert run.returncode == 7 and json.loads(run.stdout) == ["--require-committed"] and not marker.exists()
    # not isolated; writing bytecode; an empty prefix (as when mktemp fails); no prefix
    for flags in (("-B", "-X", fresh()), ("-I", "-X", fresh()), ("-I", "-B", "-X", "pycache_prefix="), ("-I", "-B")):
        run = launch(*flags)
        assert run.returncode == 1 and "no new empty bytecode directory" in run.stderr and not marker.exists(), flags
    (pkg / "__init__.abi3.so").write_bytes(b"")
    run = launch("-I", "-B", "-X", fresh())
    assert run.returncode == 1 and "beside the gate's sources" in run.stderr and not marker.exists()

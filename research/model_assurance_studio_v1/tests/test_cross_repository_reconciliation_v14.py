import importlib.util,json,tempfile,unittest,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
spec=importlib.util.spec_from_file_location('source_reconciliation',ROOT/'scripts/check_reconciled_prs.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
REGISTRY=ROOT/module.REGISTRY
class ReconciledSourceTests(unittest.TestCase):
 def test_actual_original_core_heads_and_production_tree(self):
  value=module.check({'proof-carrying-science':ROOT},REGISTRY);self.assertTrue(value['passed']);self.assertFalse(value['pcs_authority'])
  core=value['checked'][0];self.assertEqual(set(core['imported_as_files_only']),{212,216})
  self.assertEqual(set(core['original_prs_retained'])|{212,216},module.EXPECTED['proof-carrying-science'])
  # The intake of 2026-11-05, with the original heads of 196 and 197, stays reachable through its successor.
  self.assertEqual(core['previous_intake_retained'],'0b521f39af99f5856b69dfcc25bc274ec9dc804a')
 def test_rehashed_or_missing_registry_is_not_self_authorizing(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'registry.json';data=json.loads(REGISTRY.read_text());data['repositories'][0]['open_prs'][0]['head']='0'*40;p.write_text(json.dumps(data))
   with self.assertRaisesRegex(ValueError,'reviewed digest'):module.check({'proof-carrying-science':ROOT},p)
  with self.assertRaisesRegex(ValueError,'reviewed digest'):module.check({'proof-carrying-science':ROOT},ROOT/'docs/reconciliation/OPEN_PRS.json')
 def test_empty_scope_cannot_be_reported_as_a_pass(self):
  for scope in ({},{'proof-carrying-science-site':ROOT},{'unknown':ROOT}):
   with self.assertRaises(ValueError):module.check(scope,REGISTRY)

 def test_no_production_or_formal_source_may_differ_from_protected_main(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp)
   def git(*args):return subprocess.check_output(['git','-C',str(root),*args],stderr=subprocess.DEVNULL).decode().strip()
   def commit():git('add','.');git('-c','user.name=PCS tests','-c','user.email=pcs-tests@example.invalid','commit','-qm','source fixture');return git('rev-parse','HEAD')
   git('init','-q');(root/'pcs').mkdir();(root/'formal').mkdir()
   receiver=root/'pcs/transport_trace_kernel_v1.py';receiver.write_text('receiver fixture\n')
   (root/'pcs/authority.py').write_text('protected source fixture\n');(root/'formal/example.lean').write_text('-- protected fixture\n')
   main=commit();(root/'research.txt').write_text('research may change\n');commit();module._core_source(root,main)
   for path in ('pcs/authority.py','pcs/transport_trace_kernel_v1.py','formal/example.lean'):
    old=(root/path).read_bytes();(root/path).write_bytes(old+b'\n')
    with self.assertRaisesRegex(AssertionError,'Working source differs'):module._core_source(root,main)
    commit()
    with self.assertRaisesRegex(AssertionError,'Production source changed'):module._core_source(root,main)
    (root/path).write_bytes(old);commit();module._core_source(root,main)
   (root/'pcs/added.py').write_text('added\n');commit()
   with self.assertRaisesRegex(AssertionError,'Production source changed'):module._core_source(root,main)
   (root/'pcs/added.py').unlink();receiver.chmod(0o755);commit()
   with self.assertRaisesRegex(AssertionError,'Production source changed'):module._core_source(root,main)
if __name__=='__main__':unittest.main()

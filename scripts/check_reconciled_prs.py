"""Check retained PR source history and exact selected bytes across PCS candidates.

Read-only source reconciliation; not an authorization, semantic equivalence or CI attestation.
"""
import argparse,json,subprocess,hashlib
from pathlib import Path

def git(root,*args):return subprocess.check_output(['git','-C',str(root),*args],stderr=subprocess.PIPE,text=True).strip()
REGISTRY='docs/reconciliation/OPEN_PRS_20261228.json'
REGISTRY_SHA256='3a5db962b888cfe12f381ef9d58d536f0b0657fefa0d332e4197c230db1f7c0c'

# Exact qualified source histories, retained independently of linear main history.
# A mutable branch/tag name is not trusted in place of its exact object ID. This intake is kept by the branch
# archive/source-intake-20261228: deleting or moving that branch makes this check fail. Each repository's copy of
# this file names its own intake only.
INTAKES={
 'proof-carrying-science':('a6b7461dd01592594f9050cd3d2477fa9f19ac67','refs/remotes/origin/archive/source-intake-20261228'),
}
# The intakes of 2026-11-05. Each is an ancestor of its successor, so every earlier original head stays retained.
PREVIOUS_INTAKES={
 'proof-carrying-science':('0b521f39af99f5856b69dfcc25bc274ec9dc804a','refs/tags/pcs-source-intake/core-open-prs-v1-20261105'),
 'proof-carrying-science-site':('d35e2b5e6b29e0a27dc0cb117986895fd58c1456','refs/tags/pcs-source-intake/site-open-prs-v1-20261105'),
}
EXPECTED={
 'proof-carrying-science':{199,200,201,202,203,204,205,207,208,209,210,211,212,216,217,218,219,220,221,226,229,230,231},
 'proof-carrying-science-site':{149,150,151,152,153,155,156,157,158,159,160,161},
}
FILES_ONLY={'proof-carrying-science':{212,216},'proof-carrying-science-site':set()}
COMMON_CONTROLS={'scripts/check_reconciled_prs.py','scripts/test_reconciled_prs.py'}
CONTROLS={
 'proof-carrying-science':COMMON_CONTROLS|{
  '.github/workflows/model-assurance-studio-research.yml',
  'research/integration_v2/reconcile.py','research/integration_v2/test_reconcile.py',
  'docs/integration/2026-12-28/RECONCILIATION_V23.json'},
 'proof-carrying-science-site':COMMON_CONTROLS|{
  '.github/workflows/open-pr-reconciliation.yml',
  'docs/reconciliation/RECONCILIATION_20261228.md'},
}

def _ancestor(root,earlier,later):
 return subprocess.run(['git','-C',str(root),'merge-base','--is-ancestor',earlier,later],capture_output=True).returncode==0

def _tree(root,ref):
 raw=subprocess.check_output(['git','-C',str(root),'ls-tree','-rz',ref])
 result={}
 for row in raw.split(b'\0'):
  if row:
   meta,path=row.split(b'\t',1);result[path.decode()]=tuple(meta.decode().split())
 return result

def _retained_sources(root,main,intake,ref,heads,controls):
 assert git(root,'rev-parse',ref+'^{commit}')==intake,'Retained source reference differs'
 for earlier,later in [(main,'HEAD'),(main,intake),*[(sha,intake) for sha in heads]]:
  subprocess.run(['git','-C',str(root),'merge-base','--is-ancestor',earlier,later],check=True,capture_output=True)
 before=_tree(root,intake);after=_tree(root,'HEAD')
 assert {p:v for p,v in before.items() if p not in controls}=={p:v for p,v in after.items() if p not in controls},'Qualified non-control source bytes, modes or census differ'
 for name in controls:
  assert name in after and after[name][:2]==('100644','blob'),'Tracked regular integration control required: '+name
  path=Path(root)/name
  assert path.is_file() and not path.is_symlink(),'Regular integration control required: '+name
 assert not git(root,'status','--porcelain','--untracked-files=all'),'Working source differs from committed snapshot'
 return {'qualified_source_commit':intake,'retention_reference':ref,
         'original_ancestry_preserved_at_intake':True,
         'selected_noncontrol_source_files_checked':len(set(before)-controls),
         'current_main_may_use_squash_history':True}

def _not_retained(root,intake,commits):
 """Commits that carry withheld material must not become reachable from the retained source."""
 for sha in commits:
  assert not _ancestor(root,sha,intake),'Withheld history is reachable from the retained source: '+sha

def _core_source(root,main):
 """The reconciliation of 2026-12-28 changes no production source: pcs/ and formal/ keep protected main bytes."""
 for folder in ['pcs','formal']:
  assert git(root,'rev-parse','HEAD:'+folder)==git(root,'rev-parse',main+':'+folder),'Production source changed: '+folder
  assert not git(root,'status','--porcelain','--untracked-files=all','--',folder),'Working source differs: '+folder

def check(roots,manifest):
 if not __debug__:raise RuntimeError("Do not disable source-check assertions")
 raw=Path(manifest).read_bytes()
 if hashlib.sha256(raw).hexdigest()!=REGISTRY_SHA256:raise ValueError("Original PR registry differs from reviewed digest")
 if not roots or not set(roots)<=set(INTAKES):raise ValueError("Name the repository that this copy of the check belongs to")
 data=json.loads(raw);assert data['format']=='pcs-open-pr-reconciliation-v2';result=[]
 assert {r['repository'].split('/')[-1] for r in data['repositories']}==set(EXPECTED)
 for entry in data['repositories']:
  name=entry['repository'].split('/')[-1];prs=entry['open_prs']
  assert {p['number'] for p in prs}==EXPECTED[name] and len(prs)==len(EXPECTED[name])
  assert {p['number'] for p in prs if p['handling']=='FILES_ONLY'}==FILES_ONLY[name]
  assert {p['handling'] for p in prs}<={'FILES_ONLY','RETAINED_HISTORY'}
  if name not in roots:continue
  root=Path(roots[name]);main=entry['protected']['main']
  heads=[p['head'] for p in prs if p['handling']=='RETAINED_HISTORY']
  excluded=[p['head'] for p in prs if p['handling']=='FILES_ONLY']+entry['never_retained']
  for sha in [main,*heads,*excluded]:
   assert len(sha)==40 and all(c in '0123456789abcdef' for c in sha)
  previous,previous_ref=PREVIOUS_INTAKES[name]
  assert git(root,'rev-parse',previous_ref+'^{commit}')==previous,'Previous retained source reference differs'
  intake,ref=INTAKES[name]
  lineage=_retained_sources(root,main,intake,ref,[previous,*heads],CONTROLS[name])
  _not_retained(root,intake,excluded)
  if name=='proof-carrying-science':_core_source(root,main)
  if name=='proof-carrying-science-site':
   # Reviewed page changes are part of this intake, so public/ is bound to the intake and not to the earlier main.
   assert git(root,'rev-parse','HEAD:public')==git(root,'rev-parse',intake+':public'),'Public deployment tree changed'
   assert not git(root,'status','--porcelain','--untracked-files=all','--','public'),'Public working source differs'
  result.append({'repository':entry['repository'],'candidate':git(root,'rev-parse','HEAD'),
                 'original_prs_retained':sorted(p['number'] for p in prs if p['handling']=='RETAINED_HISTORY'),
                 'imported_as_files_only':sorted(FILES_ONLY[name]),'previous_intake_retained':previous,**lineage})
 return {'passed':True,'checked':result,'pcs_authority':False,'scope':'Fixed retained source ancestry and exact selected-source/authority/formal/public identities compatible with protected linear main history; not semantics, immutable storage or deployment.'}
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--core');p.add_argument('--site');p.add_argument('--manifest',default=str(Path(__file__).resolve().parents[1]/REGISTRY));a=p.parse_args()
 roots={n:v for n,v in [('proof-carrying-science',a.core),('proof-carrying-science-site',a.site)] if v};print(json.dumps(check(roots,a.manifest),indent=2))

"""Optional evidence collection of successful domain actions during actual tests."""
import json
import os
from pathlib import Path
import pytest

seen={}
@pytest.fixture(autouse=True)
def collect_verified_actions(request,monkeypatch):
    if not os.environ.get('ATLAS_ACTION_AUDIT'):yield;return
    from atlas import operations
    core=operations._mutation
    def tracked(c,u,p,s,key,b):
        result=core(c,u,p,s,key,b)
        seen.setdefault(s+'/'+key,set()).add(request.node.nodeid)
        return result
    monkeypatch.setattr(operations,'_mutation',tracked)
    yield

def pytest_sessionfinish(session,exitstatus):
    target=os.environ.get('ATLAS_ACTION_AUDIT')
    if not target:return
    from atlas.op_catalog import CAT
    expected={s+'/'+a['id'] for s in CAT for a in CAT[s]}
    report={'test_run_exit':exitstatus,'verified':{k:sorted(v) for k,v in sorted(seen.items())},'unobserved_in_this_pytest_run':sorted(expected-set(seen))}
    Path(target).write_text(json.dumps(report,indent=2)+'\n')

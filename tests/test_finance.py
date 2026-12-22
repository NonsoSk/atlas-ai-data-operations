from pathlib import Path
import json
import pytest
from atlas.world import connect,init_db,seed
from atlas.op_seed import init_ops,seed_ops
from atlas.finance_tools import init_finance,finance
from atlas.metrics import dashboard
from atlas.op_common import ApiError
from atlas.insights import saved_views

def test_invoice_reversal_and_saved_view(tmp_path):
    c=connect(tmp_path/'finance.sqlite');init_db(c);seed(c,profile='tiny');init_ops(c);seed_ops(c);init_finance(c)
    users={r['role']:dict(r) for r in c.execute('select id,role from users')};tid=c.execute('select id from work_items where project_id=1 limit 1').fetchone()[0]
    def run(who,action,**kw):
        try:return finance(c,users[who],1,action,{'reason':'Synthetic invoice test.',**kw},'POST')
        except Exception:c.rollback();raise
    cost=lambda:next(m['value'] for m in dashboard(c,1)['metrics'] if m['key']=='cost')
    before=cost();rid=run('lead','request',amount_cents=1250,category='overtime',task_id=tid)['id']
    with pytest.raises(ApiError):run('lead','approve',id=rid)
    run('finance','approve',id=rid);assert cost()==pytest.approx(before+12.5)
    run('finance','reverse',id=rid);assert cost()==before
    c.execute("insert into ledger(project_id,task_id,user_id,kind,amount_cents,event_at,source_key) values(1,?,?,'revenue',3000,'2026-12-01T00:00:00Z','test-revenue')",(tid,users['lead']['id']));c.commit()
    iid=run('finance','invoice')['id']; pdf=finance(c,users['finance'],1,'invoice-pdf',{'id':iid},'GET');assert pdf.data.startswith(b'%PDF')
    with pytest.raises(ApiError):run('finance','invoice')
    run('finance','settle',id=iid)
    with pytest.raises(ApiError):run('finance','settle',id=iid)
    view=finance(c,users['finance'],1,'overview',{},'GET');assert view['invoiced_cents']==view['paid_cents']>=3000
    saved_views(c,users['lead'],1,'POST',{'name':'Harbor','filters':{'cohort':'Harbor'}})
    assert saved_views(c,users['lead'],1,'GET',{})['rows'][0]['filters']=={'cohort':'Harbor'}
    assert not saved_views(c,users['finance'],1,'GET',{})['rows']

def test_openapi_enumerates_every_workbench_and_protected_download():
    from atlas.contracts import specification
    paths=specification()['paths']
    needed=['/api/audio/{id}','/api/briefs/draft','/api/planning/assign-sprint','/api/snapshots','/api/dataset-workbench/commit','/api/incident-analysis/{id}','/api/research/replay','/api/research/rate_trace','/api/portfolio','/api/jobs/{id}/{name}']
    assert set(needed)<=set(paths)

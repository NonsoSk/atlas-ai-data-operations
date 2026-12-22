"""Regression cases derived from the independent source-grain audit."""
from contextlib import closing
from dataclasses import replace
import pytest
from atlas import runtime
from atlas.finance_tools import finance
from atlas.op_common import ApiError
from atlas.world import connect
from atlas.research.planning import Plan,simulate
from scripts.independent.finance_transactions import transactions,simulate_ref
from scripts.independent.workforce_calendar import check


@pytest.fixture
def namespace(monkeypatch,tmp_path):
    monkeypatch.setattr(runtime,'DATA',tmp_path)
    runtime.prepare('independent','tiny',42)
    return tmp_path/'independent'


def test_lifecycle_pricing_invoices_and_dated_postings(namespace):
    with closing(connect(namespace/'atlas.sqlite')) as c:
        r=transactions(c,namespace)
        assert r['first_pass']['after_client_rejection']==r['first_pass']['after_first_acceptance']
        assert r['hourly_or_piece']['expected_cents']==r['hourly_or_piece']['posted_cents']
        assert r['dissent']['before']==r['dissent']['after_dissent']==r['dissent']['after_no_rework_expert_accept']
        assert len(set(r['expense_retry']['same_request_ids']))==1
        assert r['expense_retry']['posted_delta_cents']==2731 and r['expense_retry']['restored_after_reversal']
        assert r['invoice']['line_total_cents']==r['invoice']['settled_cents']==r['invoice']['face_cents']
        assert r['invoice']['duplicate_settle_status']==409 and r['future_post']['observed_delta_cents']==0
        expert=c.execute("SELECT amount_cents FROM ledger WHERE source_key LIKE 'adjudication-%'").fetchone()
        qa=c.execute("SELECT amount_cents FROM ledger WHERE source_key LIKE 'audit-%'").fetchone()
        assert min(expert[0],qa[0])>0
        lead=dict(c.execute("SELECT id,role FROM users WHERE role='lead' ORDER BY id DESC LIMIT 1").fetchone())
        with pytest.raises(ApiError) as exc:
            finance(c,lead,1,'request',dict(id=5,reason='Different request body',request_id='finance-audit-same-network-request'),'POST')
        assert exc.value.status==409


def test_allocator_respects_first_open_shift(namespace):
    case=check(namespace/'atlas.sqlite')
    assert case['actual_status']==case['expected_status']==409


def test_no_variable_cost_preserves_physical_capacity():
    plan=replace(Plan(),hourly_cents=0,reviewer_cents=0,piece_rate_cents=0,fixed_cents=0,penalty_cents_per_day=0)
    case=simulate(plan,42,1500)
    independent=simulate_ref(plan,42,1500)
    assert case['projected_attempts']==independent['projected_attempts']>0
    assert case['expected_accepted']==independent['expected_accepted']>0
    assert case['forecast_cost_cents']==0


def test_persisted_workbook_native_receipt():
    import json
    from hashlib import sha256
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    result=json.loads((root/'evidence/independent/finance/post/workbook.json').read_text())
    assert sha256((root/result['source']).read_bytes()).hexdigest()==result['sha256']
    assert len(result['variants'])==51
    for case in result['variants']:
        assert not case['differences'] and not any(case['errors'].values()) and case['checks']==sum(map(len,result['formulas'].values()))


def test_resolved_event_remains_in_closed_period_after_appeal():
    from scripts.independent.appeal_clock import measure
    assert measure()['matches']


def test_future_receipt_reversal_and_hourly_ties(namespace):
    from atlas.labor import charge
    from atlas.op_common import clock
    with closing(connect(namespace/'atlas.sqlite')) as c:
        user=dict(c.execute("SELECT u.id,u.role FROM users u JOIN world_workers w ON w.user_id=u.id WHERE u.role='contributor' AND w.agreement='hourly' LIMIT 1").fetchone())
        lead=dict(c.execute("SELECT id,role FROM users WHERE role='lead' LIMIT 1").fetchone())
        approver=dict(c.execute("SELECT id,role FROM users WHERE role='finance' LIMIT 1").fetchone())
        attempt=c.execute('SELECT a.id,a.task_id FROM attempts a JOIN work_items w ON w.id=a.task_id WHERE w.project_id=1 LIMIT 1').fetchone()
        t=attempt['task_id'];now=clock(c)
        c.execute('INSERT OR REPLACE INTO world_rates VALUES(?,?,?)',(user['id'],now,2001))
        charge(c,1,t,attempt['id'],user,'tie-example-A',30)
        c.execute('UPDATE world_rates SET cents=2003 WHERE user_id=? AND effective_at=?',(user['id'],now))
        charge(c,1,t,attempt['id'],user,'tie-example-B',30)
        assert dict(c.execute("SELECT source_key,amount_cents FROM ledger WHERE source_key LIKE 'tie-example-%'"))=={'tie-example-A':1000,'tie-example-B':1002}
        c.commit()
        def run(actor,act,**b):return finance(c,actor,1,act,{'reason':'Economic clock audit',**b},'POST')['id']
        def overview():return finance(c,lead,1,'overview',{},'GET')
        base=overview();r=run(lead,'request',task_id=t,amount_cents=1234,category='software')
        run(approver,'approve',id=r)
        ledger_id=c.execute('SELECT ledger_id FROM finance_requests WHERE id=?',(r,)).fetchone()[0]
        c.execute("INSERT INTO finance_reversals VALUES(?,?,?,'2030-01-01T00:00:00Z')",(ledger_id,approver['id'],'Programmed future reversal'))
        c.execute("INSERT INTO ledger(project_id,task_id,kind,amount_cents,event_at,source_key) VALUES(1,?,'revenue',8192,'2030-01-01T00:00:00Z','future-earned-audit')",(t,))
        c.commit()
        assert overview()['cost_cents']==base['cost_cents']+1234
        assert overview()['earned_cents']==base['earned_cents']
        invoice=run(approver,'invoice')
        assert not c.execute("SELECT 1 FROM finance_invoice_lines i JOIN ledger l ON i.ledger_id=l.id WHERE i.invoice_id=? AND l.source_key='future-earned-audit'",(invoice,)).fetchone()
        c.execute("INSERT INTO finance_receipts SELECT id,?,amount_cents,'2030-01-01T00:00:00Z','Dated receipt' FROM finance_invoices WHERE id=?",(approver['id'],invoice))
        assert overview()['paid_cents']==base['paid_cents']


def test_client_acceptance_counts_each_decided_release_version(namespace):
    from scripts.independent.client_acceptance import exercise
    with closing(connect(namespace/'atlas.sqlite')) as c:
        result=exercise(c,runtime.credentials(namespace))
        stages=result['stages']
        assert all(stage['match'] for stage in stages)
        assert stages[2]['actual']['outstanding_delivery']==(2,None)
        assert stages[3]['actual']=={'client_acceptance':(1,2),'outstanding_delivery':(0,None),
                                    'client_resubmissions':(1,None),'client_reversals':(1,None)}
        assert stages[4]['actual']=={'client_acceptance':(2,3),'outstanding_delivery':(0,None),
                                    'client_resubmissions':(2,None),'client_reversals':(2,None)}
        assert c.execute("SELECT count(*) FROM ledger WHERE kind='revenue' AND task_id=?",(result['task_id'],)).fetchone()[0]==1

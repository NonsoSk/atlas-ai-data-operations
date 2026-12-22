"""Reconcile the browser-created pilot by inspecting the persisted post-restart namespace."""
from pathlib import Path
import json
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from atlas.world import connect
from atlas.runtime import BANNER
from atlas.reporting import generate


def reconcile(db_path,task_id,release_id):
    c=connect(db_path);rid=release_id;tid=task_id
    try:
        project=c.execute('SELECT project_id FROM work_items WHERE id=?',(tid,)).fetchone()[0]
        before=connect(Path(db_path).parent/'baseline.sqlite')
        try:
            def totals(conn):
                return dict(conn.execute('SELECT kind,sum(amount_cents) FROM ledger WHERE project_id=? GROUP BY kind',(project,)))
            src=totals(before);after=totals(c)
        finally:before.close()
        attempts=[dict(r) for r in c.execute('SELECT id,attempt_no,status,answer,tool,evidence,active_minutes FROM attempts WHERE task_id=? ORDER BY attempt_no',(tid,))]
        reviews=[dict(r) for r in c.execute('SELECT r.id,r.attempt_id,u.name reviewer,r.decision,r.rationale,r.evidence FROM reviews r JOIN attempts a ON a.id=r.attempt_id JOIN users u ON u.id=r.reviewer_id WHERE a.task_id=? ORDER BY r.id',(tid,))]
        ledger=[dict(r) for r in c.execute('SELECT id,kind,amount_cents,source_key,event_at FROM ledger WHERE task_id=? ORDER BY id',(tid,))]
        items=[dict(r) for r in c.execute('SELECT task_id,attempt_id,correct,auditor_id,client_decision,feedback FROM op_items WHERE release_id=?',(rid,))]
        report=generate(c,ROOT/'reports/corrected-pilot',project)
        spent=sum(r['amount_cents'] for r in ledger if r['kind']=='cost');earned=sum(r['amount_cents'] for r in ledger if r['kind']=='revenue')
        assert spent==after.get('cost',0)-src.get('cost',0) and earned==after.get('revenue',0)-src.get('revenue',0)
        assert len(attempts)==2 and len(reviews)==2 and len(items)==1 and items[0]['attempt_id']==attempts[-1]['id'] and items[0]['correct']==1 and items[0]['client_decision']=='accepted'
        assert sum(r['kind']=='revenue' for r in ledger)==1
        totals_dict={'project_id':project,'task_id':tid,'release_id':rid,'attempts':attempts,'reviews':reviews,'release_items':items,'ledger':ledger,'baseline_ledger_cents':src,'after_ledger_cents':after,'incremental_cost_cents':spent,'incremental_revenue_cents':earned,'contribution_cents':earned-spent}
        (ROOT/'evidence/browser/financial-impact.json').write_text(json.dumps({'label':BANNER,'report_run_id':report['run_id'],'passed':True,**totals_dict},indent=2)+'\n')
        (ROOT/'reports/corrected-pilot/post-incident-review.md').write_text(f"""# Corrected invoice pilot

{BANNER}

Task {tid} produced two submission attempts. The first reported {attempts[0]['answer']} cents. The reviewer returned it after finding the negative B4 credit in the cited worksheet. The second attempt reported {attempts[1]['answer']} cents. Its subsequent independent review and audit cleared the one-item, predeclared pilot census.

Release {rid} includes attempt {attempts[-1]['id']}. The client accepted it once. The operating ledger recorded USD {spent/100:,.2f} in attributable incremental cost and USD {earned/100:,.2f} in incremental simulated revenue. This yields USD {(earned-spent)/100:,.2f} incremental contribution for the pilot. The source-level entries agree with the change in total project ledger balances between the untouched baseline and the post-restart copy.

The broader Juniper hold remains governed by its own batch evidence. This pilot belongs to a separately eligible cohort. [Trace, reviews and ledger entries](../../evidence/browser/financial-impact.json) · [Matched executive report](executive-report.pdf) · [Client update](client-update.md)
""")
    finally:c.close()

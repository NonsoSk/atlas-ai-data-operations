"""Check normal release gates for an unchanged historical client return in a disposable copy."""
import argparse
import json
import re
import sqlite3
import sys
import tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from scripts.independent.data_integrity import read_only,save_fresh

def probe(source):
    from atlas.releases import freeze,audit_item,release_gates
    with tempfile.TemporaryDirectory(prefix='atlas-return-assessment-') as tmp:
        working=sqlite3.connect(Path(tmp)/'ops.sqlite')
        working.row_factory=sqlite3.Row
        original=read_only(source)
        original.backup(working);original.close()
        working.execute("PRAGMA foreign_keys=ON")
        from atlas.op_seed import init_ops
        init_ops(working)
        lead=dict(working.execute("SELECT * FROM users WHERE role='lead' ORDER BY id LIMIT 1").fetchone())
        qa=dict(working.execute("SELECT * FROM users WHERE role='qa' ORDER BY id LIMIT 1").fetchone())
        candidates=working.execute("""SELECT d.task_id,d.attempt_id,d.decided_at,a.answer,a.evidence,a.attempt_no FROM world_deliveries d JOIN work_items w ON w.id=d.task_id
          JOIN attempts a ON a.id=d.attempt_id JOIN projects p ON p.id=w.project_id WHERE d.client_decision='returned' AND w.project_id=1
          AND p.domain_id=w.domain_id AND w.cohort!='Juniper' AND w.status='accepted' AND a.tool='spreadsheet' AND trim(a.evidence)!=''
          AND NOT EXISTS(SELECT 1 FROM attempts later WHERE later.task_id=w.id AND later.attempt_no>a.attempt_no)
          AND NOT EXISTS(SELECT 1 FROM op_items i WHERE i.task_id=w.id) ORDER BY d.task_id""")
        seed=json.loads(working.execute("SELECT value FROM world_meta WHERE key='generator_config'").fetchone()[0])['seed']
        for row in candidates:
            case=int(re.search(r'#case=(\d+)',row['evidence'])[1])
            true_cents=1000+(case*8731+seed*19)%280000
            if row['answer'].endswith(f'{true_cents/100:.2f} USD'):break
        else:raise ValueError("No independently correct historic return found for pilot verification.")
        rid=freeze(working,lead,1,dict(name="Independent client return check",scope="pilot",task_ids=[row['task_id']],reason="Assess unchanged returned work."))['id']
        before=release_gates(working,1,rid)
        audit_item(working,qa,1,dict(record_id=rid,task_id=row['task_id'],outcome='correct',reason='Recalculated both synthetic invoice amounts.'))
        after=release_gates(working,1,rid)
        evidence={**dict(row),"source":str(source),"independently_recomputed_invoice_cents":true_cents,
          "client_decision":"returned","unchanged":True,"first_failed_criteria":[x['criterion'] for x in before['checks'] if not x['passed']],
          "publish_ready_after_fresh_audit":after['passed'],"remaining_criteria":[x['criterion'] for x in after['checks'] if not x['passed']],
          "actually_published":False}
        working.close()
    return evidence

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument("source");ap.add_argument("output");a=ap.parse_args()
    result=probe(a.source);save_fresh(a.output,result);print(json.dumps(result,indent=2))

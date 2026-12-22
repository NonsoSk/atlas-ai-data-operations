"""Publish one audited fixture in a disposable namespace for separate consumer validation."""
import argparse
import json
import sqlite3
import sys
import tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from scripts.independent.data_integrity import read_only
from atlas.releases import freeze,audit_item,publish
from atlas.op_seed import init_ops

def make(source,output):
    with tempfile.TemporaryDirectory() as tmp:
        c=sqlite3.connect(Path(tmp)/'work.sqlite');c.row_factory=sqlite3.Row
        original=read_only(source);original.backup(c);original.close()
        init_ops(c)
        workers={role:dict(c.execute("SELECT * FROM users WHERE role=? ORDER BY id LIMIT 1",(role,)).fetchone()) for role in ('lead','qa')}
        r=c.execute("""SELECT w.id FROM work_items w JOIN projects p ON p.id=w.project_id JOIN attempts a ON a.task_id=w.id
            WHERE w.project_id=1 AND w.domain_id=p.domain_id AND w.status='accepted' AND a.status='accepted' AND w.cohort!='Juniper'
            AND a.tool='spreadsheet' AND trim(a.evidence)!='' AND NOT EXISTS(SELECT 1 FROM op_items i WHERE i.task_id=w.id)
            AND NOT EXISTS(SELECT 1 FROM world_deliveries d WHERE d.attempt_id=a.id AND d.client_decision='returned') ORDER BY w.id LIMIT 1""").fetchone()
        release=freeze(c,workers['lead'],1,dict(name='Independent source verification',scope='pilot',task_ids=[r[0]],reason='Check frozen inputs and package export.'))['id']
        frozen=json.loads(c.execute('SELECT record_json FROM op_items WHERE release_id=?',(release,)).fetchone()[0])
        cents=sum(json.loads(frozen['source_payload_json'])['cells'].values())
        if not frozen['answer'].endswith(f'{cents/100:.2f} USD'):raise ValueError('The invoice answer is unsupported.')
        audit_item(c,workers['qa'],1,dict(record_id=release,task_id=r[0],outcome='correct',reason='Recomputed both frozen invoice line items.'))
        publish(c,workers['lead'],1,dict(record_id=release,reason='Independent pilot audit and contractual gates passed.'))
        with Path(output).open('xb') as out:out.write(c.execute('SELECT package FROM op_releases WHERE id=?',(release,)).fetchone()[0])
        c.close()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('output');a=p.parse_args();make(a.source,a.output)

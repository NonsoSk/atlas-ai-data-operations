"""Reprice every signed v3 ledger line from effective agreements and work evidence."""
import argparse
import hashlib
from collections import Counter,defaultdict
from datetime import date
from decimal import Decimal,ROUND_HALF_EVEN
import json
from pathlib import Path
import sqlite3

ROOT=Path(__file__).resolve().parents[2]

def check(db):
    c=sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)
    c.row_factory=sqlite3.Row
    rates=defaultdict(list)
    for uid,start,cents in c.execute('SELECT user_id,effective_at,cents FROM world_rates ORDER BY effective_at DESC'):
        rates[uid].append((start,cents))
    cutoff=date.fromisoformat(c.execute("SELECT value FROM world_meta WHERE key='report_cutoff'").fetchone()[0][:10])
    contracts={p:(value,target) for p,value,target in c.execute('SELECT id,contract_cents,target FROM projects')}
    cnt=Counter();obs=Counter();ref=Counter();wrong=Counter();examples={}
    ids=hashlib.sha256();traces={};projects=defaultdict(Counter)
    schedule={(a,u):seconds for a,u,seconds in c.execute("SELECT attempt_id,worker_id,duration_seconds FROM world_schedule WHERE event_kind='review'")}
    sql="""SELECT l.id,l.source_key,l.amount_cents,l.kind,l.project_id,l.user_id,l.event_at,l.task_id,l.attempt_id,a.active_minutes,
       v.agreement,w.difficulty,d.decided_at,d.client_decision,d.delivered_at
       FROM ledger l JOIN attempts a ON a.id=l.attempt_id JOIN work_items w ON w.id=l.task_id
       LEFT JOIN world_workers v ON v.user_id=l.user_id
       LEFT JOIN world_deliveries d ON d.attempt_id=a.id ORDER BY l.id"""
    for row in c.execute(sql):
        k=row['source_key'].split(':')[0];posted=row['amount_cents'];p=row['project_id']
        if k=='attempt':
            rate=next(amount for start,amount in rates[row['user_id']] if start<=row['event_at'])
            days=(cutoff-date.fromisoformat(row['event_at'][:10])).days
            premium=Decimal('1.2') if 15<=days<=35 else Decimal(1)
            expected=(Decimal(rate)*premium*Decimal(str(row['active_minutes']))/60 if row['agreement']=='hourly' else Decimal(rate)*premium)
        elif k=='review':
            rate=next(amount for start,amount in rates[row['user_id']] if start<=row['event_at'])
            seconds=schedule[row['attempt_id'],row['user_id']]
            assert seconds==(4+row['difficulty'])*60
            expected=Decimal(rate)*seconds/3600
        elif k=='delivery':
            assert row['client_decision']=='accepted' and row['decided_at']==row['event_at']
            expected=Decimal(contracts[p][0])/contracts[p][1]
        else:raise AssertionError(k)
        amount=int(expected.quantize(Decimal(1),rounding=ROUND_HALF_EVEN))
        ids.update(f"{row['id']}|{p}|{row['task_id']}|{row['attempt_id']}|{row['source_key']}|{row['event_at']}|{posted}\n".encode())
        projects[p][k]+=posted
        category=('handling_'+row['agreement']) if k=='attempt' else k
        traces.setdefault(category,dict(ledger_id=row['id'],task_id=row['task_id'],attempt_id=row['attempt_id'],project_id=p,worker_id=row['user_id'],source_key=row['source_key'],event_at=row['event_at'],amount_cents=posted,repriced_cents=amount))
        obs[k]+=posted;ref[k]+=amount;cnt[k]+=1
        if amount!=posted:
            wrong[k]+=1
            if len(examples.get(k,[]))<10:examples.setdefault(k,[]).append(dict(id=row['id'],source=row['source_key'],expected=amount,posted=posted,exact=str(expected)))
    all_rows=c.execute('SELECT count(*) FROM ledger').fetchone()[0]
    assert sum(cnt.values())==all_rows
    signature=json.loads(c.execute('SELECT payload FROM world_manifest').fetchone()[0])['content_sha256']
    c.close()
    return dict(source_signature=signature,ledger_id_and_event_sha256=ids.hexdigest(),cited_entries=traces,project_posted_cents=projects,rounding='Exactly represented decimal, nearest cent ties to even; signed production originally used binary floats.',rows=cnt,posted_cents=obs,expected_cents=ref,disagreeing_lines=wrong,examples=examples)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--db',type=Path,default=ROOT/'data/full/atlas.sqlite');ap.add_argument('--output',type=Path,default=ROOT/'evidence/independent/finance/post/ledger-census.json');args=ap.parse_args()
    result=check(args.db);args.output.write_text(json.dumps(result,indent=2)+'\n');print(result['rows'],result['disagreeing_lines'])

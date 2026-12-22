"""Full relational equality at declared primary-key grain, plus an offline anomaly census."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import platform
import sqlite3
import struct
import time
from data_integrity import read_only,save_fresh


def encode(row):
    body=json.dumps(tuple(row),ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
    return struct.pack('>I',len(body))+body


def normalized(db_a,db_b,table):
    def layout(db):
        return list(db.execute(f'PRAGMA table_info("{table}")'))
    a=layout(db_a);b=layout(db_b)
    if [tuple(r) for r in a]!=[tuple(r) for r in b]:raise ValueError(f'Schema mismatch in {table}')
    keys=[r['name'] for r in sorted((r for r in a if r['pk']),key=lambda r:r['pk'])]
    if not keys:raise ValueError('Missing declared primary key: '+table)
    columns=[r['name'] for r in a if not (table=='world_migrations' and r['name']=='applied_at')]
    quote=lambda n:'"'+n.replace('"','""')+'"'
    stmt='SELECT '+','.join(map(quote,columns))+' FROM '+quote(table)+' ORDER BY '+','.join(map(quote,keys))
    d1,d2=hashlib.sha256(),hashlib.sha256();n1=n2=unequal=0
    for x,y in itertools.zip_longest(db_a.execute(stmt),db_b.execute(stmt)):
        l=tuple(x) if x is not None else None
        r=tuple(y) if y is not None else None
        unequal+=l!=r
        if l is not None:
            blob=encode(l);d1.update(blob);n1+=1
        if r is not None:
            d2.update(blob if l==r else encode(r));n2+=1
    return {'left_rows':n1,'right_rows':n2,'different_rows_in_key_order':unequal,'left_normalized_sha256':d1.hexdigest(),'right_normalized_sha256':d2.hexdigest(),
            'primary_key':keys}


def inventory(db):
    return [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]


def check(original,rebuilt,expected_count=1000000):
    t=time.perf_counter()
    out={'source':str(original),'regenerated':str(rebuilt),'encoding':'Ordered primary-key rows, each encoded as length-prefixed UTF-8 JSON array; equality compares unencoded typed values too. Only host migration applied_at is excluded.',
         'sqlite':sqlite3.sqlite_version,'host':platform.platform(),'tables':{}}
    for prefix,suffix in [('operational',''),('protected','.evaluation.sqlite')]:
        l=read_only(str(original)+suffix);r=read_only(str(rebuilt)+suffix)
        if inventory(l)!=inventory(r):raise ValueError('Table inventory differs')
        for name in inventory(l):
            out['tables'][prefix+'.'+name]=normalized(l,r,name)
        l.close();r.close()
    for label,p in [('original',original),('regenerated',rebuilt)]:
        op=read_only(p);hidden=read_only(str(p)+'.evaluation.sqlite')
        tp=tn=fp=fn=n=0
        for record,gold in itertools.zip_longest(op.execute('SELECT id,evidence FROM attempts ORDER BY id'),hidden.execute('SELECT attempt_id,defective FROM truth ORDER BY attempt_id')):
            if record is None or gold is None or record[0]!=gold[0]:raise ValueError('Attempt/evaluation IDs differ')
            flag=not record[1].strip();target=bool(gold[1]);n+=1
            tp+=flag and target;tn+=(not flag) and (not target);fp+=flag and not target;fn+=(not flag) and target
        out[label+'_anomaly_census']={'attempts':n,'true_positive':tp,'true_negative':tn,'false_positive':fp,'false_negative':fn}
        op.close();hidden.close()
    out['passed']=all(t['different_rows_in_key_order']==0 for t in out['tables'].values()) and out['original_anomaly_census']==out['regenerated_anomaly_census'] and out['regenerated_anomaly_census']['attempts']==expected_count
    out['elapsed_seconds']=round(time.perf_counter()-t,3)
    return out


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('original',type=Path);ap.add_argument('rebuilt',type=Path);ap.add_argument('receipt',type=Path);ap.add_argument('--attempts',type=int,default=1000000);a=ap.parse_args()
    result=check(a.original,a.rebuilt,a.attempts);save_fresh(a.receipt,result);print('Compared',len(result['tables']),'tables. Passed:',result['passed']);raise SystemExit(int(not result['passed']))

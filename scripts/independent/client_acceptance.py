"""Repeat the same task across separately published, client-decided release items."""
import argparse,json,sqlite3,sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from atlas import runtime
from atlas.operations import dispatch
from atlas.world import connect
from atlas.metrics import dashboard
from atlas.extended_metrics import extended_metrics

def observed(c,filters):
    ms=dashboard(c,1,filters)['metrics']+extended_metrics(c,1,filters)['metrics']
    return {m['key']:(m['numerator'],m['denominator']) for m in ms if m['key'] in ('client_acceptance','outstanding_delivery','client_resubmissions','client_reversals')}

def independent(c,task_id):
    # Query source objects individually. One published frozen record is one opportunity.
    tally={'accepted':0,'decided':0,'outstanding':0,'resubmissions':0,'reversals':0};records=[]
    cutoff=c.execute("SELECT value FROM world_meta WHERE key='demo_clock'").fetchone()[0]
    old=c.execute("SELECT attempt_id,delivered_at,client_decision,decided_at FROM world_deliveries WHERE task_id=? AND delivered_at<=?",(task_id,cutoff)).fetchall()
    for aid,at,decision,when in old:
        records.append(dict(source='historical',id=task_id,attempt_id=aid,at=at,decision=decision if when and when<=cutoff else None,withdrawn=False))
    for row in c.execute("""SELECT i.id,i.release_id,i.attempt_id,r.published_at,r.status,i.client_decision
            FROM op_items i JOIN op_releases r ON r.id=i.release_id WHERE i.task_id=? AND r.published_at<=?""",(task_id,cutoff)):
        ws=[x[0] for x in c.execute("SELECT created_at FROM op_withdrawals WHERE release_id=?",(row['release_id'],))]
        dv=[x[0] for x in c.execute("SELECT event_at FROM op_events WHERE resource='client' AND resource_id=? AND action=? AND CAST(json_extract(after_json,'$.task_id') AS INTEGER)=?",(row['release_id'],row['client_decision'],task_id))]
        records.append(dict(source='release',id=row['id'],release_id=row['release_id'],attempt_id=row['attempt_id'],at=row['published_at'],decision=row['client_decision'] if not dv or min(dv)<=cutoff else None,withdrawn=row['status']=='withdrawn' and (not ws or min(ws)<=cutoff)))
    records.sort(key=lambda r:(r['at'],r['source']=='release',r['id']))
    latest=None
    for n,row in enumerate(records):
        d=row['decision']
        if d:
            accepted=d=='accepted';tally['decided']+=1;tally['accepted']+=int(accepted)
            tally['reversals']+=int(latest is not None and latest!=accepted);latest=accepted
        elif not row['withdrawn']:tally['outstanding']+=1
        tally['resubmissions']+=int(n>0)
    return {'client_acceptance':(tally['accepted'],tally['decided']),'outstanding_delivery':(tally['outstanding'],None),'client_resubmissions':(tally['resubmissions'],None),'client_reversals':(tally['reversals'],None)},records

def exercise(c,password):
    tokens={}
    def act(role,module,action,**body):
        if role not in tokens:tokens[role]=dispatch(c,'POST','/login',{},dict(login=role,password=password))['token']
        return dispatch(c,'POST',f'/modules/{module}/actions/{action}',{},body,tokens[role])
    domain=c.execute('SELECT domain_id FROM projects WHERE id=1').fetchone()[0]
    task=act('lead','tasks','create',title='Two independently decided release items',domain_id=domain,due_at='2026-12-20')['id']
    # An isolated creation cohort exposes exactly this task with normal role-scoped dashboard filters.
    c.execute("UPDATE work_items SET cohort='Acceptance grain audit' WHERE id=?",(task,));c.commit()
    filters={'cohort':'Acceptance grain audit'}
    def version():return c.execute('SELECT version FROM work_items WHERE id=?',(task,)).fetchone()[0]
    def submit(note):
        aid=act('contributor','tasks','submit',record_id=task,version=version(),answer='19550',evidence=note,tool='spreadsheet',active_minutes=30)['attempt_id']
        act('reviewer','review','vote',record_id=aid,decision='accept',reason='Verified against signed amounts.',evidence=note)
        return aid
    def release(parent=None):
        args=dict(name='Independent item-grain delivery',task_ids=[task],reason='Check each delivery decision.')
        if parent:args['parent_id']=parent
        rid=act('lead','datasets','freeze',**args)['id']
        act('qa','datasets','audit',record_id=rid,task_id=task,outcome='correct',reason='Signed values verified.')
        act('lead','datasets','publish',record_id=rid,reason='Pass signed release gates.')
        return rid
    def read(name):
        want,records=independent(c,task);actual=observed(c,filters)
        return dict(stage=name,records=records,expected=want,actual=actual,match=want==actual)
    act('contributor','tasks','claim',record_id=task,version=version())
    old=submit('B2:B4 signed contents.')
    first=release()
    act('client','client','feedback',record_id=first,task_id=task,decision='rejected',reason='Please expand the underlying source explanation.')
    a=read('First rejected published item')
    submit('B2:B4; the credit is a negative signed line and is subtracted from the invoices.')
    second=release(first)
    b=read('Correction published, feedback outstanding')
    # Back-compatible imported delivery still awaiting feedback, with a newer live delivery also open.
    c.execute("INSERT INTO world_deliveries VALUES(?,?,?,?,?)",(task,old,'2026-11-29T08:00:00Z',None,None));c.commit()
    multiple_open=read('Two outstanding delivered items for one task')
    c.execute('DELETE FROM world_deliveries WHERE task_id=?',(task,));c.commit()
    act('client','client','feedback',record_id=second,task_id=task,decision='accepted',reason='Corrected explanation and signed values accepted.')
    d=read('Same task now has two decided items')
    # Compact input from older namespaces coexists with newly published item IDs.
    c.execute("INSERT INTO world_deliveries VALUES(?,?,?, ?,?)",(task,old,'2026-11-29T08:00:00Z','accepted','2026-11-30T12:00:00Z'));c.commit()
    e=read('Legacy delivery plus two decided release items')
    return dict(label='Synthetic data • Portfolio simulation',task_id=task,stages=[a,b,multiple_open,d,e],releases=[first,second])

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);o=ap.parse_args().output
    with TemporaryDirectory(prefix='atlas-item-grain-') as temp:
        previous=runtime.DATA
        try:
            runtime.DATA=Path(temp);folder=runtime.prepare('item-grain','tiny',42)
            with closing(connect(folder/'atlas.sqlite')) as c:r=exercise(c,runtime.credentials(folder))
        finally:runtime.DATA=previous
    o.parent.mkdir(parents=True,exist_ok=True);o.write_text(json.dumps(r,indent=2)+'\n');print([(x['stage'],x['match'],x['actual']['client_acceptance'],x['expected']['client_acceptance']) for x in r['stages']])
if __name__=='__main__':main()

"""Exercise allocation against an isolated new worker with a known availability window."""
from pathlib import Path
from contextlib import closing
from tempfile import TemporaryDirectory
import argparse,sqlite3,json,sys
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from atlas.operations import dispatch,ApiError
from atlas.runtime import credentials
from atlas.world import connect

def check(source=ROOT/'data/demo/atlas.sqlite'):
    with TemporaryDirectory(prefix='atlas-workforce-time-') as td, closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True)) as base, closing(connect(Path(td)/'copy.sqlite')) as c:
        base.backup(c)
        token=dispatch(c,'POST','/login',{},dict(login='operations',password=credentials(source.parent)))['token']
        def create(workspace,action,**k):return dispatch(c,'POST',f'/modules/{workspace}/actions/{action}',{},k,token)
        enrollment=create('workforce','intake',name='Isolated calendar case',domain_id=3,language='model-test',reason='Known capacity')['id']
        for ver,stage in enumerate(('trial','qualified','training','active'),1):
            create('workforce','qualify',record_id=enrollment,version=ver,stage=stage,reason='Controlled eligibility',weekly_hours=20,hourly_rate_cents=2400)
        uid=c.execute('select worker_id from op_enrollment_workers where enrollment_id=?',(enrollment,)).fetchone()[0]
        worker=dict(c.execute('select * from world_workers where user_id=?',(uid,)).fetchone())
        now=c.execute("select value from world_meta where key='demo_clock'").fetchone()[0]; due=now[:10]+'T02:00:00Z'
        t=create('tasks','create',title='Deadline before first scheduled shift',domain_id=3,due_at=due)['id']
        try:
            selected=create('workforce','allocate',task_id=t,version=1,language='model-test',max_cost_cents=3000);status=200
        except ApiError as e:status=e.status;selected=str(e)
        return dict(worker=worker,clock=now,deadline=due,first_possible_opening=now[:10]+'T09:00:00Z',expected_status=409,actual_status=status,returned=selected)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=ROOT/'evidence/independent/finance/post/workforce.json');a=ap.parse_args();r=check();a.output.write_text(json.dumps(r,indent=2)+'\n');print(r)

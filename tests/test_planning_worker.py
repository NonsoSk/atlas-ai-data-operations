import json
from pathlib import Path
import pytest
from atlas import jobs
from atlas.planning import init_plans,workspace
from atlas.world import connect,init_db,seed
from atlas.op_seed import init_ops,seed_ops
from atlas.op_common import ApiError

@pytest.fixture
def db(tmp_path):
    p=tmp_path/'atlas.sqlite';c=connect(p);init_db(c);seed(c,profile='tiny');init_ops(c);seed_ops(c);init_plans(c);jobs.init_jobs(c);c.commit();yield c,p;c.close()
def test_sprint_risk_and_dependency_views(db):
    c,_=db;u=dict(c.execute("SELECT * FROM users WHERE role='lead' LIMIT 1").fetchone())
    def perform(kind,b={}):return workspace(c,u,1,kind,b,'POST')
    board=workspace(c,u,1,'board',{},'GET');assert board['states'] and board['milestones']
    tid=board['states'][0]['examples'][0]['id'];sid=perform('sprint',{'name':'Control sprint','owner_id':u['id'],'goal':'Clear reviewed tasks','start_at':'2026-12-01','end_at':'2026-12-05'})['id']
    perform('assign-sprint',{'sprint_id':sid,'task_id':tid,'reason':'Acceptance window'});assert workspace(c,u,1,'board',{},'GET')['sprints'][-1]['items']==1
    b={'title':'Review queue','owner_id':u['id'],'due_at':'2026-12-04','probability':.7,'impact':5,'trigger_text':'Queue exceeds one shift','mitigation':'Assign extra reviewer'}
    rid=perform('risk',b)['id'];perform('update-risk',{**b,'id':rid,'version':1,'status':'mitigating'});assert any(r['id']==rid and r['severity']=='high' and r['version']==2 for r in workspace(c,u,1,'risks',{},'GET')['rows'])
    with pytest.raises(ApiError):perform('update-risk',{**b,'id':rid,'version':1,'status':'closed'})

def test_worker_import_recovery_and_cancel(db):
    c,p=db;uid=c.execute("select min(id) from users where role='lead'").fetchone()[0];pr=1
    from atlas.workflows import task_action
    task_action(c,dict(c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone()),pr,{'csv':'title,domain_id,due_at\nVerified deferred import,1,2026-12-07'},'preview');c.commit()
    j=jobs.enqueue(c,pr,uid,'import','bulk-test',{'csv':'title,domain_id,due_at\nVerified deferred import,1,2026-12-07'})
    assert jobs.work_once(p)
    state=c.execute('SELECT status,result,detail FROM app_jobs WHERE id=?',(j['id'],)).fetchone()
    assert state[0]=='complete',state[2]
    tid=json.loads(state[1])['ids'][0];assert c.execute('SELECT title FROM work_items WHERE id=?',(tid,)).fetchone()[0]=='Verified deferred import'
    j2=jobs.enqueue(c,pr,uid,'audit','invalid-release',{'release_id':9999999})
    assert jobs.work_once(p); assert c.execute('SELECT status FROM app_jobs WHERE id=?',(j2['id'],)).fetchone()[0]=='failed'
    assert jobs.retry(c,j2['id'],uid);assert jobs.cancel(c,j2['id'],uid);assert not jobs.work_once(p)

def test_all_project_totals_and_immutable_dashboard_snapshot(db):
    from atlas.insights import portfolio
    from atlas.snapshots import init_snapshots,snapshot
    c,_=db;u=dict(c.execute("SELECT id,role FROM users WHERE role='lead' LIMIT 1").fetchone())
    ids=[r[0] for r in c.execute('SELECT id FROM projects')];result=portfolio(c,ids,{})
    assert result['totals']['revenue_cents']==c.execute("SELECT sum(amount_cents) FROM ledger WHERE kind='revenue'").fetchone()[0]
    init_snapshots(c);sid=snapshot(c,u,1,'POST',{'name':'December baseline','filters':{}})['id'];frozen=snapshot(c,u,1,'GET',{'id':sid});c.execute("UPDATE world_meta SET value='2027-01-01T00:00:00Z' WHERE key='demo_clock'");c.commit()
    assert snapshot(c,u,1,'GET',{'id':sid})['checksum']==frozen['checksum']
    with pytest.raises(ApiError):snapshot(c,u,2,'GET',{'id':sid})

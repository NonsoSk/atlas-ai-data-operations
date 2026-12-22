"""Client-editable brief revisions and testable work packages."""
import json
from .op_common import role,txt,integer,need,event,clock,record,assigned_user

FIELDS={'use_case':'Downstream behavior','consumer':'Dataset consumers','input_examples':'Input examples','diversity':'Diversity requirements','required_schema':'Required fields','instructions':'Contributor instructions','shortcuts':'Exclusions and prohibited shortcuts','edge_cases':'Edge cases','missing_evidence':'Missing evidence policy','service_levels':'Service levels','budget':'Approved budget','billing':'Billing rule','acceptance_tests':'Acceptance tests','contacts':'Client contacts'}

def init_briefs(c):
    c.execute('''CREATE TABLE IF NOT EXISTS brief_packages(id INTEGER PRIMARY KEY,project_id INTEGER NOT NULL REFERENCES projects,brief_id INTEGER NOT NULL REFERENCES op_briefs,requirement TEXT NOT NULL,owner_id INTEGER NOT NULL REFERENCES users,criterion TEXT NOT NULL,test TEXT NOT NULL,created_at TEXT NOT NULL,UNIQUE(brief_id,requirement))''')
    for p in c.execute("SELECT p.id,(SELECT min(id) FROM users WHERE role='lead') lead FROM projects p"):
        r=c.execute("SELECT * FROM op_briefs WHERE project_id=? AND revision=2",(p['id'],)).fetchone()
        if not r:continue
        content=json.loads(r['content'])
        for key in FIELDS:
            test={'budget':'Reconcile project contract_cents with the signed budget.','acceptance_tests':'Run release_gates against the frozen ID.','required_schema':'Inspect accepted attempt fields for its pinned schema.','diversity':'Compare frozen item counts against domain quotas.','missing_evidence':'Attempt publication with a missing reference.','billing':'Replay acceptance against the unique billing source key.'}.get(key,'Inspect an applicable source example against this signed requirement and record a review decision.')
            c.execute('INSERT OR IGNORE INTO brief_packages(project_id,brief_id,requirement,owner_id,criterion,test,created_at) VALUES(?,?,?,?,?,?,?)',(p['id'],r['id'],key,p['lead'],str(content.get(key,'Unspecified in this revision')),test,r['created_at']))
    c.commit()

def briefs(c,u,p,action,body,method):
    role(u,'client','lead','operations','admin')
    if action=='overview' and method=='GET':
        rows=[dict(r) for r in c.execute('SELECT id,revision,status,content,created_at FROM op_briefs WHERE project_id=? ORDER BY revision DESC',(p,))]
        for r in rows:r['content']=json.loads(r['content'])
        packages=[dict(r) for r in c.execute('SELECT b.id,b.brief_id,b.requirement,b.criterion,b.test,u.name owner FROM brief_packages b JOIN users u ON u.id=b.owner_id WHERE b.project_id=? ORDER BY b.id',(p,))]
        return {'fields':FIELDS,'revisions':rows,'packages':packages}
    need(method=='POST','POST required.',405);c.execute('BEGIN IMMEDIATE')
    active=c.execute("SELECT * FROM op_briefs WHERE project_id=? AND status='approved' ORDER BY revision DESC LIMIT 1",(p,)).fetchone()
    if action=='draft':
        need(integer(body,'base_revision')==active['revision'],'The approved base revision changed.',409);need(not c.execute("SELECT 1 FROM op_briefs WHERE project_id=? AND status='draft'",(p,)).fetchone(),'An outstanding draft must be decided first.',409)
        current=json.loads(active['content']);prev=current.copy();current.update({k:txt(body,k,1,2000) for k in FIELDS});need(current!=prev,'Change at least one requirement.')
        rid=c.execute("INSERT INTO op_briefs(project_id,revision,status,content,created_at) VALUES(?,?,'draft',?,?)",(p,active['revision']+1,json.dumps(current,sort_keys=True),clock(c))).lastrowid
        for k in FIELDS:
            old=c.execute('SELECT * FROM brief_packages WHERE brief_id=? AND requirement=?',(active['id'],k)).fetchone()
            if old:c.execute('INSERT INTO brief_packages(project_id,brief_id,requirement,owner_id,criterion,test,created_at) VALUES(?,?,?,?,?,?,?)',(p,rid,k,old['owner_id'],current[k],old['test'],clock(c)))
        reason=txt(body,'reason')
    elif action=='approve':
        role(u,'client');rid=integer(body,'id');r=record(c,'op_briefs',rid,p);need(r['status']=='draft' and r['revision']==active['revision']+1,'Stale brief approval.',409);reason=txt(body,'reason')
        c.execute("UPDATE op_briefs SET status='superseded' WHERE id=?",(active['id'],));c.execute("UPDATE op_briefs SET status='approved',approved_by=? WHERE id=?",(u['id'],rid))
    elif action=='package':
        role(u,'lead','operations','admin');rid=integer(body,'id');pkg=record(c,'brief_packages',rid,p);b=record(c,'op_briefs',pkg['brief_id'],p);need(b['status']=='draft','Edit the package of an open draft.',409)
        owner=integer(body,'owner_id');assigned_user(c,p,owner);reason=txt(body,'criterion');c.execute('UPDATE brief_packages SET owner_id=?,criterion=?,test=? WHERE id=?',(owner,reason,txt(body,'test'),rid))
    else:raise ValueError('Unknown brief operation')
    event(c,p,u,action,'briefs',rid,reason);c.commit();return {'id':rid,'message':'Brief decision recorded.'}

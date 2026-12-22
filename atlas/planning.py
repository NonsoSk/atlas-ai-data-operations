"""Sprint, dependency and risk views from the same project and work item identities."""
from .op_common import clock,date_value,integer,txt,need,event,assigned_user,record,role,shift
from .runtime import ROOT

def init_plans(c):
    c.executescript((ROOT/'migrations/040_planning.sql').read_text())
    for r in c.execute('SELECT p.id,p.name,(SELECT min(user_id) FROM op_members m JOIN users u ON u.id=m.user_id WHERE u.role=\'lead\' AND m.project_id=p.id) lead_id FROM projects p'):
        if not r['lead_id']:continue
        now=clock(c)
        c.execute('INSERT OR IGNORE INTO plan_sprints(project_id,name,owner_id,start_at,end_at,goal) VALUES(?,?,?,?,?,?)',(r['id'],'Independent audit pilot',r['lead_id'],now,shift(now,days=7),'Close source-evidence rework and freeze an eligible pilot.'))
        if not c.execute('SELECT 1 FROM plan_risks WHERE project_id=?',(r['id'],)).fetchone():
            c.execute('INSERT INTO plan_risks(project_id,title,probability,impact,trigger_text,mitigation,owner_id,due_at,status) VALUES(?,?,?,?,?,?,?,?,?)',(r['id'],'Reviewer capacity at handoff',.45,4,'Open review work exceeds the next staffed shift.','Compare queue age with availability, then assign independent reviewers.',r['lead_id'],shift(now,days=3),'open'))
    c.commit()

def workspace(c,u,p,kind,b,method):
    role(u,'admin','lead','operations','qa','executive','finance');now=clock(c)
    if method=='GET' and kind=='board':
        states=[dict(x) for x in c.execute("SELECT status,count(*) n FROM work_items WHERE project_id=? GROUP BY status ORDER BY n DESC",(p,))]
        for row in states:row['examples']=[dict(x) for x in c.execute('SELECT id,title,due_at,cohort FROM work_items WHERE project_id=? AND status=? ORDER BY due_at,id LIMIT 4',(p,row['status']))]
        sprints=[dict(x) for x in c.execute('SELECT s.id,s.name,s.start_at,s.end_at,s.goal,u.name owner,count(i.task_id) items FROM plan_sprints s JOIN users u ON u.id=s.owner_id LEFT JOIN plan_sprint_items i ON i.sprint_id=s.id WHERE s.project_id=? GROUP BY s.id ORDER BY s.start_at',(p,))]
        milestones=[dict(x) for x in c.execute("SELECT m.id,m.title,m.due_at,m.status,m.raci,d.title dependency,d.due_at dependency_due,CASE WHEN m.status='complete' THEN 'complete' WHEN d.status!='complete' AND (d.due_at>m.due_at OR d.due_at<?) THEN 'blocked' WHEN m.due_at<? THEN 'late' ELSE 'on track' END forecast FROM op_milestones m LEFT JOIN op_milestones d ON d.id=m.dependency_id WHERE m.project_id=? ORDER BY m.due_at",(now,now,p))]
        return {'states':states,'sprints':sprints,'milestones':milestones}
    if method=='GET' and kind=='risks':
        return {'rows':[dict(x) for x in c.execute("SELECT r.*,u.name owner,CASE WHEN probability*impact>=2.5 THEN 'high' WHEN probability*impact>=1 THEN 'moderate' ELSE 'low' END severity FROM plan_risks r JOIN users u ON u.id=r.owner_id WHERE project_id=? ORDER BY probability*impact DESC,id",(p,))]}
    need(method=='POST','Use POST for a planning change.',405);role(u,'admin','lead','operations','qa')
    c.execute('BEGIN IMMEDIATE')
    if kind=='sprint':
        owner=integer(b,'owner_id');assigned_user(c,p,owner);start=date_value(b,'start_at');finish=date_value(b,'end_at');need(start<=finish,'Sprint end precedes its start.')
        rid=c.execute('INSERT INTO plan_sprints(project_id,name,owner_id,start_at,end_at,goal) VALUES(?,?,?,?,?,?)',(p,txt(b,'name',2,120),owner,start,finish,txt(b,'goal'))).lastrowid;reason=b['goal']
    elif kind=='assign-sprint':
        sid=integer(b,'sprint_id');rid=integer(b,'task_id');record(c,'plan_sprints',sid,p);record(c,'work_items',rid,p);reason=txt(b,'reason')
        c.execute('INSERT INTO plan_sprint_items VALUES(?,?,?,?) ON CONFLICT(task_id) DO UPDATE SET sprint_id=excluded.sprint_id,assigned_by=excluded.assigned_by,assigned_at=excluded.assigned_at',(rid,sid,u['id'],now))
    elif kind in ('risk','update-risk'):
        owner=integer(b,'owner_id');assigned_user(c,p,owner);pro=float(b.get('probability',-1));need(0<=pro<=1,'Probability must be between zero and one.');impact=integer(b,'impact',1,5)
        values=(txt(b,'title'),pro,impact,txt(b,'trigger_text'),txt(b,'mitigation'),owner,date_value(b,'due_at'));reason=b['mitigation']
        if kind=='risk': rid=c.execute("INSERT INTO plan_risks(title,probability,impact,trigger_text,mitigation,owner_id,due_at,project_id,status) VALUES(?,?,?,?,?,?,?,?,'open')",(*values,p)).lastrowid
        else:
            rid=integer(b,'id');ver=integer(b,'version');status=txt(b,'status');need(status in ('open','mitigating','closed'),'Unknown status.');n=c.execute('UPDATE plan_risks SET title=?,probability=?,impact=?,trigger_text=?,mitigation=?,owner_id=?,due_at=?,status=?,version=version+1 WHERE project_id=? AND id=? AND version=?',(*values,status,p,rid,ver)).rowcount;need(n,'Risk was updated or is outside the current scope.',409)
    else:raise ValueError('Unknown planning operation')
    event(c,p,u,kind,'planning',rid,reason);c.commit();return {'id':rid,'message':'Planning decision saved.'}

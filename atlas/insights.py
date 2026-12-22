"""Portfolio series from event-time records. Aggregate reviews and ledger independently."""
from datetime import date, timedelta
from calendar import monthrange

def overview(c, project, cutoff, months=6, filters=None):
    from .metrics import scope
    end=date.fromisoformat(cutoff[:10])
    if months not in (3,6,12): raise ValueError('Choose 3, 6 or 12 months')
    base,vals=scope(filters or {}); bindings=[project,*vals]
    head='WITH scoped AS ('+base+') '
    end_month=end.replace(day=1); periods=[]
    for _ in range(months*2):
        periods.insert(0,end_month.isoformat()[:7]); end_month=(end_month-timedelta(days=1)).replace(day=1)
    begin=periods[0]+'-01'; stop=(end+timedelta(days=1)).isoformat()
    gross=dict(c.execute(head+'SELECT substr(a.submitted_at,1,7),count(*) FROM attempts a JOIN scoped w ON w.id=a.task_id WHERE a.submitted_at>=? AND a.submitted_at<? GROUP BY 1',bindings+[begin,stop]))
    accepted=production_period(c,project,begin,stop,filters)
    pr=c.execute('SELECT target,start_at,due_at FROM projects WHERE id=?',(project,)).fetchone()
    start,finish=[date.fromisoformat(v[:10]) for v in pr[1:]]
    workdays=[start+timedelta(days=i) for i in range((finish-start).days+1) if (start+timedelta(days=i)).weekday()<5]
    # Cumulative rounding keeps the sum of planned daily allocations equal to the target.
    target={}
    for i,day in enumerate(workdays):
        if day<=end:
            key=day.isoformat()[:7]; target[key]=target.get(key,0)+round((i+1)*pr[0]/len(workdays))-round(i*pr[0]/len(workdays))
    rows=[{'month':p,'attempts':gross.get(p,0),'accepted':accepted.get(p,0),'project_plan':target.get(p,0)} for p in periods[months:]]
    prior=sum(accepted.get(p,0) for p in periods[:months]);current=sum(r['accepted'] for r in rows)
    statuses=[dict(r) for r in c.execute(head+'SELECT w.status AS label,count(*) AS count FROM scoped w WHERE w.created_at<? GROUP BY w.status ORDER BY 2 DESC',bindings+[stop])]
    return {'series':rows,'statuses':statuses,'cutoff':end.isoformat(),'total':sum(r['count'] for r in statuses),'accepted_current':current,'accepted_prior':prior,'previous_period':periods[:months],'status_note':'Current work state for tasks created by cutoff','accepted_definition':'First resolved accepted attempt per distinct task','plan_definition':'Whole-project target allocated uniformly across contract weekdays.'}


def saved_views(c,user,project,method,payload):
    import json
    from .op_common import need,txt,event
    allowed={'domain','cohort','language','version','risk','start','end','client'}
    if method=='GET':
        return {'rows':[{'id':r[0],'name':r[1],'filters':json.loads(r[2])} for r in c.execute('SELECT id,name,filters FROM op_saved_views WHERE project_id=? AND user_id=? ORDER BY name',(project,user['id']))]}
    name=txt(payload,'name',1,70);filters=payload.get('filters')
    need(isinstance(filters,dict) and set(filters)<=allowed and all(isinstance(v,str) and len(v)<=100 for v in filters.values()),'Invalid dashboard filters.')
    c.execute('INSERT INTO op_saved_views(project_id,user_id,name,filters) VALUES(?,?,?,?) ON CONFLICT(user_id,project_id,name) DO UPDATE SET filters=excluded.filters',(project,user['id'],name,json.dumps(filters,sort_keys=True)))
    event(c,project,user,'save-view','dashboard',None,name);c.commit();return {'message':'View saved'}


def first_acceptances(c):
    """SQL over a caller-provided scoped task set. Keep authorized events across later appeals."""
    has_experts=c.execute("SELECT 1 FROM sqlite_master WHERE name='op_adjudications'").fetchone()
    expert_events="""
        UNION ALL SELECT a.task_id,j.created_at FROM op_adjudications j JOIN attempts a ON a.id=j.attempt_id
        JOIN scoped w ON w.id=a.task_id WHERE j.decision='accept'""" if has_experts else ""
    exclude=" AND a.id NOT IN (SELECT attempt_id FROM op_adjudications WHERE attempt_id IS NOT NULL)" if has_experts else ""
    return f"""SELECT task_id,min(resolved) resolved FROM (
        SELECT a.task_id,max(r.created_at) resolved FROM attempts a JOIN scoped w ON w.id=a.task_id
        JOIN reviews r ON r.attempt_id=a.id AND r.decision IN ('accept','return')
        WHERE a.status='accepted'{exclude} GROUP BY a.id,a.task_id HAVING min(r.decision='accept')=1
        {expert_events}) GROUP BY task_id"""


def production_period(c,project,begin,stop,filters=None,period="month"):
    """Group the first authorized acceptance of each task by its effective date."""
    from .metrics import scope
    base,vals=scope(filters or {});width={"month":7,"day":10}[period]
    sql=f"""WITH scoped AS ({base}), firsts AS ({first_acceptances(c)})
        SELECT substr(resolved,1,{width}),count(*) FROM firsts WHERE resolved>=? AND resolved<? GROUP BY 1"""
    return dict(c.execute(sql,[project,*vals,begin,stop]))


def portfolio(c,authorized,filters):
    """Aggregate at native grains across an explicit authorized project set."""
    from .metrics import dashboard
    rows=[];sums={'accepted':0,'target':0,'yield_correct':0,'yield_decided':0,'revenue_cents':0,'cost_cents':0,'contract_cents':0,'audit_correct':0,'audited':0,'rework_tasks':0}
    for pid in sorted(authorized):
        pr=c.execute('SELECT p.*,cl.name client FROM projects p JOIN clients cl ON cl.id=p.client_id WHERE p.id=?',(pid,)).fetchone()
        if filters.get('client') and str(pr['client_id'])!=str(filters['client']):continue
        d=dashboard(c,pid,filters);m={x['key']:x for x in d['metrics']}
        a=m['throughput'];y=m['first_pass_yield'];audit=m['audit_accuracy']
        values=dict(accepted=a['numerator'],target=a['denominator'],yield_correct=y['numerator'],yield_decided=y['denominator'],revenue_cents=m['recognized_revenue']['numerator'],cost_cents=m['cost']['numerator'],contract_cents=m['contract_value']['numerator'],audit_correct=audit['numerator'],audited=audit['denominator'],rework_tasks=m['rework_rate']['numerator'])
        for k,v in values.items():sums[k]+=v or 0
        rows.append({'id':pid,'name':pr['name'],'client':pr['client'],'due_at':pr['due_at'],'open_incidents':len(d['alerts']),**values})
    return {'projects':rows,'totals':sums,'projects_in_scope':len(rows),'basis':'Yields use summed task-level numerators and denominators. Financial amounts use ledger cents. Targets are whole-project commitments.'}

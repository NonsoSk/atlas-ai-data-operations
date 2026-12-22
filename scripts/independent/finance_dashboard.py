"""Independent read-only source-grain reconciliation. Application functions produce only the observed side."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
import argparse
import hashlib
import json
import math
import sqlite3
import statistics
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from atlas.metrics import dashboard
from atlas.extended_metrics import extended_metrics
from atlas.insights import overview,portfolio
from atlas.finance_tools import finance

def rows(c,sql,args=()):
    return [dict(r) for r in c.execute(sql,args)]

def pct(n,d,m=1):
    return round(n*m/d,2) if d else None

def quantile(values,p):
    v=sorted(values);x=(len(v)-1)*p; i=int(x)
    return round(v[i]+(v[min(i+1,len(v)-1)]-v[i])*(x-i),2)

class Population:
    def __init__(self,c,p):
        self.project=p
        self.head=rows(c,'select * from projects where id=?',(p,))[0]
        self.clock=c.execute("select value from world_meta where key='demo_clock'").fetchone()[0]
        self.users={r['id']:r for r in rows(c,'select id,language,cohort,role from users')}
        self.tasks=rows(c,'select id,domain_id,cohort,guideline_version,status,title,created_at,due_at,difficulty,owner_id from work_items where project_id=?',(p,))
        self.attempts=rows(c,'select a.* from attempts a where a.task_id in (select id from work_items where project_id=?)',(p,))
        attempt_tasks={a['id']:a['task_id'] for a in self.attempts}
        self.reviews=rows(c,'select r.* from reviews r join attempts a on a.id=r.attempt_id join work_items w on a.task_id=w.id where w.project_id=? order by r.created_at,r.id',(p,))
        self.ratings=defaultdict(list)
        for r in self.reviews:self.ratings[r['attempt_id']].append(r)
        self.experts=defaultdict(list)
        for item in rows(c,'select j.* from op_adjudications j join op_disputes d on d.id=j.dispute_id where d.project_id=? order by j.created_at,j.id',(p,)): self.experts[item['attempt_id']].append(item)
        self.cash=rows(c,'select l.kind,l.task_id,l.amount_cents,l.event_at,l.id from ledger l where project_id=?',(p,))
        self.reversals={r['ledger_id']:r['event_at'] for r in rows(c,'select r.ledger_id,r.event_at from finance_reversals r join ledger l on l.id=r.ledger_id where l.project_id=?',(p,))}
        self.deliveries=rows(c,'select d.* from world_deliveries d join work_items w on w.id=d.task_id where w.project_id=?',(p,))
        self.items=rows(c,'select i.id,i.task_id,i.attempt_id,i.correct,i.selected,i.client_decision,i.feedback,i.audited_at,r.published_at,r.status release_status,r.id release_id from op_items i join op_releases r on r.id=i.release_id where r.project_id=?',(p,))
        self.feedback_times=defaultdict(list)
        for e in rows(c,"select resource_id,after_json,action,event_at from op_events where project_id=? and resource='client' and action in ('accepted','rejected')",(p,)):
            tid=json.loads(e['after_json']).get('task_id')
            self.feedback_times[e['resource_id'],tid,e['action']].append(e['event_at'])
        self.withdrawals={r['release_id']:r['since'] for r in rows(c,"select v.release_id,min(v.created_at) since from op_withdrawals v join op_releases r on r.id=v.release_id where r.project_id=? group by v.release_id",(p,))}

        self.disputes=rows(c,'select * from op_disputes where project_id=?',(p,))
        self.qual=rows(c,'select * from op_qualifications where project_id=?',(p,))
        self.gold=rows(c,'select * from op_assessments where project_id=?',(p,))
        self.staff={r['user_id']:r for r in rows(c,'select * from world_workers')}
        self.cal=rows(c,'select day,weekday,holiday from world_calendar')
        self.quotas=dict(c.execute('select domain_id,target from op_quotas where project_id=?',(p,)))
        self.findings=defaultdict(set)
        for r in rows(c,"select severity,attempt_id from op_findings where project_id=? and status in ('open','appealed')",(p,)):
            self.findings[attempt_tasks[r['attempt_id']]].add(r['severity'])
        self.incidents=rows(c,'select id,batch,status from op_incidents where project_id=?',(p,))

    def calculate(self,f):
        day=self.clock[:10];tasks={}
        for w in self.tasks:
            if f.get('start','')>w['created_at'][:10] or f.get('end','9999')<w['created_at'][:10]:continue
            if any(str(f[k])!=str(v) for k,v in [('client',self.head['client_id']),('domain',w['domain_id']),('version',w['guideline_version']),
                    ('cohort',w['cohort']),('language',self.users.get(w['owner_id'],{}).get('language'))] if k in f):continue
            if f.get('risk') and f['risk'] not in self.findings[w['id']]:continue
            tasks[w['id']]=w
        aids={a['id']:a for a in self.attempts if a['task_id'] in tasks and a['submitted_at']<=self.clock}
        bytask=defaultdict(list); gained={}; outcomes=defaultdict(list); votes_by_task=defaultdict(list); earliest={}
        for a in sorted(aids.values(),key=lambda x:x['attempt_no']):
            t=a['task_id'];bytask[t].append(a)
            vs=[r for r in self.ratings[a['id']] if r['decision']!='abstain' and r['created_at']<=self.clock]
            exp=[j for j in self.experts[a['id']] if j['created_at']<=self.clock]
            votes_by_task[t].extend(vs)
            # An expert or a returned/accepted attempt is a resolved decision; dissent on an open dispute is a vote.
            if exp:
                outcomes[t].append(exp[0]['decision'])
                acc=[r['created_at'] for r in exp if r['decision']=='accept']
                if acc:gained[t]=min([*acc,*([gained[t]] if t in gained else [])])
            elif vs and a['status'] in ('accepted','rework','rejected'):
                real='accept' if a['status']=='accepted' else 'return'
                outcomes[t].append(real)
                if real=='accept' and t not in gained:gained[t]=max(r['created_at'] for r in vs if r['decision']=='accept')
            if vs:earliest[a['id']]=vs[0]['decision']
        values={};nu={}
        def count(k,n):values[k]=n;nu[k]=[n,None]
        def ratio(k,n,d,m=1):values[k]=pct(n,d,m);nu[k]=[n,d]
        decided={t for t,v in votes_by_task.items() if v}; accepted=sum(w['status']=='accepted' for w in tasks.values())
        values['throughput']=accepted;nu['throughput']=[accepted,self.head['target']]
        ratio('first_pass_yield',sum(bool(outcomes[t]) and outcomes[t][0]=='accept' and bytask[t][0]['attempt_no']==1 and bytask[t][0]['status']=='accepted' for t in decided),len(decided),100)
        ratio('rework_rate',sum('return' in o for o in outcomes.values()),len(decided),100)
        count('gross_submissions',len(aids))
        durations=[a['active_minutes'] for a in aids.values() if a['active_minutes']>=0]
        ratio('handling_time',round(sum(durations),2),len(durations))
        money=Counter()
        for l in self.cash:
            if (f and l['task_id'] not in tasks) or l['event_at']>self.clock:continue
            money[l['kind']]+=l['amount_cents']
            if l['id'] in self.reversals and self.reversals[l['id']]<=self.clock:money[l['kind']]-=l['amount_cents']
        rev,cost=money['revenue'],money['cost']
        ratio('recognized_revenue',rev,100);ratio('cost',cost,100);ratio('margin',rev-cost,rev,100)
        ratio('cost_per_accepted',cost/100,accepted);ratio('contract_value',self.head['contract_cents'],100)
        items=[i for i in self.items if i['task_id'] in tasks]
        audit=[i for i in items if i['selected'] and i['correct'] is not None and i['audited_at']<=self.clock]
        ratio('audit_accuracy',sum(i['correct'] for i in audit),len(audit),100)
        ratio('audit_defect_rate',sum(1-i['correct'] for i in audit),len(audit),100)
        deliveries=defaultdict(list)
        for record in self.deliveries:
            if record['task_id'] in tasks and record['delivered_at']<=self.clock:
                decision=record['client_decision'] if (record['decided_at'] or '9999')<=self.clock else None
                deliveries[record['task_id']].append((record['delivered_at'],0,decision,False))
        published=[i for i in items if i['published_at'] and i['published_at']<=self.clock]
        for i in published:
            decision=i['client_decision']
            times=self.feedback_times[i['release_id'],i['task_id'],decision]
            if times and min(times)>self.clock:decision=None
            withdrawn=i['release_status']=='withdrawn' and self.withdrawals.get(i['release_id'],i['published_at'])<=self.clock
            deliveries[i['task_id']].append((i['published_at'],i['id'],decision,withdrawn))
        accepted_items=decided_items=outs=resubs=reversals=0
        for sequence in deliveries.values():
            sequence.sort()
            outcomes_at_client=[decision=='accepted' for _,_,decision,_ in sequence if decision is not None]
            accepted_items+=sum(outcomes_at_client);decided_items+=len(outcomes_at_client)
            outs+=sum(decision is None and not withdrawn for _,_,decision,withdrawn in sequence);resubs+=len(sequence)-1
            reversals+=sum(a!=b for a,b in zip(outcomes_at_client,outcomes_at_client[1:]))
        ratio('client_acceptance',accepted_items,decided_items,100)
        count('pending',sum(w['status']=='submitted' and t in bytask and not votes_by_task[t] for t,w in tasks.items()))
        outstanding=[w['created_at'][:10] for w in tasks.values() if w['status'] in ['submitted','claimed','open','held','disputed','rework']]
        count('backlog_age',(date.fromisoformat(day)-date.fromisoformat(min(outstanding))).days if outstanding else None)
        for k,n in [('repeat_corrections',sum(max(0,o.count('return')-1) for o in outcomes.values())),('outstanding_delivery',outs),('client_resubmissions',resubs),('client_reversals',reversals)]:count(k,n)
        escaped=[i for i in published if i['client_decision'] and (i['feedback'] or '').strip()]
        words=('defect','incorrect','discrepanc','wrong','mismatch','missing evidence','missing source','invalid','arithmetic','misclassif')
        ratio('escaped_defects',sum(i['client_decision']=='rejected' and any(x in i['feedback'].lower() for x in words) for i in escaped),len(escaped),100)
        ds=[d for d in self.disputes if d['attempt_id'] in aids and d['attempt_id'] in earliest and d['status']=='adjudicated' and d['expert_id'] and d['decision'] in ['accept','return']]
        ratio('overturn_rate',sum(earliest[d['attempt_id']]!=d['decision'] for d in ds),len(ds),100)
        due=[w for w in tasks.values() if w['due_at']<=self.clock and w['status']!='cancelled']
        ratio('sla_compliance',sum(gained.get(w['id'],'9999')<=w['due_at'] for w in due),len(due),100)
        keys=[tuple(s.strip().lower() for s in (tasks[a['task_id']]['title'],a['tool'],a['answer'],a['evidence'])) for a in aids.values() if a['answer'].strip() and a['evidence'].strip()]
        ratio('duplicate_rate',len(keys)-len(set(keys)),len(keys),100)
        covered=Counter(w['domain_id'] for w in tasks.values() if w['status']=='accepted')
        quota={d:n for d,n in self.quotas.items() if not f.get('domain') or str(d)==str(f['domain'])}
        ratio('coverage',sum(min(n,covered[d]) for d,n in quota.items()),sum(quota.values()),100)
        date_end=min(date.fromisoformat(day),date.fromisoformat(f.get('end',day))+timedelta(days=1));date_start=max(date.fromisoformat(f.get('start','2000-01-01')),date_end-timedelta(days=28))
        available=0;used=0;minutes=Counter()
        for a in aids.values():
            if str(date_start)<=a['submitted_at']<str(date_end):minutes[a['contributor_id']]+=a['active_minutes']
        for uid,n in minutes.items():
            staff=self.staff[uid];days=[d for d in self.cal if str(date_start)<=d['day']<str(date_end) and d['weekday']<5 and not d['holiday'] and d['weekday']!=staff['weekly_absence_day'] and staff['start_at'][:10]<=d['day']<(staff['end_at'] or '9999')[:10]]
            if days:used+=n;available+=len(days)*(staff['hours_week']/5)*60
        ratio('utilization',used,available,100)
        def match(r,when):
            if f.get('version') or f.get('risk') or not when or when>self.clock:return False
            if not f.get('start','')<=when[:10]<=f.get('end','9999'):return False
            return all(str(v)==str(f[k]) for k,v in [('domain',r['domain_id']),('client',self.head['client_id']),('language',self.users[r['worker_id']]['language']),('cohort',self.users[r['worker_id']]['cohort'])] if k in f)
        gold=[r for r in self.gold if r['status']=='scored' and match(r,r['scored_at'])]
        ratio('gold_accuracy',sum(r['correct'] for r in gold),len(gold),100)
        qdays=[]
        from datetime import datetime
        for q in self.qual:
            starts=[r['created_at'] for r in self.gold if (r['domain_id'],r['worker_id'])==(q['domain_id'],q['worker_id'])]
            if starts and q['status']=='qualified' and match(q,q['decision_at']) and q['decision_at']>=min(starts):qdays.append((datetime.fromisoformat(q['decision_at'])-datetime.fromisoformat(min(starts))).total_seconds()/86400)
        ratio('time_to_proficiency',sum(qdays),len(qdays))
        return values,nu,tasks,aids,gained

def run(c,p,f):
    ref,counts,tasks,attempts,gain=p.calculate(f)
    main=dashboard(c,p.project,f); ext=extended_metrics(c,p.project,f)
    actual={x['key']:x for x in [*main['metrics'],*ext['metrics']]}
    assert set(ref)==set(actual) and len(ref)==27
    result={}
    for k,x in actual.items():
        expected=counts[k]; pair=[x['numerator'],x['denominator']]
        def near(a,b):return math.isclose(a,b,rel_tol=1e-9,abs_tol=1e-4) if isinstance(a,(int,float)) and isinstance(b,(int,float)) else a==b
        result[k]=dict(expected=ref[k],actual=x['value'],expected_components=expected,actual_components=pair,match=near(ref[k],x['value']) and all(near(a,b) for a,b in zip(expected,pair)))
    aht={r['difficulty']:r for r in ext['handling_by_difficulty']}
    mins=defaultdict(list)
    for a in attempts.values():mins[tasks[a['task_id']]['difficulty']].append(a['active_minutes'])
    assert set(mins)==set(aht)
    handling={i:{'median':quantile(v,.5),'p90':quantile(v,.9),'n':len(v),'match':(quantile(v,.5),quantile(v,.9),len(v))==(aht[i]['median_minutes'],aht[i]['p90_minutes'],aht[i]['completed_attempts'])} for i,v in mins.items()}
    trend=[]
    for cutoff,n in [('2026-11-30',3),('2026-10-07',6),('2026-10-31',12)]:
        r=overview(c,p.project,cutoff,n,f);stop=cutoff+'T23:59:59Z'
        aa=Counter(a['submitted_at'][:7] for a in attempts.values() if a['submitted_at']<=stop)
        ga=Counter(d[:7] for d in gain.values() if d<=stop)
        workdays=[];cur=date.fromisoformat(p.head['start_at'][:10]);end=date.fromisoformat(p.head['due_at'][:10]);plan=Counter()
        while cur<=end:
            if cur.weekday()<5:workdays.append(cur)
            cur+=timedelta(days=1)
        for i,d in enumerate(workdays):
            if str(d)<=cutoff:plan[str(d)[:7]]+=round((i+1)*p.head['target']/len(workdays))-round(i*p.head['target']/len(workdays))
        exp=[{'month':z['month'],'attempts':aa[z['month']],'accepted':ga[z['month']],'project_plan':plan[z['month']]} for z in r['series']]
        statuses=Counter(w['status'] for w in tasks.values() if w['created_at']<=stop)
        expected_prior=sum(ga[m] for m in r['previous_period'])
        trend.append(dict(cutoff=cutoff,window=n,expected=exp,actual=r['series'],expected_statuses=dict(statuses),actual_statuses={z['label']:z['count'] for z in r['statuses']},expected_prior=expected_prior,actual_prior=r['accepted_prior'],match=exp==r['series'] and statuses=={z['label']:z['count'] for z in r['statuses']} and expected_prior==r['accepted_prior'] and sum(z['accepted'] for z in exp)==r['accepted_current']))
    return dict(filters=f,rows=len(tasks),metrics=result,handling_by_difficulty=handling,trend=trend)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--db',type=Path,default=ROOT/'data/full/atlas.sqlite');ap.add_argument('--output',type=Path,default=ROOT/'evidence/independent/finance/post/dashboard.json');args=ap.parse_args()
    c=sqlite3.connect(args.db.resolve().as_uri()+'?mode=ro',uri=True);c.row_factory=sqlite3.Row;c.execute('PRAGMA query_only=ON')
    original=Population(c,1)
    scopes=[{}, {'domain':1},{'cohort':'Juniper','language':'en'},{'version':2,'start':'2026-11-05','end':'2026-11-18'},{'client':1},{'risk':'critical'},{'cohort':'absent fixture'}]
    slices=[run(c,original,f) for f in scopes]
    full={}; observed_portfolio=portfolio(c,[r[0] for r in c.execute('select id from projects')],{})
    for observed in observed_portfolio['projects']:
        pid=observed['id'];source=original if pid==1 else Population(c,pid)
        expected,counts,*_=source.calculate({})
        wanted={'accepted':counts['throughput'][0],'target':counts['throughput'][1],'yield_correct':counts['first_pass_yield'][0],'yield_decided':counts['first_pass_yield'][1],
                'revenue_cents':counts['recognized_revenue'][0],'cost_cents':counts['cost'][0],'contract_cents':counts['contract_value'][0],'audit_correct':counts['audit_accuracy'][0],
                'audited':counts['audit_accuracy'][1],'rework_tasks':counts['rework_rate'][0]}
        full[pid]=dict(expected=wanted,actual={k:observed[k] for k in wanted})
    totals={k:sum(r['expected'][k] for r in full.values()) for k in observed_portfolio['totals']}
    manifest=json.loads(c.execute('select payload from world_manifest where id=1').fetchone()[0])
    report=dict(label='Synthetic data • Portfolio simulation',source=manifest['content_sha256'],profile=manifest['config'],clock=original.clock,slices=slices,projects=full,
                portfolio_expected=totals,portfolio_actual=observed_portfolio['totals'])
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(report,indent=2)+'\n')
    print([(x['filters'],[k for k,r in x['metrics'].items() if not r['match']]) for x in slices]);print('Portfolio deltas',{k:(v,observed_portfolio['totals'][k]) for k,v in totals.items() if v!=observed_portfolio['totals'][k]})
    c.close()

if __name__=='__main__':main()

"""Counterfactual checks on a SQLite backup in a temporary directory."""
from __future__ import annotations
from pathlib import Path
from tempfile import TemporaryDirectory
from dataclasses import replace
from datetime import date,timedelta
from decimal import Decimal,ROUND_HALF_UP
import argparse,json,math,sqlite3,sys
from collections import Counter
from contextlib import closing
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from atlas.metrics import dashboard
from atlas.finance_tools import finance
from atlas.op_common import ApiError
from atlas.operations import dispatch
from atlas.research.planning import allocation,simulate,Plan,staffing,backtest
from atlas.runtime import credentials
from atlas.world import connect
from scripts.independent.finance_dashboard import Population


def money(x):return int(Decimal(str(x)).quantize(Decimal('1'),rounding=ROUND_HALF_UP))

def simulate_ref(p,seed,trials):
    """Independent closed-form solution for the three labor pools plus budget. Repeat sampled input draws to compare identical trials."""
    days=p.days-p.training_days
    av=days*(p.hours+p.overtime)*(1-p.attrition/2);simple=p.minutes/60/p.productivity
    unit_hours=simple*(1+.8*p.complex_fraction);rev_hours=p.review_minutes*(1+p.audit_fraction)/60
    specialist=math.floor(p.contributors*p.expert_fraction)
    capacities=[p.contributors*av/unit_hours,(specialist*av/(1.8*simple*p.complex_fraction)) if p.complex_fraction else float('inf'),p.reviewers*av/rev_hours]
    rate=(p.hours+1.5*p.overtime)/(p.hours+p.overtime)
    unitcost=(unit_hours*p.hourly_cents+rev_hours*p.reviewer_cents)*rate+p.piece_rate_cents
    committed=p.fixed_cents+p.training_days*p.hours*(p.contributors*p.hourly_cents+p.reviewers*p.reviewer_cents)
    if p.budget_cents<committed:budgetmax=0
    elif unitcost==0:budgetmax=float('inf')
    else:budgetmax=(p.budget_cents-committed)/unitcost
    rng=np.random.default_rng(seed)
    speed=rng.lognormal(-.5*.09**2,.09,trials);attendance=rng.beta(94,6,trials)/.94;rs=rng.lognormal(-.5*.075**2,.075,trials)
    y=rng.beta(p.yield_rate*150,(1-p.yield_rate)*150,trials) if p.yield_rate<1 else np.ones(trials)
    attempts=[math.floor(min(min(capacities[:2])*a*b,capacities[2]*r*b,budgetmax)) for a,b,r in zip(speed,attendance,rs)]
    successes=rng.binomial(attempts,y); volumes=[min(s,p.target) for s in successes]
    finishes=[]; costs=[]
    for a,s,yp in zip(attempts,successes,y):
        if s and (s>=p.target or budgetmax*(s/a)>=p.target):
            finish=p.training_days+math.ceil(days*p.target/s)
        else:finish=float('inf')
        finishes.append(finish)
        late=max(0,finish-p.days) if math.isfinite(finish) else p.days
        costs.append(round(min(a,math.ceil(p.target/yp))*unitcost)+committed+min(late*p.penalty_cents_per_day,.10*p.contract_cents))
    avcost=round(sum(costs)/trials); netrev=round(sum(int(x) for x in volumes)/trials*p.contract_cents/p.target)
    goal=int(sum(int(x) for x in volumes)/trials)
    def dayq(q):
        rank=sorted(finishes)[math.ceil(q*trials)-1]
        return str(np.busday_offset('2026-12-01',int(rank)-1,roll='forward')) if math.isfinite(rank) else None
    return dict(capacity_attempts=math.floor(min(*capacities,budgetmax)+1e-9),expected_accepted=goal,expected_backlog=p.target-goal,projected_attempts=int(sum(attempts)/trials),
                deadline_probability=float(sum(int(s>=p.target) for s in successes)/trials),forecast_cost_cents=avcost,forecast_revenue_cents=netrev,
                profit_cents=netrev-avcost,margin=(netrev-avcost)/netrev if netrev else None,cash_need_cents=avcost,fixed_and_training_cents=committed,
                completion_dates={f'p{int(q*100)}':dayq(q) for q in (.1,.5,.9)},unfunded_completion_fraction=sum(not math.isfinite(f) for f in finishes)/trials)

def transactions(c,folder,invoice_out=None):
    users={};tokens={}
    def act(login,space,key,**body):
        if login not in tokens:
            auth=dispatch(c,'POST','/login',{},dict(login=login,password=credentials(folder)))
            tokens[login]=auth['token'];users[login]=auth['user']
        return dispatch(c,'POST',f'/modules/{space}/actions/{key}',{},body,tokens[login])
    dom=c.execute('select domain_id from projects where id=1').fetchone()[0]
    def create(name,required=1):
        tid=act('lead','tasks','create',title=name,domain_id=dom,required_reviews=required,due_at='2026-12-20')['id']
        act('contributor','tasks','claim',record_id=tid,version=1)
        aid=act('contributor','tasks','submit',record_id=tid,version=2,answer='19550',tool='spreadsheet',evidence='B2:B4',active_minutes=30)['attempt_id']
        return tid,aid
    def vote(aid,login='reviewer',decision='accept'):
        return act(login,'review','vote',record_id=aid,decision=decision,reason='Rechecked signed lines',evidence='B2:B4')
    def scoped(k):return next(m for m in dashboard(c,1)['metrics'] if m['key']==k)['numerator']
    t,a=create('Independent first-decision audit')
    pre=scoped('first_pass_yield');vote(a)
    after=scoped('first_pass_yield')
    rid=act('lead','datasets','freeze',name='Independent scoped release',task_ids=[t],scope='pilot')['id']
    act('qa','datasets','audit',record_id=rid,task_id=t,outcome='correct',reason='Verified signed cents.')
    act('lead','datasets','publish',record_id=rid,reason='Independent pilot passes.')
    act('client','client','feedback',record_id=rid,task_id=t,decision='rejected',reason='New client delivery preference, no source defect.')
    fp=dict(before_first_vote=pre,after_first_acceptance=after,after_client_rejection=scoped('first_pass_yield'),expected_after_rejection=after)
    con=users['contributor']['id'];wr=c.execute('select agreement from world_workers where user_id=?',(con,)).fetchone()[0]
    effective=c.execute('select cents from world_rates where user_id=? and effective_at<=(select value from world_meta where key=\'demo_clock\') order by effective_at desc limit 1',(con,)).fetchone()[0]
    actual=c.execute("select amount_cents from ledger where source_key=?",(f'handling-{a}',)).fetchone()[0]
    contractual=int(effective) if wr=='per_task' else money(effective*.5)
    costs=dict(agreement=wr,effective_rate_cents=effective,active_minutes=30,expected_cents=contractual,posted_cents=actual)
    t2,a2=create('Independent dissent audit',2);vote(a2)
    pending_before=scoped('rework_rate');vote(a2,'reviewer2','return');after_dissent=scoped('rework_rate')
    dispute=c.execute('select id from op_disputes where attempt_id=?',(a2,)).fetchone()[0]
    act('expert','adjudication','decide',record_id=dispute,version=1,decision='accept',reason='The source supports this amount',evidence='B2:B4')
    contested=dict(before=pending_before,after_dissent=after_dissent,after_no_rework_expert_accept=scoped('rework_rate'),expected=pending_before)
    priv={x['role']:dict(x) for x in c.execute("select id,role from users where role in ('finance','lead','admin')")}
    def fc(who,key,**body):
        try:return finance(c,priv[who],1,key,{'reason':'Independent simulated finance event',**body},'POST')['id']
        except BaseException:c.rollback();raise
    request=dict(request_id='finance-audit-same-network-request',task_id=t,amount_cents=2731,category='software')
    one,two=[fc('lead','request',**request) for _ in range(2)]
    reqs={one,two};start_cost=scoped('cost')
    for e in reqs:fc('finance','approve',id=e)
    accum=scoped('cost')-start_cost
    for e in reqs:fc('finance','reverse',id=e)
    restored=scoped('cost')==start_cost
    invoice=fc('finance','invoice');lines=c.execute('select count(*),sum(amount_cents) from finance_invoice_lines where invoice_id=?',(invoice,)).fetchone()
    amount=c.execute('select amount_cents from finance_invoices where id=?',(invoice,)).fetchone()[0]
    if invoice_out:
        invoice_out.parent.mkdir(parents=True,exist_ok=True)
        pdf=finance(c,priv['finance'],1,'invoice-pdf',{'id':invoice},'GET')
        invoice_out.write_bytes(pdf.data)
    fc('finance','settle',id=invoice);duplicate=None
    try:fc('finance','settle',id=invoice)
    except ApiError as e:duplicate=e.status
    payment=c.execute('select amount_cents from finance_receipts where invoice_id=?',(invoice,)).fetchone()[0]
    before_cost=scoped('cost')
    c.execute("insert into ledger(project_id,task_id,user_id,kind,amount_cents,event_at,source_key) values(1,?,?,'cost',13579,'2030-01-01T00:00:00Z','future-valid-cost-audit')",(t,con));c.commit()
    future_cost=scoped('cost')
    return dict(first_pass=fp,hourly_or_piece=costs,dissent=contested,
                expense_retry=dict(same_request_ids=[one,two],posted_delta_cents=accum,expected_delta_cents=2731,restored_after_reversal=restored),
                invoice=dict(lines=lines[0],line_total_cents=lines[1],face_cents=amount,settled_cents=payment,duplicate_settle_status=duplicate),
                future_post=dict(before_cost=before_cost,after_future_post=future_cost,clock=c.execute("select value from world_meta where key='demo_clock'").fetchone()[0],expected_delta_cents=0,observed_delta_cents=future_cost-before_cost))

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--full-db',type=Path,default=ROOT/'data/full/atlas.sqlite');ap.add_argument('--output',type=Path,default=ROOT/'evidence/independent/finance/post/transactions.json');args=ap.parse_args()
    source=ROOT/'data/demo/atlas.sqlite';full=args.full_db
    with TemporaryDirectory(prefix='atlas-finance-audit-') as td, closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True)) as src, closing(connect(Path(td)/'isolated.sqlite')) as c:
        src.backup(c)
        from atlas.schema_upgrade import upgrade
        upgrade(Path(td)/"isolated.sqlite")
        from atlas.op_seed import init_ops
        init_ops(c)
        changes=transactions(c,source.parent,args.output.parent/"invoice.pdf")
    with closing(sqlite3.connect(full.resolve().as_uri()+'?mode=ro',uri=True)) as c:
        c.row_factory=sqlite3.Row
        payments=c.execute("select sum(m.amount_cents),count(*) from payments m").fetchone()
        contributions=c.execute("""select sum(l.amount_cents),count(*),count(distinct s.payment_id),count(distinct s.ledger_id),sum(case when l.user_id!=p.user_id then 1 else 0 end) from world_settlements s join ledger l on l.id=s.ledger_id join payments p on p.id=s.payment_id""").fetchone()
        # The checkpoint models first human accepting votes. Compare the actual target to resolved production.
        northstar=backtest(c);project=next((pid for pid, in c.execute('select id from projects order by id') if backtest(c,pid)['status']=='measured'),None);observed=backtest(c,project);p=Population(c,project)
        derived=p.calculate({})[-1];closed=Counter(stamp[:10] for stamp in derived.values())
        d=date.fromisoformat(observed['cutoff']);y=[closed[str(d+timedelta(days=k))] for k in range(1,29)]
        hist=[d-timedelta(days=k) for k in range(56)]
        baseline=sum(closed[str(i)] for i in hist[:28])/28
        week=[sum(closed[str(day)] for day in hist if day.weekday()==i)/8 for i in range(7)]
        back=dict(northstar=northstar,compared_project=project,reported=observed,expected_resolved_weekday_mae=sum(abs(z-week[(d+timedelta(days=i+1)).weekday()]) for i,z in enumerate(y))/28,
                  expected_resolved_flat_mae=sum(abs(z-baseline) for z in y)/28)
    stored=json.loads((ROOT/'reports/research/simulations.json').read_text())['runs'];runs=[]
    cases=[(r['name'],Plan.from_dict(r['parameters']),r) for r in stored]
    cases.extend((n,replace(Plan(),**vals),{}) for n,vals in [('no-variable-cost',dict(hourly_cents=0,reviewer_cents=0,piece_rate_cents=0,fixed_cents=0,penalty_cents_per_day=0)),('zero-reviewers',dict(reviewers=0)),('no-specialists',dict(expert_fraction=0)),('full-yield',dict(yield_rate=1)),('over-budget-overhead',dict(budget_cents=20)),('generous-cash',dict(budget_cents=300000000))])
    for name,plan,saved in cases:
        ref=simulate_ref(plan,42,1500);current=simulate(plan,42,1500)
        def matches(a,b):return math.isclose(a,b,rel_tol=1e-9,abs_tol=1e-9) if isinstance(a,(int,float)) and isinstance(b,(int,float)) else a==b
        mismatches={k:dict(expected=v,actual=current[k]) for k,v in ref.items() if not matches(v,current[k])}
        runs.append(dict(name=name,expected=ref,actual={k:current[k] for k in ref},mismatches=mismatches,saved_run_matches=all(matches(saved[k],current[k]) for k in ref) if saved else None))
    report=dict(label='Synthetic data • Portfolio simulation',scenarios=runs,capacity_known_answer=dict(expected=[58824,123,142],actual=staffing()),holdout=back,transactions=changes,
                settlement=dict(payment_cents=payments[0],payments=payments[1],allocated_cents=contributions[0],lines=contributions[1],distinct_allocated_payments=contributions[2],distinct_lines=contributions[3],wrong_payees=contributions[4]))
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(changes,indent=2));print([(r['name'],list(r['mismatches'])) for r in runs]);print(back)

if __name__=='__main__':main()

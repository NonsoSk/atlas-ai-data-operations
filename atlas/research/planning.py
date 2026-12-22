"""Constrained workload allocation in USD cents. All scenario probabilities are modeled."""
from dataclasses import asdict, dataclass, fields, replace
from datetime import date
import math
from pathlib import Path
import numpy as np
from scipy.optimize import linprog
from .common import LABEL, emit, save


@dataclass(frozen=True)
class Plan:
    target: int = 50000
    days: int = 40
    contributors: int = 148
    reviewers: int = 27
    expert_fraction: float = .29
    complex_fraction: float = .22
    hours: float = 6
    overtime: float = 0
    minutes: float = 24
    review_minutes: float = 8
    productivity: float = 1
    yield_rate: float = .85
    attrition: float = .04
    audit_fraction: float = .10
    training_days: int = 1
    hourly_cents: int = 2600
    reviewer_cents: int = 3400
    contract_cents: int = 150000000
    budget_cents: int = 145000000
    fixed_cents: int = 3400000
    piece_rate_cents: int = 35
    penalty_cents_per_day: int = 100000

    @classmethod
    def from_dict(cls, params):
        if not isinstance(params,dict) or set(params) - {f.name for f in fields(cls)}:
            raise ValueError("Unknown scenario parameter")
        p = cls(**params)
        for f in fields(p):
            x = getattr(p, f.name)
            if isinstance(x,bool) or not isinstance(x,(float,int)) or not math.isfinite(x) or x < 0 or x>1e12:
                raise ValueError(f"Invalid {f.name}")
            if f.type is int and int(x)!=x:
                raise ValueError(f"{f.name} requires a whole number")
        if not (0 < p.yield_rate <= 1 and .05 <= p.audit_fraction <= 1 and 0 <= p.attrition < 1):
            raise ValueError("Yield must be positive, audit coverage at least 5%, and attrition below 100%")
        if not (0 <= p.complex_fraction <= 1 and 0 <= p.expert_fraction <= 1 and 0 < p.hours <= 8 and p.hours+p.overtime <= 10):
            raise ValueError("Invalid skill mix, complexity mix or shift length")
        if min(p.target,p.days,p.minutes,p.review_minutes,p.productivity) <= 0 or p.training_days>=p.days or p.days>730:
            raise ValueError("Positive volume and usable workdays required")
        return p


def staffing(target=50000, yield_rate=.85, days=40, hours=6, minutes=30, buffer=.15):
    if min(target,yield_rate,days,hours,minutes)<=0 or yield_rate>1 or buffer<0:
        raise ValueError("Invalid capacity assumptions")
    attempts = math.ceil(target/yield_rate)
    headcount = math.ceil(attempts*minutes/(days*hours*60))
    return dict(required_attempts=attempts, contributors=headcount, buffered_contributors=math.ceil(headcount*(1+buffer)))


def margin(revenue, cost):
    return {"profit_cents":revenue-cost,"margin":(revenue-cost)/revenue if revenue else None}


def allocation(p):
    """LP variables are ordinary attempts by generalists, ordinary by experts, complex by experts."""
    days=p.days-p.training_days
    hours=(p.hours+p.overtime)*days*(1-p.attrition/2)
    expert=math.floor(p.contributors*p.expert_fraction)
    simple=p.minutes/(60*p.productivity)
    effort=np.array([simple,simple,1.8*simple])
    review=p.review_minutes/60*(1+p.audit_fraction)
    wage=p.hourly_cents*(p.hours+1.5*p.overtime)/(p.hours+p.overtime)
    review_wage=p.reviewer_cents*(p.hours+1.5*p.overtime)/(p.hours+p.overtime)
    spend=effort*wage+review*review_wage+p.piece_rate_cents
    startup=p.fixed_cents + p.training_days*p.hours*(p.contributors*p.hourly_cents+p.reviewers*p.reviewer_cents)
    pool=np.array([hours*(p.contributors-expert),hours*expert,hours*p.reviewers,p.budget_cents-startup])
    names=["generalist hours","specialist hours","review and independent audit hours","cash budget"]
    if pool[-1]<0:
        return dict(attempts=0, binding=["fixed and training costs exceed budget"], startup=startup, marginal=0, allocation=[0,0,0])
    A=[[simple,0,0],[0,simple,1.8*simple],[review]*3,spend]
    result=linprog([-1.,-1.,-1.],A_ub=A,b_ub=pool,
        A_eq=[[-p.complex_fraction,-p.complex_fraction,1-p.complex_fraction]],b_eq=[0],bounds=(0,None),method="highs")
    if not result.success:
        raise ValueError("Solver could not produce a feasible allocation")
    attempts=float(sum(result.x))
    return dict(attempts=attempts,allocation=result.x.round(2).tolist(),binding=[name for name, slack in zip(names,result.ineqlin.residual) if slack < 1e-4],
        startup=round(startup),marginal=float(spend@result.x/attempts) if attempts else 0)


def simulate(p,seed=42,trials=1500, start="2026-12-01"):
    if trials < 1000 or trials>10000:
        raise ValueError("Supply 1000 to 10000 trials")
    planned=allocation(p)
    rng=np.random.default_rng(seed)
    # Shared project-level shocks preserve correlations among workers in each trial.
    productivity=rng.lognormal(-.5*.09**2,.09,trials)
    attendance=rng.beta(94,6,trials)/.94
    review_speed=rng.lognormal(-.5*.075**2,.075,trials)
    available_hours=(p.days-p.training_days)*(p.hours+p.overtime)*(1-p.attrition/2)
    simple_hours=p.minutes/(p.productivity*60)
    mean_hours=simple_hours*(1+.8*p.complex_fraction)
    handling=p.contributors*available_hours/mean_hours*productivity*attendance
    specialised=(math.floor(p.contributors*p.expert_fraction)*available_hours/(1.8*simple_hours*p.complex_fraction)*productivity*attendance
                 if p.complex_fraction else handling)
    review_capacity=p.reviewers*available_hours*60/(p.review_minutes*(1+p.audit_fraction))*review_speed*attendance
    max_units=(p.budget_cents-planned["startup"])/planned["marginal"] if planned["marginal"] else (math.inf if planned["attempts"] else 0)
    attempts=np.floor(np.minimum(np.minimum(handling,specialised),np.minimum(review_capacity,max_units))).astype(np.int64)
    attempts=np.maximum(attempts,0)
    y=rng.beta(p.yield_rate*150,(1-p.yield_rate)*150,trials) if p.yield_rate<1 else np.ones(trials)
    volume=rng.binomial(attempts,y)
    # Each failure consumes an attempt; required rework is already captured in attempted volume.
    expected=int(np.minimum(volume,p.target).mean())
    finish=np.full(trials,np.inf)
    trial_yield=np.divide(volume,attempts,out=np.zeros(trials),where=attempts>0)
    reachable=volume>0 if math.isinf(max_units) else (volume>0)&((max_units*trial_yield>=p.target)|(volume>=p.target))
    finish[reachable]=p.training_days+np.ceil((p.days-p.training_days)*p.target/volume[reachable])
    def q_day(q):
        v=float(np.sort(finish)[math.ceil(q*trials)-1])
        return str(np.busday_offset(np.datetime64(start),int(v)-1,roll="forward")) if np.isfinite(v) else None
    used=np.minimum(attempts, np.ceil(p.target/y))
    production=np.rint(used*planned["marginal"])
    late=np.where(np.isfinite(finish),np.maximum(0,finish-p.days),p.days)
    penalties=np.minimum(late*p.penalty_cents_per_day,p.contract_cents*.1)
    cost=round(float(np.mean(production+planned["startup"]+penalties)))
    earned=round(float(np.minimum(volume/p.target,1).mean()*p.contract_cents))
    return {"label":LABEL,"mode":"modeled", "target":p.target,"trials":trials,"seed":seed,
            "expected_accepted":expected,"projected_attempts":int(attempts.mean()),"capacity_attempts":math.floor(planned["attempts"]),
            "expected_backlog":p.target-expected,"deadline_probability":float(np.mean(volume>=p.target)),
            "completion_dates":{k:q_day(q) for k,q in [("p10",.1),("p50",.5),("p90",.9)]},
            "unfunded_completion_fraction":float(np.mean(~np.isfinite(finish))),"forecast_cost_cents":cost,
            "forecast_revenue_cents":earned,"cash_need_cents":cost,**margin(earned,cost),
            "binding_constraints":planned["binding"],"attempt_allocation":planned["allocation"],
            "fixed_and_training_cents":planned["startup"],"planning_start":start,
            "sensitivity":{"productivity_volume_correlation":float(np.corrcoef(productivity,volume)[0,1]) if np.std(volume)>0 else None,
                           "review_speed_volume_correlation":float(np.corrcoef(review_speed,volume)[0,1]) if np.std(volume)>0 else None,
                           "yield_volume_correlation":float(np.corrcoef(y,volume)[0,1]) if np.std(volume)>0 and p.yield_rate<1 else None},
            "assumptions":"Five-day weeks. Completion extends at the sampled rate within the cash cap. Unfunded completions have no date. Forecast costs include expected billed hours, piece bonuses, training, fixed overhead and capped lateness penalties."}


DEFAULTS = {"Baseline":Plan(), "Overtime":replace(Plan(),overtime=1.5),
            "Twelve more reviewers":replace(Plan(),reviewers=39),
            "Ten-day extension":replace(Plan(),days=50),
            "Standalone 12-week exercise":replace(Plan(),target=150000,days=60,contributors=310,reviewers=85,
                                                contract_cents=300000000,budget_cents=285000000)}


def backtest(conn,project=1):
    from atlas.insights import production_period
    from datetime import timedelta
    observed={date.fromisoformat(day):n for day,n in production_period(conn,project,'0001','9999',period='day').items()}
    if len(observed)<30:
        return {"status":"insufficient data","eligible_days":len(observed)}
    end=max(observed)
    test=[end-timedelta(days=k) for k in range(27,-1,-1)]
    train_end=test[0]-timedelta(days=1)
    # Fixed-origin weekday model and trailing-28-day flat baseline never read holdout labels.
    train=[train_end-timedelta(days=i) for i in range(56)]
    naive=np.mean([observed.get(d,0) for d in train[:28]])
    by_day=[np.mean([observed.get(d,0) for d in train if d.weekday()==i]) for i in range(7)]
    return {"status":"measured","cutoff":str(train_end),"holdout_days":28,
        "weekday_mae":float(np.mean([abs(observed.get(d,0)-by_day[d.weekday()]) for d in test])),
        "naive_mae":float(np.mean([abs(observed.get(d,0)-naive) for d in test])),
        "unit":"distinct first resolved acceptances per calendar day"}


def run_simulations(conn,output_dir):
    runs=[]
    for name, p in DEFAULTS.items():
        outcome=simulate(p)
        scope=None if name.startswith("Standalone") else 1
        rid=save(conn,scope,"simulation",name,asdict(p),outcome,"Reference plan in the synthetic Northstar exercise" if scope else "Separate portfolio exercise")
        runs.append(dict(name=name,run_id=rid,parameters=asdict(p),**outcome))
    out={"label":LABEL,"runs":runs,"known_answer":staffing(),"holdout":backtest(conn)}
    emit(Path(output_dir)/"simulations.json",out)
    conn.commit()
    return out

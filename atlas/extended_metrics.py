"""Additional governed measures. Each query operates at its source grain before combining totals."""
from datetime import date,timedelta
import math
from .delivery_metrics import DELIVERED_ITEMS

EXTRA_REGISTRY={
 "gold_accuracy":("Gold assessment accuracy","%","Correct scored blinded assessments","Scored blinded assessments in the observation window"),
 "audit_defect_rate":("Independent audit defect rate","%","Incorrect audited selected release items","Selected release items with a completed binary audit"),
 "escaped_defects":("Client-reported escaped defects","%","Published release items rejected with an explicit defect reason","Client-decided published items with a documented reason"),
 "overturn_rate":("Expert overturn rate","%","Expert decisions differing from the original non-abstaining review","Adjudicated attempts with a comparable original review"),
 "utilization":("Contributor utilization","%","Active minutes spent on scoped attempts during the window","Available work minutes of participating contributors during the window"),
 "sla_compliance":("Task SLA compliance","%","Due tasks reaching authorized acceptance by their deadline","Non-cancelled tasks whose deadline has elapsed"),
 "coverage":("Contracted quota coverage","%","Accepted volume capped at each contracted domain quota","Sum of contracted quotas in the selected domain scope"),
 "duplicate_rate":("Exact duplicate rate","%","Extra attempts with identical normalized task, answer, tool and evidence","Scoped attempts with nonempty answer and evidence"),
 "time_to_proficiency":("Mean days to qualification","days","Elapsed days from first assessment assignment to current qualified decision","Qualified worker-domain pairs with an observed assessment start"),
}
COUNT_REGISTRY={
    "repeat_corrections": ("Repeat return events","events","Returned submission attempts after the first return on the same task",""),
    "outstanding_delivery": ("Outstanding client decisions","items","Published release items awaiting a decision and still available to the client",""),
    "client_resubmissions": ("Resubmitted release items","items","Published deliveries of a task after its first delivery",""),
    "client_reversals": ("Client decision reversals","decisions","Consecutive decided release items of the same task with a change in acceptance outcome",""),
}
EXTRA_REGISTRY.update(COUNT_REGISTRY)
REMEDIES=("defect","incorrect","discrepanc","wrong","mismatch","missing evidence","missing source","invalid","arithmetic","misclassif")


def measure(key,n,d,basis):
    label,unit,nl,dl=EXTRA_REGISTRY[key]
    return dict(key=key,label=label,unit=unit,value=round(n/d*(100 if unit=="%" else 1),2) if d else None,
        numerator=n,denominator=d,numerator_label=nl,denominator_label=dl,basis=basis)


def _percentiles(values):
    if not values:return None,None
    ordered=sorted(values)
    def p(q):
        rank=q*(len(ordered)-1)
        lo,hi=math.floor(rank),math.ceil(rank)
        return round(ordered[lo]+(ordered[hi]-ordered[lo])*(rank-lo),2)
    return p(.5),p(.9)


def extended_metrics(c,project_id,params=None):
    from atlas.metrics import scope
    params=params or {}
    base,binds=scope(params)
    cte="WITH scoped AS ("+base+") "
    args=[project_id,*binds]
    def query(sql,more=()):return c.execute(cte+sql,[*args,*more])
    cutoff=c.execute("SELECT value FROM world_meta WHERE key='demo_clock'").fetchone()[0]
    end=date.fromisoformat(cutoff[:10])
    if params.get("end"):
        end=min(end,date.fromisoformat(str(params["end"])[:10])+timedelta(days=1))
    start=end-timedelta(days=28)
    if params.get("start"):start=max(start,date.fromisoformat(str(params["start"])[:10]))
    start_day,end_day=str(start),str(end)
    metrics=[]
    def put(key,nums,basis):metrics.append(measure(key,nums[0] or 0,nums[1],basis))
    audit=query("""SELECT sum(i.correct=0),count(i.correct) FROM scoped w JOIN op_items i ON i.task_id=w.id
        WHERE i.selected=1 AND i.audited_at<=?""",(cutoff,)).fetchone()
    put("audit_defect_rate",audit,"Frozen release-item version. Independent sampled pass/fail audits completed by the clock.")
    predicate=" OR ".join("instr(lower(i.feedback),?)>0" for _ in REMEDIES)
    escaped=query("""SELECT SUM(i.client_decision='rejected' AND ("""+predicate+""")),COUNT(*) FROM scoped w JOIN op_items i ON i.task_id=w.id
        JOIN op_releases b ON b.id=i.release_id WHERE b.published_at IS NOT NULL AND b.published_at<=?
        AND i.client_decision IS NOT NULL AND length(trim(coalesce(i.feedback,'')))>0""",(*REMEDIES,cutoff)).fetchone()
    put("escaped_defects",escaped,"Client-reported quality issues classified from documented reasons under feedback rule v1. Financial objections and historical decisions without feedback text are excluded.")
    over=query("""SELECT SUM(d.decision<>(SELECT r.decision FROM reviews r WHERE r.attempt_id=d.attempt_id
        AND r.decision IN ('accept','return') ORDER BY r.created_at,r.id LIMIT 1)),COUNT(*) FROM scoped w
        JOIN attempts a ON a.task_id=w.id JOIN op_disputes d ON d.attempt_id=a.id WHERE d.status='adjudicated'
        AND d.expert_id IS NOT NULL AND d.decision IN ('accept','return')
        AND EXISTS(SELECT 1 FROM reviews r WHERE r.attempt_id=a.id AND r.decision IN ('accept','return'))""").fetchone()
    put("overturn_rate",over,"Each completed expert adjudication compares to its earliest substantive human vote at the reporting clock.")
    # Historical first authorized acceptance is identified by an accepted attempt and final evidence time.
    from .insights import first_acceptances
    sla=query(f""", accepted AS ({first_acceptances(c)})
        SELECT sum(v.resolved<=w.due_at),count(*) FROM scoped w LEFT JOIN accepted v ON v.task_id=w.id
        WHERE w.due_at<=? AND w.status!='cancelled'""",(cutoff,)).fetchone()
    put("sla_compliance",sla,"Distinct non-cancelled due tasks. Acceptance requires a closed accepted attempt and all substantive reviews in agreement, or a logged accepting expert decision.")
    dup=query(""", groups AS (SELECT count(*) n FROM scoped w JOIN attempts a ON a.task_id=w.id
        WHERE trim(a.answer)<>'' AND trim(a.evidence)<>'' GROUP BY lower(trim(w.title)),lower(trim(a.tool)),lower(trim(a.answer)),lower(trim(a.evidence)))
        SELECT coalesce(sum(n-1),0),coalesce(sum(n),0) FROM groups""").fetchone()
    put("duplicate_rate",dup,"Within the selected task cohort, exact duplicates ignore outer whitespace and case. The earliest occurrence of each signature is excluded from the numerator.")
    domain=params.get("domain") or params.get("domain_id")
    quotas=query(""", counts AS (SELECT domain_id,count(*) n FROM scoped WHERE status='accepted' GROUP BY domain_id)
        SELECT sum(min(coalesce(q.target,0),coalesce(n,0))),coalesce(sum(q.target),0) FROM op_quotas q
        LEFT JOIN counts x ON x.domain_id=q.domain_id WHERE q.project_id=? AND (? IS NULL OR q.domain_id=?)""",(project_id,domain,domain)).fetchone()
    put("coverage",quotas,"Accepted tasks in the selected slice contribute toward their fixed contracted domain quotas. Volume above quota cannot offset an unfilled domain.")
    times={}
    for r in query("""SELECT w.difficulty,a.active_minutes FROM scoped w JOIN attempts a ON a.task_id=w.id
        WHERE a.active_minutes>=0 AND a.submitted_at<=?""",(cutoff,)):
        times.setdefault(r[0],[]).append(r[1])
    breakdown=[]
    for difficulty,values in sorted(times.items()):
        median,p90=_percentiles(values)
        breakdown.append(dict(difficulty=difficulty,completed_attempts=len(values),median_minutes=median,p90_minutes=p90))
    util=query(""", active AS (SELECT a.contributor_id,sum(a.active_minutes) minutes FROM scoped w JOIN attempts a ON a.task_id=w.id
        WHERE a.submitted_at>=? AND a.submitted_at<? GROUP BY a.contributor_id),
        scheduled AS (SELECT u.user_id,u.hours_week*12*count(*) minutes FROM active a JOIN world_workers u ON u.user_id=a.contributor_id
        JOIN world_calendar d ON d.day>=? AND d.day<? AND d.weekday<5 AND d.holiday=0 AND d.weekday<>u.weekly_absence_day AND d.day>=substr(u.start_at,1,10)
        AND (u.end_at IS NULL OR d.day<substr(u.end_at,1,10)) GROUP BY u.user_id)
        SELECT sum(a.minutes),coalesce(sum(s.minutes),0) FROM active a JOIN scheduled s ON s.user_id=a.contributor_id""",(start_day,end_day,start_day,end_day)).fetchone()
    put("utilization",util,"Completed calendar days only. Scoped handling uses the seeding schedule of participating contributors observed in the window. Capacity includes their time available for other projects. Holidays and recurring absences are excluded.")
    # Assessment observations have worker/domain grain. Restrict only to dimensions carried by that observation.
    clauses=["g.project_id=?"]; inputs=[project_id]
    for val,col in ((domain,"g.domain_id"),(params.get("cohort"),"u.cohort"),(params.get("language"),"u.language"),(params.get("client"),"pr.client_id")):
        if val:
            clauses.append(col+"=?"); inputs.append(val)
    by_day=[]
    date_args=[]
    for key,op in (("start",">="),("end","<=")):
        if params.get(key):by_day.append("substr(g.scored_at,1,10)"+op+"?");date_args.append(str(params[key])[:10])
    predicate=" AND ".join(clauses)
    if params.get("risk") or params.get("version"):
        gold=qualified=(0,0)
        basis="Assessments and qualification records lack task risk and guideline version. This filter has no comparable denominator."
    else:
        gold=c.execute("""SELECT sum(g.correct),count(g.correct) FROM op_assessments g JOIN users u ON u.id=g.worker_id
            JOIN projects pr ON pr.id=g.project_id WHERE """+predicate+" AND g.status='scored' AND g.scored_at<=?"+
            (" AND "+" AND ".join(by_day) if by_day else ""),[*inputs,cutoff,*date_args]).fetchone()
        qualified=c.execute("""WITH first_test AS (SELECT project_id,worker_id,domain_id,min(created_at) began FROM op_assessments GROUP BY 1,2,3)
            SELECT sum(julianday(g.decision_at)-julianday(a.began)),count(*) FROM op_qualifications g JOIN first_test a USING(project_id,worker_id,domain_id)
            JOIN users u ON u.id=g.worker_id JOIN projects pr ON pr.id=g.project_id WHERE """+predicate+
            " AND g.status='qualified' AND g.decision_at>=a.began AND g.decision_at<=?"+
            ((" AND "+" AND ".join(by_day)).replace("g.scored_at","g.decision_at") if by_day else ""),[*inputs,cutoff,*date_args]).fetchone()
        basis="Window applied at scoring or qualification decision. Cohort and language follow the assessed worker. Pending observations are excluded."
    put("gold_accuracy",gold,basis)
    put("time_to_proficiency",qualified,basis+" Elapsed days begin at the first recorded trial in the same project, domain and worker. Only currently qualified pairs are eligible.")
    delivery=query(", delivered AS ("+DELIVERED_ITEMS+"""), ordered AS (
        SELECT *,row_number() OVER(PARTITION BY task_id ORDER BY published_at,source_order,item_id) ordinal FROM delivered
    ), decided AS (
        SELECT decision,lag(decision) OVER(PARTITION BY task_id ORDER BY published_at,source_order,item_id) previous
        FROM delivered WHERE decision IS NOT NULL)
        SELECT coalesce(sum(decision IS NULL AND NOT withdrawn),0),coalesce(sum(ordinal>1),0),
        (SELECT count(*) FROM decided WHERE (decision='accepted')<>(previous='accepted')) FROM ordered""").fetchone()
    repeats=query(""", returned AS (SELECT a.task_id,count(DISTINCT a.id) n FROM attempts a JOIN scoped w ON w.id=a.task_id
        WHERE (a.status IN ('rework','rejected') AND EXISTS(SELECT 1 FROM reviews v WHERE v.attempt_id=a.id AND v.decision='return'))
           OR a.id IN (SELECT attempt_id FROM op_adjudications WHERE decision='return') GROUP BY a.task_id)
        SELECT coalesce(sum(n-1),0) FROM returned""").fetchone()[0]
    for key,val in zip(COUNT_REGISTRY,(repeats,*delivery)):
        title,unit,numerator,denominator=COUNT_REGISTRY[key]
        metrics.append(dict(key=key,label=title,unit=unit,value=val,numerator=val,denominator=None,numerator_label=numerator,
                    denominator_label=denominator,basis="Task creation cohort through the economic clock. Separate delivered versions preserve their individual decisions."))
    return {"metrics":metrics,"handling_by_difficulty":breakdown,"cutoff":cutoff,"windows":{"utilization_from":start_day,"utilization_until_exclusive":end_day}}

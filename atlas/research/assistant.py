"""Read-only, bounded investigations. User input selects an intent and never enters SQL."""
from dataclasses import replace
from datetime import date,timedelta
import re
from .planning import DEFAULTS,simulate
from .common import LABEL

QUESTIONS=("Which deliveries are likely to miss their deadline, and why?",
           "Why did first-pass yield decline last week?",
           "Which rubric version has the most overturned decisions?",
           "What changes if we add 12 reviewers?",
           "Which domains are below quota?",
           "Draft a client update for the current hold.")


def route(question):
    q=" ".join(re.findall(r"[a-z0-9]+",question.casefold()))
    if ("client" in q or "draft" in q) and ("hold" in q or "update" in q): return "hold"
    if "overturn" in q or ("rubric" in q and "revers" in q): return "overturn"
    if "reviewer" in q and any(t in q for t in ("add","more","12","twelve")): return "reviewers"
    if "quota" in q or "underrepresented" in q: return "quota"
    if "yield" in q or "first pass" in q: return "yield"
    if "deadline" in q or "late" in q or "miss" in q: return "deadline"
    return "unknown"


def ask(conn,p,question):
    from atlas.metrics import decided_tasks,dashboard
    if not isinstance(question,str) or not 1<=len(question)<=1000: raise ValueError("Enter a question under 1001 characters")
    intent=route(question)
    cutoff=conn.execute("SELECT value FROM world_meta WHERE key='demo_clock'").fetchone()[0]
    end=date.fromisoformat(cutoff[:10])
    rows=[]
    limits="Figures describe synthetic operational evidence at the reporting cutoff."
    steps=["Select authorized project and reporting cutoff","Retrieve scoped source rows"]
    if intent=="hold":
        rows=[dict(r) for r in conn.execute("""SELECT id,title,batch,status,next_update,owner_id FROM op_incidents WHERE project_id=?
            AND status NOT IN ('verified','closed') ORDER BY due_at,id LIMIT 5""",(p,))]
        for r in rows: r["module"]="incidents"
        answer=(f'Draft client update for {rows[0]["batch"]}. Delivery remains under review. Our next update is scheduled for {rows[0]["next_update"]}.'
                if rows else "No active hold is recorded for this project.")
        limits="Internal draft. Nothing has been sent to the client."
    elif intent=="deadline":
        rows=[dict(r) for r in conn.execute("""SELECT m.id,m.title,m.status,m.due_at,d.title depends_on,d.status dependency_status
            FROM op_milestones m LEFT JOIN op_milestones d ON d.id=m.dependency_id AND d.project_id=m.project_id
            WHERE m.project_id=? AND m.status NOT IN ('complete','approved','closed','delivered') ORDER BY m.due_at,m.id LIMIT 20""",(p,))]
        for r in rows:
            r["module"]="projects"
            r["days_remaining"]=(date.fromisoformat(r["due_at"][:10])-end).days
            r["signal"]="past due" if r["days_remaining"]<0 else ("open dependency" if r["depends_on"] and r["dependency_status"] not in ("complete","approved","closed","delivered") else "due within 7 days" if r["days_remaining"]<=7 else "on schedule")
        alerts=[r for r in rows if r["signal"]!="on schedule"]
        answer=(f'{len(alerts)} of {len(rows)} open milestones have a schedule warning. {alerts[0]["title"]} has the signal “{alerts[0]["signal"]}”.'
               if alerts else f'No warning among {len(rows)} open milestones.')
        limits="A deadline warning reflects dates and dependency state. It is not a statistical forecast."
    elif intent=="yield":
        steps+=["Compare the two most recent complete seven-day creation cohorts","Inspect guideline and cohort slices and source tasks"]
        for lag in (14,7):
            begin=end-timedelta(days=lag)
            stop=begin+timedelta(days=6)
            params={"start":str(begin),"end":str(stop)}
            d=dashboard(conn,p,params)
            m=next(m for m in d["metrics"] if m["key"]=="first_pass_yield")
            rows.append(dict(start=str(begin),end=str(stop),accepted_first=m["numerator"],decided=m["denominator"],yield_pct=m["value"],module="tasks"))
        if any(r["yield_pct"] is None for r in rows):
            answer="Insufficient evidence. At least one comparison period has no decided tasks."
        else:
            delta=round(rows[1]["yield_pct"]-rows[0]["yield_pct"],2)
            answer=f'First-pass yield moved from {rows[0]["yield_pct"]}% ({rows[0]["accepted_first"]}/{rows[0]["decided"]}) to {rows[1]["yield_pct"]}% ({rows[1]["accepted_first"]}/{rows[1]["decided"]}), a change of {delta:+.2f} percentage points.'
        sql="""WITH scoped AS (SELECT * FROM work_items WHERE project_id=? AND created_at>=? AND created_at<?), decided AS ("""+decided_tasks(conn)+""")
          SELECT guideline_version,cohort,count(*) decided,sum(first_pass) accepted_first,min(task_id) example_task_id
          FROM decided GROUP BY 1,2 ORDER BY 1.0*sum(first_pass)/count(*),count(*) DESC LIMIT 8"""
        slices=[dict(r) for r in conn.execute(sql,(p,str(end-timedelta(days=7)),str(end)))]
        if slices:
            low=slices[0]
            answer+=f' In the latest window, cohort {low["cohort"]} under guideline {low["guideline_version"]} had {low["accepted_first"]}/{low["decided"]} first-pass acceptances.'
        for r in slices: r["module"]="tasks"
        rows+=slices
        limits="Creation-cohort figures include decisions observed by the cutoff. Cohort and version differences support an investigation, not a causal attribution."
    elif intent=="overturn":
        rows=[dict(r) for r in conn.execute("""WITH votes AS (SELECT r.attempt_id,r.decision,ROW_NUMBER() OVER(PARTITION BY r.attempt_id ORDER BY r.created_at,r.id) ix
            FROM reviews r WHERE r.decision IN ('accept','return')) SELECT w.rubric_version,COUNT(*) expert_decisions,
            SUM(v.decision<>d.decision) overturned,MIN(d.id) example_dispute_id FROM op_disputes d JOIN attempts a ON a.id=d.attempt_id
            JOIN work_items w ON w.id=a.task_id JOIN votes v ON v.attempt_id=d.attempt_id AND v.ix=1
            WHERE d.project_id=? AND d.decision IN ('accept','return') AND d.expert_id IS NOT NULL
            GROUP BY w.rubric_version ORDER BY overturned DESC,expert_decisions DESC""",(p,))]
        for r in rows: r["module"]="adjudication"
        answer=(f'Rubric {rows[0]["rubric_version"]} has {rows[0]["overturned"]} overturns among {rows[0]["expert_decisions"]} expert decisions.'
                if rows else "Insufficient evidence. No completed expert decisions can be compared to an original review.")
    elif intent=="reviewers":
        match=re.search(r"\badd\s+(\d{1,4}|twelve)\s+(?:(?:more|additional|new)\s+)?reviewers?\b",question.casefold())
        if p!=1:
            answer="Insufficient evidence. This staffing exercise has inputs approved only for Northstar."
        elif not match or (match[1]!="twelve" and int(match[1])>1000):
            answer="Specify a whole number from 0 to 1,000 reviewers to add to the reference plan."
        else:
            extra=12 if match[1]=="twelve" else int(match[1])
            base=DEFAULTS["Baseline"]
            for name,plan in (("Baseline",base),(f"{extra} additional reviewers",replace(base,reviewers=base.reviewers+extra))):
                out=simulate(plan,start=str(end))
                rows.append({"scenario":name,"reviewers":plan.reviewers,**{k:out[k] for k in ("target","expected_accepted","deadline_probability","forecast_cost_cents","trials","binding_constraints")},"module":"finance"})
            answer=f'Adding {extra} reviewers changes expected accepted volume from {rows[0]["expected_accepted"]:,} to {rows[1]["expected_accepted"]:,} of {rows[0]["target"]:,} tasks across {rows[0]["trials"]:,} modeled trials.'
            limits="Uses the reference Northstar plan, fixed seed and shared scenario assumptions."
    elif intent=="quota":
        rows=[dict(r) for r in conn.execute("""SELECT q.domain_id,d.name,q.target,count(w.id) accepted,q.target-count(w.id) shortfall
            FROM op_quotas q JOIN domains d ON d.id=q.domain_id LEFT JOIN work_items w ON w.domain_id=q.domain_id AND w.project_id=q.project_id AND w.status='accepted'
            WHERE q.project_id=? GROUP BY q.domain_id,d.name,q.target HAVING count(w.id)<q.target ORDER BY shortfall DESC,d.name LIMIT 20""",(p,))]
        for r in rows: r["module"]="datasets"
        answer=(f'{len(rows)} domains are below target. {rows[0]["name"]} has {rows[0]["accepted"]:,} of {rows[0]["target"]:,} accepted tasks.'
                if rows else "No domain with a recorded quota is below target.")
    else:
        answer="Insufficient evidence. Choose a supported operational question."
        limits="The offline router supports the six listed investigations."
    return dict(label=LABEL,mode="offline evidence functions",intent=intent,answer=answer,project_id=p,cutoff=cutoff,
        filters={"project_id":p},steps=steps,rows=rows,limitations=limits)

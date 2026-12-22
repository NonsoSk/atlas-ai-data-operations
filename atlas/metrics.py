"""Metric definitions used by the operational API, reports and offline assistant."""
from .delivery_metrics import DELIVERED_ITEMS
import math
from datetime import datetime, timedelta, timezone

REGISTRY = {
    "first_pass_yield": ("First-pass yield", "%", "Tasks accepted at first decision without rework", "Tasks with first non-abstaining decision"),
    "rework_rate": ("Rework rate", "%", "Tasks with at least one return", "Tasks with a non-abstaining decision"),
    "throughput": ("Accepted tasks", "tasks", "Distinct currently accepted tasks", "Contracted task target"),
    "gross_submissions": ("Gross submissions", "attempts", "Submitted attempts in scope", ""),
    "handling_time": ("Mean handling time", "min", "Valid active minutes", "Completed attempts with time"),
    "recognized_revenue": ("Recognized revenue", "USD", "Posted simulated revenue in cents", "100 cents per dollar"),
    "cost": ("Attributable cost", "USD", "Posted cost including failed attempts", "100 cents per dollar"),
    "margin": ("Recognized margin", "%", "Recognized revenue less matched costs", "Recognized revenue"),
    "cost_per_accepted": ("Cost per accepted task", "USD", "All attributable costs in dollars", "Distinct accepted tasks"),
    "audit_accuracy": ("Audit accuracy", "%", "Correct independently sampled items", "Independently audited items"),
    "client_acceptance": ("Client acceptance", "%", "Accepted published release items", "Client-decided published release items"),
    "pending": ("Awaiting a decision", "tasks", "Submitted tasks with no non-abstaining decision", ""),
    "backlog_age": ("Oldest open work", "days", "Days since oldest outstanding task was created", ""),
    "contract_value": ("Contract value", "USD", "Project contract value in cents", "100 cents per dollar"),
}
# The caller supplies a "scoped" CTE of work_items. A first vote alone does not
# complete a task when another independent review or an adjudication is pending.
def decided_tasks(conn):
    # A raw generator database has no manual adjudications until its first migration.
    live=conn.execute("SELECT 1 FROM sqlite_master WHERE name='op_adjudications'").fetchone()
    experts="""SELECT attempt_id,max(decision='return') returned FROM op_adjudications GROUP BY attempt_id""" if live else "SELECT NULL attempt_id,0 returned WHERE 0"
    return f"""
        SELECT w.id task_id,w.cohort,w.guideline_version,
          max(CASE WHEN a.attempt_no=1 AND a.status='accepted' AND r.decision='accept' AND j.attempt_id IS NULL
              AND NOT EXISTS (SELECT 1 FROM reviews opposed WHERE opposed.attempt_id=a.id AND opposed.decision='return')
              THEN 1 ELSE 0 END) first_pass,
          max(CASE WHEN j.returned=1 OR (a.status IN ('rework','rejected') AND r.decision='return') THEN 1 ELSE 0 END) was_returned
        FROM scoped w JOIN attempts a ON a.task_id=w.id
        LEFT JOIN reviews r ON r.attempt_id=a.id AND r.decision IN ('accept','return')
        LEFT JOIN ({experts}) j ON j.attempt_id=a.id
        WHERE r.id IS NOT NULL OR j.attempt_id IS NOT NULL GROUP BY w.id
    """

def metric(key, num, den=None):
    label, unit, numerator_label, denominator_label = REGISTRY[key]
    if den is None or key == "throughput":
        value = num
    else:
        value = None if den == 0 else round(num / den * (100 if unit == "%" else 1), 2)
    return dict(key=key,label=label,unit=unit,value=value,numerator=num,denominator=den,
                numerator_label=numerator_label,denominator_label=denominator_label)

def scope(params):
    clauses = ["w.project_id=?"]
    vals = []
    for field, sql in (("domain","w.domain_id"),("domain_id","w.domain_id"),("cohort","w.cohort"),
                       ("version","w.guideline_version"),("language","u.language"),("client","p.client_id")):
        if params.get(field):
            clauses.append(sql+"=?")
            vals.append(params[field])
    if params.get("risk"):
        clauses.append("EXISTS (SELECT 1 FROM op_findings f JOIN attempts z ON z.id=f.attempt_id WHERE z.task_id=w.id AND f.severity=? AND f.status IN ('open','appealed'))")
        vals.append(params["risk"])
    for field,op in (("start",">="),("end","<=")):
        if params.get(field):
            clauses.append("w.created_at"+op+"?")
            vals.append(str(params[field])+("T23:59:59Z" if field=="end" and len(str(params[field]))==10 else ""))
    return "SELECT w.* FROM work_items w LEFT JOIN users u ON u.id=w.owner_id JOIN projects p ON p.id=w.project_id WHERE "+" AND ".join(clauses),vals

def dashboard(conn,project_id,params=None):
    params=params or {}
    base,vals=scope(params)
    bindings=[project_id,*vals]
    cte="WITH scoped AS ("+base+") "
    def fetch(sql):
        return conn.execute(cte+sql,bindings)
    counts=fetch("SELECT count(*) n,sum(status='accepted') accepted,min(CASE WHEN status IN ('open','submitted','rework','claimed','held','disputed') THEN created_at END) oldest FROM scoped").fetchone()
    accepted=int(counts["accepted"] or 0)
    reviews=fetch(", decided AS ("+decided_tasks(conn)+") SELECT count(*), coalesce(sum(first_pass),0), coalesce(sum(was_returned),0) FROM decided").fetchone()
    attempts=fetch("SELECT count(*),coalesce(sum(CASE WHEN active_minutes>=0 THEN active_minutes END),0),count(CASE WHEN active_minutes>=0 THEN 1 END) FROM scoped w JOIN attempts a ON a.task_id=w.id").fetchone()
    # A reversal offsets its entire source entry on the same project and task.
    # Read indexed source rows once, without materializing the cross-project union.
    has_reversals=conn.execute("SELECT 1 FROM sqlite_master WHERE name='finance_reversals'").fetchone()
    at_clock="(SELECT value FROM world_meta WHERE key='demo_clock')"
    active=" AND NOT EXISTS (SELECT 1 FROM finance_reversals r WHERE r.ledger_id=l.id AND r.event_at<="+at_clock+")" if has_reversals else ""
    active+=" AND l.event_at<="+at_clock
    totals="SELECT l.kind,sum(l.amount_cents) FROM ledger l"
    if vals:
        financial=dict(fetch(totals+" JOIN scoped w ON w.id=l.task_id WHERE 1=1"+active+" GROUP BY l.kind"))
    else:
        financial=dict(conn.execute(totals+" WHERE l.project_id=?"+active+" GROUP BY l.kind",(project_id,)))
    audit=fetch("SELECT coalesce(sum(i.correct),0),count(i.correct) FROM op_items i JOIN scoped w ON w.id=i.task_id WHERE i.selected=1 AND i.audited_at<="+at_clock).fetchone()
    client=fetch(", delivered AS ("+DELIVERED_ITEMS+") SELECT coalesce(sum(decision='accepted'),0),count(decision) FROM delivered").fetchone()
    contract=conn.execute("SELECT target,contract_cents FROM projects WHERE id=?",(project_id,)).fetchone()
    clock=conn.execute("SELECT value FROM world_meta WHERE key='demo_clock'").fetchone()
    cutoff=clock[0] if clock else "2026-12-01T00:00:00Z"
    def parse(s):
        return datetime.fromisoformat(s[:10])
    days=max(0,(parse(cutoff)-parse(counts["oldest"])).days) if counts["oldest"] else None
    pending=fetch("SELECT count(*) FROM scoped w WHERE w.status='submitted' AND EXISTS(SELECT 1 FROM attempts a WHERE a.task_id=w.id) AND NOT EXISTS(SELECT 1 FROM attempts a JOIN reviews r ON r.attempt_id=a.id WHERE a.task_id=w.id AND r.decision IN ('accept','return'))").fetchone()[0]
    cost=financial.get("cost",0)
    rev=financial.get("revenue",0)
    metrics=[metric("throughput",accepted,contract[0]),metric("first_pass_yield",reviews[1],reviews[0]),
             metric("rework_rate",reviews[2],reviews[0]),metric("recognized_revenue",rev,100),
             metric("cost",cost,100),metric("margin",rev-cost,rev),metric("audit_accuracy",audit[0],audit[1]),
             metric("client_acceptance",client[0],client[1]),metric("gross_submissions",attempts[0]),
             metric("handling_time",round(attempts[1],2),attempts[2]),metric("cost_per_accepted",cost/100,accepted),
             metric("pending",pending),metric("backlog_age",days),metric("contract_value",contract[1],100)]
    trend=[dict(r) for r in fetch("""SELECT substr(created_at,1,7) period,count(*) total,sum(status='accepted') accepted,
        sum(status='rework') rework FROM scoped GROUP BY period ORDER BY period""")]
    groups=[dict(r) for r in fetch("""SELECT w.domain_id,d.name domain,w.cohort,w.guideline_version,count(*) total,sum(w.status='accepted') accepted
        FROM scoped w JOIN domains d ON d.id=w.domain_id GROUP BY w.domain_id,w.cohort,w.guideline_version ORDER BY total DESC""")]
    alerts=[dict(r) for r in conn.execute("SELECT id,title,status,batch,reason,next_update,owner_id,'incidents' module FROM op_incidents WHERE project_id=? AND status NOT IN ('verified','closed') ORDER BY id",(project_id,))]
    return dict(metrics=metrics,alerts=alerts,trend=trend,groups=groups,cutoff=cutoff,filters=params,
                period_basis="Task creation cohort. Outcomes and ledger balances reflect the current demo clock. Trend counts show current states by creation month.")

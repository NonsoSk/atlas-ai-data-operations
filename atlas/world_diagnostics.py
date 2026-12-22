"""Source-backed case-mix and within-stratum FPY investigation. No instructor data."""
from datetime import date,timedelta
from .metrics import decided_tasks
from .world import LABEL

WINDOWS={
    "mix":(("reference",97,75),("alert",75,53),("follow_up",53,31)),
    "within_cohort":(("reference",38,21),("alert",21,3),("follow_up",3,0)),
}


def decompose(counts):
    """Symmetric Kitagawa decomposition on strata observed in both windows."""
    old,current=counts["reference"],counts["alert"]
    common=sorted(set(old)&set(current))
    before=sum(old[s][0] for s in common)
    after=sum(current[s][0] for s in common)
    if not before or not after:
        return None,[]
    mix=within=0.0
    parts=[]
    for key in common:
        n0,k0=old[key]
        n1,k1=current[key]
        p0,p1=n0/before,n1/after
        r0,r1=k0/n0,k1/n1
        contribution_mix=(p1-p0)*(r0+r1)/2
        contribution_rate=(r1-r0)*(p1+p0)/2
        mix+=contribution_mix
        within+=contribution_rate
        parts.append({"stratum":key,"reference_n":n0,"reference_first_pass":k0,"alert_n":n1,"alert_first_pass":k1,
                      "reference_weight":p0,"alert_weight":p1,"composition_pp":100*contribution_mix,"within_strata_pp":100*contribution_rate})
    n0=sum(n for n,k in old.values())
    n1=sum(n for n,k in current.values())
    overall=100*(sum(k for n,k in current.values())/n1 - sum(k for n,k in old.values())/n0)
    matched=100*(sum(current[s][1] for s in common)/after - sum(old[s][1] for s in common)/before)
    if abs(matched-100*(mix+within))>1e-8:
        raise ArithmeticError("Decomposition components do not add to the matched difference.")
    return {"overall_pp":overall,"common_support_pp":matched,"composition_pp":100*mix,"within_strata_pp":100*within,
            "reference_coverage":before/n0,"alert_coverage":after/n1,"matched_strata":len(common),
            "unmatched_reference_tasks":n0-before,"unmatched_alert_tasks":n1-after},parts


def diagnose(conn,kind,project_ids):
    """Public, predeclared observation windows; caller supplies session-authorized project scope."""
    if kind not in WINDOWS:
        raise ValueError("Unknown diagnostic comparison.")
    ids=sorted(set(project_ids))
    if not ids or len(ids)>1000 or any(type(i) is not int or i<1 for i in ids):
        raise ValueError("An explicit bounded authorized project scope is required.")
    clock=conn.execute("SELECT value FROM world_meta WHERE key='report_cutoff'").fetchone()
    cutoff=date.fromisoformat(clock[0][:10])
    periods=[(label,(cutoff-timedelta(days=a)).isoformat(),(cutoff-timedelta(days=b)).isoformat()) for label,a,b in WINDOWS[kind]]
    holes=",".join("?" for i in ids)
    cohort=" AND w.cohort='Juniper'" if kind=="within_cohort" else ""
    strata="d.name||' / tier '||w.difficulty" if kind=="within_cohort" else "'Tier '||w.difficulty"
    scope=f"SELECT w.* FROM work_items w WHERE w.project_id IN ({holes}) AND w.created_at>=? AND w.created_at<?"+cohort
    counts={}
    windows=[]
    examples=[]
    by_version=[]
    for label,start,stop in periods:
        sql=f"""WITH scoped AS ({scope}), decisions AS ({decided_tasks(conn)})
        SELECT {strata} stratum,w.guideline_version,count(*) n,sum(f.first_pass) k,
               min(CASE WHEN f.first_pass=0 THEN w.id END) returned_id,min(CASE WHEN f.first_pass=1 THEN w.id END) accepted_id
        FROM decisions f JOIN scoped w ON w.id=f.task_id JOIN domains d ON d.id=w.domain_id
        GROUP BY stratum,w.guideline_version ORDER BY n DESC,stratum"""
        rows=list(conn.execute(sql,[*ids,start,stop]))
        grouped={}
        versions={}
        n=sum(r["n"] for r in rows)
        k=sum(r["k"] for r in rows)
        for r in rows:
            acc=grouped.setdefault(r["stratum"],[0,0]);acc[0]+=r["n"];acc[1]+=r["k"]
            vs=versions.setdefault(r["guideline_version"],[0,0]);vs[0]+=r["n"];vs[1]+=r["k"]
        by_version.extend({"window":label,"guideline_version":v,"decided":nk[0],"first_pass":nk[1]} for v,nk in sorted(versions.items()))
        counts[label]=grouped
        windows.append({"window":label,"start":start,"end_exclusive":stop,"decided":n,"first_pass":k,"rate":k/n if n else None})
        for r in rows[:2]:
            task=r["returned_id"] if label=="alert" else r["accepted_id"]
            if task is None:
                continue
            source=conn.execute("""SELECT w.project_id,w.id task_id,w.status,w.guideline_version,a.id attempt_id,a.evidence,a.submitted_at
                FROM work_items w JOIN attempts a ON a.task_id=w.id WHERE w.id=? AND a.attempt_no=1""",(task,)).fetchone()
            if source:
                examples.append({"window":label,"stratum":r["stratum"],**dict(source)})
    decomposition,parts=decompose(counts)
    start=periods[1][1];stop=periods[-1][2]
    corrections=[dict(row) for row in conn.execute(f"""SELECT w.project_id,w.id task_id,w.cohort,w.guideline_version,
         first.id original_attempt_id,first.submitted_at original_at,first.evidence original_evidence,
         final.id corrected_attempt_id,final.submitted_at corrected_at,final.evidence corrected_evidence
         FROM work_items w JOIN attempts first ON first.task_id=w.id AND first.attempt_no=1
         JOIN attempts final ON final.task_id=w.id AND final.attempt_no>1 AND final.status='accepted'
         WHERE w.project_id IN ({holes}) AND w.created_at>=? AND w.created_at<? {cohort}
         AND EXISTS(SELECT 1 FROM reviews r WHERE r.attempt_id=first.id AND r.decision='return')
         AND EXISTS(SELECT 1 FROM reviews r WHERE r.attempt_id=final.id AND r.decision='accept')
         ORDER BY final.submitted_at DESC,w.id LIMIT 5""",[*ids,start,stop])]
    supported=bool(decomposition and min(windows[0]["decided"],windows[1]["decided"])>=30 and
                   min(decomposition["reference_coverage"],decomposition["alert_coverage"])>=.8)
    interpretation="Insufficient comparable task history to interpret this change."
    if supported:
        delta=decomposition["common_support_pp"]
        composition=decomposition["composition_pp"]
        within=decomposition["within_strata_pp"]
        if delta>=0:
            interpretation="First-pass yield was stable or increased on common support in these windows."
        elif composition<0 and abs(composition)>abs(within):
            interpretation="The larger contribution to the observed decline came from a change in the mix of task strata."
        else:
            interpretation="The larger contribution to the observed decline came from changing acceptance rates within comparable task strata."
    return {"label":LABEL,"kind":kind,"scope_project_ids":ids,"report_cutoff":str(cutoff),
            "stratification":"professional domain and difficulty tier" if kind=="within_cohort" else "difficulty tier",
            "cohort":"Juniper" if kind=="within_cohort" else "all","windows":windows,"decomposition":decomposition,
            "strata":sorted(parts,key=lambda r:-abs(r["within_strata_pp"])-abs(r["composition_pp"])),
            "guideline_counts":by_version,"source_examples":examples,"recovery_examples":corrections,
            "supported":supported,"interpretation":interpretation,
            "limitations":"Creation cohorts use the final observed state of each task. Windows and strata are predeclared. Decomposition is descriptive. Other shifts in demand, staffing or sources can affect the rates. Individual corrections show case recovery; they do not establish population recovery or cause."}

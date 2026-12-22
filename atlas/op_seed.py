"""Idempotent operation fixtures layered on an immutable generated baseline."""
from pathlib import Path
from .op_common import *
from .workflows import create_task
from .releases import freeze,audit_item,publish,release_gates
from .world_assets import task_source,correct_answer

def init_ops(c):
    folder=Path(__file__).resolve().parents[1]/"migrations"
    for name in ("020_operations.sql","070_blind_assignments.sql","080_language_consent.sql"):
        c.executescript((folder/name).read_text())

def provision_demo(c,password):
    need(isinstance(password,str) and len(password)>=8,"Local password must contain at least eight characters.")
    for r in c.execute("SELECT role,id FROM users ORDER BY role,id"):
        count=c.execute("SELECT count(*) FROM op_accounts a JOIN users u ON u.id=a.user_id WHERE u.role=?",(r['role'],)).fetchone()[0]
        if count>=(2 if r['role'] in ('reviewer','client','contributor','expert') else 1):
            continue
        login=r["role"] if count==0 else r["role"]+str(count+1)
        if not c.execute("SELECT 1 FROM op_accounts WHERE user_id=?",(r["id"],)).fetchone():
            c.execute("INSERT INTO op_accounts VALUES(?,?,?)",(r["id"],login,hash_password(password)))
    c.commit()

def seed_ops(c):
    # Historical regression revision predates the independently proposed interactive pilot.
    c.execute("""INSERT OR IGNORE INTO op_versions(project_id,revision,change_id,schema_json,guideline,rubric,pilot_cohort,created_at)
        SELECT project_id,2,NULL,'{"required":["answer","evidence"]}',
        'Juniper pilot: attach a file and an explicit source range to each tool result.',
        'Require file identity, matching values and a replayable range. Escalate ambiguous references.',
        'Juniper',min(created_at) FROM work_items WHERE guideline_version=2 GROUP BY project_id""")
    if c.execute("SELECT 1 FROM op_briefs LIMIT 1").fetchone():
        # Backfill the two original, still-unedited client-approved milestones on older demo copies.
        c.execute("""INSERT OR IGNORE INTO op_milestone_sharing
            SELECT m.id,(SELECT min(id) FROM users WHERE role='lead'),p.start_at,1
            FROM op_milestones m JOIN projects p ON p.id=m.project_id WHERE m.version=1
            AND m.title IN ('Evidence pilot handoff','Client acceptance decision')
            AND ((m.title='Evidence pilot handoff' AND m.criterion='Signed audit and immutable consumer package.')
              OR (m.title='Client acceptance decision' AND m.criterion='Client records a decision on each release item.'))
            AND NOT EXISTS(SELECT 1 FROM op_events e WHERE e.resource='projects' AND e.resource_id=m.id AND e.action='create')""")
        return
    admin={"id":first(c,"admin"),"role":"admin"}
    lead={"id":first(c,"lead"),"role":"lead"}
    qa={"id":first(c,"qa"),"role":"qa"}
    now=clock(c)
    c.execute("""INSERT OR IGNORE INTO op_members SELECT u.id,p.id FROM users u CROSS JOIN projects p
       WHERE u.role!='client' OR u.client_id=p.client_id""")
    c.execute("INSERT OR IGNORE INTO op_quotas SELECT * FROM world_quotas")
    c.execute("INSERT OR IGNORE INTO op_skills SELECT user_id,skill_domain,1,hours_week FROM world_workers WHERE end_at IS NULL")
    for pr in c.execute("SELECT * FROM projects ORDER BY id"):
        p=pr["id"]
        buyer=c.execute("SELECT id FROM users WHERE role='client' AND client_id=?",(pr["client_id"],)).fetchone()[0]
        initial={"request":"Create examples of agents completing office work.","ambiguities":["What constitutes completion?","How should tools be evidenced?"]}
        agreement={"owner":"Project lead","consumer":"Synthetic research client's evaluation team","use_case":"Reconcile invoices, query databases, analyze spreadsheets and produce decision reports.","target":pr['target'],
          "duration_weeks":8,"required":["source reference","answer","tool evidence"],"tools":["spreadsheet","sql","document","browser","annotation","python"],
          "tool_family_map":{"chart":"annotation","image":"annotation","audio":"annotation","screen":"annotation"},"files":["CSV","JSONL","Parquet","XLSX","TXT","PNG","WAV"],"diversity":"Contracted domain quota table; template-group disjoint splits.",
          "shortcuts":"No copied references, unsupported completion claims or fabricated evidence.","missing_evidence":"Return for correction. Never auto-accept.",
          "audit":"Predeclare a simple random 500 from the frozen snapshot or a census for ≤500. Require 98% one-sided 95% Wilson lower bound, exact fraction for census.",
          "release_scopes":{"pilot":f"Evidence pilot requires one accepted demonstration in domain {pr['domain_id']}.","contract":"Meet every agreed domain quota."},
          "billing":"USD integer cents, bill each distinct accepted task once; round per-task contract allocation half-up."}
        agreement.update(input_examples='A three-line signed invoice, read-only inventory database and decision memo.',
          required_schema='Answer, source reference, tool and version-required evidence range.',instructions='Read the pinned rubric, use permitted tools and preserve the source.',
          edge_cases='Negative credits, empty result sets and missing receipts.',service_levels='Eight-week target with a named next-update time during holds.',
          budget=f"USD {pr['contract_cents']/100:,.0f} simulated contract",acceptance_tests='Validate schema, reviews, rights, quotas, split separation and independent accuracy.',
          contacts=c.execute("SELECT name FROM users WHERE id=?",(buyer,)).fetchone()[0])
        ins(c,"op_briefs",project_id=p,revision=1,status="superseded",content=js(initial),created_at=pr["start_at"],approved_by=None)
        ins(c,"op_briefs",project_id=p,revision=2,status="approved",content=js(agreement),created_at=pr["start_at"],approved_by=buyer)
        ins(c,"op_versions",project_id=p,revision=1,change_id=None,schema_json=js({"required":["answer","evidence"]}),guideline="Cite source and range, including credits.",rubric="Accept only a complete and supported reconciliation.",pilot_cohort="All",created_at=pr["start_at"])
        ins(c,"op_changes",project_id=p,title="Capture the source range for each tool result",downstream="Replay tool evidence during independent model evaluation.",status="requested")
        mid=ins(c,"op_milestones",project_id=p,title="Evidence pilot handoff",status="active",owner_id=lead["id"],due_at=shift(now,days=3),criterion="Signed audit and immutable consumer package.",raci="Lead accountable · QA responsible · Client consulted")
        cid=ins(c,"op_milestones",project_id=p,title="Client acceptance decision",status="planned",owner_id=buyer,due_at=shift(now,days=5),dependency_id=mid,criterion="Client records a decision on each release item.",raci="Client accountable · Lead consulted")
        c.executemany("INSERT OR IGNORE INTO op_milestone_sharing VALUES(?,?,?,1)",[(mid,lead["id"],pr["start_at"]),(cid,lead["id"],pr["start_at"])])
    p=1
    signed=ins(c,"op_changes",project_id=p,title="Product versus Engineering · phase the evidence migration",downstream="Preserve replay compatibility across the two ingestion cohorts.",status="approved",clarification="Product wants uniform fields before delivery; Engineering needs time for ingestion and retraining.",cost_cents=90000,days=1,immediate="Replace all fields now; modeled $2,200 and three working days.",phased="Pilot one cohort; modeled $900 and one working day.",decision="Run the phased pilot and compare recovery with the unaffected cohort.",signed_by=first(c,"client"))
    event(c,p,{"id":first(c,"client"),"role":"client"},"sign","requirements",signed,"Synthetic client approved the bounded pilot.")
    inc=ins(c,"op_incidents",project_id=p,title="Tool evidence drift in the Juniper batch",status="held",owner_id=lead["id"],batch="Juniper",reason="Missing source ranges appeared in recent submissions. Compare work by cohort, domain and guideline before attributing cause.",next_update=shift(now,hours=12),due_at=shift(now,days=2))
    ins(c,"op_actions",project_id=p,incident_id=inc,title="Inspect independent reviewer evidence and rerun the held sample",owner_id=qa["id"],status="assigned",due_at=shift(now,days=1),created_at=now)
    ins(c,"op_incidents",project_id=p,title="Investigate rising complexity in the incoming queue",status="investigating",owner_id=lead["id"],batch="Meridian",reason="Compare within-domain first-pass yields and domain mix before changing reviewer guidance.",next_update=shift(now,days=1),due_at=shift(now,days=4))
    ins(c,"op_enrollments",project_id=p,name="Lumi Fen",domain_id=1,language="en",stage="trial",owner_id=first(c,"operations"),reason="Complete the signed invoice reconciliation trial.")
    disputed=c.execute("SELECT a.id FROM attempts a JOIN work_items w ON w.id=a.task_id WHERE w.project_id=? AND a.status='disputed' ORDER BY a.id LIMIT 25",(p,)).fetchall()
    for r in disputed:
        ins(c,"op_disputes",project_id=p,attempt_id=r[0],status="open",decision="",reason="Conflicting independent evidence judgments.",created_at=now)
    for r in c.execute("SELECT a.id FROM attempts a JOIN work_items w ON w.id=a.task_id WHERE w.project_id=? AND trim(a.evidence)='' ORDER BY a.id LIMIT 40",(p,)):
        ins(c,"op_findings",project_id=p,attempt_id=r[0],rule="tool-evidence-v1",severity="critical",evidence="The submitted demonstration has no tool reference.",status="open")
    sp=ins(c,"op_speakers",project_id=p,alias="Simulated reader 01",language="English",dialect="Synthetic text",purpose="Sandbox intent evaluation",consent_version=1,consent_status="active",split="train")
    ins(c,"op_samples",project_id=p,speaker_id=sp,transcript="Show the invoice balance.",translation="Show the invoice balance.",intent="query_balance",source="Synthetic text fixture",status="unverified",created_by=lead["id"])
    from .language_collection import parse_audio,put_audio
    # A tone is a time-alignment fixture and carries no spoken words.
    tone=Path(__file__).resolve().parents[1]/"fixtures/media/signal.wav"
    if tone.exists():
        sid=ins(c,"op_samples",project_id=p,speaker_id=sp,transcript="[tone]",translation="[tone]",intent="audio calibration",source="Generated sine tone; no spoken language",status="unverified",created_by=lead["id"])
        data,ms=parse_audio(base64.b64encode(tone.read_bytes()).decode())
        put_audio(c,sid,data,ms)
        ins(c,"op_language_lineage",sample_id=sid,parent_id=None,required_reviews=2)
    profile=json.loads(c.execute("SELECT value FROM world_meta WHERE key='generator_config'").fetchone()[0]).get("profile")
    if profile not in ("full","stress"):
        domain=c.execute("SELECT domain_id FROM projects WHERE id=1").fetchone()[0]
        create_task(c,lead,p,dict(title="Reconcile the Northstar invoice credit",domain_id=domain,due_at=shift(now,days=3),kind="spreadsheet",cohort="Harbor"))
        eligible=[r[0] for r in c.execute("""SELECT w.id FROM work_items w JOIN attempts a ON a.task_id=w.id WHERE w.project_id=1 AND w.domain_id=? AND w.status='accepted' AND a.status='accepted' AND trim(a.evidence)!='' AND w.cohort!='Juniper' AND NOT EXISTS(SELECT 1 FROM world_deliveries d WHERE d.attempt_id=a.id AND d.client_decision='returned') AND EXISTS(SELECT 1 FROM reviews v WHERE v.attempt_id=a.id AND v.decision='accept') ORDER BY w.id LIMIT 3""",(domain,))]
        if eligible:
            rid=freeze(c,lead,p,{"name":"Office evidence pilot","task_ids":eligible,"scope":"pilot"})["id"]
            seed_value=json.loads(c.execute("SELECT value FROM world_meta WHERE key='generator_config'").fetchone()[0])["seed"]
            for tid in eligible:
                work=record(c,"work_items",tid,p)
                _,source=task_source(c,work)
                expected=correct_answer((work["template_id"]-1)%8,source["case"],seed_value)
                claim=c.execute("SELECT answer,evidence FROM attempts WHERE task_id=? ORDER BY attempt_no DESC LIMIT 1",(tid,)).fetchone()
                correct=claim["answer"].endswith(expected) and source["file"] in claim["evidence"]
                audit_item(c,qa,p,dict(record_id=rid,task_id=tid,outcome="correct" if correct else "incorrect",reason="Synthetic census decision computed by replaying case "+str(source["case"])+" against the signed source and citation."))
            if release_gates(c,p,rid)["passed"]:
                publish(c,lead,p,dict(record_id=rid,reason="Seeded independent census and pilot quotas satisfied."))
        bad=c.execute("SELECT w.id FROM work_items w JOIN attempts a ON a.task_id=w.id WHERE w.project_id=? AND w.status!='accepted' ORDER BY w.id LIMIT 1",(p,)).fetchone()
        if bad:
            freeze(c,lead,p,{"name":"Quarantined evidence pilot","task_ids":[bad[0]],"scope":"pilot","reason":"Deliberately failing release for gate verification."})
    event(c,p,admin,"initialize","projects",1,"Northstar sandbox initialized from a signed synthetic population.")
    c.commit()

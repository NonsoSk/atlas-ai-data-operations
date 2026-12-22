"""Exercise authenticated sessions against a real, isolated SQLite store."""
import concurrent.futures
import hashlib
import io
import json
import zipfile
import pytest
from atlas.world import connect,init_db,seed
from atlas.operations import init_ops,seed_ops,provision_demo,dispatch,ApiError
from atlas.releases import wilson_lower

@pytest.fixture(scope="module")
def base(tmp_path_factory):
    path=tmp_path_factory.mktemp("ops")/"atlas.sqlite"
    c=connect(path)
    init_db(c);seed(c,profile="tiny");init_ops(c);seed_ops(c);provision_demo(c,"local-testing-only")
    c.close()
    return path

@pytest.fixture()
def app(base,tmp_path):
    path=tmp_path/"test.sqlite"
    origin=connect(base)
    c=connect(path)
    origin.backup(c);origin.close()
    sessions={}
    def request(role,method,path_,body=None,params=None):
        if role not in sessions:sessions[role]=dispatch(c,"POST","/login",{},{"login":role,"password":"local-testing-only"})["token"]
        return dispatch(c,method,path_,params or {},body or {},sessions[role])
    def post(role,module,action,**body):
        return request(role,"POST",f"/modules/{module}/actions/{action}",body)
    yield c,request,post,sessions,path
    c.close()

def test_project_lead_account_display_name(app):
    c, request, _, sessions, _ = app
    lead = request("lead", "GET", "/me")["user"]
    assert lead["name"] == "Emmanuel Ibe"
    assert c.execute("SELECT name FROM users WHERE id=?", (lead["id"],)).fetchone()[0] == "Ari Lake 001"

    admin = request("admin", "GET", "/me")["user"]
    assert admin["name"] == c.execute("SELECT name FROM users WHERE id=?", (admin["id"],)).fetchone()[0]

    c.execute("UPDATE users SET name=? WHERE id=?", ("Custom lead", lead["id"]))
    assert dispatch(c, "GET", "/me", session=sessions["lead"])["user"]["name"] == "Custom lead"

def test_workflow_and_download(app):
    c,req,post,sessions,path=app
    domain=c.execute("SELECT domain_id FROM projects WHERE id=1").fetchone()[0]
    tid=post("lead","tasks","create",title="Verify signed credit",domain_id=domain,due_at="2026-12-10")["id"]
    body=dict(record_id=tid,version=1,request_id="claim-it")
    assert post("contributor","tasks","claim",**body)==post("contributor","tasks","claim",**body)
    with pytest.raises(ApiError) as stale:post("contributor2","tasks","claim",record_id=tid,version=1)
    assert stale.value.status==409
    def submit(version,answer):
        return post("contributor","tasks","submit",record_id=tid,version=version,active_minutes=30,evidence="northstar-ledger.csv!B2:B4",tool="spreadsheet",answer=answer)["attempt_id"]
    wrong=submit(2,"20800")
    assert c.execute("SELECT count(*) FROM op_findings WHERE attempt_id=? AND severity='critical'",(wrong,)).fetchone()[0]>=1
    with pytest.raises(ApiError):post("reviewer","review","vote",record_id=wrong,decision="accept",reason="Unchecked",evidence="B2")
    post("reviewer","review","vote",record_id=wrong,decision="return",reason="The credit is omitted.",evidence="B4")
    ok=submit(4,"19550")
    post("reviewer","review","vote",record_id=ok,decision="accept",reason="Signed total reconciles.",evidence="B2:B4")
    rid=post("lead","datasets","freeze",name="Workflow proof",task_ids=[tid],scope="pilot")["id"]
    with pytest.raises(ApiError):post("lead","datasets","publish",record_id=rid,reason="Skip audit")
    post("qa","datasets","audit",record_id=rid,task_id=tid,outcome="correct",reason="Independent source check.")
    post("lead","datasets","publish",record_id=rid,reason="Census passes.")
    data=req("client","GET",f"/package/{rid}").data
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        record=json.loads(z.read("records.jsonl"))
        assert record['task_id']==tid and record['attempt_id']==ok and record['answer']=="19550"
        for line in z.read("SHA256SUMS").decode().splitlines():
            sha,file=line.split("  ")
            assert hashlib.sha256(z.read(file)).hexdigest()==sha
    post("client","client","feedback",record_id=rid,task_id=tid,decision="rejected",reason="Use explicit currency evidence.")
    ok2=submit(7,"19550")
    post("reviewer","review","vote",record_id=ok2,decision="accept",reason="Revision valid.",evidence="Signed range B2:B4")
    rid2=post("lead","datasets","freeze",name="Workflow proof",parent_id=rid,task_ids=[tid],scope="pilot")["id"]
    assert req("lead","GET",f"/modules/datasets/{rid2}")["fields"]["changes_from_parent"]["corrected"][0]["new_attempt"]==ok2
    post("qa","datasets","audit",record_id=rid2,task_id=tid,outcome="correct",reason="Checked updated record.")
    post("lead","datasets","publish",record_id=rid2,reason="Corrected census.")
    feedback=dict(record_id=rid2,task_id=tid,decision="accepted",reason="Meets contract.",request_id="customer-response")
    assert post("client","client","feedback",**feedback)==post("client","client","feedback",**feedback)
    assert req("client","GET",f"/package/{rid}").data==data
    restart=connect(path)
    assert dispatch(restart,"GET","/me",{}, {},sessions["client"])["user"]["role"]=="client"
    assert restart.execute("SELECT count(*) FROM ledger WHERE task_id=? AND kind='revenue'",(tid,)).fetchone()[0]==1
    restart.close()

def test_views_and_authorization(app):
    c,req,post,sessions,path=app
    for role in ("lead","admin","operations","client","qa","expert","contributor","reviewer","finance","executive"):
        me=req(role,"GET","/me")
        for m in me["modules"]:
            slug=m["slug"]
            if slug=="dashboard":
                assert req(role,"GET","/dashboard")["metrics"]
                continue
            page=req(role,"GET","/modules/"+slug)
            if page["rows"]:
                assert req(role,"GET",f"/modules/{slug}/{page['rows'][0]['id']}")["fields"]
    project2=c.execute("SELECT p.id FROM projects p WHERE p.client_id=2").fetchone()[0]
    for path_ in ("/dashboard","/modules/client","/modules/projects","/modules/requirements","/package/1"):
        with pytest.raises(ApiError):req("client","GET",path_,params={"project_id":project2,"q":"secret"})
    for path_ in ("/dashboard","/modules/tasks","/modules/finance","/modules/audit","/modules/quality"):
        with pytest.raises(ApiError):req("client","GET",path_)
    with pytest.raises(ApiError):post("contributor","incidents","declare")
    me=req("lead","GET","/me")
    req("lead","POST","/logout")
    with pytest.raises(ApiError):dispatch(c,"GET","/me",{}, {},sessions["lead"])

def test_change_training_and_pinning(app):
    c,req,post,_,_=app
    rid=post("client","requirements","request",title="Add an evidence digest",downstream="Verify the exact source bytes.")["id"]
    post("lead","requirements","clarify",record_id=rid,version=1,clarification="Use file-level digests.")
    post("lead","requirements","estimate",record_id=rid,version=2,cost_cents=12000,days=1,immediate="Full retraining, 3 days",phased="Pilot, 1 day",decision="Phase the evidence field.")
    post("client","requirements","sign",record_id=rid,version=3)
    cohort=c.execute("SELECT cohort FROM users WHERE role='contributor' ORDER BY id LIMIT 1").fetchone()[0]
    old=post("lead","tasks","create",title="Before the pilot",domain_id=1,due_at="2026-12-12",cohort=cohort)["id"]
    old_version=c.execute("SELECT guideline_version FROM work_items WHERE id=?",(old,)).fetchone()[0]
    post("lead","requirements","pilot",record_id=rid,version=4,cohort=cohort,schema_field="source_digest",guideline="Capture file digest",rubric="Verify file digest")
    new=post("lead","tasks","create",title="During the pilot",domain_id=1,due_at="2026-12-12",cohort=cohort)["id"]
    new_version=c.execute("SELECT guideline_version FROM work_items WHERE id=?",(new,)).fetchone()[0]
    assert new_version>old_version and c.execute("SELECT guideline_version FROM work_items WHERE id=?",(old,)).fetchone()[0]==old_version
    post("lead","tasks","migrate",record_id=old,version=1,revision=new_version,reason="Authorized change.")
    train=req("contributor","GET","/modules/workforce")["rows"]
    assert train
    post("contributor","tasks","claim",record_id=new,version=1)
    fields=req("contributor","GET",f"/modules/tasks/{new}")["actions"]
    assert any(x.get("key")=="source_digest" for a in fields for x in a.get("fields",[]))
    input_=dict(record_id=new,version=2,answer="19550",evidence="B2:B4",tool="spreadsheet",active_minutes=8)
    with pytest.raises(ApiError):post("contributor","tasks","submit",**input_)
    aid=post("contributor","tasks","submit",**input_,source_digest="source-receipt-841")["attempt_id"]
    pinned=c.execute("SELECT fields_json FROM op_attempt_contract WHERE attempt_id=?",(aid,)).fetchone()
    assert json.loads(pinned[0])["source_digest"]=="source-receipt-841"
    post("contributor","workforce","complete-training",training_id=train[0]["id"],reason="Pilot exercise complete.")

def test_concurrent_claims(app):
    _,req,post,sessions,path=app
    tid=post("lead","tasks","create",title="Concurrent claims",domain_id=1,due_at="2026-12-12")["id"]
    for login in ("contributor","contributor2"):req(login,"GET","/me")
    def claim(login):
        c=connect(path)
        try:
            dispatch(c,"POST","/modules/tasks/actions/claim",{},dict(record_id=tid,version=1),sessions[login]); return 200
        except ApiError as e:
            return e.status
        finally:c.close()
    with concurrent.futures.ThreadPoolExecutor(2) as ex:assert sorted(ex.map(claim,("contributor","contributor2")))==[200,409]
def test_wilson_known_answers():
    assert wilson_lower(500,500)>=.98 and wilson_lower(480,500)<.98
    assert wilson_lower(0,0) is None

def test_bulk_notes_attachments_and_expiration(app):
    c,req,post,_,_=app
    data="title,domain_id,due_at\nLate,99999,2026-12-15\n"
    errors=post("lead","tasks","preview",csv=data)
    assert errors["errors"][0]["line"]==2
    with pytest.raises(ApiError):post("lead","tasks","import",csv=data)
    data="title,domain_id,due_at\nIndependent source,1,2026-12-15\nSecond source,2,2026-12-10"
    with pytest.raises(ApiError):post("lead","tasks","import",csv=data)
    assert post("lead","tasks","preview",csv=data)["errors"]==[]
    first,other=post("lead","tasks","import",csv=data)["ids"]
    uid=req("contributor","GET","/me")['user']['id']
    post("lead","tasks","assign",record_id=first,version=1,owner_id=uid,reason="Match skill")
    post("contributor","tasks","draft",record_id=first,version=2,content="Recovered source notes.")
    post("contributor","tasks","comment",record_id=first,comment="Please confirm source range.")
    d=req("contributor","GET",f"/modules/tasks/{first}")["fields"]
    assert d["draft"]["content"]=="Recovered source notes." and d["comments"]
    with pytest.raises(ApiError):post("contributor","tasks","attach",record_id=first,version=3,filename="../unsafe.txt",base64="Y2VsbA==")
    with pytest.raises(ApiError):post("contributor","tasks","attach",record_id=first,version=3,filename="source.wav",base64="Y2VsbA==")
    aid=post("contributor","tasks","attach",record_id=first,version=3,filename="source.txt",base64="Y2VsbA==")["attachment_id"]
    assert req("contributor","GET",f"/attachments/{aid}").data==b"cell"
    with pytest.raises(ApiError):req("contributor2","GET",f"/attachments/{aid}")
    post("admin","audit","advance",hours=9,reason="Expire assignment lease.")
    with pytest.raises(ApiError):post("contributor","tasks","draft",record_id=first,version=3,content="stale")
    post("contributor2","tasks","claim",record_id=first,version=3)
    assert req("contributor2","GET",f"/modules/tasks/{first}")["fields"].get('draft') is None

def test_blind_assignment_conflicts_eligibility_and_expiry(app):
    c,req,post,sessions,path=app
    title="Independent review lease regression"
    tid=post("lead","tasks","create",title=title,domain_id=1,kind="text classification",
             required_reviews=1,due_at="2026-12-12")["id"]
    post("contributor","tasks","claim",record_id=tid,version=1)
    aid=post("contributor","tasks","submit",record_id=tid,version=2,answer="escalate",
             evidence="Policy clause 2",tool="document",active_minutes=15)["attempt_id"]
    route=f"/modules/review/{aid}"
    voters=("reviewer","reviewer2")
    for login in voters:
        detail=req(login,"GET",route)
        assert "your_assignment" not in detail["fields"]
        assert "reserve" in {a["id"] for a in detail["actions"]}
    # Separate authenticated connections contend for a single seat.
    def reserve(login):
        local=connect(path)
        try:
            dispatch(local,"POST","/modules/review/actions/reserve",{},
                     {"record_id":aid},sessions[login])
            return 200
        except ApiError as exc:
            return exc.status
        finally:
            local.close()
    with concurrent.futures.ThreadPoolExecutor(2) as executor:
        statuses=list(executor.map(reserve,voters))
    assert sorted(statuses)==[200,409]
    winner,other=voters[statuses.index(200)],voters[statuses.index(409)]
    owned=req(winner,"GET",route)
    first=owned["fields"]["your_assignment"]["id"]
    assert "unreserve" in {a["id"] for a in owned["actions"]}
    assert "reviewer_id" not in owned["fields"]["your_assignment"]
    assert post(winner,"review","reserve",record_id=aid)["assignment_id"]==first
    assert req(other,"GET","/modules/review",params={"q":title})["total"]==0
    with pytest.raises(ApiError) as hidden:req(other,"GET",route)
    assert hidden.value.status==404
    decision=dict(record_id=aid,decision="accept",reason="Source checked.",evidence="Policy clause 2")
    with pytest.raises(ApiError) as occupied:post(other,"review","vote",**decision)
    assert occupied.value.status==409
    with pytest.raises(ApiError):post(other,"review","unreserve",record_id=aid)
    with pytest.raises(ApiError):post(winner,"review","unreserve",record_id=aid,project_id=2)
    with pytest.raises(ApiError):post("contributor","review","reserve",record_id=aid)
    post(winner,"review","unreserve",record_id=aid)
    post(other,"review","reserve",record_id=aid)
    post("admin","audit","advance",hours=3,reason="Expire the blind review slot.")
    next_id=post(winner,"review","reserve",record_id=aid)["assignment_id"]
    # Move only the stored system deadline to model idle wall clock time in this fixture.
    c.execute("UPDATE op_blind_assignments SET system_expires='2000-01-01T00:00:00Z' WHERE id=?",(next_id,))
    c.commit()
    assert req(other,"GET","/modules/review",params={"q":title})["total"]==1
    elected=post(other,"review","reserve",record_id=aid)["assignment_id"]
    worker=req(other,"GET","/me")["user"]["id"]
    now=c.execute("SELECT value FROM world_meta WHERE key='demo_clock'").fetchone()[0][:10]
    from datetime import date,timedelta
    start=date.fromisoformat(now)-timedelta(days=1)
    end=start+timedelta(days=3)
    post("lead","workforce","schedule",worker_id=worker,start_at=start.isoformat(),end_at=end.isoformat(),hours=0,reason="Reviewer unable to attend.")
    assert req(other,"GET","/modules/review",params={"q":title})["total"]==0
    with pytest.raises(ApiError) as restricted:post(other,"review","vote",**decision)
    assert restricted.value.status==403
    post(other,"review","unreserve",record_id=aid)
    assert post(winner,"review","vote",**decision)["status"]=="accepted"
    assert req(winner,"GET","/modules/review",params={"q":title})["total"]==0
    records=c.execute("SELECT status,review_id FROM op_blind_assignments WHERE attempt_id=? ORDER BY id",(aid,)).fetchall()
    assert [r["status"] for r in records]==["released","expired","expired","released","completed"]
    assert c.execute("SELECT attempt_id FROM reviews WHERE id=?",(records[-1]["review_id"],)).fetchone()[0]==aid
    assert c.execute("SELECT status FROM op_blind_assignments WHERE id=?",(elected,)).fetchone()[0]=="released"

def test_blind_review_and_appeal(app):
    _,req,post,_,_=app
    tid=post("lead","tasks","create",title="Borderline policy",domain_id=1,kind="text classification",required_reviews=2,due_at="2026-12-10")["id"]
    post("contributor","tasks","claim",record_id=tid,version=1)
    aid=post("contributor","tasks","submit",record_id=tid,version=2,answer="escalate",evidence="Policy §2",tool="document",active_minutes=22)["attempt_id"]
    post("reviewer","review","annotate",record_id=aid,kind="evidence spans",reference="2-15",value="policy phrase",confidence=80)
    assert post("reviewer","review","vote",record_id=aid,decision="accept",reason="Reviewer A private reason",evidence="Clause 2")["status"]=="submitted"
    blind=req("reviewer2","GET",f"/modules/review/{aid}")
    assert "Reviewer A private reason" not in json.dumps(blind)
    for role in ("expert","qa"):
        assert "Reviewer A private reason" not in json.dumps(req(role,"GET",f"/modules/review/{aid}"))
    assert req("qa","GET","/modules/audit",params={"q":"Reviewer A private reason"})["total"]==0
    assert post("reviewer2","review","vote",record_id=aid,decision="return",reason="Second anchor applies",evidence="Clause 3")["status"]=="disputed"
    row=next(x for x in req("expert","GET","/modules/adjudication",params={"page_size":100})['rows'] if x["attempt_id"]==aid)
    rid=row['id']
    votes=req("expert","GET",f"/modules/adjudication/{rid}")["fields"]["anonymous_votes"]
    assert len(votes)==2 and all("reviewer_id" not in v for v in votes)
    post("expert","adjudication","decide",record_id=rid,version=1,decision="accept",evidence="Clause 2",reason="Exception is supported.")
    post("contributor","adjudication","appeal",record_id=rid,version=2,reason="Clarify the next pilot anchor.")
    assert req("expert","GET",f"/modules/adjudication/{rid}")["fields"]["status"]=="appealed"
    with pytest.raises(ApiError):post("expert","adjudication","decide",record_id=rid,version=3,decision="accept",reason="First expert trying own appeal",evidence="Clause A")
    post("expert2","adjudication","decide",record_id=rid,version=3,decision="return",reason="Independent appeal found exception incomplete.",evidence="Clause C")
    preserved=req("expert","GET",f"/modules/adjudication/{rid}")["fields"]["expert_decisions"]
    assert [j["decision"] for j in preserved]==["accept","return"]

def test_consent_and_immutable_rollback(app):
    c,req,post,_,_=app
    # Generate a verified fictional text sample and include its lineage in a real frozen pilot.
    sid=post("lead","datasets","speaker",alias="Synthetic reader two",language="English",dialect="Synthetic text",purpose="Sandbox intent classifier and client release",client_release_consent=True,consent_version=1)["id"]
    item=post("lead","datasets","sample",speaker_id=sid,transcript="Find the due date",translation="Find the due date",intent="lookup",source="Mock text")["id"]
    post("expert","datasets","verify-sample",sample_id=item,reason="Synthetic transcript matches source.")
    domain=c.execute("SELECT domain_id FROM projects WHERE id=1").fetchone()[0]
    tid=post("lead","tasks","create",title="Release consent case",domain_id=domain,due_at="2026-12-12")["id"]
    post("contributor","tasks","claim",record_id=tid,version=1)
    aid=post("contributor","tasks","submit",record_id=tid,version=2,answer="19550",evidence="B2:B4",tool="spreadsheet",active_minutes=6)["attempt_id"]
    post("reviewer","review","vote",record_id=aid,decision="accept",evidence="B2:B4",reason="Range correct")
    rid=post("lead","datasets","freeze",name="Consent test",task_ids=[tid],sample_ids=[item])["id"]
    post("qa","datasets","audit",record_id=rid,task_id=tid,outcome="correct",reason="Sample checked")
    post("lead","datasets","publish",record_id=rid,reason="Pilot census passed")
    before=req("client","GET",f"/package/{rid}").data
    post("operations","datasets","withdraw",speaker_id=sid,reason="Simulated consent withdrawn.")
    assert req("client","GET",f"/modules/client/{rid}")["fields"]["remediation"]
    with pytest.raises(ApiError):req("client","GET",f"/package/{rid}")
    with pytest.raises(ApiError):post("lead","datasets","freeze",name="Further export",task_ids=[tid],sample_ids=[item])
    with pytest.raises(ApiError):post("lead","datasets","sample",speaker_id=sid,transcript="X",translation="X",intent="lookup",source="Text")
    post("lead","datasets","rollback",record_id=rid,reason="Withdrawal remediation.")
    assert c.execute("SELECT package FROM op_releases WHERE id=?",(rid,)).fetchone()[0]==before
    with pytest.raises(Exception,match="immutable published package"):
        c.execute("UPDATE op_releases SET package=X'00' WHERE id=?",(rid,))

def test_release_gate_fails_audit_and_duplicate_freeze(app):
    c,req,post,_,_=app
    failing=c.execute("SELECT id FROM op_releases WHERE name='Quarantined evidence pilot'").fetchone()[0]
    gate=req("lead","GET",f"/modules/datasets/{failing}")["fields"]["release_gates"]
    assert not gate["passed"] and any(not ck["passed"] and ck["remedy"] for ck in gate["checks"])
    tid=c.execute("SELECT task_id FROM op_items WHERE release_id=?",(failing,)).fetchone()[0]
    post("qa","datasets","audit",record_id=failing,task_id=tid,outcome="incorrect",reason="Missing contract evidence.")
    with pytest.raises(ApiError):post("qa","datasets","audit",record_id=failing,task_id=tid,outcome="correct",reason="Attempt to overwrite")
    with pytest.raises(ApiError):post("lead","datasets","freeze",name="Rename to retry",task_ids=[tid])
    with pytest.raises(ApiError):post("lead","datasets","publish",record_id=failing,reason="No bypass")
    with pytest.raises(ApiError):req("client","GET",f"/modules/client/{failing}")

def test_qualification_appeal_schedule_and_allocation(app):
    c,req,post,_,_=app
    worker=req("contributor","GET","/me")['user']
    uid=worker['id']
    dom=c.execute("SELECT skill_domain FROM world_workers WHERE user_id=?",(uid,)).fetchone()[0]
    rid=post("lead","workforce","assess",worker_id=uid,domain_id=dom,reason="Initial skill check")["id"]
    assessment=req("contributor","GET","/modules/workforce")['summary']['assessments'][0]
    assert assessment['id']==rid and assessment['correct'] is None
    post("contributor","workforce","answer-assessment",assessment_id=rid,value=0,evidence="B2:B4")
    post("lead","workforce","qualification",worker_id=uid,domain_id=dom,qualification="restricted",reason="Reviewed signed total mismatch.",evidence="Range B2:B4.")
    tid=post("lead","tasks","create",title="Qualified assignment",domain_id=dom,due_at="2026-12-10")["id"]
    with pytest.raises(ApiError):post("contributor","tasks","claim",record_id=tid,version=1)
    post("contributor","workforce","appeal-restriction",domain_id=dom,version=1,reason="Independent review requested.")
    with pytest.raises(ApiError):post("lead","workforce","qualification",worker_id=uid,domain_id=dom,qualification="qualified",version=2,reason="Self appeal review")
    post("operations","workforce","qualification",worker_id=uid,domain_id=dom,qualification="qualified",version=2,reason="Human review of corrected evidence.")
    post("lead","workforce","schedule",worker_id=uid,start_at="2026-11-30",end_at="2026-12-03",hours=0,reason="Approved absence.")
    with pytest.raises(ApiError):post("contributor","tasks","claim",record_id=tid,version=1)
    with pytest.raises(ApiError):post("lead","workforce","schedule",worker_id=uid,start_at="2026-12-01",end_at="2026-12-04",hours=4,reason="overlap")
    post("admin","audit","advance",hours=72,reason="Next shift begins")
    lang=c.execute("SELECT language FROM users WHERE id=?",(uid,)).fetchone()[0]
    post("operations","workforce","allocate",task_id=tid,version=1,language=lang)
    assert req("lead","GET",f"/modules/tasks/{tid}")["fields"]["status"]=="claimed"

def test_incident_risk_milestones_and_change_validation(app):
    c,req,post,_,_=app
    lead=req("lead","GET","/me")["user"]
    rid=post("lead","incidents","declare",title="Check an arriving file",batch="Harbor",owner_id=lead["id"],due_at="2026-12-03",next_update="2026-12-02",reason="File arrived after the review closed.")["id"]
    post("lead","incidents","hold",record_id=rid,version=1,next_update="2026-12-02",reason="Isolate delayed cohort.")
    post("lead","incidents","remediate",record_id=rid,version=2,owner_id=lead['id'],title="Rematch late file",due_at="2026-12-03",next_update="2026-12-02",reason="Review replacement.")
    post("qa","incidents","verify",record_id=rid,version=3,next_update="2026-12-03",reason="Hold closed.",evidence="Independent corrected sample reconciled.")
    assert req("lead","GET",f"/modules/incidents/{rid}")["fields"]["actions"][0]["status"]=="verified"
    post("lead","incidents","reopen",record_id=rid,version=4,next_update="2026-12-04",reason="Additional evidence.")
    ms=post("lead","projects","create",title="Deliver recovery documentation",owner_id=lead["id"],due_at="2026-12-11",criterion="Source plus signed decision",dependency_id=1)["id"]
    with pytest.raises(ApiError):post("lead","projects","update",record_id=ms,version=1,status="complete",due_at="2026-12-11",owner_id=lead["id"],reason="Too early")
    post("lead","projects","subscribe")
    post("lead","projects","update",record_id=1,version=1,status="complete",due_at="2026-12-11",owner_id=lead["id"],reason="Evidence checked")
    post("lead","projects","update",record_id=ms,version=1,status="complete",due_at="2026-12-11",owner_id=lead["id"],reason="Delivered report")

def test_contract_freeze_accepts_fifty_thousand_distinct_submissions(app):
    c,req,post,_,_=app
    uid=req("contributor","GET","/me")["user"]["id"]
    target=c.execute("SELECT target FROM projects WHERE id=1").fetchone()[0]
    assert target==50000
    first=100000
    c.execute("""WITH RECURSIVE ids(i) AS (SELECT 0 UNION ALL SELECT i+1 FROM ids WHERE i+1<?)
        INSERT INTO work_items(id,project_id,domain_id,title,status,owner_id,created_at,due_at)
        SELECT i+?,1,(i%15)+1,'Add zero plus one: case '||i,'accepted',?,'2026-12-01T00:00:00Z','2026-12-15T00:00:00Z' FROM ids""",(target,first,uid))
    c.execute("""INSERT INTO attempts(task_id,contributor_id,status,submitted_at,answer,tool,evidence)
        SELECT id,?,'accepted','2026-12-01T00:00:00Z','1','spreadsheet','B2=0, B3=1' FROM work_items WHERE id>=?""",(uid,first))
    reviewer=req("reviewer","GET","/me")["user"]["id"]
    c.execute("""INSERT INTO reviews(attempt_id,reviewer_id,decision,rationale,evidence,created_at)
        SELECT id,?,'accept','Known synthetic arithmetic fixture','B2:B3','2026-12-01T00:00:00Z' FROM attempts WHERE task_id>=?""",(reviewer,first))
    c.commit()
    frozen=post("lead","datasets","freeze",name="Full contract boundary fixture",scope="contract",task_ids=list(range(first,first+target)))
    assert frozen["sample_size"]==500
    assert tuple(c.execute("SELECT count(*),sum(selected) FROM op_items WHERE release_id=?",(frozen["id"],)).fetchone())==(50000,500)
    sampled=c.execute("SELECT task_id,record_json FROM op_items WHERE release_id=? AND selected=1 ORDER BY task_id",(frozen["id"],)).fetchall()
    for picked in sampled:
        content=json.loads(picked["record_json"])
        correct=content["answer"]=="1" and content["evidence"]=="B2=0, B3=1"
        post("qa","datasets","audit",record_id=frozen["id"],task_id=picked["task_id"],outcome="correct" if correct else "incorrect",reason="Checked the independent known-answer arithmetic fixture.")
    post("lead","datasets","publish",record_id=frozen["id"],reason="All fifteen contract quotas and the frozen 500-item sample passed.")
    with zipfile.ZipFile(io.BytesIO(req("client","GET",f"/package/{frozen['id']}").data)) as z:
        assert len(z.read("records.jsonl").splitlines())==target
        gate=json.loads(z.read("release.json"))["checks"][-1]
        assert gate["method"]=="one-sided 95% Wilson" and gate["correct"]==500 and gate["confidence_bound"]>.98

def test_audio_capture_segments_adjudication_and_consent_package(app):
    import base64
    from pathlib import Path
    c,req,post,_,_=app
    sid=post("contributor","datasets","speaker",alias="Reader recording",language="English",dialect="Synthetic tone",purpose="Train and release the synthetic time alignment",client_release_consent=True,consent_version=3,coverage_opt_in="yes",coverage_group="35–54")['id']
    wav=(Path(__file__).resolve().parents[1]/"fixtures/media/signal.wav").read_bytes()
    payload=dict(speaker_id=sid,transcript="[tone]",translation="[tone]",intent="calibration",source="generated tone WAV",audio_base64=base64.b64encode(wav).decode(),required_reviews=2)
    with pytest.raises(ApiError):post("contributor","datasets","sample",**{**payload,"audio_base64":"abcd"})
    aid=post("contributor","datasets","sample",**payload)['id']
    assert req("contributor","GET",f"/audio/{aid}").data==wav
    with pytest.raises(ApiError):req("contributor2","GET",f"/audio/{aid}")
    with pytest.raises(ApiError):req("client","GET",f"/audio/{aid}")
    visible=req("qa","GET","/language")
    assert any(r["language"]=="Ehugbo" and not r["speakers"] for r in visible["coverage"])
    assert any(r["coverage_group"]=="35–54" for r in visible["opt_in_demographics"])
    with pytest.raises(ApiError):post("qa","datasets","verify-sample",sample_id=aid,decision="verify",reason="No interval yet.")
    with pytest.raises(ApiError):post("qa","datasets","segment",sample_id=aid,start_ms=150,end_ms=9000,transcript="[tone]",translation="[tone]")
    post("contributor","datasets","segment",sample_id=aid,start_ms=150,end_ms=430,transcript="[tone]",translation="[tone]")
    post("qa","datasets","verify-sample",sample_id=aid,decision="verify",reason="Tone lies inside the marked interval.")
    second=next(x for x in req("expert","GET","/language")["samples"] if x["id"]==aid)
    assert second["status"]=="in review" and "anonymous_reviews" not in second
    post("expert","datasets","verify-sample",sample_id=aid,decision="return",reason="Borderline endpoint.")
    with pytest.raises(ApiError):post("expert","datasets","adjudicate-sample",sample_id=aid,decision="verify",evidence="Previous rater is not independent.")
    post("expert2","datasets","adjudicate-sample",sample_id=aid,decision="verify",evidence="Time-alignment rubric permits this terminal sample.")
    domain=c.execute("SELECT domain_id FROM projects WHERE id=1").fetchone()[0]
    tid=post("lead","tasks","create",title="Audio sandbox export",domain_id=domain,due_at="2026-12-12")['id']
    post("contributor","tasks","claim",record_id=tid,version=1)
    attempt=post("contributor","tasks","submit",record_id=tid,version=2,answer="19550",evidence="B2:B4",tool="spreadsheet",active_minutes=5)["attempt_id"]
    post("reviewer","review","vote",record_id=attempt,decision="accept",evidence="B2:B4",reason="Addition checked.")
    rid=post("lead","datasets","freeze",task_ids=[tid],sample_ids=[aid],name="Audio release")['id']
    post("qa","datasets","audit",record_id=rid,task_id=tid,outcome="correct",reason="Census verified.")
    post("lead","datasets","publish",record_id=rid,reason="Evidence and rights checked.")
    z=zipfile.ZipFile(io.BytesIO(req("client","GET",f"/package/{rid}").data))
    included=json.loads(z.read("language.jsonl"))
    assert included["consent_version"]==3 and included["segments"][0]["end_ms"]==430
    assert z.read(included["audio"]["path"])==wav
    post("operations","datasets","withdraw",speaker_id=sid,reason="Withdraw from the calibration corpus.")
    for login in ("contributor","qa","lead"):
        with pytest.raises(ApiError):req(login,"GET",f"/audio/{aid}")
    assert all(x["id"]!=aid for x in req("lead","GET","/language")["samples"])
    with pytest.raises(ApiError):req("client","GET",f"/package/{rid}")

def test_source_references_and_explicit_expert_escalation(app):
    c,req,post,_,_=app
    tid=post("lead","tasks","create",title="Evidence escalation",domain_id=1,kind="text classification",due_at="2026-12-11")["id"]
    post("contributor","tasks","claim",record_id=tid,version=1)
    aid=post("contributor","tasks","submit",record_id=tid,version=2,answer="review",evidence="policy A",tool="annotation",active_minutes=4)["attempt_id"]
    dis=post("reviewer","review","escalate",record_id=aid,reason="Two rubric anchors apply.",evidence="Policy clauses A and C.")['id']
    assert req("expert","GET",f"/modules/adjudication/{dis}")['fields']['anonymous_votes'][0]['decision']=="abstain"

def test_expired_sessions_scoped_milestones_and_economic_audit(app):
    from atlas.op_common import digest
    c,req,post,sessions,_=app
    lead=req("lead","GET","/me")["user"]
    post("client","projects","subscribe")
    rid=post("lead","projects","create",title="Private dependency review",due_at="2026-12-12",owner_id=lead["id"],criterion="Internal validation")["id"]
    with pytest.raises(ApiError):req("client","GET",f"/modules/projects/{rid}")
    assert req("client","GET","/modules/projects",params={"q":"Private dependency"})["total"]==0
    post("lead","projects","comment",record_id=rid,comment="Private supervisor note")
    post("lead","projects","share",record_id=rid,version=1,reason="Publish the agreed milestone.")
    assert "Private supervisor note" not in json.dumps(req("client","GET",f"/modules/projects/{rid}"))
    notice=req("client","GET","/modules/projects")["summary"]["notifications"][0]
    post("client","projects","read-alert",notification_id=notice["id"])
    post("lead","projects","update",record_id=rid,version=1,owner_id=lead["id"],status="active",due_at="2026-12-13",reason="Dependency moved one day.")
    ev=c.execute("SELECT * FROM op_events WHERE resource='projects' AND resource_id=? AND action='update'",(rid,)).fetchone()
    assert json.loads(ev["before_json"])["version"]==1 and json.loads(ev["after_json"])["version"]==2
    assert ev["system_at"]!=ev["event_at"] and ev["correlation_id"]
    with pytest.raises(ApiError):req("client","GET",f"/modules/projects/{rid}")
    c.execute("UPDATE op_sessions SET expires='2000-01-01T00:00:00Z' WHERE digest=?",(digest(sessions["client"]),));c.commit()
    with pytest.raises(ApiError) as denied:req("client","GET","/projects")
    assert denied.value.status==401

def test_contract_blocks_unknown_tools_and_missing_pinned_fields(app):
    c,req,post,_,_=app
    owner=req("contributor","GET","/me")["user"]["id"]
    reviewer=req("reviewer","GET","/me")["user"]["id"]
    # Simulate legacy accepted records from a pre-validation importer. The gate must validate the frozen bytes again.
    p=c.execute("SELECT domain_id FROM projects WHERE id=1").fetchone()[0]
    inputs=[("Forbidden legacy tool","remote-shell",1),("Missing pilot evidence","spreadsheet",44)]
    c.execute("INSERT INTO op_versions VALUES(1,44,NULL,?,'Cite source line','Compare signed input','Pilot','2026-12-01T00:00:00Z')",(json.dumps({"required":["answer","evidence","source_range"]}),))
    for title,tool,revision in inputs:
        tid=c.execute("INSERT INTO work_items(project_id,domain_id,title,status,owner_id,guideline_version,rubric_version,created_at,due_at) VALUES(1,?,?,'accepted',?,?,?,'2026-12-01T00:00:00Z','2026-12-03T00:00:00Z')",(p,title,owner,revision,revision)).lastrowid
        aid=c.execute("INSERT INTO attempts(task_id,contributor_id,status,submitted_at,evidence,answer,tool) VALUES(?,?,'accepted','2026-12-01T00:00:00Z','B2:B4','19550',?)",(tid,owner,tool)).lastrowid
        c.execute("INSERT INTO reviews(attempt_id,reviewer_id,decision,rationale,evidence,created_at) VALUES(?,?,'accept','prior decision','B2:B4','2026-12-01T00:00:00Z')",(aid,reviewer))
        c.commit()
        rid=post("lead","datasets","freeze",name=title,task_ids=[tid])['id']
        post("qa","datasets","audit",record_id=rid,task_id=tid,outcome="correct",reason="Numerical value checked.")
        blocked={r['criterion'] for r in req("lead","GET",f"/modules/datasets/{rid}")['fields']['release_gates']['checks'] if not r['passed']}
        assert blocked==({"Contract tool allowlist"} if revision==1 else {"Schema and required tool evidence"})
        with pytest.raises(ApiError):post("lead","datasets","publish",record_id=rid,reason="Numerical correctness cannot bypass the signed contract.")

def test_same_source_across_templates_requires_split_repair(app):
    import hashlib
    c,req,post,_,_=app
    owner=req("contributor","GET","/me")["user"]["id"]
    reviewer=req("reviewer","GET","/me")["user"]["id"]
    tids=[];seen=set()
    for template in c.execute("SELECT id FROM world_templates ORDER BY id"):
        group=f"template-{template[0]}"
        slot=int(hashlib.sha256(group.encode()).hexdigest()[:8],16)%10
        split="test" if slot==0 else "validation" if slot==1 else "train"
        if split in seen:continue
        seen.add(split)
        tid=c.execute("INSERT INTO work_items(project_id,domain_id,template_id,title,status,owner_id,created_at,due_at) VALUES(1,7,?,'Shared public source','accepted',?,'2026-12-01T00:00:00Z','2026-12-03T00:00:00Z')",(template[0],owner)).lastrowid
        aid=c.execute("INSERT INTO attempts(task_id,contributor_id,status,submitted_at,evidence,answer,tool) VALUES(?,?,'accepted','2026-12-01T00:00:00Z',?,'supported','document')",(tid,owner,f"source-{template[0]}.txt#case=000042;line=2")).lastrowid
        c.execute("INSERT INTO reviews(attempt_id,reviewer_id,decision,rationale,evidence,created_at) VALUES(?,?,'accept','Reviewed','source line','2026-12-01T00:00:00Z')",(aid,reviewer));tids.append(tid)
        if len(tids)==2:break
    c.commit()
    old=post("lead","datasets","freeze",name="Source overlap",task_ids=tids)["id"]
    for tid in tids:post("qa","datasets","audit",record_id=old,task_id=tid,outcome="correct",reason="Census fixture.")
    checks=req("lead","GET",f"/modules/datasets/{old}")["fields"]["release_gates"]["checks"]
    assert [ck["criterion"] for ck in checks if not ck["passed"]]==["Disjoint canonical source identities"]
    with pytest.raises(ApiError):post("lead","datasets","publish",record_id=old,reason="Source contamination blocks publishing.")
    fixed=post("lead","datasets","freeze",name="Source overlap",task_ids=tids,parent_id=old,split_policy="source-and-template")["id"]
    for tid in tids:post("qa","datasets","audit",record_id=fixed,task_id=tid,outcome="correct",reason="New frozen partition inspected.")
    post("lead","datasets","publish",record_id=fixed,reason="Shared source and template components align.")
    assert c.execute("SELECT count(DISTINCT split) FROM op_items WHERE release_id=?",(old,)).fetchone()[0]==2
    assert c.execute("SELECT count(DISTINCT split) FROM op_items WHERE release_id=?",(fixed,)).fetchone()[0]==1

def test_workforce_intake_comments_and_finding_disposition(app):
    c,req,post,_,_=app
    person=post("operations","workforce","intake",name="Tali Moss",domain_id=1,language="en",reason="Submitted a fictional work sample.")["id"]
    with pytest.raises(ApiError):post("contributor","workforce","qualify",record_id=person,version=1,stage="trial",reason="Self-qualification")
    post("operations","workforce","qualify",record_id=person,version=1,stage="trial",reason="Invite to a blinded allocation exercise.")
    assert req("operations","GET",f"/modules/workforce/{person}")["fields"]["stage"]=="trial"
    incident=req("lead","GET","/modules/incidents")["rows"][0]['id']
    post("qa","incidents","comment",record_id=incident,comment="Compare the before and after evidence on the same task families.")
    assert "same task families" in json.dumps(req("lead","GET",f"/modules/incidents/{incident}")["fields"]["comments"])
    request=req("client","GET","/modules/requirements")["rows"][0]["id"]
    post("client","requirements","comment",record_id=request,comment="Please confirm the evidence retention interval.")
    assert "retention interval" in json.dumps(req("lead","GET",f"/modules/requirements/{request}")["fields"]["thread"])
    tid=post("lead","tasks","create",title="Inspect signed credit",domain_id=7,due_at="2026-12-13")["id"]
    post("contributor","tasks","claim",record_id=tid,version=1)
    attempt=post("contributor","tasks","submit",record_id=tid,version=2,answer="20800",tool="spreadsheet",evidence="B2:B4",active_minutes=2)["attempt_id"]
    finding=next(r for r in req("qa","GET","/modules/quality")["rows"] if r["attempt_id"]==attempt)
    post("qa","quality","resolve",record_id=finding['id'],version=finding['version'],disposition="appealed",reason="Request a second view of the source range.")
    reopened=req("qa","GET",f"/modules/quality/{finding['id']}")["fields"]
    assert reopened["status"]=="appealed"
    with pytest.raises(ApiError):post("reviewer","review","vote",record_id=attempt,decision="accept",reason="An open appeal is still unresolved.",evidence="B2:B4")

def test_onboarding_creates_allocatable_worker_after_verified_transition(app):
    c,req,post,_,_=app
    candidate=post("operations","workforce","intake",name="Synthetic Analyst 71",domain_id=3,language="test-locale",reason="Fictional applicant.")['id']
    for version,stage in enumerate(("trial","qualified","training"),1):
        post("lead","workforce","qualify",record_id=candidate,version=version,stage=stage,reason="Human supervisor reviewed the evidence.")
    with pytest.raises(ApiError):post("lead","workforce","qualify",record_id=candidate,version=4,stage="active",reason="Incomplete rate and shift.")
    post("operations","workforce","qualify",record_id=candidate,version=4,stage="active",hourly_rate_cents=2400,weekly_hours=20,reason="Shift and hourly agreement approved.")
    worker=req("operations","GET",f"/modules/workforce/{candidate}")["fields"]["onboarded_worker_id"]
    tid=post("lead","tasks","create",title="Onboarding allocation",domain_id=3,due_at="2026-12-05")["id"]
    with pytest.raises(ApiError):post("operations","workforce","allocate",task_id=tid,version=1,language="test-locale",max_cost_cents=100)
    selected=post("operations","workforce","allocate",task_id=tid,version=1,language="test-locale",max_cost_cents=1200)
    assert selected["allocation"]["worker_id"]==worker and selected["allocation"]["estimated_cost_cents"]==1200

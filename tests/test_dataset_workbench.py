import json
import sqlite3
from contextlib import closing
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from atlas.dataset_workbench import init_workbench
from atlas.jobs import init_jobs
from atlas.op_seed import init_ops,provision_demo,seed_ops
from atlas.runtime import credentials
from atlas.server import app_for
from atlas.world import connect,seed

@pytest.fixture
def namespace(tmp_path):
    path=tmp_path/"work.sqlite"
    with closing(connect(path)) as c:
        seed(c,"tiny",volume=1000);init_ops(c);seed_ops(c);init_jobs(c);init_workbench(c);provision_demo(c,credentials(tmp_path));c.commit()
    return path

def session(path,role="lead"):
    client=TestClient(app_for(path,True),base_url="http://127.0.0.1")
    r=client.post("/api/demo-login",json={"role":role})
    assert r.status_code==200,r.text
    return client

CSV="""uid,area,file,question,response,partition
A,Finance,invoices.csv#row=1,Sum two lines,12,train
B,Finance,invoices.csv#row=2,Check the tax,8,test
 a ,Finance,invoices.csv#row=1,Sum two lines,12,train
bad,Unknown domain,other.csv,Read one,11,test
duplicate,Finance,b.csv,Read bond,yes,train
duplicate,Finance,b.csv,Read bond,no,test"""
MAPPING={"external_id":"uid","domain":"area","source_reference":"file","prompt":"question","answer":"response","split":"partition"}

def post(client,action,**body):
    return client.post("/api/dataset-workbench/"+action,json={"project_id":1,**body})

def checked(r):
    assert r.status_code==200,r.text
    return r.json()

def test_version_history_dedup_mapping_and_restart(namespace):
    c=session(namespace)
    raw={"name":"Trial","format":"csv","text":CSV}
    assert checked(post(c,"preview",**raw))["requires_mapping"]
    first=checked(post(c,"preview",**raw,mapping=MAPPING))
    assert first["valid_count"]==2 and len(first["quarantine"])==4
    assert first["proposed_cross_split_groups"]==1 and first["grouped_cross_split_groups"]==0
    assert checked(post(c,"preview",**raw,mapping=MAPPING))["preview_id"]==first["preview_id"]
    other=checked(post(c,"preview",name="Trial",format="csv",text=CSV.replace("Check the tax","Check another amount"),mapping=MAPPING))
    c.close()
    c=session(namespace)
    restored=checked(c.get("/api/dataset-workbench",params={"project_id":1,"preview_id":first["preview_id"]}))
    assert restored["resumed_preview"]["valid_count"]==2
    confirm={"preview_id":first["preview_id"],"request_key":"confirm-first","reason":"Keep the two traced records."}
    v1=checked(post(c,"commit",**confirm))
    assert checked(post(c,"commit",**confirm))["version_id"]==v1["version_id"]
    assert post(c,"commit",preview_id=other["preview_id"],request_key="stale",reason="Commit old preview").status_code==409
    h=checked(post(c,"seed-preview",name="Trial",limit=12))
    assert h["valid_count"] and json.loads(h["sample"][0]["lineage"])["decisions"]
    v2=checked(post(c,"commit",preview_id=h["preview_id"],request_key="confirm-second",reason="Add accepted work snapshot."))
    body={"version_id":v1["version_id"],"expected_head":v2["version_id"],"request_key":"undo-change","reason":"Restore the approved comparison."}
    v3=checked(post(c,"rollback",**body));assert v3["revision"]==3 and v3["sha256"]==v1["sha256"]
    assert checked(post(c,"rollback",**body))["version_id"]==v3["version_id"]
    assert post(c,"rollback",**{**body,"request_key":"stale-rollback"}).status_code==409
    selected=checked(c.get("/api/dataset-workbench",params={"project_id":1,"version_id":v3["version_id"]}))["selected"]
    assert selected["head"]==v3["version_id"] and len(selected["quarantine"])==4
    assert sum(r["records"] for r in selected["coverage"])==2
    assert selected["source_groups"]==1 and selected["linked_records"]==0
    assert c.get("/api/dataset-workbench",params={"project_id":2,"version_id":v1["version_id"]}).status_code==404
    with closing(connect(namespace)) as db:
        with pytest.raises(sqlite3.IntegrityError,match="frozen candidate"):
            db.execute("UPDATE dataset_members SET split='test' WHERE version_id=?",(v3["version_id"],))
    c.close()


def test_rbac_owner_and_bad_jsonl(namespace):
    lead=session(namespace)
    b=checked(post(lead,"preview",name="Broken file",format="jsonl",text='bad\n{"external_id":"a","domain":"Finance","source_reference":"q.csv","prompt":"What?","answer":"person@example.invalid"}'))
    assert b["valid_count"]==0 and len(b["quarantine"])==2
    assert post(lead,"commit",preview_id=b["preview_id"],reason="Invalid pending records",request_key="wrong").status_code==422
    qa=session(namespace,"qa")
    assert qa.get("/api/dataset-workbench",params={"project_id":1,"preview_id":b["preview_id"]}).status_code==404
    assert post(qa,"commit",preview_id=b["preview_id"],reason="Another owner",request_key="owner").status_code==404
    buyer=session(namespace,"client")
    assert buyer.get("/api/dataset-workbench",params={"project_id":1}).status_code==403
    assert post(buyer,"seed-preview",name="Hidden").status_code==403
    for client in (lead,qa,buyer):client.close()


def test_speaker_split_and_consent_revocation(namespace):
    with closing(connect(namespace)) as db:
        creator=db.execute("SELECT id FROM users WHERE role='lead' LIMIT 1").fetchone()[0]
        sid=db.execute("INSERT INTO op_speakers(project_id,alias,language,dialect,purpose,consent_version,consent_status,split) VALUES(1,'Demo synthetic reader','Synthetic','Synthetic','Sandbox evaluation',1,'active','test')").lastrowid
        ids=[db.execute("INSERT INTO op_samples(project_id,speaker_id,transcript,translation,intent,source,status,created_by) VALUES(1,?,'Synthetic tone','Synthetic rendering','intent','test','verified',?)",(sid,creator)).lastrowid for _ in range(2)]
        db.commit()
    c=session(namespace)
    rows=[{"external_id":str(i),"domain":"Language services","source_reference":f"language-sample:{s}","prompt":f"Check synthetic case {i}","answer":"Synthetic tone","split":sp} for i,(s,sp) in enumerate(zip(ids,("train","validation")))]
    def preview(name):
        return checked(post(c,"preview",name=name,format="jsonl",text="\n".join(map(json.dumps,rows))))
    first=preview("Speech")
    assert first["split_counts"]=={"test":2} and first["proposed_cross_split_groups"]==1
    old=checked(post(c,"commit",preview_id=first["preview_id"],reason="Two verified synthetic samples",request_key="first-language"))
    pending=preview("Future language snapshot")
    second=checked(post(c,"seed-preview",name="Speech",limit=8))
    newer=checked(post(c,"commit",preview_id=second["preview_id"],reason="Use accepted structured work",request_key="second-language"))
    with closing(connect(namespace)) as db:
        db.execute("UPDATE op_speakers SET consent_status='withdrawn' WHERE id=?",(sid,));db.commit()
    assert post(c,"commit",preview_id=pending["preview_id"],reason="Stale consent",request_key="stale-language").status_code==409
    assert post(c,"rollback",version_id=old["version_id"],expected_head=newer["version_id"],reason="Cannot recover withdrawn inputs",request_key="rollback-language").status_code==409
    selected=checked(c.get("/api/dataset-workbench",params={"project_id":1,"version_id":old["version_id"]}))["selected"]
    assert all(row["withheld"] and "Synthetic tone" not in row["answer"] for row in selected["records"])
    unaffected=checked(c.get("/api/dataset-workbench",params={"project_id":1,"version_id":newer["version_id"]}))["selected"]
    assert unaffected["linked_records"]>0 and all(not row.get("withheld") for row in unaffected["records"])
    assert preview("New after withdrawal")["valid_count"]==0
    c.close()


def test_quarantines_invalid_optional_measures_without_counting_them(namespace):
    c=session(namespace)
    template={"external_id":"q","domain":"Finance","source_reference":"q.csv","prompt":"Read a value","answer":"$4"}
    variants=[{"time_unit":"cups"},{"currency":"ZZZ"},{"created_at":"2026-11-02","submitted_at":"2026-11-01"},{"answer":"broken\0cell"}]
    rs=[{**template,"external_id":str(i),**v} for i,v in enumerate(variants)]
    r=checked(post(c,"preview",name="Check constrained source fields",format="jsonl",text="\n".join(map(json.dumps,rs))))
    assert r["valid_count"]==0
    assert len({row["reason"] for row in r["quarantine"]})==4
    c.close()

def test_candidate_handoff_keeps_fingerprint_and_audit_gate(namespace):
    from atlas.op_common import ApiError
    from atlas.releases import publish
    c=session(namespace)
    pr=checked(post(c,"seed-preview",name="Source-linked",limit=12))
    v=checked(post(c,"commit",preview_id=pr["preview_id"],reason="Fix the source snapshot.",request_key="handoff-sources"))
    args=dict(version_id=v["version_id"],reason="Run the contracted audit.",release_name="Governed pilot",request_key="first-handoff")
    f=checked(post(c,"handoff",**args))
    assert f["sha256"]==v["sha256"] and f["status"]=="frozen" and not f["passed"]
    assert checked(post(c,"handoff",**args))["release_id"]==f["release_id"]
    assert post(c,"handoff",**{**args,"scope":"contract"}).status_code==409
    buyer=session(namespace,"client")
    assert post(buyer,"handoff",**args).status_code==403
    with closing(connect(namespace)) as db:
        lead=dict(db.execute("SELECT * FROM users WHERE role='lead' ORDER BY id LIMIT 1").fetchone())
        pinned=db.execute("SELECT source_sha256 FROM dataset_release_links WHERE version_id=?",(v["version_id"],)).fetchone()[0]
        manifest=json.loads(db.execute("SELECT manifest FROM op_releases WHERE id=?",(f["release_id"],)).fetchone()[0])
        assert manifest["candidate_version"]["sha256"]==pinned==v["sha256"]
        assert set(x[0] for x in db.execute("SELECT attempt_id FROM dataset_members WHERE version_id=?",(v["version_id"],)))==set(x[0] for x in db.execute("SELECT attempt_id FROM op_items WHERE release_id=?",(f["release_id"],)))
        with pytest.raises(ApiError,match="Blocked by"):
            publish(db,lead,1,{"record_id":f["release_id"],"reason":"Attempt before independent audit."})
    imported=checked(post(c,"preview",name="Unlinked",format="csv",text=CSV,mapping=MAPPING))
    external=checked(post(c,"commit",preview_id=imported["preview_id"],reason="Retain external candidate.",request_key="unlinked"))
    assert post(c,"handoff",**{**args,"version_id":external["version_id"],"request_key":"cannot-promote"}).status_code==409
    buyer.close();c.close()

def test_candidate_hash_in_published_package(tmp_path):
    from io import BytesIO
    from zipfile import ZipFile
    from atlas.dataset_workbench import request
    from atlas.releases import audit_item,publish
    with closing(connect(tmp_path/"package.sqlite")) as db:
        seed(db,"demo");init_ops(db);seed_ops(db);init_workbench(db)
        lead=dict(db.execute("SELECT * FROM users WHERE role='lead' ORDER BY id LIMIT 1").fetchone())
        qa=dict(db.execute("SELECT * FROM users WHERE role='qa' ORDER BY id LIMIT 1").fetchone())
        row=dict(db.execute("""SELECT 'task-'||w.id external_id,w.domain_id domain,w.id task_id,a.id attempt_id,
            w.title prompt,a.answer,a.evidence source_reference FROM work_items w JOIN attempts a ON a.task_id=w.id
            JOIN projects p ON p.id=w.project_id WHERE p.id=1 AND w.domain_id=p.domain_id AND w.status='accepted'
            AND a.status='accepted' AND w.cohort!='Juniper' AND length(trim(a.evidence))>0 AND a.tool='spreadsheet'
            AND NOT EXISTS(SELECT 1 FROM op_items i WHERE i.task_id=w.id) ORDER BY w.id LIMIT 1""").fetchone())
        preview=request(db,lead,1,"preview",{"name":"Audited trace","format":"jsonl","text":json.dumps(row)})
        version=request(db,lead,1,"commit",{"preview_id":preview["preview_id"],"request_key":"sign","reason":"Check traceable source."})
        release=request(db,lead,1,"handoff",{"version_id":version["version_id"],"release_name":"Census pilot","request_key":"freeze","reason":"Independently audit one source."})
        assert [x["criterion"] for x in release["checks"] if not x["passed"]]==["Fresh independent probability audit"]
        audit_item(db,qa,1,{"record_id":release["release_id"],"task_id":row["task_id"],"outcome":"correct","reason":"Verified the synthetic workbook calculation and cited source."})
        publish(db,lead,1,{"record_id":release["release_id"],"reason":"All evidence-pilot criteria passed."})
        payload=db.execute("SELECT package FROM op_releases WHERE id=?",(release["release_id"],)).fetchone()[0]
        with ZipFile(BytesIO(payload)) as z:
            manifest=json.loads(z.read("release.json"))["manifest"]
            assert manifest["candidate_version"]["sha256"]==version["sha256"]
            assert json.loads(z.read("records.jsonl"))["attempt_id"]==row["attempt_id"]

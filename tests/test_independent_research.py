"""Regression cases from the pre-fix research audit, with independently judged synthetic fixtures."""
import hashlib
import io
from copy import deepcopy
from pathlib import Path

from openpyxl import load_workbook
from atlas.research.benchmark import case,check,execute
from scripts.independent.language_validation import collection,intent_audit
from scripts.independent.workflow_oracle import matches


def test_english_speakers_and_normalized_utterances_are_disjoint():
    data=intent_audit()
    for s in ("validation","test"):
        assert data[s]["speakers_in_train"]==data[s]["in_train_text"]==0
    assert data["audit_paraphrases"]["n"]==16


def test_grade_checks_reference_and_independent_domain_operation():
    for cid in range(1,1001,100):
        c=case(cid)
        run,blob=execute(c,"careful")
        assert run["success"]
        op=next(e for e in run["trace"] if e["tool"]=="workflow.resolve")
        assert matches(c["workflow"],op["output"])
        op["output"]=None
        assert not check(c,run["trace"],run["artifact"],blob,run["claim"])[0]
        run,blob=execute(c,"careful")
        read=next(e for e in run["trace"] if e["tool"]==c["allowed_tools"][0] and e["status"]=="ok")
        read["arguments"]["source"]="local://different-fixture"
        assert not check(c,run["trace"],run["artifact"],blob,run["claim"])[0]


def test_excel_absolute_references_and_malformed_function_names():
    c=case(201)
    run,blob=execute(c,"careful")
    for clean in (True,False):
        wb=load_workbook(io.BytesIO(blob))
        cell=wb["Eligible"]["D2"]
        cell.value=cell.value.replace("B","$B$") if clean else cell.value.replace("SUM","SU$M")
        buf=io.BytesIO()
        wb.save(buf)
        wb.close()
        payload=buf.getvalue()
        trace=deepcopy(run["trace"])
        trace[-1]["output"]={"bytes":len(payload),"sha256":hashlib.sha256(payload).hexdigest()}
        assert check(c,trace,run["artifact"],payload,run["claim"])[0] is clean


def test_future_collection_uses_purpose_version_and_qualified_independent_verifier():
    out=collection()
    assert out["internal"]["freeze_status"]==409
    explicit=out["explicit_export"]
    assert explicit["client_received_audio"] and explicit["withdrawal_remediation"]==1
    assert [explicit[k] for k in ("changed_consent_version_download","changed_consent_purpose_download","withdrawn_package")]==[409]*3
    assert out["future_qualification_fixture"]=={"unqualified":409,"other invented variety":409,"invented variety":200}
    assert out["empty_ehugbo_coverage"]==0


def test_snapshot_withholds_active_internal_only_source(tmp_path):
    import sqlite3
    from atlas.world import connect,seed
    from atlas.op_seed import init_ops
    from atlas.postgres_snapshot import export
    src=tmp_path/"native.sqlite"
    with connect(src) as db:
        seed(db,"tiny")
        init_ops(db)
        db.execute("""INSERT INTO op_speakers(id,project_id,alias,language,dialect,purpose,consent_version,consent_status,split)
            VALUES(1,1,'private_alias','invented','invented','Internal exercise',1,'active','train')""")
        db.execute("""INSERT INTO op_samples(id,project_id,speaker_id,transcript,translation,intent,source,status,created_by)
            VALUES(1,1,1,'private_utterance','private_translation','fixture','fixture','verified',1)""")
    for has_schema in (True,False):
        if not has_schema:
            with sqlite3.connect(src) as c:c.execute("DROP TABLE op_language_export_consents")
        out=tmp_path/f"snapshot-{has_schema}.sql"
        receipt=export(src,out)
        assert receipt["row_counts"]["op_samples"]==0
        assert all(marker not in out.read_text() for marker in ("private_alias","private_utterance","private_translation"))


def test_startup_upgrades_stamped_legacy_namespace_and_preserves_operational_rows(tmp_path,monkeypatch):
    from atlas import runtime
    from atlas.operations import dispatch
    from atlas.world import connect
    monkeypatch.setattr(runtime,"DATA",tmp_path)
    folder=runtime.prepare("stamped-old",profile="demo")
    db=folder/"atlas.sqlite"
    with connect(db) as c:
        # Recreate only metadata/schema introduced after the stamped historical revision.
        count=c.execute("SELECT count(*) FROM attempts").fetchone()[0]
        c.execute("DROP TABLE op_linguistic_qualifications")
        c.execute("DROP TABLE op_participant_collections")
        c.execute("DROP TABLE op_language_export_consents")
        c.execute("UPDATE alembic_version SET version_num='0002_scheduling'")
    runtime.prepare("stamped-old",profile="demo")
    with connect(db) as c:
        assert c.execute("SELECT version_num FROM alembic_version").fetchone()[0]=="0003_language_consent"
        assert c.execute("SELECT count(*) FROM attempts").fetchone()[0]==count
        assert c.execute("SELECT count(*) FROM op_language_export_consents").fetchone()[0]==0
        rid=c.execute("SELECT min(id) FROM op_releases WHERE project_id=1").fetchone()[0]
        from atlas.releases import release_gates
        checks=release_gates(c,1,rid)["checks"]
        assert next(r for r in checks if r["criterion"]=="Active rights and consent")["passed"]


def test_authenticated_trace_rating_stays_in_project_and_excludes_author(tmp_path):
    from contextlib import ExitStack,closing
    from fastapi.testclient import TestClient
    from atlas.op_seed import init_ops,provision_demo,seed_ops
    from atlas.runtime import credentials
    from atlas.server import app_for
    from atlas.world import connect,seed
    path=tmp_path/"research.sqlite"
    with closing(connect(path)) as c:
        seed(c,"tiny",volume=1000)
        init_ops(c)
        seed_ops(c)
        provision_demo(c,credentials(tmp_path))
        c.commit()
    app=app_for(path,True)
    with ExitStack() as stack:
        def session(role):
            client=TestClient(app,base_url="http://127.0.0.1")
            stack.callback(client.close)
            assert client.post("/api/demo-login",json={"role":role}).status_code==200
            return client
        lead,expert,client=[session(role) for role in ("lead","expert","client")]
        run=lead.post("/api/research/benchmark_case",json={"project_id":1,"case_id":501})
        assert run.status_code==200
        rid=run.json()["id"]
        vote={"project_id":1,"trace_id":rid,"rating":"pass","rationale":"Independently checked the supplier result."}
        assert client.post("/api/research/blind_trace",json={"project_id":1}).status_code==403
        assert lead.post("/api/research/rate_trace",json=vote).status_code==422
        assert expert.post("/api/research/rate_trace",json={**vote,"project_id":2}).status_code in (404,422)
        blind=expert.post("/api/research/blind_trace",json={"project_id":1})
        assert blind.status_code==200 and blind.json()["trace_id"]==rid
        assert blind.json()["workflow"]["kind"]=="source_supplier" and "success" not in blind.json()
        assert expert.post("/api/research/rate_trace",json=vote).status_code==200
        assert expert.post("/api/research/rate_trace",json=vote).status_code==422

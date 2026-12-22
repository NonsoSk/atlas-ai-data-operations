"""All tests use isolated SQLite files. No full-scale artifact is required."""
import json
import sqlite3
import wave
from pathlib import Path
import pytest
from atlas.world import connect, init_db, seed, truth_path
from atlas.world_assets import case_source, correct_answer, materialize
from atlas.world_validation import export_sample, inspect_world, quarantine_preview, verify_sample

def generated(tmp_path,name="case",**kwargs):
    c=connect(tmp_path/(name+".sqlite"))
    seed(c,"tiny",**kwargs)
    return c

def test_fresh_migration_and_census(tmp_path):
    c=generated(tmp_path)
    init_db(c)
    assert c.execute("PRAGMA foreign_keys").fetchone()[0]==1
    result=inspect_world(c,baseline=True)
    assert result["passed"],result["violations"]
    assert result["counts"]["attempts"]==100
    assert result["counts"]["reviewed_attempts"]==60
    assert result["counts"]["reviews"]==70
    assert result["counts"]["payments"]==20
    assert c.execute("SELECT count(*) FROM attempts a JOIN work_items w ON w.id=a.task_id WHERE w.project_id=1").fetchone()[0]>=10
    assert result["counts"]["months"]==18
    assert sum(r["n"] for r in result["distributions"]["active_minutes_histogram"])==100
    c.close()

def test_seed_independent_of_chunk_and_resumable(tmp_path):
    c1=generated(tmp_path,chunk_size=30,seed=19)
    interrupted=connect(tmp_path/"interrupted.sqlite")
    marks=[]
    with pytest.raises(InterruptedError):
        seed(interrupted,"tiny",19,chunk_size=20,progress=lambda n,t:marks.append(n),cancel=lambda:bool(marks))
    assert interrupted.execute("SELECT count(*) FROM attempts").fetchone()[0]==20
    interrupted.close()
    resumed=connect(tmp_path/"interrupted.sqlite")
    m=seed(resumed,"tiny",19,chunk_size=50)
    assert m["content_sha256"]==json.loads(c1.execute("SELECT payload FROM world_manifest").fetchone()[0])["content_sha256"]
    assert seed(resumed,"tiny",19)==m
    assert inspect_world(resumed,baseline=True)["passed"]
    with pytest.raises(ValueError): seed(resumed,"tiny",20)
    changed=generated(tmp_path,"changed",seed=22)
    assert json.loads(changed.execute("SELECT payload FROM world_manifest").fetchone()[0])["content_sha256"]!=m["content_sha256"]
    for c in (c1,resumed,changed): c.close()

def test_private_ground_truth(tmp_path):
    c=generated(tmp_path)
    assert [r[1] for r in c.execute("PRAGMA database_list")]==["main"]
    with pytest.raises(sqlite3.OperationalError): c.execute("SELECT * FROM truth")
    db=sqlite3.connect(truth_path(c))
    assert db.execute("SELECT count(*),sum(defective)>0 FROM truth").fetchone()==(100,1)
    assert db.execute("SELECT count(*) FROM injections").fetchone()[0]>=11
    db.close();c.close()

def test_adjustable_dates_and_no_silent_shrink(tmp_path):
    c=connect(tmp_path/"custom.sqlite")
    with pytest.raises(ValueError):seed(c,"full",volume=100)
    with pytest.raises(ValueError):seed(c,"tiny",end_date="2026-01-23")
    m=seed(c,"tiny",seed=3,end_date="2025-02-28",volume=240,locale="es")
    assert m["counts"]["attempts"]==240 and m["window_start"].startswith("2023-09-01")
    assert m["exclusive_cutoff"]=="2025-03-01T00:00:00Z"
    assert c.execute("SELECT count(*) FROM users WHERE language='es'").fetchone()[0]>0
    c.close()

def test_independence_invariants(tmp_path):
    c=generated(tmp_path)
    a=c.execute("SELECT * FROM attempts LIMIT 1").fetchone()
    with pytest.raises(sqlite3.IntegrityError,match="own work"):
        c.execute("INSERT INTO reviews(attempt_id,reviewer_id,decision,rationale,evidence,created_at) VALUES(?,?,'accept','','',?)",(a["id"],a["contributor_id"],a["submitted_at"]))
    with pytest.raises(sqlite3.IntegrityError):
        c.execute("INSERT INTO ledger(project_id,kind,amount_cents,event_at,source_key) VALUES(999999,'cost',100,'2026-12-01','invalid-project')")
    c.close()

def test_quarantine_and_files(tmp_path):
    folder=Path(__file__).resolve().parents[1]/"fixtures"
    preview=quarantine_preview(folder/"quarantine/invalid-import.csv")
    assert len(preview)==8
    assert set(e for r in preview for e in r["errors"])>={"duplicate normalized ID","contradictory labels","timestamp inversion","invalid unit"}
    assert quarantine_preview(folder/"quarantine/broken.xlsx")[0]["errors"]
    names=materialize(tmp_path/"assets")
    assert len(names)==7
    assert (tmp_path/"assets/inspection.png").read_bytes().startswith(b"\x89PNG")
    with wave.open(str(tmp_path/"assets/signal.wav")) as signal: assert signal.getframerate()==8000 and signal.getnframes()==4800
    assert json.loads((tmp_path/"assets/actions.json").read_text())["frames"][-1]["state"]=="Confirmed"
    with sqlite3.connect(tmp_path/"assets/inventory.sqlite") as c:
        assert c.execute("SELECT sum(approved) FROM inventory WHERE case_id=1").fetchone()[0]==case_source(1)["approved_rows"]
    assert correct_answer(0,1)=="105.29 USD"

def test_sample_roundtrip_and_tamper(tmp_path):
    c=generated(tmp_path)
    folder=tmp_path/"sample"
    m=export_sample(c,folder,25)
    assert verify_sample(folder)==m["rows"]==25
    with (folder/"attempts-v1.csv").open("a") as f:f.write("changed\n")
    with pytest.raises(ValueError,match="Checksum"):verify_sample(folder)
    c.close()


def test_review_sources_follow_actual_template(tmp_path):
    from atlas.world_assets import task_source
    c=generated(tmp_path)
    kinds=set()
    for task in c.execute("SELECT * FROM work_items"):
        kind,source=task_source(c,task)
        kinds.add(kind)
        assert source["file"] and source["instruction"] and "defective" not in source and "expected_answer" not in source
        if kind=="spreadsheet":
            assert sum(source["cells"].values())==sum(line["net_cents"] for line in case_source(source["case"])["lines"])
    assert {"spreadsheet","chart QA","image regions","audio segments"}<=kinds
    c.close()


def test_seed_recovers_incomplete_evaluation_checkpoint(tmp_path):
    c=generated(tmp_path)
    path=truth_path(c)
    with sqlite3.connect(path) as evaluation:
        original=evaluation.execute("SELECT * FROM truth WHERE attempt_id=63").fetchone()
        evaluation.execute("DELETE FROM truth WHERE attempt_id=63")
        evaluation.execute("DELETE FROM injections")
    seed(c,"tiny")
    with sqlite3.connect(path) as evaluation:
        assert evaluation.execute("SELECT * FROM truth WHERE attempt_id=63").fetchone()==original
        assert evaluation.execute("SELECT count(*) FROM injections").fetchone()[0]>=11
    c.close()


def test_instructor_requires_scoped_evidence(tmp_path):
    from atlas.op_common import event
    from atlas.op_seed import init_ops
    from atlas.world_instructor import compare
    c=generated(tmp_path)
    init_ops(c)
    row=c.execute("SELECT a.id,w.project_id,w.cohort FROM attempts a JOIN work_items w ON w.id=a.task_id LIMIT 1").fetchone()
    lead=c.execute("SELECT id,role FROM users WHERE role='lead' LIMIT 1").fetchone()
    cur=c.execute("""INSERT INTO op_incidents(project_id,title,status,owner_id,batch,reason,next_update,due_at)
        VALUES(?,'Trace a range','held',?,?,'Compare source references','2026-12-02','2026-12-03')""",
        (row["project_id"],lead["id"],row["cohort"]))
    with pytest.raises(PermissionError):
        compare(c,event_id=1,attempt_id=row["id"])
    with pytest.raises(ValueError,match="First record"):
        compare(c,event_id=1,attempt_id=row["id"],reveal=True)
    event(c,row["project_id"],dict(lead),"remediate","incidents",cur.lastrowid,"Checked two source citations and requested another review.")
    event_id=c.execute("SELECT max(id) FROM op_events").fetchone()[0]
    assert compare(c,event_id=event_id,attempt_id=row["id"],reveal=True)["synthetic_label"]["defective"] in (0,1)
    outside=c.execute("SELECT a.id FROM attempts a JOIN work_items w ON w.id=a.task_id WHERE w.project_id!=? LIMIT 1",(row["project_id"],)).fetchone()[0]
    with pytest.raises(ValueError,match="outside"):
        compare(c,event_id=event_id,attempt_id=outside,reveal=True)
    c.close()


def test_dashboard_yield_requires_completed_first_pass(tmp_path):
    from atlas.metrics import dashboard
    from atlas.op_seed import init_ops
    c=generated(tmp_path,volume=500)
    init_ops(c)
    w=c.execute("SELECT w.*,a.id aid FROM work_items w JOIN attempts a ON a.task_id=w.id WHERE w.project_id=1 AND w.status='accepted' AND a.attempt_no=1 AND (SELECT count(*) FROM reviews r WHERE r.attempt_id=a.id)=1 LIMIT 1").fetchone()
    assert w is not None
    def fpy():
        m=next(m for m in dashboard(c,1)["metrics"] if m["key"]=="first_pass_yield")
        return (m["numerator"],m["denominator"])
    before=fpy()
    reviewer=c.execute("SELECT u.id FROM users u WHERE u.role='reviewer' AND NOT EXISTS(SELECT 1 FROM reviews r WHERE r.attempt_id=? AND r.reviewer_id=u.id) LIMIT 1",(w["aid"],)).fetchone()[0]
    c.execute("INSERT INTO reviews(attempt_id,reviewer_id,decision,rationale,evidence,created_at) VALUES(?,?,'return','Check the cited amount','B2:B3','2026-12-01T00:00:00Z')",(w["aid"],reviewer))
    c.execute("UPDATE attempts SET status='disputed' WHERE id=?",(w["aid"],))
    c.execute("UPDATE work_items SET status='disputed' WHERE id=?",(w["id"],))
    assert fpy()==(before[0]-1,before[1])
    c.execute("UPDATE attempts SET status='accepted' WHERE id=?",(w["aid"],))
    c.execute("UPDATE work_items SET status='accepted' WHERE id=?",(w["id"],))
    # An expert resolving two conflicting reviews is a later decision.
    assert fpy()==(before[0]-1,before[1])
    c.close()


def test_decomposition_preserves_exact_effect_and_common_support():
    from atlas.world_diagnostics import decompose
    value,parts=decompose({"reference":{"easy":(90,81),"hard":(10,2),"old_only":(10,10)},
                           "alert":{"easy":(10,9),"hard":(90,18)}})
    assert value["composition_pp"]==pytest.approx(-56)
    assert value["within_strata_pp"]==pytest.approx(0)
    assert value["common_support_pp"]==pytest.approx(sum(p["composition_pp"]+p["within_strata_pp"] for p in parts))
    assert value["unmatched_reference_tasks"]==10
    value,_=decompose({"reference":{"x":(10,9)},"alert":{"y":(10,4)}})
    assert value is None


def test_diagnostic_scope_and_record_links(tmp_path):
    from atlas.world_diagnostics import diagnose
    c=generated(tmp_path,volume=2000)
    with pytest.raises(ValueError): diagnose(c,"mix",[])
    result=diagnose(c,"within_cohort",[1])
    for w in result["windows"]:
        assert w["first_pass"]<=w["decided"]
    assert result["cohort"]=="Juniper"
    for row in result["source_examples"]:
        assert row["project_id"]==1
        assert c.execute("SELECT task_id FROM attempts WHERE id=?",(row["attempt_id"],)).fetchone()[0]==row["task_id"]
    for row in result["recovery_examples"]:
        assert row["original_at"]<=row["corrected_at"]
        assert row["corrected_attempt_id"]!=row["original_attempt_id"]
    c.close()


def test_shift_replay_preserves_demand_and_honors_staff_capacity(tmp_path):
    from atlas.shift_replay import place,replay,instant
    source=generated(tmp_path,volume=200)
    dest=sqlite3.connect(":memory:")
    snapshot=source.execute("SELECT payload FROM world_manifest").fetchone()[0]
    report=replay(source,dest)
    assert report["scheduled"]+report["unfilled"]==200
    assert report["replay_overlaps"]==report["over_capacity_shifts"]==0
    assert source.execute("SELECT payload FROM world_manifest").fetchone()[0]==snapshot
    w={"shift_offset":1,"hours_week":30,"weekly_absence_day":0,"start":instant("2026-11-01T00:00:00Z"),"exit":None}
    # A late Friday task skips the weekend, personal Monday absence and Tuesday holiday.
    from datetime import date
    observed=place(instant("2026-11-13T13:50:00Z"),3600,w,{date(2026,11,17)},instant("2026-12-01T00:00:00Z"))
    assert observed[0]==instant("2026-11-18T08:00:00Z") and observed[1]==instant("2026-11-18T09:00:00Z")
    w["exit"]=instant("2026-11-17T00:00:00Z")
    assert place(instant("2026-11-13T13:50:00Z"),3600,w,{date(2026,11,17)},instant("2026-12-01T00:00:00Z")) is None
    dest.close();source.close()


def test_chronological_schedule_resumes_with_all_dependencies(tmp_path):
    seed_args=dict(profile="tiny",seed=31,volume=500,chronological=True)
    c=connect(tmp_path/"scheduled.sqlite")
    uninterrupted=seed(c,**seed_args,chunk_size=30)
    result=inspect_world(c,baseline=True)
    assert result["passed"],result["violations"]
    assert result["schedule"]["attempt"]["intervals"]==500
    assert result["schedule"]["review"]["intervals"]==350
    d=connect(tmp_path/"interrupted-schedule.sqlite")
    marks=[]
    with pytest.raises(InterruptedError):
        seed(d,**seed_args,chunk_size=20,cancel=lambda:len(marks)>2,progress=lambda n,t:marks.append(n))
    d.close()
    d=connect(tmp_path/"interrupted-schedule.sqlite")
    resumed=seed(d,**seed_args,chunk_size=110)
    assert resumed==uninterrupted and inspect_world(d,baseline=True)["passed"]
    with pytest.raises(ValueError):seed(d,"tiny",seed=31,volume=500,chronological=False)
    d.execute("UPDATE world_schedule SET duration_seconds=duration_seconds+1 WHERE event_kind='attempt' AND event_id=1")
    result=inspect_world(d,baseline=True)
    assert result["violations"]["duration or readiness mismatch"]==1 and result["violations"]["signed operational and schedule content mismatch"]==1
    c.close();d.close()

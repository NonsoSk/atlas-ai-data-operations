import sqlite3
from pathlib import Path
import pytest
from atlas.postgres_snapshot import copy_field,export
from atlas.world import connect,seed
from atlas.op_seed import init_ops


def test_copy_encoding():
    assert copy_field(None)==r"\N"
    assert copy_field(r"\N")==r"\\N"
    assert copy_field("x\ty\nz\r\\.")==r"x\ty\nz\r\\."
    assert copy_field(b"\0\xff")==r"\\x00ff"


def test_snapshot_invariants_and_allowed_relations(tmp_path):
    src=tmp_path/"source.sqlite"
    db=connect(src)
    seed(db,"tiny");init_ops(db)
    db.execute("INSERT INTO op_accounts VALUES(1,'test-account','NEVER_EXPORT_THIS_CREDENTIAL')")
    db.commit()
    db.close()
    target=tmp_path/"snapshot.sql"
    manifest=export(src,target)
    txt=target.read_text()
    assert manifest["row_counts"]["attempts"]==100
    assert manifest["row_counts"]["reviews"]==70
    assert manifest["foreign_keys"]>20
    assert manifest["economic_totals"]["cash_settled_cents"]>0
    assert "CREATE SCHEMA atlas_snapshot_v1;" in txt and "COMMIT;" in txt
    assert "op_accounts" not in txt and "NEVER_EXPORT_THIS_CREDENTIAL" not in txt
    assert "instructor.truth" not in txt and "CREATE TABLE \"truth\"" not in txt
    assert "timestamptz" in txt and "\\." in txt
    assert "DROP " not in txt.upper()
    with pytest.raises(FileExistsError):export(src,target)
    assert export(src,tmp_path/"second.sql")["sha256"]==manifest["sha256"]


def test_transfer_respects_withdrawn_languages(tmp_path):
    c=connect(tmp_path/"source.sqlite")
    seed(c,"tiny");init_ops(c)
    c.execute("INSERT INTO op_speakers(id,project_id,alias,language,dialect,purpose,consent_version,consent_status,split) VALUES(1,1,'withdrawn_demo_alias','private_language','private_dialect','test',1,'withdrawn','test')")
    c.execute("INSERT INTO op_samples(id,project_id,speaker_id,transcript,translation,intent,source,status,created_by) VALUES(1,1,1,'private_transcript','private_translation','test','test','verified',1)")
    c.commit();c.close()
    path=tmp_path/"records.sql"
    m=export(tmp_path/"source.sqlite",path)
    assert m["withheld_language_samples"]==1
    data=path.read_text()
    assert all(v not in data for v in ("withdrawn_demo_alias","private_language","private_transcript","private_translation"))


def test_transfer_withholds_language_inside_frozen_candidates_and_manifests(tmp_path):
    import json
    from atlas.dataset_workbench import init_workbench,request
    from atlas.op_seed import seed_ops
    from atlas.op_common import clock
    src=tmp_path/"internal.sqlite"
    c=connect(src)
    seed(c,"tiny",volume=1000);init_ops(c);seed_ops(c);init_workbench(c)
    lead=dict(c.execute("SELECT * FROM users WHERE role='lead' ORDER BY id LIMIT 1").fetchone())
    sid=c.execute("INSERT INTO op_speakers(project_id,alias,language,dialect,purpose,consent_version,consent_status,split) VALUES(1,'Syn','synthetic','synthetic','test',1,'active','test')").lastrowid
    sample=c.execute("INSERT INTO op_samples(project_id,speaker_id,transcript,translation,intent,source,status,created_by) VALUES(1,?,'restricted_transcript_marker','restricted_translation_marker','test','fixture','verified',?)",(sid,lead["id"])).lastrowid
    row={"external_id":"lang","domain":"Language services","source_reference":f"language-sample:{sample}","prompt":"Review source","answer":"restricted_transcript_marker"}
    first=request(c,lead,1,"preview",{"name":"Protected","format":"jsonl","text":json.dumps(row)})
    request(c,lead,1,"commit",{"preview_id":first["preview_id"],"reason":"Inspect synthetic sample.","request_key":"test-language"})
    c.execute("INSERT INTO op_segments(sample_id,worker_id,start_ms,end_ms,transcript,translation,created_at) VALUES(?,?,0,35,'restricted_segment_marker','text',?)",(sample,lead["id"],clock(c)))
    rid=c.execute("INSERT INTO op_releases(project_id,name,version,status,created_at,frozen_at,seed,sample_size,threshold,notes,manifest) VALUES(1,'F',1,'frozen',?,?,1,0,.98,'test',?)",(clock(c),clock(c),json.dumps({"samples":[{"id":sample,"transcript":"restricted_manifest_marker"}]}))).lastrowid
    c.execute("INSERT INTO op_sample_releases VALUES(?,?)",(rid,sample))
    c.execute("UPDATE op_speakers SET consent_status='withdrawn' WHERE id=?",(sid,))
    c.commit();c.close()
    output=tmp_path/"handover.sql";receipt=export(src,output)
    assert receipt["withheld_candidate_members"]==1 and receipt["row_counts"]["dataset_versions"]==1
    assert receipt["row_counts"]["dataset_members"]==receipt["row_counts"]["op_segments"]==0
    text=output.read_text()
    assert all(s not in text for s in ("restricted_transcript_marker","restricted_segment_marker","restricted_manifest_marker","restricted_translation_marker"))

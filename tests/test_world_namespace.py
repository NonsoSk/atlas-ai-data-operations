"""Exercise the normal namespace CLI on isolated downscaled staff and event fixtures."""
import json
import sqlite3
import sys
from contextlib import closing
import pytest
from atlas import cli,runtime,world

@pytest.fixture
def isolated(monkeypatch,tmp_path):
    monkeypatch.setattr(runtime,"DATA",tmp_path)
    monkeypatch.setitem(world.PROFILES,"full",world.PROFILES["tiny"])
    def invoke(*args):
        monkeypatch.setattr(sys,"argv",["atlasctl.py",*args])
        return cli.main()
    return tmp_path,invoke

def test_new_full_namespace_is_signed_v4_and_restores_private_labels(isolated):
    folder,run=isolated
    assert run("seed","--profile","full","--seed","42")==0
    ns=folder/"full"
    assert json.loads((ns/"namespace.json").read_text())["generator_version"]==5
    with closing(sqlite3.connect(ns/"baseline.sqlite")) as c:
        original=json.loads(c.execute("SELECT payload FROM world_manifest").fetchone()[0])
    assert original["config"]["generator_version"]==5
    evidence=folder/"verified.json"
    assert run("validate","--name","full","--output",str(evidence))==0
    checked=json.loads(evidence.read_text())
    assert checked["passed"] and checked["live"]["passed"] and checked["schedule"]["review"]["intervals"]==70
    baseline_truth=ns/"baseline.sqlite.evaluation.sqlite"
    live_truth=ns/"atlas.sqlite.evaluation.sqlite"
    with closing(sqlite3.connect(baseline_truth)) as c:labels=c.execute("SELECT * FROM truth ORDER BY attempt_id").fetchall()
    baseline_truth.unlink();live_truth.unlink()
    assert run("restore-labels","--name","full")==0
    for p in [baseline_truth,live_truth]:
        with closing(sqlite3.connect(p)) as c:assert labels==c.execute("SELECT * FROM truth ORDER BY attempt_id").fetchall()
    with closing(world.connect(ns/"atlas.sqlite")) as c:
        c.execute("UPDATE work_items SET status='open' WHERE id=1");c.commit()
    assert run("reset-demo","--name","full")==0
    with closing(world.connect(ns/"atlas.sqlite")) as c:assert world._dimensions_digest(c)==original["content_sha256"]

def test_existing_unversioned_full_marker_stays_v2(isolated):
    folder,run=isolated
    assert run("seed","--profile","full","--generator-version","2")==0
    ns=folder/"full";marker=ns/"namespace.json"
    old=json.loads(marker.read_text());del old["generator_version"];marker.write_text(json.dumps(old))
    with closing(world.connect(ns/"baseline.sqlite")) as c:
        original=world._dimensions_digest(c)
    assert run("seed","--profile","full")==0
    assert json.loads(marker.read_text())["generator_version"]==2
    assert run("seed","--profile","full","--generator-version","3")==1
    with closing(world.connect(ns/"baseline.sqlite")) as c:
        assert world._dimensions_digest(c)==original
    assert run("validate","--name","full","--baseline")==0

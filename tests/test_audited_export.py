"""A release requires its Parquet representation even when other encoders work."""
import json
import sqlite3
import sys

import pytest

from atlas.package_writer import write_package


def test_missing_parquet_dependency_leaves_snapshot_frozen(monkeypatch):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE op_releases(
            id INTEGER PRIMARY KEY, status TEXT, name TEXT, version INTEGER,
            parent_id INTEGER, frozen_at TEXT, notes TEXT, manifest TEXT,
            published_at TEXT, package BLOB, sha256 TEXT
        );
        CREATE TABLE op_items(
            release_id INTEGER, task_id INTEGER, record_json TEXT,
            client_decision TEXT, feedback TEXT
        );
        CREATE TABLE world_meta(key TEXT PRIMARY KEY, value TEXT);
        INSERT INTO world_meta VALUES('demo_clock', '2026-12-01T00:00:00Z');
    """)
    db.execute(
        "INSERT INTO op_releases(id,status,name,version,frozen_at,notes,manifest) "
        "VALUES(1,'frozen','Known sample',1,'2026-12-01T00:00:00Z','',?)",
        (json.dumps({"audit_plan": "census", "samples": []}),),
    )
    db.execute(
        "INSERT INTO op_items(release_id,task_id,record_json) VALUES(1,1,?)",
        (json.dumps({"task_id": 1, "answer": "two", "evidence": "sheet A1"}),),
    )
    db.commit()
    monkeypatch.setitem(sys.modules, "pyarrow.parquet", None)
    snapshot = db.execute("SELECT * FROM op_releases WHERE id=1").fetchone()
    with pytest.raises(ImportError):
        write_package(db, snapshot, [])
    actual = db.execute(
        "SELECT status,package,sha256,published_at FROM op_releases WHERE id=1"
    ).fetchone()
    assert tuple(actual) == ("frozen", None, None, None)
    db.close()

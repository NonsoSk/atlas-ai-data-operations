from pathlib import Path
import sqlite3

import pytest

from atlas import schema_upgrade
from atlas.world import connect, seed


def test_fresh_upgrade_legacy_adoption_and_idempotency(tmp_path):
    for mode in ("blank","legacy"):
        path=tmp_path/(mode+".sqlite")
        if mode=="legacy":
            c=connect(path)
            seed(c,profile="tiny",seed=13)
            before=c.execute("SELECT count(*), sum(active_minutes) FROM attempts").fetchone()
            c.close()
        assert schema_upgrade.upgrade(path)=="0003_language_consent"
        assert schema_upgrade.upgrade(path)=="0003_language_consent"
        c=connect(path)
        assert c.execute("SELECT version_num FROM alembic_version").fetchone()[0]=="0003_language_consent"
        assert c.execute("PRAGMA foreign_key_check").fetchall()==[]
        if mode=="legacy":
            assert tuple(c.execute("SELECT count(*),sum(active_minutes) FROM attempts").fetchone())==tuple(before)
        c.close()


def test_failed_revision_rolls_back_ddl_and_revision(tmp_path,monkeypatch):
    path=tmp_path/"interrupted.sqlite"
    sql=schema_upgrade.apply_native_sql
    def fail(connection,names):
        sql(connection,names)
        if "070_blind_assignments.sql" in names:
            raise RuntimeError("simulated interruption")
    monkeypatch.setattr(schema_upgrade,"apply_native_sql",fail)
    with pytest.raises(RuntimeError,match="interruption"):
        schema_upgrade.upgrade(path)
    with sqlite3.connect(path) as c:
        assert not c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    monkeypatch.setattr(schema_upgrade,"apply_native_sql",sql)
    assert schema_upgrade.upgrade(path)=="0003_language_consent"

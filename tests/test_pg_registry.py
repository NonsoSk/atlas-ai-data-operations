"""Registry contract tests. Live cases require the operator's private test cluster."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import os
from pathlib import Path
import threading
from uuid import uuid4
import zipfile

import pytest
from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError

from atlas.pg_registry import (
    AssetKey, CHUNK, Registry, RegistryConflict, RegistryIntegrityError,
    RegistryMissing, RegistryUnavailable, configured_registry, engine_from_url,
)


def test_registry_configuration_is_opt_in_and_errors_are_redacted(monkeypatch, tmp_path):
    monkeypatch.delenv("ATLAS_PG_REGISTRY_URL", raising=False)
    monkeypatch.delenv("ATLAS_PG_REGISTRY_URL_FILE", raising=False)
    assert configured_registry() is None
    secret = tmp_path / "registry-url"
    secret.write_text("postgresql+pg8000://example:private-value@localhost/atlas\n")
    monkeypatch.setenv("ATLAS_PG_REGISTRY_URL_FILE", str(secret))
    instance = configured_registry()
    assert instance.engine.url.get_backend_name() == "postgresql"
    instance.engine.dispose()
    monkeypatch.setenv("ATLAS_PG_REGISTRY_URL", "a-secret-that-must-remain-private")
    with pytest.raises(RegistryUnavailable) as ambiguous:
        configured_registry()
    assert "a-secret" not in str(ambiguous.value)
    monkeypatch.delenv("ATLAS_PG_REGISTRY_URL_FILE")
    with pytest.raises(RegistryUnavailable) as invalid:
        configured_registry()
    assert "a-secret" not in str(invalid.value)


def test_release_identity_validation():
    assert AssetKey(uuid4(), 1, 1, 1).parameters()["version"] == 1
    for key in [AssetKey("invalid", 1, 1, 1), AssetKey(uuid4(), True, 1, 1), AssetKey(uuid4(), 1, 0, 1)]:
        with pytest.raises(ValueError):
            key.parameters()


def test_live_registry_transactions_and_streaming():
    uri = os.environ.get("ATLAS_TEST_PG_REGISTRY_URL")
    if not uri:
        pytest.skip("Run scripts/verify_pg_registry.py for a disposable PostgreSQL cluster.")
    registry = Registry(engine_from_url(uri))
    key = AssetKey(uuid4(), 7, 1, 1)
    def release(number):
        return AssetKey(key.namespace_uuid, key.project_id, number, 1)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr(zipfile.ZipInfo("records.csv", (2026,12,1,0,0,0)), "task_id,answer\n1,42\n")
        archive.writestr(zipfile.ZipInfo("evidence.txt", (2026,12,1,0,0,0)), b"Independent synthetic record.\n" * 60001)
    payload = buffer.getvalue()
    size = len(payload)
    digest = hashlib.sha256(payload).hexdigest()
    def segments():
        for offset in range(0, size, 70007):
            yield payload[offset:offset+70007]
    def do_not_open():
        raise AssertionError("An exact-key retry must not reopen the native BLOB.")
        yield
    def interrupted():
        yield payload[:CHUNK+1]
        raise InterruptedError("test-induced stream interruption")
    try:
        registry.ensure_schema()
        registry.ensure_schema()
        assert registry.archive(key, digest, size, segments()) is True
        assert registry.archive(key, digest, size, do_not_open()) is False
        with pytest.raises(RegistryConflict):
            registry.archive(key, "0"*64, size, do_not_open())
        with pytest.raises(RegistryConflict):
            registry.open_verified(key, digest, size+1)
        with pytest.raises(InterruptedError):
            registry.archive(release(2), digest, size, interrupted())
        with pytest.raises(RegistryIntegrityError):
            registry.archive(release(3), "0"*64, size, segments())
        with pytest.raises(RegistryIntegrityError):
            registry.archive(release(4), digest, size+1, segments())
        for rid in (2, 3, 4):
            with pytest.raises(RegistryMissing):
                registry.open_verified(release(rid), digest, size)
        with registry.engine.connect() as c:
            count, largest = c.execute(text("SELECT count(*),max(octet_length(payload)) FROM atlas_registry.release_chunks WHERE namespace_id=CAST(:ns AS uuid)"),
                                       {"ns":str(key.namespace_uuid)}).one()
            assert count == (size+CHUNK-1)//CHUNK and largest == CHUNK
        registry.engine.dispose()
        registry = Registry(engine_from_url(uri))
        with registry.open_verified(key, digest, size) as downloaded:
            assert hashlib.file_digest(downloaded, "sha256").hexdigest() == digest
            downloaded.seek(0)
            with zipfile.ZipFile(downloaded) as archive:
                assert archive.read("records.csv") == b"task_id,answer\n1,42\n"
        with registry.engine.begin() as c:
            backend = c.execute(text("SHOW server_version")).scalar_one()
        with pytest.raises(DBAPIError):
            with registry.engine.begin() as c:
                c.execute(text("UPDATE atlas_registry.release_objects SET byte_count=byte_count WHERE namespace_id=CAST(:ns AS uuid)"),
                          {"ns":str(key.namespace_uuid)})
        with pytest.raises(DBAPIError):
            with registry.engine.begin() as c:
                c.execute(text("DELETE FROM atlas_registry.release_chunks WHERE namespace_id=CAST(:ns AS uuid)"),
                          {"ns":str(key.namespace_uuid)})
        barrier=threading.Barrier(2)
        def race(_):
            barrier.wait(5)
            return registry.archive(release(5), digest, size, segments())
        with ThreadPoolExecutor(max_workers=2) as pool:
            assert sorted(pool.map(race, (0,1))) == [False, True]
        assert registry.archive(release(6), hashlib.sha256(b"").hexdigest(), 0, []) is True
        with registry.open_verified(release(6), hashlib.sha256(b"").hexdigest(), 0) as empty:
            assert empty.read() == b""
        with registry.engine.connect() as c:
            missing_headers=c.execute(text("SELECT count(*) FROM atlas_registry.release_objects WHERE namespace_id=CAST(:ns AS uuid) AND release_id IN (2,3,4)"),{"ns":str(key.namespace_uuid)}).scalar_one()
            missing_chunks=c.execute(text("SELECT count(*) FROM atlas_registry.release_chunks WHERE namespace_id=CAST(:ns AS uuid) AND release_id IN (2,3,4)"),{"ns":str(key.namespace_uuid)}).scalar_one()
            assert missing_headers==missing_chunks==0
        # Simulate inconsistent content in a separately inserted test identity. The ordinary registry cannot mutate signed rows.
        bad_key=release(8)
        bind=bad_key.parameters()
        with registry.engine.begin() as c:
            c.execute(text("INSERT INTO atlas_registry.release_objects VALUES(CAST(:namespace_id AS uuid),:project_id,:release_id,:version,:digest,1,DEFAULT)"),
                      {**bind,"digest":hashlib.sha256(b"A").hexdigest()})
            c.execute(text("INSERT INTO atlas_registry.release_chunks VALUES(CAST(:namespace_id AS uuid),:project_id,:release_id,:version,0,:payload)"),
                      {**bind,"payload":b"B"})
        with pytest.raises(RegistryIntegrityError):
            registry.open_verified(bad_key,hashlib.sha256(b"A").hexdigest(),1)
        # Test the exact deployment grants without creating a password or opening PostgreSQL TCP.
        role="regcheck_"+uuid4().hex
        with registry.engine.begin() as c:
            c.exec_driver_sql("CREATE ROLE "+role+" NOLOGIN")
            c.exec_driver_sql("GRANT USAGE ON SCHEMA atlas_registry TO "+role)
            c.exec_driver_sql("GRANT SELECT,INSERT ON atlas_registry.release_objects,atlas_registry.release_chunks TO "+role)
        restricted=Registry(engine_from_url(uri))
        @event.listens_for(restricted.engine,"connect")
        def use_app_role(dbapi_connection,_):
            cursor=dbapi_connection.cursor()
            try:cursor.execute("SET ROLE "+role)
            finally:cursor.close()
        try:
            with restricted.engine.connect() as c:
                assert c.exec_driver_sql("SELECT current_user").scalar_one()==role
            assert restricted.archive(release(7),digest,size,segments()) is True
            assert restricted.archive(release(7),digest,size,do_not_open()) is False
            with restricted.open_verified(release(7),digest,size) as f:
                assert hashlib.file_digest(f,"sha256").hexdigest()==digest
            with pytest.raises(DBAPIError):
                with restricted.engine.begin() as c:
                    c.exec_driver_sql("DELETE FROM atlas_registry.release_chunks WHERE false")
        finally:
            restricted.engine.dispose()
            with registry.engine.begin() as c:
                c.exec_driver_sql("REVOKE ALL ON atlas_registry.release_objects,atlas_registry.release_chunks FROM "+role)
                c.exec_driver_sql("REVOKE ALL ON SCHEMA atlas_registry FROM "+role)
                c.exec_driver_sql("DROP ROLE "+role)
        path=os.environ.get("ATLAS_TEST_PG_REGISTRY_RECEIPT")
        if path:
            Path(path).write_text(json.dumps(dict(server_version=backend,package_bytes=size,sha256=digest,chunk_rows=count,
                largest_chunk_bytes=largest,reopened_csv_rows=1,concurrent_inserts=1,concurrent_exact_retries=1,
                interrupted_header_count=missing_headers,interrupted_chunk_count=missing_chunks,
                verified=["initial insert","exact retry without source read","conflicting identity rejected","fresh connection ZIP and CSV readback",
                          "immutable header and chunks","interrupted insert rolled back","size and digest failures rolled back","concurrent idempotency","empty stream","stored content mismatch refused before readback","least-privilege role insert, retry, read and denied delete"])))
    finally:
        registry.engine.dispose()

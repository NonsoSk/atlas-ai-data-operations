"""Verify native authorization and optional PostgreSQL delivery through the named service."""
from contextlib import closing, contextmanager
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import io
import json
import os
import socket
import threading
import time
import zipfile

import httpx
import pytest
from fastapi.testclient import TestClient

from atlas import downloads, operations, runtime
from atlas.op_common import ApiError
from atlas.server import app_for
from atlas.world import connect


@pytest.fixture
def published(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime, "DATA", tmp_path)
    monkeypatch.delenv("ATLAS_PG_REGISTRY_URL", raising=False)
    monkeypatch.delenv("ATLAS_PG_REGISTRY_URL_FILE", raising=False)
    folder = runtime.prepare("registry-check", "tiny")
    db = folder / "atlas.sqlite"
    with closing(connect(db)) as conn:
        tokens = {}
        def act(login, workspace, action, **payload):
            if login not in tokens:
                tokens[login] = operations.dispatch(conn, "POST", "/login", {}, {
                    "login": login, "password": runtime.credentials(folder),
                })["token"]
            return operations.dispatch(conn, "POST", f"/modules/{workspace}/actions/{action}", {}, payload, tokens[login])

        domain = conn.execute("SELECT domain_id FROM projects WHERE id=1").fetchone()[0]
        task = act("lead", "tasks", "create", title="Registry consent verification", domain_id=domain, due_at="2026-12-10")["id"]
        act("contributor", "tasks", "claim", record_id=task, version=1)
        attempt = act("contributor", "tasks", "submit", record_id=task, version=2, answer="19550",
                      evidence="B2:B4", tool="spreadsheet", active_minutes=7)["attempt_id"]
        act("reviewer", "review", "vote", record_id=attempt, decision="accept", evidence="B2:B4", reason="Signed total reconciles.")
        speaker = act("lead", "datasets", "speaker", alias="Fictional archive reader", language="English",
                      dialect="Synthetic text", purpose="Consent to the simulated client delivery", client_release_consent=True, consent_version=1)["id"]
        sample = act("lead", "datasets", "sample", speaker_id=speaker, transcript="Check the invoice.", translation="Check the invoice.",
                     intent="lookup", source="Synthetic text")["id"]
        act("expert", "datasets", "verify-sample", sample_id=sample, reason="Compared controlled source.")
        release = act("lead", "datasets", "freeze", name="Signed registry pilot", task_ids=[task], sample_ids=[sample])["id"]
        act("qa", "datasets", "audit", record_id=release, task_id=task, outcome="correct", reason="Independent source check.")
        act("lead", "datasets", "publish", record_id=release, reason="Audit passed.")
        expected = conn.execute("SELECT package FROM op_releases WHERE id=?", (release,)).fetchone()[0]
    return db, release, speaker, expected


def login(client, db, account):
    response = client.post("/api/login", json={"login": account, "password": runtime.credentials(db.parent)})
    assert response.status_code == 200


def withdraw(client, speaker):
    response = client.post("/api/modules/datasets/actions/withdraw", json={"speaker_id": speaker, "reason": "Simulated withdrawal."})
    assert response.status_code == 200


def test_named_registry_generation_changes_on_copy_and_reset(published):
    db, _, _, _ = published
    with closing(connect(db)) as c:
        original = downloads.registry_namespace(c, db)
    runtime.prepare(db.parent.name, "tiny")
    with closing(connect(db)) as c:
        assert downloads.registry_namespace(c, db) == original
    copied = db.parent.parent / "other" / "atlas.sqlite"
    runtime.copy_db(db, copied)
    with closing(connect(copied)) as c:
        with pytest.raises(ApiError):
            downloads.registry_namespace(c, copied)
        downloads.bind_registry_namespace(c, copied)
        c.commit()
        alternate = downloads.registry_namespace(c, copied)
        assert alternate != original
    runtime.copy_db(db.parent / "baseline.sqlite", db)
    runtime.prepare(db.parent.name, "tiny")
    with closing(connect(db)) as c:
        assert downloads.registry_namespace(c, db) not in {original, alternate}


def test_native_stream_and_authorization_precede_registry(published, monkeypatch):
    db, rid, speaker, expected = published
    url = f"/api/package/{rid}?project_id=1"
    client = TestClient(app_for(db), base_url="http://127.0.0.1")
    login(client, db, "client")
    response = client.get(url)
    assert response.content == expected and response.headers["etag"] == f'"{sha256(expected).hexdigest()}"'
    _, stream = downloads.open_release(db, client.cookies.get("atlas_session"), 1, rid)
    with ThreadPoolExecutor(1) as pool:
        assert pool.submit(b"".join, stream).result() == expected
    monkeypatch.setenv("ATLAS_PG_REGISTRY_URL", "test-configuration")
    def unexpected(*args):
        pytest.fail("Access denial must precede all registry operations")
    monkeypatch.setattr(downloads, "_registered_file", unexpected)
    login(client, db, "client2")
    assert client.get(url).status_code == 404
    login(client, db, "contributor")
    assert client.get(url).status_code == 403
    login(client, db, "operations")
    withdraw(client, speaker)
    login(client, db, "client")
    assert client.get(url).status_code == 409


def test_opted_in_registry_failure_is_bounded_and_redacted(published, monkeypatch):
    db, rid, _, _ = published
    client = TestClient(app_for(db), base_url="http://127.0.0.1")
    login(client, db, "client")
    monkeypatch.setenv("ATLAS_PG_REGISTRY_URL", "invalid-operator-sensitive-configuration")
    response = client.get(f"/api/package/{rid}")
    assert response.status_code == 503 and "registry is unavailable" in response.json()["detail"]
    assert b"operator-sensitive" not in response.content and b"PK" not in response.content


def test_rechecks_withdrawal_after_registry_verification(published, monkeypatch):
    db, rid, speaker, expected = published
    authorized = TestClient(app_for(db), base_url="http://127.0.0.1")
    operator = TestClient(app_for(db), base_url="http://127.0.0.1")
    login(authorized, db, "client")
    login(operator, db, "operations")
    monkeypatch.setenv("ATLAS_PG_REGISTRY_URL", "test-configuration")
    handle = io.BytesIO(expected)
    def withdrawal_while_loading(conn, path, project, meta):
        assert project == 1 and meta["id"] == rid
        withdraw(operator, speaker)
        return handle, downloads.registry_namespace(conn, path)
    monkeypatch.setattr(downloads, "_registered_file", withdrawal_while_loading)
    response = authorized.get(f"/api/package/{rid}?project_id=1")
    assert response.status_code == 409 and not response.content.startswith(b"PK") and handle.closed


@contextmanager
def live_service(db):
    import uvicorn
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app_for(db), log_level="warning", access_log=False))
        thread = threading.Thread(target=server.run, kwargs={"sockets":[listener]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                if not thread.is_alive() or time.monotonic() >= deadline:
                    raise RuntimeError("Private HTTP service did not become ready")
                time.sleep(.02)
            with httpx.Client(base_url=f"http://127.0.0.1:{listener.getsockname()[1]}", trust_env=False, timeout=10) as client:
                yield client
        finally:
            server.should_exit = True
            thread.join(10)
            assert not thread.is_alive()


@pytest.mark.skipif(not os.environ.get("ATLAS_TEST_PG_REGISTRY_URL"),
                    reason="Explicit private PostgreSQL fixture required; run scripts/verify_pg_registry.py")
def test_live_postgres_download_service(published, monkeypatch):
    from atlas import pg_registry
    db, rid, speaker, expected = published
    monkeypatch.setenv("ATLAS_PG_REGISTRY_URL", os.environ["ATLAS_TEST_PG_REGISTRY_URL"])
    db_registry = pg_registry.configured_registry()
    db_registry.ensure_schema()
    digest = sha256(expected).hexdigest()
    url = f"/api/package/{rid}?project_id=1"
    try:
        with live_service(db) as service:
            login(service, db, "client2")
            assert service.get(url).status_code == 404
            login(service, db, "client")
            response = service.get(url)
            assert response.status_code == 200 and response.content == expected
            assert response.headers["etag"] == f'"{digest}"'
            with zipfile.ZipFile(io.BytesIO(response.content)) as z:
                for line in z.read("SHA256SUMS").decode().splitlines():
                    checksum, member = line.split("  ")
                    assert sha256(z.read(member)).hexdigest() == checksum

        # Restart the actual HTTP service. An exact-key retry must not consume the native ZIP.
        def must_not_read(*_):
            raise AssertionError("Registry cache hit read the native source bytes")
            yield
        with monkeypatch.context() as override:
            override.setattr(downloads, "_native_chunks", must_not_read)
            with live_service(db) as restarted:
                login(restarted, db, "client")
                retry = restarted.get(url)
                assert retry.status_code == 200 and retry.content == expected

        copied = db.parent.parent / "copied-pilot" / "atlas.sqlite"
        runtime.copy_db(db, copied)
        # The disposable copied workspace uses the same local credentials as its source.
        runtime.atomic_text(copied.parent / "demo-password.txt", runtime.credentials(db.parent), private=True)
        with closing(connect(copied)) as c:
            downloads.bind_registry_namespace(c, copied)
            c.commit()
            namespace = downloads.registry_namespace(c, copied)
            version = c.execute("SELECT version FROM op_releases WHERE id=?", (rid,)).fetchone()[0]
        key = pg_registry.AssetKey(namespace, 1, rid, version)
        different = b"Deliberately conflicting private archive fixture"
        db_registry.archive(key, sha256(different).hexdigest(), len(different), iter([different]))
        with live_service(copied) as conflict:
            login(conflict, copied, "client")
            rejected = conflict.get(url)
            assert rejected.status_code == 409 and b"PK" not in rejected.content
        with live_service(db) as original:
            login(original, db, "operations")
            withdraw(original, speaker)
            login(original, db, "client")
            denied = original.get(url)
            assert denied.status_code == 409 and b"PK" not in denied.content
    finally:
        db_registry.engine.dispose()
    receipt = os.environ.get("ATLAS_TEST_PG_HTTP_RECEIPT")
    if receipt:
        Path(receipt).write_text(json.dumps({
            "label": "Synthetic data • Portfolio simulation", "passed": True,
            "transport": "Uvicorn HTTP over private TCP loopback, SQLAlchemy PostgreSQL release registry",
            "authorized_first_read": 200, "restart_registry_only_read": 200, "other_tenant": 404,
            "copied_generation_identity_conflict": 409, "withdrawn_consent": 409,
            "package_bytes": len(expected), "sha256": digest, "verified_zip_members": True,
        }, indent=2) + "\n")

"""Authorize signed ZIP downloads against the current operating database."""
import hashlib
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import UUID, uuid4

from .op_common import ApiError, identity, need, project
from .op_catalog import ACCESS
from .language_consent import ineligible_release_samples
from .package_writer import CHUNK


def _location(db_path):
    return hashlib.sha256(os.fsencode(Path(db_path).resolve())).hexdigest()


def bind_registry_namespace(c, db_path):
    """A reset or a copied working DB starts a new release-generation namespace."""
    location = _location(db_path)
    stored = c.execute("SELECT value FROM world_meta WHERE key='release_registry_namespace'").fetchone()
    if stored and stored[0].partition("/")[0] == location:
        UUID(stored[0].partition("/")[2])
        return
    c.execute("""INSERT INTO world_meta(key,value) VALUES('release_registry_namespace',?)
                 ON CONFLICT(key) DO UPDATE SET value=excluded.value""", (f"{location}/{uuid4()}",))


def registry_namespace(c, db_path):
    stored = c.execute("SELECT value FROM world_meta WHERE key='release_registry_namespace'").fetchone()
    location, _, identifier = (stored[0] if stored else "").partition("/")
    need(location == _location(db_path), "Prepare this named Atlas database before using the release registry.", 503)
    try:
        return str(UUID(identifier))
    except ValueError:
        raise ApiError(503, "The named release registry identity is invalid.") from None


def release_meta(c, user, p, rid):
    modules = ACCESS[user["role"]]
    need(user["role"] != "contributor" and any(x in modules for x in ("datasets", "client")),
         "Package access unavailable.", 403)
    row = c.execute("""SELECT id,version,length(package) bytes,sha256 FROM op_releases
                       WHERE project_id=? AND id=? AND status='published' AND package IS NOT NULL""",
                    (p, rid)).fetchone()
    need(row, "Published package unavailable.", 404)
    withdrawn = c.execute("SELECT 1 FROM op_withdrawals WHERE release_id=?", (rid,)).fetchone()
    need(not withdrawn and not ineligible_release_samples(c,p,rid), "Download suspended for consent remediation.", 409)
    return dict(row)


def _authorized(c, token, project_id, release_id):
    user = identity(c, token)
    project_id = project(c, user, project_id)
    return project_id, release_meta(c, user, project_id, release_id)


def _native_chunks(c, release_id):
    with closing(c.blobopen("op_releases", "package", release_id, readonly=True)) as blob:
        while block := blob.read(CHUNK):
            yield block


def _registered_file(c, db_path, project_id, meta):
    from . import pg_registry
    namespace = registry_namespace(c, db_path)
    key = pg_registry.AssetKey(namespace, project_id, meta["id"], meta["version"])
    registry = None
    try:
        registry = pg_registry.configured_registry()
        need(registry is not None, "The selected release registry has no connection configured.", 503)
        with closing(_native_chunks(c, meta["id"])) as source:
            registry.archive(key, meta["sha256"], meta["bytes"], source)
        return registry.open_verified(key, meta["sha256"], meta["bytes"]), namespace
    except pg_registry.RegistryConflict:
        raise ApiError(409, "The archive key already identifies a different signed release.") from None
    except pg_registry.RegistryIntegrityError:
        raise ApiError(409, "The stored package failed signed size or checksum verification.") from None
    except (pg_registry.RegistryUnavailable, pg_registry.RegistryMissing, OSError, ValueError):
        raise ApiError(503, "The configured release registry is unavailable. Check its connection and migration.") from None
    finally:
        if registry is not None:
            registry.engine.dispose()


class ReleaseStream:
    """StreamingResponse may read successive chunks on different worker threads."""
    def __init__(self, reader, connection=None):
        self.reader = reader
        self.connection = connection

    def close(self):
        if self.reader is not None:
            try:
                self.reader.close()
            finally:
                self.reader = None
                if self.connection is not None:
                    self.connection.close()

    def __iter__(self):
        try:
            while block := self.reader.read(CHUNK):
                yield block
        finally:
            self.close()


def registry_enabled():
    return bool(os.environ.get("ATLAS_PG_REGISTRY_URL") or os.environ.get("ATLAS_PG_REGISTRY_URL_FILE"))


def open_release(db_path, token, p, rid):
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"
    connection = sqlite3.connect(uri, uri=True, timeout=5, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    archived = None
    try:
        connection.execute("BEGIN")
        pid, meta = _authorized(connection, token, p, rid)
        if not registry_enabled():
            blob = connection.blobopen("op_releases", "package", rid, readonly=True)
            return meta, ReleaseStream(blob, connection)

        archived, namespace = _registered_file(connection, db_path, pid, meta)
        # Re-check a fresh snapshot after any archive/network delay, before HTTP sends its first byte.
        connection.rollback()
        connection.execute("BEGIN")
        _, current = _authorized(connection, token, pid, rid)
        need(current == meta and registry_namespace(connection, db_path) == namespace,
             "The signed release identity changed during verification.", 409)
        connection.close()
        return meta, ReleaseStream(archived)
    except BaseException:
        if archived is not None:
            archived.close()
        connection.close()
        raise

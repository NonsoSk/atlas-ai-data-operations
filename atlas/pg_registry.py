"""Optional PostgreSQL archive for locally authorized, independently signed-off releases."""
import argparse
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import sys
import tempfile
from uuid import UUID

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

CHUNK = 256 * 1024
MIGRATION = Path(__file__).resolve().parents[1] / "infra" / "postgres" / "001_release_registry.sql"
KEY_COLUMNS = "namespace_id,project_id,release_id,version"
KEY_PARAMS = "CAST(:namespace_id AS uuid),:project_id,:release_id,:version"
KEY_WHERE = "namespace_id=CAST(:namespace_id AS uuid) AND project_id=:project_id AND release_id=:release_id AND version=:version"
HEADER = text("SELECT sha256,byte_count FROM atlas_registry.release_objects WHERE " + KEY_WHERE)
INSERT_HEADER = text("INSERT INTO atlas_registry.release_objects(" + KEY_COLUMNS +
                     ",sha256,byte_count) VALUES (" + KEY_PARAMS + ",:digest,:size) ON CONFLICT DO NOTHING RETURNING release_id")
INSERT_CHUNK = text("INSERT INTO atlas_registry.release_chunks(" + KEY_COLUMNS +
                    ",chunk_no,payload) VALUES (" + KEY_PARAMS + ",:seq,:payload)")
READ_CHUNKS = text("SELECT chunk_no,payload FROM atlas_registry.release_chunks WHERE " + KEY_WHERE +
                   " AND chunk_no>=:seq ORDER BY chunk_no LIMIT 4")


class RegistryError(Exception):
    """Registry failure safe to translate at the HTTP/CLI boundary."""


class RegistryUnavailable(RegistryError):
    pass


class RegistryConflict(RegistryError):
    pass


class RegistryIntegrityError(RegistryError):
    pass


class RegistryMissing(RegistryError):
    pass


@dataclass(frozen=True)
class AssetKey:
    namespace_uuid: str | UUID
    project_id: int
    release_id: int
    version: int

    def parameters(self):
        try:
            namespace = str(UUID(str(self.namespace_uuid)))
        except ValueError:
            raise ValueError("A canonical source namespace UUID is required.") from None
        for field, limit in (("project_id", 2**63), ("release_id", 2**63), ("version", 2**31)):
            v = getattr(self, field)
            if type(v) is not int or not 0 < v < limit:
                raise ValueError("Invalid canonical release key.")
        return dict(namespace_id=namespace, project_id=self.project_id, release_id=self.release_id, version=self.version)


def _params(key, expected_sha256, size):
    if not isinstance(expected_sha256, str) or not re.fullmatch("[0-9a-fA-F]{64}", expected_sha256):
        raise RegistryIntegrityError("Source release checksum is missing or invalid.")
    if type(size) is not int or not 0 <= size < 2**63:
        raise RegistryIntegrityError("Source release size is invalid.")
    return {**key.parameters(), "digest": expected_sha256.lower(), "size": size}


def _check_header(connection, binding):
    row = connection.execute(HEADER, binding).one_or_none()
    if row is None:
        raise RegistryMissing("Release is absent from the PostgreSQL registry.")
    if row.sha256 != binding["digest"] or row.byte_count != binding["size"]:
        raise RegistryConflict("The same release identity has different immutable metadata.")


def engine_from_url(url):
    try:
        parsed = make_url(url)
        if parsed.drivername not in ("postgresql", "postgresql+pg8000") or not parsed.database:
            raise ValueError
        return create_engine(parsed.set(drivername="postgresql+pg8000"), pool_pre_ping=True,
                             hide_parameters=True, connect_args={"timeout": 15})
    except (SQLAlchemyError, ImportError, ValueError, TypeError):
        raise RegistryUnavailable("Invalid PostgreSQL registry configuration or missing driver.") from None


def configured_registry():
    raw = os.environ.get("ATLAS_PG_REGISTRY_URL", "").strip()
    filename = os.environ.get("ATLAS_PG_REGISTRY_URL_FILE", "").strip()
    if raw and filename:
        raise RegistryUnavailable("Configure exactly one PostgreSQL registry URL source.")
    if filename:
        try:
            with Path(filename).open(encoding="utf-8") as stream:
                raw = stream.read(16385).strip()
            if not raw or len(raw) > 16384:
                raise ValueError
        except (ValueError, OSError, UnicodeError):
            raise RegistryUnavailable("PostgreSQL registry URL file is unavailable or invalid.") from None
    return Registry(engine_from_url(raw)) if raw else None


class Registry:
    """A trusted caller supplies the identity, size and digest of an authorized native release."""
    def __init__(self, engine):
        self.engine = engine

    def ensure_schema(self):
        try:
            with self.engine.begin() as db:
                for statement in MIGRATION.read_text(encoding="utf-8").split("-- next statement"):
                    db.exec_driver_sql(statement)
        except (OSError, SQLAlchemyError):
            raise RegistryUnavailable("PostgreSQL registry initialization failed.") from None

    def archive(self, key, expected_sha256, size, chunks):
        """Return True on the unique insert. Exact retries do not open their lazy native reader."""
        binding = _params(key, expected_sha256, size)
        try:
            with self.engine.begin() as db:
                if db.execute(INSERT_HEADER, binding).scalar_one_or_none() is None:
                    _check_header(db, binding)
                    return False
                digest = hashlib.sha256()
                pending = bytearray()
                seq = received = 0
                for part in chunks:
                    if not isinstance(part, (bytes, bytearray, memoryview)):
                        raise RegistryIntegrityError("Package source yielded a nonbinary chunk.")
                    data = memoryview(part).cast("B")
                    received += len(data)
                    if received > size:
                        raise RegistryIntegrityError("Package source exceeds its signed byte count.")
                    digest.update(data)
                    while data:
                        take = min(CHUNK-len(pending), len(data))
                        pending.extend(data[:take])
                        data = data[take:]
                        if len(pending) == CHUNK:
                            db.execute(INSERT_CHUNK, {**binding, "seq": seq, "payload": bytes(pending)})
                            seq += 1
                            pending.clear()
                if received != size or digest.hexdigest() != binding["digest"]:
                    raise RegistryIntegrityError("Package bytes do not match the native signed manifest.")
                if pending:
                    db.execute(INSERT_CHUNK, {**binding, "seq": seq, "payload": bytes(pending)})
            return True
        except SQLAlchemyError:
            raise RegistryUnavailable("PostgreSQL release archive transaction failed.") from None

    def open_verified(self, key, expected_sha256, size):
        """Return an anonymous seekable file, verified before HTTP response headers can be sent."""
        binding = _params(key, expected_sha256, size)
        output = tempfile.TemporaryFile("w+b")
        try:
            digest = hashlib.sha256()
            seq = received = 0
            with self.engine.connect() as db:
                _check_header(db, binding)
                while True:
                    rows = db.execute(READ_CHUNKS, {**binding, "seq": seq}).all()
                    if not rows:
                        break
                    for number, payload in rows:
                        required = min(CHUNK, size-received)
                        if number != seq or required <= 0 or len(payload) != required:
                            raise RegistryIntegrityError("Archived release has missing or malformed chunks.")
                        output.write(payload)
                        digest.update(payload)
                        received += len(payload)
                        seq += 1
            if received != size or digest.hexdigest() != binding["digest"]:
                raise RegistryIntegrityError("Archived release failed signed checksum or byte count verification.")
            output.seek(0)
            return output
        except SQLAlchemyError:
            output.close()
            raise RegistryUnavailable("PostgreSQL release read failed.") from None
        except BaseException:
            output.close()
            raise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=["init"])
    p.parse_args()
    registry = configured_registry()
    if registry is None:
        raise RegistryUnavailable("Provide an operator-configured PostgreSQL registry URL.")
    try:
        registry.ensure_schema()
        print("PostgreSQL release registry initialized.")
    finally:
        registry.engine.dispose()


if __name__ == "__main__":
    try:
        main()
    except RegistryError as error:
        sys.exit(str(error))

-- Run as the schema owner. Each marked statement is executed in one shared transaction.
CREATE SCHEMA IF NOT EXISTS atlas_registry;
-- next statement
CREATE TABLE IF NOT EXISTS atlas_registry.release_objects (
    namespace_id uuid NOT NULL,
    project_id bigint NOT NULL CHECK (project_id > 0),
    release_id bigint NOT NULL CHECK (release_id > 0),
    version integer NOT NULL CHECK (version > 0),
    sha256 text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    byte_count bigint NOT NULL CHECK (byte_count >= 0),
    archived_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(namespace_id, project_id, release_id, version)
);
-- next statement
CREATE TABLE IF NOT EXISTS atlas_registry.release_chunks (
    namespace_id uuid NOT NULL,
    project_id bigint NOT NULL,
    release_id bigint NOT NULL,
    version integer NOT NULL,
    chunk_no bigint NOT NULL CHECK (chunk_no >= 0),
    payload bytea NOT NULL CHECK (octet_length(payload) BETWEEN 1 AND 262144),
    PRIMARY KEY(namespace_id, project_id, release_id, version, chunk_no),
    FOREIGN KEY(namespace_id, project_id, release_id, version)
        REFERENCES atlas_registry.release_objects(namespace_id, project_id, release_id, version)
);
-- next statement
CREATE OR REPLACE FUNCTION atlas_registry.prevent_mutation() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Archived release content is immutable';
END;
$$;
-- next statement
CREATE OR REPLACE TRIGGER registry_objects_immutable
BEFORE UPDATE OR DELETE OR TRUNCATE ON atlas_registry.release_objects
FOR EACH STATEMENT EXECUTE FUNCTION atlas_registry.prevent_mutation();
-- next statement
CREATE OR REPLACE TRIGGER registry_chunks_immutable
BEFORE UPDATE OR DELETE OR TRUNCATE ON atlas_registry.release_chunks
FOR EACH STATEMENT EXECUTE FUNCTION atlas_registry.prevent_mutation();
-- next statement
CREATE OR REPLACE FUNCTION atlas_registry.validate_chunk_size() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    total bigint;
    remaining bigint;
BEGIN
    SELECT h.byte_count INTO STRICT total FROM atlas_registry.release_objects h
    WHERE h.namespace_id=NEW.namespace_id AND h.project_id=NEW.project_id
      AND h.release_id=NEW.release_id AND h.version=NEW.version;
    IF total = 0 OR NEW.chunk_no > (total-1)/262144 THEN
        RAISE EXCEPTION 'Chunk is outside the declared release';
    END IF;
    remaining := total - NEW.chunk_no * 262144;
    IF octet_length(NEW.payload) <> least(remaining,262144::bigint) THEN
        RAISE EXCEPTION 'Chunk length differs from the release manifest';
    END IF;
    RETURN NEW;
END;
$$;
-- next statement
CREATE OR REPLACE TRIGGER registry_chunk_bounds BEFORE INSERT ON atlas_registry.release_chunks
FOR EACH ROW EXECUTE FUNCTION atlas_registry.validate_chunk_size();

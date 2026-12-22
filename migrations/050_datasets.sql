CREATE TABLE IF NOT EXISTS dataset_previews (
 id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects, owner_id INTEGER NOT NULL REFERENCES users,
 name TEXT NOT NULL, source_format TEXT NOT NULL, original_text TEXT NOT NULL, mapping TEXT NOT NULL,
 base_version_id INTEGER REFERENCES dataset_versions, seed INTEGER NOT NULL, candidates TEXT NOT NULL, quarantine TEXT NOT NULL,
 input_count INTEGER NOT NULL, created_at TEXT NOT NULL, source_sha256 TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS dataset_versions (
 id INTEGER PRIMARY KEY,project_id INTEGER NOT NULL REFERENCES projects,name TEXT NOT NULL,revision INTEGER NOT NULL,
 parent_id INTEGER REFERENCES dataset_versions,restored_from INTEGER REFERENCES dataset_versions,preview_id INTEGER UNIQUE REFERENCES dataset_previews,
 owner_id INTEGER NOT NULL REFERENCES users,reason TEXT NOT NULL,created_at TEXT NOT NULL,sha256 TEXT NOT NULL,
 record_count INTEGER NOT NULL,quarantine_count INTEGER NOT NULL,request_key TEXT NOT NULL,UNIQUE(project_id,name,revision),UNIQUE(project_id,request_key));
CREATE TABLE IF NOT EXISTS dataset_members (
 version_id INTEGER NOT NULL REFERENCES dataset_versions,external_id TEXT NOT NULL,domain_id INTEGER NOT NULL REFERENCES domains,
 task_id INTEGER REFERENCES work_items,attempt_id INTEGER REFERENCES attempts,source_reference TEXT NOT NULL,source_group TEXT NOT NULL,
 prompt TEXT NOT NULL,answer TEXT NOT NULL,lineage TEXT NOT NULL,proposed_split TEXT NOT NULL,split TEXT NOT NULL CHECK(split IN ('train','validation','test')),
 PRIMARY KEY(version_id,external_id));
CREATE INDEX IF NOT EXISTS dataset_groups ON dataset_members(version_id,source_group,split);
CREATE TABLE IF NOT EXISTS dataset_quarantine (
 version_id INTEGER NOT NULL REFERENCES dataset_versions,row_num INTEGER NOT NULL,external_id TEXT NOT NULL,reason TEXT NOT NULL,PRIMARY KEY(version_id,row_num));
CREATE TRIGGER IF NOT EXISTS dataset_members_locked BEFORE UPDATE ON dataset_members BEGIN SELECT RAISE(ABORT,'frozen candidate membership'); END;
CREATE TRIGGER IF NOT EXISTS dataset_members_retained BEFORE DELETE ON dataset_members BEGIN SELECT RAISE(ABORT,'frozen candidate membership'); END;
CREATE TRIGGER IF NOT EXISTS dataset_versions_locked BEFORE UPDATE ON dataset_versions BEGIN SELECT RAISE(ABORT,'immutable candidate version'); END;
CREATE TRIGGER IF NOT EXISTS dataset_versions_retained BEFORE DELETE ON dataset_versions BEGIN SELECT RAISE(ABORT,'immutable candidate version'); END;
CREATE INDEX IF NOT EXISTS ix_dataset_previews_lookup ON dataset_previews(project_id,owner_id,name,source_format,source_sha256,base_version_id);
CREATE TRIGGER IF NOT EXISTS dataset_quarantine_locked BEFORE UPDATE ON dataset_quarantine BEGIN SELECT RAISE(ABORT,'immutable quarantine'); END;
CREATE TRIGGER IF NOT EXISTS dataset_quarantine_retained BEFORE DELETE ON dataset_quarantine BEGIN SELECT RAISE(ABORT,'immutable quarantine'); END;
CREATE TABLE IF NOT EXISTS dataset_release_links(
 version_id INTEGER PRIMARY KEY REFERENCES dataset_versions,release_id INTEGER NOT NULL UNIQUE REFERENCES op_releases,
 project_id INTEGER NOT NULL REFERENCES projects,actor_id INTEGER NOT NULL REFERENCES users,request_key TEXT NOT NULL,
 input_hash TEXT NOT NULL,source_sha256 TEXT NOT NULL,split_changes INTEGER NOT NULL,created_at TEXT NOT NULL,
 UNIQUE(project_id,request_key));
CREATE TRIGGER IF NOT EXISTS dataset_release_provenance_locked BEFORE UPDATE ON dataset_release_links BEGIN SELECT RAISE(ABORT,'immutable handoff provenance'); END;
CREATE TRIGGER IF NOT EXISTS dataset_release_provenance_retained BEFORE DELETE ON dataset_release_links BEGIN SELECT RAISE(ABORT,'immutable handoff provenance'); END;

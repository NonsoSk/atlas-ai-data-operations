CREATE TABLE IF NOT EXISTS op_blind_assignments(
 id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id), attempt_id INTEGER NOT NULL REFERENCES attempts(id),
 reviewer_id INTEGER NOT NULL REFERENCES users(id), status TEXT NOT NULL CHECK(status IN ('reserved','released','expired','completed','closed')),
 assigned_at TEXT NOT NULL, expires_at TEXT NOT NULL, system_expires TEXT NOT NULL, finished_at TEXT, review_id INTEGER REFERENCES reviews(id),
 CHECK(expires_at>assigned_at));
CREATE UNIQUE INDEX IF NOT EXISTS op_blind_current ON op_blind_assignments(attempt_id,reviewer_id) WHERE status='reserved';
CREATE INDEX IF NOT EXISTS op_blind_availability ON op_blind_assignments(attempt_id,status,expires_at,system_expires);
CREATE INDEX IF NOT EXISTS op_blind_reviewer ON op_blind_assignments(project_id,reviewer_id,status);

PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS world_migrations(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS world_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS clients(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS domains(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS users(
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','executive','lead','operations','contributor','reviewer','expert','qa','finance','client')),
 client_id INTEGER REFERENCES clients, cohort TEXT NOT NULL DEFAULT 'Harbor', language TEXT NOT NULL DEFAULT 'en',
 CHECK((role='client')=(client_id IS NOT NULL)));
CREATE INDEX IF NOT EXISTS ix_users_role ON users(role,id);
CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY, client_id INTEGER NOT NULL REFERENCES clients, name TEXT NOT NULL UNIQUE,
 domain_id INTEGER NOT NULL REFERENCES domains, target INTEGER NOT NULL CHECK(target>0), contract_cents INTEGER NOT NULL CHECK(contract_cents>=0),
 start_at TEXT NOT NULL, due_at TEXT NOT NULL CHECK(due_at>start_at));
CREATE TABLE IF NOT EXISTS world_quotas(project_id INTEGER NOT NULL REFERENCES projects, domain_id INTEGER NOT NULL REFERENCES domains, target INTEGER NOT NULL CHECK(target>=0), PRIMARY KEY(project_id,domain_id));
CREATE TABLE IF NOT EXISTS world_templates(id INTEGER PRIMARY KEY, domain_id INTEGER NOT NULL REFERENCES domains, family TEXT NOT NULL, prompt TEXT NOT NULL, tool TEXT NOT NULL, asset TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS world_workers(user_id INTEGER PRIMARY KEY REFERENCES users, skill_domain INTEGER NOT NULL REFERENCES domains,
 shift_offset INTEGER NOT NULL, hours_week INTEGER NOT NULL, agreement TEXT NOT NULL, start_at TEXT NOT NULL, end_at TEXT, skill_level INTEGER NOT NULL, weekly_absence_day INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS world_rates(user_id INTEGER NOT NULL REFERENCES users, effective_at TEXT NOT NULL, cents INTEGER NOT NULL CHECK(cents>0), PRIMARY KEY(user_id,effective_at));
CREATE TABLE IF NOT EXISTS work_items(id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects, domain_id INTEGER NOT NULL REFERENCES domains,
 title TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','claimed','submitted','rework','accepted','disputed','held','cancelled')),
 owner_id INTEGER REFERENCES users, version INTEGER NOT NULL DEFAULT 1 CHECK(version>0), guideline_version INTEGER NOT NULL DEFAULT 1,
 rubric_version INTEGER NOT NULL DEFAULT 1, cohort TEXT NOT NULL DEFAULT 'Harbor', difficulty INTEGER NOT NULL DEFAULT 1 CHECK(difficulty BETWEEN 1 AND 3),
 template_id INTEGER REFERENCES world_templates, created_at TEXT NOT NULL, due_at TEXT NOT NULL CHECK(due_at>=created_at));
CREATE INDEX IF NOT EXISTS ix_work_project ON work_items(project_id,id DESC);
CREATE INDEX IF NOT EXISTS ix_work_status ON work_items(project_id,status,id DESC);
CREATE INDEX IF NOT EXISTS ix_work_scope ON work_items(domain_id,cohort,guideline_version);
CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY, task_id INTEGER NOT NULL REFERENCES work_items,
 contributor_id INTEGER NOT NULL REFERENCES users, attempt_no INTEGER NOT NULL DEFAULT 1 CHECK(attempt_no>0),
 status TEXT NOT NULL DEFAULT 'submitted' CHECK(status IN ('submitted','rework','accepted','disputed','failed','rejected')), submitted_at TEXT NOT NULL,
 active_minutes REAL NOT NULL DEFAULT 0 CHECK(active_minutes>=0), queue_minutes REAL NOT NULL DEFAULT 0 CHECK(queue_minutes>=0),
 evidence TEXT NOT NULL DEFAULT '', answer TEXT NOT NULL DEFAULT '', tool TEXT NOT NULL DEFAULT '', tool_latency_ms INTEGER NOT NULL DEFAULT 0 CHECK(tool_latency_ms>=0),
 UNIQUE(task_id,attempt_no));
CREATE INDEX IF NOT EXISTS ix_attempt_date ON attempts(submitted_at,id);
CREATE INDEX IF NOT EXISTS ix_attempt_owner ON attempts(contributor_id,id);
CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY, attempt_id INTEGER NOT NULL REFERENCES attempts, reviewer_id INTEGER NOT NULL REFERENCES users,
 decision TEXT NOT NULL CHECK(decision IN ('accept','return','abstain')), rationale TEXT NOT NULL, evidence TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL,
 UNIQUE(attempt_id,reviewer_id));
CREATE TRIGGER IF NOT EXISTS world_review_independence BEFORE INSERT ON reviews BEGIN
 SELECT CASE WHEN NEW.reviewer_id=(SELECT contributor_id FROM attempts WHERE id=NEW.attempt_id) THEN RAISE(ABORT,'own work cannot be reviewed') END;
 SELECT CASE WHEN (SELECT role FROM users WHERE id=NEW.reviewer_id) NOT IN ('reviewer','expert','qa','lead') THEN RAISE(ABORT,'reviewer qualification required') END;
 SELECT CASE WHEN NEW.created_at<(SELECT submitted_at FROM attempts WHERE id=NEW.attempt_id) THEN RAISE(ABORT,'review predates submission') END;
END;
CREATE TABLE IF NOT EXISTS ledger(id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects, task_id INTEGER REFERENCES work_items,
 attempt_id INTEGER REFERENCES attempts, user_id INTEGER REFERENCES users, kind TEXT NOT NULL CHECK(kind IN ('cost','revenue')),
 amount_cents INTEGER NOT NULL CHECK(amount_cents>=0), event_at TEXT NOT NULL, source_key TEXT NOT NULL UNIQUE);
CREATE INDEX IF NOT EXISTS ix_ledger_project ON ledger(project_id,kind,event_at);
CREATE INDEX IF NOT EXISTS ix_ledger_task ON ledger(task_id);
CREATE TABLE IF NOT EXISTS payments(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users, amount_cents INTEGER NOT NULL CHECK(amount_cents>=0),event_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS world_settlements(payment_id INTEGER NOT NULL REFERENCES payments, ledger_id INTEGER NOT NULL UNIQUE REFERENCES ledger, PRIMARY KEY(payment_id,ledger_id));
CREATE TABLE IF NOT EXISTS world_deliveries(task_id INTEGER PRIMARY KEY REFERENCES work_items,attempt_id INTEGER UNIQUE NOT NULL REFERENCES attempts,
 delivered_at TEXT NOT NULL,client_decision TEXT CHECK(client_decision IN ('accepted','returned')),decided_at TEXT,CHECK(decided_at IS NULL OR decided_at>=delivered_at));
CREATE TABLE IF NOT EXISTS world_calendar(day TEXT PRIMARY KEY,weekday INTEGER NOT NULL,holiday INTEGER NOT NULL,demand_weight REAL NOT NULL);
CREATE TABLE IF NOT EXISTS world_seed_log(stage TEXT PRIMARY KEY,last_group INTEGER NOT NULL,config TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS world_manifest(id INTEGER PRIMARY KEY CHECK(id=1),payload TEXT NOT NULL,sha256 TEXT NOT NULL,signer_id INTEGER NOT NULL REFERENCES users,signed_at TEXT NOT NULL);
INSERT OR IGNORE INTO world_migrations(version) VALUES (1);

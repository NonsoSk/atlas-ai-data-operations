CREATE TABLE IF NOT EXISTS world_schedule(
 event_kind TEXT NOT NULL CHECK(event_kind IN ('attempt','review')), event_id INTEGER NOT NULL,
 attempt_id INTEGER NOT NULL REFERENCES attempts, worker_id INTEGER NOT NULL REFERENCES users,
 ready_at TEXT NOT NULL, start_at TEXT NOT NULL, finish_at TEXT NOT NULL,
 duration_seconds INTEGER NOT NULL CHECK(duration_seconds>0), local_day TEXT NOT NULL,
 PRIMARY KEY(event_kind,event_id), CHECK(finish_at>start_at AND start_at>=ready_at));
CREATE INDEX IF NOT EXISTS schedule_worker_interval ON world_schedule(worker_id,start_at,finish_at);

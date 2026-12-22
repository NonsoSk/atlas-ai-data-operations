import sqlite3
from atlas.insights import production_period

def test_expert_acceptance_uses_decision_month():
    c=sqlite3.connect(':memory:')
    c.executescript("""
    CREATE TABLE work_items(id INTEGER,project_id INTEGER,owner_id INTEGER);
    CREATE TABLE projects(id INTEGER); CREATE TABLE users(id INTEGER);
    CREATE TABLE attempts(id INTEGER,task_id INTEGER,status TEXT);
    CREATE TABLE reviews(attempt_id INTEGER,decision TEXT,created_at TEXT);
    CREATE TABLE op_adjudications(attempt_id INTEGER,decision TEXT,created_at TEXT);
    INSERT INTO work_items VALUES(1,1,4);
    INSERT INTO projects VALUES(1);
    INSERT INTO attempts VALUES(2,1,'accepted');
    INSERT INTO reviews VALUES(2,'accept','2026-11-30T12:00:00Z');
    INSERT INTO reviews VALUES(2,'return','2026-11-30T12:05:00Z');
    INSERT INTO op_adjudications VALUES(2,'accept','2026-12-01T09:00:00Z');
    """)
    assert production_period(c,1,'2026-11-01','2027-01-01')=={'2026-12':1}


def test_multiple_reviewers_complete_in_later_month_and_appeal_counts_once():
    c=sqlite3.connect(':memory:')
    c.executescript("""
    CREATE TABLE work_items(id INTEGER,project_id INTEGER,owner_id INTEGER);
    CREATE TABLE projects(id INTEGER); CREATE TABLE users(id INTEGER);
    CREATE TABLE attempts(id INTEGER,task_id INTEGER,status TEXT);
    CREATE TABLE reviews(attempt_id INTEGER,decision TEXT,created_at TEXT);
    CREATE TABLE op_adjudications(attempt_id INTEGER,decision TEXT,created_at TEXT);
    INSERT INTO projects VALUES(1);
    INSERT INTO work_items VALUES(1,1,3),(2,1,3),(3,1,3);
    INSERT INTO attempts VALUES(1,1,'accepted'),(2,2,'accepted'),(3,3,'accepted');
    INSERT INTO reviews VALUES(1,'accept','2026-11-30'),(1,'accept','2026-12-01'),(2,'return','2026-11-28');
    INSERT INTO op_adjudications VALUES(2,'return','2026-11-29'),(2,'accept','2026-12-02'),(2,'accept','2027-01-01');
    """)
    assert production_period(c,1,'2026-11-01','2027-01-31')=={'2026-12':2}

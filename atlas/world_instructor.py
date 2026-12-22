"""Explicit local instructor-only comparison. Never imported by web or assistant routers."""
import sqlite3
from contextlib import closing
from pathlib import Path
from .world import LABEL,truth_path


def compare(db, *, event_id, attempt_id, reveal=False):
    if not reveal:
        raise PermissionError("Explicit instructor reveal is required.")
    evidence=db.execute("""SELECT e.project_id,e.reason,e.actor_id,e.resource_id,n.batch
        FROM op_events e JOIN op_incidents n ON e.resource_id=n.id AND e.project_id=n.project_id
        WHERE e.id=? AND e.role IN ('lead','qa','operations','admin') AND e.resource='incidents'
        AND e.action IN ('hold','remediate','verify') AND length(trim(e.reason))>0""",(event_id,)).fetchone()
    if evidence is None:
        raise ValueError("First record an investigation decision and reason in the incident workflow.")
    task=db.execute("""SELECT a.id,a.task_id,a.submitted_at,w.project_id,w.cohort
        FROM attempts a JOIN work_items w ON w.id=a.task_id WHERE a.id=? AND w.project_id=?""",
        (attempt_id,evidence["project_id"])).fetchone()
    if task is None or evidence["batch"] not in ("*",task["cohort"]):
        raise ValueError("The attempt lies outside the incident project or affected cohort.")
    path=Path(truth_path(db))
    if not path.is_file():
        raise FileNotFoundError("The protected local evaluation store is unavailable.")
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as hidden:
        hidden.row_factory=sqlite3.Row
        truth=hidden.execute("SELECT defective,reason FROM truth WHERE attempt_id=?",(attempt_id,)).fetchone()
        if not truth:
            raise ValueError("This attempt has no synthetic instructor label.")
        injections=[dict(r) for r in hidden.execute("""SELECT code,cause,symptom FROM injections
          WHERE start_at<=? AND end_at>=? AND cohort IN ('all',?) ORDER BY code""",
          (task["submitted_at"][:10],task["submitted_at"][:10],task["cohort"]))]
    return {"label":LABEL,"audience":"Local instructor","investigation_event_id":event_id,"recorded_reason":evidence["reason"],
            "attempt_id":attempt_id,"task_id":task["task_id"],"synthetic_label":dict(truth),
            "overlapping_injections":injections,"interpretation":"An overlapping injection describes a simulated condition. It cannot establish the cause of an individual error."}

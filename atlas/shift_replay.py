"""Alternate capacity-respecting shift replay using immutable observed source demand."""
import json
import math
import sqlite3
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
from .world import LABEL

UTC=timezone.utc

def instant(raw):
    return datetime.fromisoformat(raw.replace("Z","+00:00"))

def stamp(moment):
    return moment.isoformat(timespec="seconds").replace("+00:00","Z")

def place(ready,seconds,worker,holidays,cutoff):
    """Place a nonpreemptible task on an eligible local shift with an employment bound."""
    offset=timedelta(hours=worker["shift_offset"])
    width=timedelta(hours=worker["hours_week"]/5)
    if seconds>width.total_seconds():
        return None
    end=min(cutoff,worker["exit"]) if worker["exit"] else cutoff
    ready=max(ready,worker["start"])
    local_day=(ready+offset).date()
    while ready<end:
        opening=datetime.combine(local_day,datetime.min.time(),UTC)+timedelta(hours=9)-offset
        candidate=max(ready,opening)
        finish=candidate+timedelta(seconds=seconds)
        if local_day.weekday()<5 and local_day.weekday()!=worker["weekly_absence_day"] and local_day not in holidays:
            if finish<=min(opening+width,end):
                return candidate,finish,local_day
        local_day+=timedelta(days=1)
        ready=datetime.combine(local_day,datetime.min.time(),UTC)+timedelta(hours=9)-offset
    return None


def replay(source,dest):
    if dest.execute("SELECT 1 FROM sqlite_master WHERE type='table'").fetchone():
        raise ValueError("Use an empty analytical destination; the operational namespace must be preserved.")
    m=json.loads(source.execute("SELECT payload FROM world_manifest").fetchone()[0])
    cutoff=instant(m["exclusive_cutoff"])
    workers={}
    for row in source.execute("SELECT * FROM world_workers"):
        w=dict(row);w["start"]=instant(w["start_at"]);w["exit"]=instant(w["end_at"]) if w["end_at"] else None
        workers[w["user_id"]]=w
    holidays={date.fromisoformat(row[0]) for row in source.execute("SELECT day FROM world_calendar WHERE holiday=1")}
    dest.executescript("""
      CREATE TABLE capacity_work(attempt_id INTEGER PRIMARY KEY,task_id INTEGER NOT NULL,project_id INTEGER NOT NULL,
       worker_id INTEGER NOT NULL,seconds INTEGER NOT NULL CHECK(seconds>=0),ready_at TEXT NOT NULL,
       planned_start TEXT,planned_finish TEXT,local_day TEXT,delay_seconds INTEGER,reason TEXT NOT NULL,
       CHECK((planned_start IS NULL)=(planned_finish IS NULL)), CHECK(planned_finish>=planned_start));
      CREATE INDEX capacity_worker_schedule ON capacity_work(worker_id,planned_start,attempt_id);
      CREATE TABLE capacity_shift(worker_id INTEGER NOT NULL,local_day TEXT NOT NULL,planned_seconds INTEGER NOT NULL,
       maximum_seconds INTEGER NOT NULL,PRIMARY KEY(worker_id,local_day),CHECK(planned_seconds<=maximum_seconds));
      CREATE TABLE replay_manifest(payload TEXT NOT NULL);
    """)
    cursor={}
    latest={}
    posted=[]
    previous_overlap=0
    input_rows=0
    past_due=0
    available_hours={uid:round(w["hours_week"]/5*3600) for uid,w in workers.items()}
    for row in source.execute("""SELECT a.id,a.task_id,a.contributor_id,w.project_id,a.submitted_at,a.active_minutes,w.due_at
           FROM attempts a JOIN work_items w ON w.id=a.task_id WHERE a.id<=? ORDER BY a.contributor_id,a.submitted_at,a.id""",(m["config"]["volume"],)):
        aid,tid,uid,pid,submitted_s,minutes,due=row
        seconds=round(minutes*60)
        submitted=instant(submitted_s)
        ready=submitted-timedelta(seconds=seconds)
        if uid in latest and latest[uid]>ready:
            previous_overlap+=1
        latest[uid]=submitted
        proposed=place(max(cursor.get(uid,ready),ready),seconds,workers[uid],holidays,cutoff)
        if proposed:
            begin,end,day=proposed
            cursor[uid]=end
            past_due+=end>instant(due)
            line=(aid,tid,pid,uid,seconds,stamp(ready),stamp(begin),stamp(end),day.isoformat(),round((begin-ready).total_seconds()),"scheduled")
        else:
            line=(aid,tid,pid,uid,seconds,stamp(ready),None,None,None,None,"no eligible shift before worker exit or reporting cutoff")
        posted.append(line)
        input_rows+=1
        if len(posted)==2000:
            dest.executemany("INSERT INTO capacity_work VALUES(?,?,?,?,?,?,?,?,?,?,?)",posted)
            posted.clear()
    if posted:
        dest.executemany("INSERT INTO capacity_work VALUES(?,?,?,?,?,?,?,?,?,?,?)",posted)
    dest.executemany("INSERT INTO capacity_shift VALUES(?,?,?,?)",((uid,day,total,available_hours[uid]) for uid,day,total in
        dest.execute("SELECT worker_id,local_day,sum(seconds) FROM capacity_work WHERE planned_start IS NOT NULL GROUP BY worker_id,local_day")))
    violations=dest.execute("""WITH intervals AS(SELECT worker_id,planned_start,lag(planned_finish) OVER(
          PARTITION BY worker_id ORDER BY planned_start,attempt_id) prev FROM capacity_work WHERE planned_start IS NOT NULL)
          SELECT count(*) FROM intervals WHERE prev>planned_start""").fetchone()[0]
    scheduled=dest.execute("SELECT count(*) FROM capacity_work WHERE planned_start IS NOT NULL").fetchone()[0]
    pcts={}
    if scheduled:
        for q in (.5,.9,.99):
            s=dest.execute("SELECT delay_seconds FROM capacity_work WHERE planned_start IS NOT NULL ORDER BY delay_seconds LIMIT 1 OFFSET ?",
                           (math.ceil(q*scheduled)-1,)).fetchone()[0]
            pcts[f"p{int(q*100)}_queue_hours"]=round(s/3600,3)
    out={"label":LABEL,"profile":m["config"]["profile"],"source_sha256":m["content_sha256"],"source_attempts":input_rows,
         "scheduled":scheduled,"unfilled":input_rows-scheduled,"past_original_task_due_date":past_due,"observed_interval_overlaps":previous_overlap,
         "replay_overlaps":violations,"over_capacity_shifts":dest.execute("SELECT count(*) FROM capacity_shift WHERE planned_seconds>maximum_seconds").fetchone()[0],
         "occupied_worker_days":dest.execute("SELECT count(*) FROM capacity_shift").fetchone()[0],**pcts,
         "assumptions":"All workers keep their observed assignments, effort, UTC shift offsets and employment dates. Weekday shifts start at 09:00 local; weekly hours are divided by five. The public holiday calendar and personal absence days block shifts. Submit time minus active effort estimates readiness. Unfinished work stays unfilled at the historical cutoff.",
         "limits":"This controlled schedule changes only productive placement. It does not replay the dependent reviews, rework decisions, payments or release gates. Records and signed baseline balances are unchanged."}
    if scheduled+out["unfilled"]!=m["config"]["volume"] or violations or out["over_capacity_shifts"]:
        raise ValueError("Source population or staffing invariants failed")
    dest.execute("INSERT INTO replay_manifest VALUES(?)",(json.dumps(out),))
    dest.commit()
    return out

"""Blind recomputation from source rows, with no imports from the serving app or its validators."""
import argparse
import json
import platform
import sqlite3
import sys
import time
from pathlib import Path


def read_only(path):
    db=sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)
    db.row_factory=sqlite3.Row
    db.execute('PRAGMA query_only=ON');db.execute('BEGIN')
    return db


def save_fresh(path,result):
    path=Path(path);path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('x') as stream:json.dump(result,stream,indent=2,ensure_ascii=False,allow_nan=False);stream.write('\n')


def rows(db,sql,args=()):
    return [dict(r) for r in db.execute(sql,args)]


def profile(db):
    """A count with no declared denominator is a whole-source row count."""
    queries={
      'roles':"SELECT role,count(DISTINCT id) users FROM users GROUP BY role ORDER BY role",
      'grain':"""SELECT (SELECT count(*) FROM clients) clients,(SELECT count(*) FROM projects) projects,
        (SELECT count(*) FROM domains) domains,(SELECT count(*) FROM work_items) tasks,
        (SELECT count(*) FROM attempts) attempts,(SELECT count(DISTINCT task_id) FROM attempts) attempted_tasks,
        (SELECT count(*) FROM reviews) reviews,(SELECT count(DISTINCT attempt_id) FROM reviews) reviewed_attempts,
        (SELECT count(*) FROM payments) payments,(SELECT count(*) FROM world_deliveries) deliveries,
        (SELECT count(*) FROM world_calendar) calendar_days,(SELECT count(DISTINCT substr(day,1,7)) FROM world_calendar) calendar_months""",
      'step_distributions':"""SELECT a.attempt_no,count(*) attempts,min(a.id) first_source_id,avg(a.active_minutes) mean_minutes
         FROM attempts a GROUP BY 1""",
      'review_assignment':"""SELECT a.id%10 id_residue,count(*) attempts,sum((SELECT count(*) FROM reviews r WHERE r.attempt_id=a.id)) decisions,
        sum(EXISTS(SELECT 1 FROM reviews r WHERE r.attempt_id=a.id)) reviewed,
        sum(a.attempt_no>1) corrections FROM attempts a GROUP BY 1 ORDER BY 1""",
      'review_conflict':"""SELECT count(*) votes,sum(r.reviewer_id=a.contributor_id) self_votes,
        sum(u.role NOT IN ('reviewer','qa','lead','expert')) role_mismatches,sum(r.created_at<a.submitted_at) before_submit
        FROM reviews r JOIN attempts a ON a.id=r.attempt_id JOIN users u ON u.id=r.reviewer_id""",
      'inconsistent_links':"""SELECT
        (SELECT count(*) FROM ledger l JOIN attempts a ON a.id=l.attempt_id JOIN work_items w ON w.id=l.task_id
          WHERE a.task_id!=w.id OR w.project_id!=l.project_id) ledger_task_project_mismatch,
        (SELECT count(*) FROM world_deliveries d JOIN attempts a ON a.id=d.attempt_id WHERE a.task_id!=d.task_id OR a.status!='accepted'
          OR trim(a.evidence)='' OR NOT EXISTS(SELECT 1 FROM reviews r WHERE r.attempt_id=a.id AND r.decision='accept' AND r.created_at<=d.delivered_at)) invalid_delivery,
        (SELECT count(*) FROM attempts a JOIN work_items w ON w.id=a.task_id WHERE a.submitted_at<w.created_at) premature_attempt,
        (SELECT count(*) FROM attempts a WHERE a.attempt_no>1 AND NOT EXISTS (SELECT 1 FROM attempts prev JOIN reviews r ON r.attempt_id=prev.id
          WHERE prev.task_id=a.task_id AND prev.attempt_no=a.attempt_no-1 AND r.decision='return' AND r.created_at<=a.submitted_at)) premature_rework,
        (SELECT count(*) FROM attempts a WHERE a.status='accepted' AND NOT EXISTS(SELECT 1 FROM reviews r WHERE r.attempt_id=a.id AND r.decision='accept')) unreviewed_accept,
        (SELECT count(*) FROM projects p WHERE p.target!=(SELECT sum(q.target) FROM world_quotas q WHERE q.project_id=p.id)) quota_mismatch""",
      'economic_closure':"""WITH alloc AS (SELECT s.payment_id,sum(l.amount_cents) total,min(l.user_id) min_user,max(l.user_id) max_user,
        max(l.event_at) earned,max(l.kind!='cost') nonpayroll FROM world_settlements s JOIN ledger l ON l.id=s.ledger_id GROUP BY s.payment_id)
        SELECT count(*) transactions,sum(p.amount_cents) paid_cents,sum(a.total) allocated_cents,
        sum(a.payment_id IS NULL OR p.amount_cents!=a.total OR p.user_id!=a.min_user OR p.user_id!=a.max_user OR p.event_at<a.earned OR a.nonpayroll) invalid
        FROM payments p LEFT JOIN alloc a ON a.payment_id=p.id""",
      'revenue':"""WITH x AS(SELECT d.task_id,d.client_decision,d.decided_at,coalesce(sum(l.amount_cents),0) posted,
        count(l.id) postings,p.contract_cents,p.target,sum(l.event_at!=d.decided_at) mistimed
        FROM world_deliveries d JOIN work_items w ON w.id=d.task_id JOIN projects p ON p.id=w.project_id
        LEFT JOIN ledger l ON l.task_id=d.task_id AND l.kind='revenue' GROUP BY d.task_id)
        SELECT count(*) delivered,sum(client_decision='accepted') accepted,sum(posted) posted_cents,
        sum(case when client_decision='accepted' then round(1.0*contract_cents/target) else 0 end) recomputed_cents,
        sum(postings!=case when client_decision='accepted' then 1 else 0 end OR coalesce(mistimed,0)>0) invalid
        FROM x""",
      'payroll_by_role':"""WITH e AS(SELECT user_id,count(*) earned_lines,sum(amount_cents) cents,
          sum(CASE WHEN event_at<'2026-09-01' AND NOT EXISTS(SELECT 1 FROM world_settlements s WHERE s.ledger_id=l.id) THEN amount_cents ELSE 0 END) aged_unsettled
          FROM ledger l WHERE kind='cost' GROUP BY user_id),p AS(SELECT user_id,count(*) n,sum(amount_cents) cents FROM payments GROUP BY user_id)
        SELECT u.role,count(*) earners,sum(p.user_id IS NOT NULL) paid_workers,sum(e.earned_lines) earned_lines,sum(e.cents) earned_cents,
        sum(coalesce(p.n,0)) payment_count,sum(coalesce(p.cents,0)) paid_cents,sum(e.aged_unsettled) unsettled_older_than_90d_cents FROM e JOIN users u ON e.user_id=u.id LEFT JOIN p ON p.user_id=e.user_id GROUP BY u.role""",
      'client_returns':"""SELECT count(*) prior_returns,sum(a.status='accepted' AND w.status='accepted') internally_accepted,
        sum(NOT EXISTS(SELECT 1 FROM attempts y WHERE y.task_id=a.task_id AND y.attempt_no>a.attempt_no)) no_later_attempt,
        sum(EXISTS(SELECT 1 FROM ledger l WHERE l.task_id=d.task_id AND l.kind='revenue')) already_billed
        FROM world_deliveries d JOIN attempts a ON a.id=d.attempt_id JOIN work_items w ON w.id=a.task_id WHERE d.client_decision='returned'""",
      'declared_skill':"""SELECT 'contributor' role,count(*) activities,sum(w.domain_id=wr.skill_domain) declared_primary_domain_matches FROM attempts a
        JOIN work_items w ON w.id=a.task_id JOIN world_workers wr ON wr.user_id=a.contributor_id UNION ALL SELECT 'reviewer',count(*),sum(w.domain_id=wr.skill_domain)
        FROM reviews r JOIN attempts a ON a.id=r.attempt_id JOIN work_items w ON w.id=a.task_id JOIN world_workers wr ON wr.user_id=r.reviewer_id""",
      'time_coverage':"""SELECT min(submitted_at) first_submission,max(submitted_at) last_submission,count(DISTINCT substr(submitted_at,1,7)) observed_months,
        sum(submitted_at>='2026-11-25') final_six_days_attempts FROM attempts""",
      'monthly_work':"""SELECT substr(submitted_at,1,7) month,count(*) attempts,round(avg(active_minutes),2) average_effort,
         round(avg(queue_minutes),2) average_wait FROM attempts GROUP BY month""",
      'project_distribution':"""SELECT w.project_id,count(*) attempts,count(distinct w.domain_id) covered_domains FROM attempts a JOIN work_items w ON w.id=a.task_id
          GROUP BY w.project_id ORDER BY attempts DESC""",
      'incidents':"""SELECT CASE WHEN w.created_at>='2026-11-28' THEN 'recovery' WHEN w.created_at>='2026-11-10' THEN 'guideline incident'
          WHEN w.created_at>='2026-10-22' THEN 'comparison' END period,w.cohort,w.guideline_version,
          count(DISTINCT a.id) primary_attempts,sum(r.decision='return') primary_returns,sum(trim(a.evidence)='') missing_evidence
          FROM work_items w JOIN attempts a ON a.task_id=w.id AND a.attempt_no=1 JOIN reviews r ON r.id=2*a.id
          WHERE w.project_id=1 AND w.created_at>='2026-10-22' GROUP BY period,w.cohort,w.guideline_version""",
      'active_effort_bins':"""SELECT w.difficulty,count(*) attempts,round(avg(a.active_minutes),2) mean,
        sum(a.active_minutes<10) under_10,sum(a.active_minutes>=10 AND a.active_minutes<30) ten_to_thirty,
        sum(a.active_minutes>=30 AND a.active_minutes<60) thirty_to_sixty,sum(a.active_minutes>=60) sixty_plus
        FROM attempts a JOIN work_items w ON a.task_id=w.id GROUP BY w.difficulty""",
      'backlog':"""SELECT w.status,count(*) tasks,min(w.created_at) oldest,round(avg(julianday('2026-12-01')-julianday(w.created_at)),2) mean_age_days FROM work_items w GROUP BY w.status""",
      'source_groups':"""SELECT a.tool,count(*) attempts,sum(trim(a.evidence)='') missing_source,
         sum(trim(a.evidence)!='' AND instr(a.evidence,'#case=')>0) case_references,sum(trim(a.evidence)!='' AND instr(a.evidence,';line=')>0) line_references
         FROM attempts a GROUP BY a.tool ORDER BY a.tool""",
      'unique_people_props':"""SELECT count(*) people,count(distinct id) identities,count(distinct name) distinct_names FROM users""",
      'actual_dates':"""SELECT min(day) starts,max(day) closes,max(cast(julianday(day)-julianday(previous) AS INTEGER)) max_day_gap
         FROM (SELECT day,lag(day) OVER(ORDER BY day) previous FROM world_calendar)""",
    }
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='world_schedule'").fetchone():
        queries['schedule_by_role']="""WITH booking AS(SELECT s.*,unixepoch(s.start_at) t0,unixepoch(s.finish_at) t1,
            max(unixepoch(s.finish_at)) OVER (PARTITION BY worker_id ORDER BY start_at,event_kind,event_id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) occupied
            FROM world_schedule s)
            SELECT b.event_kind,count(*) booked,round(sum(b.duration_seconds)/3600.0,2) total_hours,sum(b.t0<coalesce(b.occupied,0)) overlaps,
            sum(b.duration_seconds!=b.t1-b.t0 OR b.start_at<b.ready_at) time_or_duration_errors,
            sum(d.weekday>=5 OR d.holiday!=0 OR d.weekday=w.weekly_absence_day OR b.start_at<w.start_at OR (w.end_at IS NOT NULL AND b.finish_at>w.end_at)
                OR b.t0<unixepoch(local_day)+32400-w.shift_offset*3600 OR b.t1>unixepoch(local_day)+32400-w.shift_offset*3600+w.hours_week*720) closed_shift,
            sum(substr(datetime(b.t0+w.shift_offset*3600,'unixepoch'),1,10)!=local_day) local_date_mismatch
            FROM booking b JOIN world_workers w ON w.user_id=b.worker_id JOIN world_calendar d ON d.day=b.local_day GROUP BY b.event_kind"""
        queries['workweek']="""WITH weeks AS (SELECT worker_id,strftime('%G-%V',local_day) week,sum(duration_seconds) labor
               FROM world_schedule GROUP BY 1,2) SELECT count(*) weeks,sum(labor>3600*hours_week) over_weekly_hours
               FROM weeks JOIN world_workers ON user_id=worker_id"""
    else:
        queries['estimated_contributor_overlaps']="""WITH intervals AS(SELECT contributor_id,unixepoch(submitted_at)-round(active_minutes*60) first,
          unixepoch(submitted_at) last,id FROM attempts), chronology AS (SELECT i.*,max(last) OVER(
          PARTITION BY contributor_id ORDER BY first,id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) occupied FROM intervals i)
          SELECT count(*) attempts,sum(first<coalesce(occupied,-1)) overlapping_intervals FROM chronology"""
    out={name:rows(db,q) for name,q in queries.items()}
    out['foreign_key_violations']=len(rows(db,'PRAGMA foreign_key_check'))
    return out


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('db');ap.add_argument('receipt');a=ap.parse_args()
    t=time.perf_counter();c=read_only(a.db)
    results=profile(c);signature=json.loads(c.execute("select payload from world_manifest").fetchone()[0]);c.close()
    report={"source":a.db,"config":signature["config"],"stored_content_sha256":signature["content_sha256"],"python":sys.version.split()[0],
        "sqlite":sqlite3.sqlite_version,"host":sys.platform,"query_seconds":round(time.perf_counter()-t,3),"results":results}
    save_fresh(a.receipt,report)
    print('Saved',a.receipt,flush=True)

"""Reserve active labor intervals before booking any dependent simulated event."""
from collections import defaultdict
from datetime import date,timedelta
from fractions import Fraction
from .shift_replay import instant,place,stamp
from .world import ROOT

def exact_charge(rate_cents,seconds,agreement="hourly",overtime=False):
    fee=Fraction(rate_cents) if agreement=="per_task" else Fraction(rate_cents*seconds,3600)
    return round(fee*Fraction(6,5) if overtime else fee)

class Scheduler:
    def __init__(self,c,context,cutoff,version=3):
        self.version=version
        c.executescript((ROOT/"migrations/011_chronological.sql").read_text())
        self.cutoff=cutoff
        self.members={uid:dict(w) for uid,w in context[1].items()}
        self.pools={role:[self.members[w["id"]] for w in pool] for role,pool in context[0].items() if isinstance(pool,list)}
        self.days={date.fromisoformat(row[0]) for row in c.execute("SELECT day FROM world_calendar WHERE holiday=1")}
        self.cursor={u:instant(end) for u,end in c.execute("SELECT worker_id,max(finish_at) FROM world_schedule GROUP BY worker_id")}
        self.specialists=defaultdict(list)
        for w in self.members.values():self.specialists[(w['role'],w['skill_domain'])].append(w)
        self.rates=defaultdict(list)
        for u,start,cents in c.execute("SELECT user_id,effective_at,cents FROM world_rates ORDER BY effective_at DESC"):
            self.rates[u].append((start,cents))
        for worker in self.members.values():
            worker["start"]=instant(worker["start_at"])
            worker["exit"]=instant(worker["end_at"]) if worker["end_at"] else None

    def rate(self,uid,when):
        day=stamp(when)
        return next(cents for start,cents in self.rates[uid] if start<=day)

    def reserve(self,preferred,ready,seconds,kind,event_id,attempt_id,rows,excluded=None,keep=False):
        staff=self.members[preferred]
        # Retain the proposed worker unless the worker exits imminently or cannot
        # take this job before the cutoff. Reserve time for later client decisions.
        end=self.cutoff-timedelta(hours=1)
        candidates=[staff]
        if not keep and staff["exit"] and staff["exit"]<ready+timedelta(days=7):
            candidates.extend(w for w in self.pools[staff["role"]] if w["id"]!=preferred and w["id"]!=excluded
                              and w["cohort"]==staff["cohort"] and w["shift_offset"]==staff["shift_offset"])
        def slot(w):
            if w["id"]==excluded or (not keep and w["exit"] and w["exit"]<ready+timedelta(days=7)):return None
            return place(max(ready,self.cursor.get(w["id"],ready)),seconds,w,self.days,end)
        plan=None
        for candidate in candidates:
            plan=slot(candidate)
            if plan:break
        if self.version>=4 and not keep:
            pool=self.specialists[(staff["role"],staff["skill_domain"])]
            if (not plan or plan[0]>ready+timedelta(hours=1)) and pool:
                start=event_id%len(pool)
                for j in range(min(8,len(pool))):
                    other=pool[(start+j)%len(pool)]
                    if other['cohort']!=staff['cohort']:continue
                    test=slot(other)
                    if test and (not plan or test[1]<plan[1]):candidate,plan=other,test
        if not plan and not keep:
            pool=self.specialists[(staff["role"],staff["skill_domain"])] if self.version>=4 else self.pools[staff["role"]]
            for candidate in pool:
                if candidate["cohort"]==staff["cohort"]:
                    plan=slot(candidate)
                    if plan:break
        if not plan and not keep and self.version>=4 and kind=="review":
            for candidate in self.specialists[(staff["role"],staff["skill_domain"])]:
                plan=slot(candidate)
                if plan:break
        if not plan:
            raise ValueError(f"Capacity exhausted before cutoff for {kind} {event_id}; use a larger qualified workforce or earlier demand cutoff.")
        start,finish,local_day=plan
        self.cursor[candidate["id"]]=finish
        rows.append((kind,event_id,attempt_id,candidate["id"],stamp(ready),stamp(start),stamp(finish),seconds,local_day.isoformat()))
        return candidate,start,finish

    def book(self,data):
        # Input comprises unsigned task intents and seeded votes. Only the placed
        # times, actual actors and dependent amounts below enter the signed history.
        for key in ("attempts","reviews","ledger","payments","world_deliveries"):
            data[key]=[list(row) for row in data[key]]
        tasks={r[0]:r for r in data["work_items"]}
        by_attempt=defaultdict(list)
        for review in data["reviews"]:by_attempt[review[1]].append(review)
        ledger={r[0]:r for r in data["ledger"]}
        deliveries={r[1]:r for r in data["world_deliveries"]}
        last_review={}
        for a in data["attempts"]:
            aid,tid,uid,number=a[:4]
            task=tasks[tid]
            assigned=last_review[tid]+timedelta(minutes=6) if number>1 else instant(task[12])
            ready=assigned+timedelta(minutes=a[7])
            original_finish=instant(a[5])
            worker,start,finish=self.reserve(task[5] if number>1 else uid,ready,round(a[6]*60),"attempt",aid,aid,data["world_schedule"],keep=number>1 and self.version<4)
            uid=worker["id"];a[2]=uid;task[5]=uid
            a[5]=stamp(finish);a[7]=round((start-assigned).total_seconds()/60,3)
            labor=ledger[aid*8]
            rate=self.rate(uid,finish)
            overtime=15<=(self.cutoff.date()-finish.date()).days<=35
            if self.version>=5:
                cents=exact_charge(rate,round((finish-start).total_seconds()),worker["agreement"],overtime)
            else:
                cents=round((rate if worker["agreement"]=="per_task" else rate*a[6]/60)*(1.2 if overtime else 1))
            labor[4]=uid;labor[6]=cents;labor[7]=stamp(finish)
            prior=finish
            first_reviewer=None
            for index,review in enumerate(by_attempt[aid]):
                seconds=(4+task[10])*60
                ready=finish+max(timedelta(0),instant(review[6])-original_finish-timedelta(seconds=seconds))
                reviewer,_,decided=self.reserve(review[2],ready,seconds,"review",review[0],aid,data["world_schedule"],excluded=first_reviewer)
                review[2]=reviewer["id"];review[6]=stamp(decided)
                entry=ledger[aid*8+1+index]
                review_rate=self.rate(review[2],decided)
                entry[4]=review[2];entry[6]=exact_charge(review_rate,seconds) if self.version>=5 else round(review_rate*seconds/3600);entry[7]=review[6]
                first_reviewer=review[2];prior=max(prior,decided)
            last_review[tid]=prior
            if delivery:=deliveries.get(aid):
                sent=prior+timedelta(minutes=12)
                delivery[2]=stamp(sent)
                if delivery[3]:delivery[4]=stamp(sent+timedelta(minutes=24))
                if delivery[3]=="accepted":ledger[aid*8+3][7]=delivery[4]
        earnings=defaultdict(list)
        for payment,line in data["world_settlements"]:earnings[payment].append(ledger[line])
        for payment in data["payments"]:
            entries=earnings[payment[0]]
            if len({e[4] for e in entries})!=1:raise ValueError("Payment would span more than one worker")
            payment[1]=entries[0][4];payment[2]=sum(e[6] for e in entries)
            payment[3]=stamp(min(max(instant(e[7]) for e in entries)+timedelta(days=5),self.cutoff-timedelta(seconds=1)))
        return data


def validate_schedule(c):
    """Independently check persisted event intervals against employment, calendar and transaction rows."""
    checks={
        "productive interval overlaps":"""WITH intervals AS (SELECT start_at,max(finish_at) OVER(
            PARTITION BY worker_id ORDER BY start_at,event_kind,event_id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) occupied_until
            FROM world_schedule) SELECT count(*) FROM intervals WHERE start_at<occupied_until""",
        "work outside employment or reporting cutoff":"""SELECT count(*) FROM world_schedule s JOIN world_workers w ON w.user_id=s.worker_id
            WHERE s.start_at<w.start_at OR (w.end_at IS NOT NULL AND s.finish_at>w.end_at)
            OR s.finish_at>=(SELECT value FROM world_meta WHERE key='report_cutoff')""",
        "interval on closed shift or absence":"""SELECT count(*) FROM world_schedule s JOIN world_workers w ON w.user_id=s.worker_id
            LEFT JOIN world_calendar d ON d.day=s.local_day
            WHERE d.day IS NULL OR d.holiday=1 OR d.weekday>=5 OR d.weekday=w.weekly_absence_day
            OR unixepoch(s.start_at)<unixepoch(s.local_day||' 09:00:00')-w.shift_offset*3600
            OR unixepoch(s.finish_at)>unixepoch(s.local_day||' 09:00:00')-w.shift_offset*3600+w.hours_week*720""",
        "worker days above capacity":"""SELECT count(*) FROM (SELECT worker_id,local_day,sum(duration_seconds) productive
            FROM world_schedule GROUP BY worker_id,local_day) a JOIN world_workers w ON w.user_id=a.worker_id WHERE productive>w.hours_week*720""",
        "duration or readiness mismatch":"""SELECT count(*) FROM world_schedule WHERE unixepoch(finish_at)-unixepoch(start_at)!=duration_seconds OR start_at<ready_at""",
        "orphaned or mismatched submission interval":"""SELECT count(*) FROM attempts a LEFT JOIN world_schedule s ON s.event_kind='attempt' AND s.event_id=a.id
            WHERE s.event_id IS NULL OR s.attempt_id!=a.id OR s.worker_id!=a.contributor_id OR s.finish_at!=a.submitted_at
               OR s.duration_seconds!=round(a.active_minutes*60)""",
        "orphaned or mismatched review interval":"""SELECT count(*) FROM reviews r LEFT JOIN world_schedule s ON s.event_kind='review' AND s.event_id=r.id
            JOIN attempts a ON a.id=r.attempt_id JOIN work_items w ON w.id=a.task_id
            WHERE s.event_id IS NULL OR s.attempt_id!=a.id OR s.worker_id!=r.reviewer_id OR s.finish_at!=r.created_at
                OR s.start_at<a.submitted_at OR s.duration_seconds!=60*(4+w.difficulty)""",
        "missing or extra schedule identities":"""SELECT abs((SELECT count(*) FROM world_schedule)-(SELECT count(*) FROM attempts)-(SELECT count(*) FROM reviews))""",
        "attempt starts before assignment or approved return":"""SELECT count(*) FROM world_schedule s JOIN attempts a ON a.id=s.attempt_id
            JOIN work_items w ON w.id=a.task_id WHERE s.event_kind='attempt' AND
            (s.start_at<w.created_at OR (a.attempt_no>1 AND NOT EXISTS(
            SELECT 1 FROM attempts prev JOIN reviews r ON r.attempt_id=prev.id WHERE prev.task_id=a.task_id
            AND prev.attempt_no=a.attempt_no-1 AND r.decision='return' AND r.created_at<=s.start_at)))""",
        "labor accrual differs from completed service":"""SELECT count(*) FROM world_schedule s JOIN ledger l ON l.id=CASE
            WHEN s.event_kind='attempt' THEN s.attempt_id*8 ELSE s.attempt_id*8+1+s.event_id%2 END
            WHERE l.user_id!=s.worker_id OR l.event_at!=s.finish_at OR l.kind!='cost'""",
        "missing labor accrual":"""SELECT abs((SELECT count(*) FROM world_schedule)-(SELECT count(*) FROM ledger WHERE kind='cost'))""",
        "delivery or recognition before supporting decisions":"""SELECT count(*) FROM world_deliveries d
            WHERE EXISTS(SELECT 1 FROM reviews r WHERE r.attempt_id=d.attempt_id AND r.created_at>d.delivered_at)
            OR d.decided_at<d.delivered_at OR EXISTS(SELECT 1 FROM ledger l WHERE l.source_key='delivery:'||d.task_id AND l.event_at!=d.decided_at)""",
    }
    failures={name:c.execute(sql).fetchone()[0] for name,sql in checks.items()}
    summary={r[0]:{"intervals":r[1],"workers":r[2],"productive_hours":round(r[3]/3600,2),"first_start":r[4],"last_finish":r[5]}
             for r in c.execute("SELECT event_kind,count(*),count(DISTINCT worker_id),sum(duration_seconds),min(start_at),max(finish_at) FROM world_schedule GROUP BY event_kind")}
    return failures,summary

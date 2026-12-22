"""Versioned, deterministic synthetic operations data. No network calls or real identities."""
from __future__ import annotations

import bisect
import calendar
import hashlib
import json
import math
import os
import random
import sqlite3
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .world_assets import correct_answer, incorrect_answer, source_reference

ROOT = Path(__file__).resolve().parents[1]
LABEL = "Synthetic data • Portfolio simulation"
DOMAINS = ("Finance", "Accounting", "E-commerce", "Logistics", "Procurement", "Customer support",
           "Software engineering", "Analytics", "Statistics", "Marketing", "HR", "Education",
           "Legal document classification", "Insurance", "Travel", "Agriculture", "Manufacturing",
           "Energy", "Public administration", "Language services")
COHORTS = ("Harbor", "Juniper", "Cedar", "Meridian")
CLIENTS = ("Northstar Office", "Cinderline Systems", "Marble Kite Works", "Juniper Vale",
           "Cobalt Terrace", "Evening Atlas", "Plume Harbor", "Fern Relay", "Amber Ladder", "Copper Fable")
FAMILIES = (
    ("Balance reconciliation", "Reconcile the net amount to approved source lines", "spreadsheet", "invoice.csv"),
    ("Exception report", "Identify the exception and cite its source", "document", "policy.txt"),
    ("Queue analysis", "Select eligible rows and report the count", "sql", "inventory.sqlite"),
    ("Trend interpretation", "Compare the observations at the two reporting cutoffs", "chart", "trend.svg"),
    ("Region annotation", "Locate the outlined unit on the inspection panel", "image", "inspection.png"),
    ("Segment review", "Record the first tone interval in milliseconds", "audio", "signal.wav"),
    ("Action verification", "Identify the first saved state after the edit", "screen", "actions.json"),
    ("Evidence selection", "Select and quote the passage supporting the decision", "document", "policy.txt"),
)
# attempts, clients, projects, contributors, reviewers, experts, project leads
PROFILES = {"tiny": (100, 2, 3, 12, 6, 2, 2), "demo": (5000, 4, 8, 96, 20, 8, 4),
            "full": (500000, 10, 30, 2500, 250, 100, 25),
            "stress": (1000000, 10, 30, 2500, 250, 100, 25)}
WORLD_VERSION = 2


def connect(path):
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(path), timeout=30)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA busy_timeout=30000")
    return db


def init_db(conn):
    conn.executescript((ROOT / "migrations/001_world.sql").read_text())
    conn.commit()


def truth_path(conn):
    path = conn.execute("PRAGMA database_list").fetchone()[2]
    return Path(path).with_name(Path(path).name + ".evaluation.sqlite") if path else ":memory:"


def _evaluation(conn):
    path = truth_path(conn)
    if str(path) != ":memory:":
        descriptor = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
        os.close(descriptor)
    conn.execute("ATTACH DATABASE ? AS instructor", (str(path),))
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS instructor.truth(attempt_id INTEGER PRIMARY KEY, defective INTEGER NOT NULL,reason TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS instructor.injections(code TEXT PRIMARY KEY, start_at TEXT,end_at TEXT,cohort TEXT,cause TEXT,symptom TEXT);
    """)


def _iso(value):
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


def _utc(day):
    return datetime.combine(day, datetime.min.time(), timezone.utc)


def _window(end):
    index = end.year * 12 + end.month - 18
    return date(index // 12, index % 12 + 1, 1)


def _stream(seed, group, channel):
    return random.Random(seed * 100000000003 + group * 1009 + channel * 1000003)


def _events(days):
    # Offsets are relative to the exclusive reporting cutoff.
    return [
        ("guideline", 21, 4, "Juniper", "A revised tool-citation example omits the workbook range.", "More unsupported totals"),
        ("capacity", 33, 17, "all", "The senior review shift loses coverage.", "Longer decision queues"),
        ("demand", 75, 54, "all", "An extra delivery order is scheduled.", "More submissions per business day"),
        ("weak_gold", 100, 84, "Cedar", "A borderline rubric anchor permits two interpretations.", "Independent decisions disagree"),
        ("duplicate", 155, 135, "all", "A source importer repeats case prompts.", "More exact and near matches"),
        ("late_file", 46, 38, "all", "Revised source material arrives after assignment.", "Waiting time increases"),
        ("evidence", 21, 4, "Juniper", "The pilot omits source range references.", "Missing tool evidence"),
        ("split_overlap", 155, 135, "all", "A repeated source spans proposed training and test batches.", "Source IDs repeat across candidate splits"),
        ("noisy_rule", 122, 108, "Harbor", "A whitespace normalizer misses a source prefix.", "Valid citations have irregular whitespace"),
        ("attrition", 90, 1, "Meridian", "A scheduled rotation ends.", "Fewer available workers"),
        ("overrun", 35, 15, "all", "A specialist shift earns an overtime premium.", "Increased labor cost per minute"),
        ("mix", 75, 54, "all", "The added order contains more complex cases.", "Lower aggregate yield with comparable within-tier decisions"),
    ]


def _dimensions(conn, config, shape, start, cutoff):
    _, clients, projects, contributors, reviewers, experts, leads = shape
    from fractions import Fraction
    seed = config["seed"]
    conn.executemany("INSERT INTO clients VALUES(?,?)", enumerate(CLIENTS[:clients], 1))
    conn.executemany("INSERT INTO domains VALUES(?,?)", enumerate(DOMAINS, 1))
    rows = []
    for domain_id, domain in enumerate(DOMAINS, 1):
        for i, (family, prompt, tool, asset) in enumerate(FAMILIES):
            rows.append(((domain_id-1)*len(FAMILIES)+i+1, domain_id, family, f"{domain}: {prompt}.", tool, asset))
    conn.executemany("INSERT INTO world_templates VALUES(?,?,?,?,?,?)", rows)
    for p in range(1, projects+1):
        client = 1 + (p-1) % clients
        domain = (p*7-1) % 20 + 1
        name = "Northstar Office Agent" if p == 1 else f"{CLIENTS[client-1]} · {DOMAINS[domain-1]} {1+(p-1)//clients}"
        target = 50000 if p == 1 else 2600 + ((p*7657) % 20900)
        begins = cutoff - timedelta(days=42) if p == 1 else start
        ends = begins + timedelta(weeks=8) if p == 1 else cutoff + timedelta(days=(p*7)%31+2)
        conn.execute("INSERT INTO projects VALUES(?,?,?,?,?,?,?,?)",
                     (p, client, name, domain, target, target*(3000 if p==1 else 2450), _iso(_utc(begins)), _iso(_utc(ends))))
        available = list(range(1, 16)) if p == 1 else sorted({domain, domain%20+1, (domain+8)%20+1})
        quotas = [(p, d, target//len(available)+(i<target%len(available))) for i,d in enumerate(available)]
        conn.executemany("INSERT INTO world_quotas VALUES(?,?,?)", quotas)
    names = ("Ari", "Mira", "Dev", "Nell", "Ava", "Oren", "Rin", "Sela", "Zia", "Ivo", "Lio", "Pia")
    surnames = ("Vale", "Tern", "Fenn", "Lake", "Moss", "Wren", "Cove", "Reed", "Ash", "Grey", "Elan", "Frost", "Quill")
    roles = (("lead",leads),("contributor",contributors),("reviewer",reviewers),("expert",experts),("admin",1),("executive",1),
             ("operations",1),("qa",1),("finance",1),("client",clients))
    uid = 0
    for role, count in roles:
        for index in range(count):
            uid += 1
            rng = _stream(seed, uid, 19)
            cohort = COHORTS[index % 4]
            name = f"{names[index%len(names)]} {surnames[(index//len(names)+uid*3)%len(surnames)]} {uid:03}"
            language = config["locale"] if index%8 else "fr"
            conn.execute("INSERT INTO users VALUES(?,?,?,?,?,?)", (uid,name,role,index+1 if role=="client" else None,cohort,language))
            if role in ("lead","contributor","reviewer","expert"):
                onboard = start + timedelta(days=rng.randrange(80) if index%6==5 else 0)
                exits = cutoff - timedelta(days=90+rng.randrange(5)) if cohort=="Meridian" and index%13==3 and index>20 else None
                agreement = "per_task" if role=="contributor" and uid%4==0 else "hourly"
                base_rate = rng.randint(890,1630) if agreement=="per_task" else rng.randint(1700,3400) + (800 if role=="reviewer" else 0)
                conn.execute("INSERT INTO world_workers VALUES(?,?,?,?,?,?,?,?,?)",
                             (uid, index%20+1,(-5,0,1,5,8)[index%5], (30,36,40)[index%3],agreement,_iso(_utc(onboard)),
                              _iso(_utc(exits)) if exits else None,1+index%3,rng.randint(0,6) if index%7==0 else -1))
                conn.executemany("INSERT INTO world_rates VALUES(?,?,?)", [(uid,_iso(_utc(onboard)),base_rate),
                    (uid,_iso(_utc(cutoff-timedelta(days=120))),round(Fraction(base_rate*21,20)) if config["generator_version"]>=5 else round(base_rate*1.05))])
    day = start
    while day < cutoff:
        holiday = (day.month,day.day) in ((1,1),(5,1),(12,25))
        age = (cutoff-day).days
        weight = (0.12 if holiday else (0.25 if day.weekday()>=5 else 1.0))*(1.6 if 54<=age<=75 else 1)
        conn.execute("INSERT INTO world_calendar VALUES(?,?,?,?)", (day.isoformat(),day.weekday(),int(holiday),weight))
        day += timedelta(days=1)
    for code, earliest, latest, cohort, cause, symptom in _events(None):
        conn.execute("INSERT INTO instructor.injections VALUES(?,?,?,?,?,?)", (code,(cutoff-timedelta(days=earliest)).isoformat(),
            (cutoff-timedelta(days=latest)).isoformat(),cohort,cause,symptom))
    conn.executemany("INSERT INTO world_meta VALUES(?,?)", (("demo_clock",_iso(_utc(cutoff))),("report_cutoff",_iso(_utc(cutoff))),
                     ("generator_config",json.dumps(config,sort_keys=True))))


def _context(conn, cutoff):
    workers = defaultdict(list)
    members = {}
    for row in conn.execute("""SELECT u.id,u.role,u.cohort,w.*, min(r.cents) base FROM users u JOIN world_workers w ON w.user_id=u.id
                               JOIN world_rates r ON r.user_id=u.id GROUP BY u.id ORDER BY u.id"""):
        row = dict(row)
        row["onboard"] = date.fromisoformat(row["start_at"][:10])
        row["exit"] = date.fromisoformat(row["end_at"][:10]) if row["end_at"] else None
        workers[row["role"]].append(row)
        members[row["id"]] = row
    days,weights = [],[]
    for d,w in conn.execute("SELECT day,demand_weight FROM world_calendar ORDER BY day"):
        days.append(date.fromisoformat(d))
        weights.append(w+(weights[-1] if weights else 0))
    quotas = defaultdict(list)
    for p,d in conn.execute("SELECT project_id,domain_id FROM world_quotas ORDER BY project_id,domain_id"):
        quotas[p].append(d)
    from .world_v4 import pools_by_domain
    for role in ("contributor","reviewer"):
        workers[role+"_by_domain"]=pools_by_domain(workers[role])
    return workers,members,days,weights,quotas


def _choose(pool,rng,day,domain=None,exclude=None):
    eligible = lambda w: w["id"]!=exclude and w["onboard"]<=day and (not w["exit"] or day<w["exit"]) and w["weekly_absence_day"]!=day.weekday()
    candidate = None
    for _ in range(10):
        w = rng.choice(pool)
        if eligible(w):
            candidate = w
            if domain is None or w["skill_domain"]==domain:
                return w
    if candidate:
        return candidate
    return next(w for w in pool if eligible(w))


def _group(group, config, total, context, cutoff):
    workers,_,days,weights,quotas = context
    demand,performance,quality,rating = [_stream(config["seed"],group,channel) for channel in (2,3,4,5)]
    # The chronological profile reserves the declared clearance window to finish queued work.
    v4=config["generator_version"]>=4
    last_demand=-1-config["clearance_days"] if config["generator_version"]>=3 else -1
    if v4:
        while days[last_demand].weekday()>=5 or (days[last_demand].month,days[last_demand].day) in ((1,1),(5,1),(12,25)):
            last_demand-=1
    final_weight=weights[last_demand]
    day = days[bisect.bisect_left(weights,(group+demand.random())/(total//10)*final_weight)]
    age = (cutoff-day).days
    if group == total//10-1 and age>42:
        age=1+config["clearance_days"] if config["generator_version"]>=3 else 1
        day=days[last_demand] if v4 else cutoff-timedelta(days=age)
        age=(cutoff-day).days
    project_ids = list(quotas)[1:]
    project = 1 if age<=42 and (demand.random()<0.72 or group==total//10-1) else demand.choices(project_ids,[i**-0.68 for i in range(1,len(project_ids)+1)])[0]
    domain = demand.choice(quotas[project])
    data = defaultdict(list)
    first = None
    # Independent trajectories start in the worker's local morning. The second
    # submission for a returned first trajectory explicitly follows its decision.
    # Eligibility ranks are sampled before work quality, keeping the exact review quota
    # without making its membership recoverable from an external identifier.
    identifiers=_stream(config["seed"],group,9).sample(range(1,11),10) if v4 else range(1,11)
    def staff(role,rng,exclude=None):
        pool=workers[role]
        if v4:
            specialized=workers[role+"_by_domain"].get(domain,[])
            if any(w["id"]!=exclude and w["onboard"]<=day and (not w["exit"] or day<w["exit"]) and w["weekly_absence_day"]!=day.weekday() for w in specialized):
                pool=specialized
        return _choose(pool,rng,day,domain if role=="contributor" else None,exclude)
    for slot,offset in enumerate(identifiers):
        aid = group*10+offset
        repeated = slot==1 and first and first["returned"]
        worker = first["worker"] if repeated else staff("contributor",demand)
        user = worker["id"]
        cohort = worker["cohort"]
        difficulty = first["difficulty"] if repeated else demand.choices((1,2,3),(1,3,5) if 54<=age<=75 else (5,3,1))[0]
        family = first["family"] if repeated else demand.randrange(len(FAMILIES))
        tid = (domain-1)*len(FAMILIES)+family+1
        guideline = 2 if age<=21 and cohort=="Juniper" else 1
        tool,asset = FAMILIES[family][-2:]
        service_ms = min(60000,round(performance.lognormvariate(6.7+0.15*family,0.64)))
        experience = min((day-worker["onboard"]).days/75,1)
        minutes = min(105, max(2, round(performance.lognormvariate(2.65+.30*difficulty+.02*(domain%7)-.29*experience-.05*worker["skill_level"],
                                                               config["time_sigma"]) + service_ms/60000,1)))
        queue = round(min(300, performance.expovariate(1/(41 if 38<=age<=46 else 12))),1)
        created = _utc(day)+timedelta(hours=max(0,8-worker["shift_offset"]),minutes=demand.randrange(40))
        if v4 and age<=3:
            # The closing intake is an overnight file drop. Actual work must still fit a worker shift.
            created=_utc(day)+timedelta(minutes=created.minute)
        begin = max(created,first["decision_time"]+timedelta(minutes=6)) if repeated else created
        deadline = _utc(cutoff)-timedelta(seconds=1)
        submitted = min(begin+timedelta(minutes=minutes+queue),deadline-timedelta(minutes=70))
        task = first["task"] if repeated else aid
        ref = task-1 if 135<=age<=155 and slot==3 else task
        ev = source_reference(family,asset,ref,config["generator_version"])
        defect_prob = min(.90, config["defect_rate"] + .033*(difficulty-1) + (.26 if guideline==2 and age>=4 else 0))
        defective = quality.random() < defect_prob*(.45 if repeated else 1.0)
        reason = quality.choice(("missing source range","arithmetic discrepancy","unsupported unit")) if defective else "correct"
        if reason=="missing source range" or quality.random()<.013:
            ev = ""
        if cohort=="Harbor" and 108<=age<=122:
            ev = "  "+ev+"  "
        answer_value = incorrect_answer(family,ref,config["seed"]) if defective and reason!="missing source range" else correct_answer(family,ref,config["seed"])
        answer = f"{FAMILIES[family][0]}. Source case {ref}. {answer_value}"
        reviewed = slot<6
        v1 = "return" if quality.random() < (.87 if defective else .035) else "accept"
        if not reviewed:
            status = "failed" if slot==6 or (not ev.strip() and slot%2==1) else "submitted"
        else:
            status = "rework" if v1=="return" else "accepted"
        second = slot==4
        disagrees = second and rating.random()<(.44 if 84<=age<=100 and cohort=="Cedar" else .055)
        if disagrees:
            status = "disputed"
        workstatus = "rework" if status=="failed" else status
        if not repeated:
            title = f"{FAMILIES[family][0]} · {DOMAINS[domain-1]} / case {ref:06}"
            data["work_items"].append([task,project,domain,title,workstatus,user,1,guideline,guideline,cohort,difficulty,tid,_iso(created),_iso(created+timedelta(days=3))])
        else:
            data["work_items"][0][4]=workstatus
            data["work_items"][0][6]=2
        data["attempts"].append((aid,task,user,2 if repeated else 1,status,_iso(submitted),minutes,queue,ev,answer,tool,service_ms))
        data["instructor.truth"].append((aid,int(defective),reason))
        # Keys derived from group and slot leave fixed room for independent review costs and revenue.
        line_id = aid*8
        rate = worker["base"]*(1.05 if age<=120 else 1)
        labor = round((rate if worker["agreement"]=="per_task" else rate*minutes/60)*(1.20 if 15<=age<=35 else 1))
        data["ledger"].append((line_id,project,task,aid,user,"cost",labor,_iso(submitted),f"attempt:{aid}:labor"))
        if not v4 and slot in (0,2):
            pay = group*2+(1 if slot==0 else 2)
            data["payments"].append([pay,user,labor,_iso(min(submitted+timedelta(days=5),deadline))])
            data["world_settlements"].append((pay,line_id))
        if not v4 and repeated:
            data["payments"][0][2]+=labor
            data["payments"][0][3]=_iso(min(submitted+timedelta(days=5),deadline))
            data["world_settlements"].append((group*2+1,line_id))
        decision_time = min(submitted+timedelta(minutes=min(60,5+rating.expovariate(1/(30 if 17<=age<=33 else 7)))), deadline)
        if reviewed:
            r1=staff("reviewer",rating)
            for j in range(1+int(second)):
                reviewer = r1 if j==0 else staff("reviewer",rating,r1["id"])
                vote = ("return" if v1=="accept" else "accept") if j and disagrees else v1
                when = min(decision_time+timedelta(minutes=j*4),deadline)
                rationale = ("Source supports the reported result." if vote=="accept" else "Recheck the cited source and reported result.")
                data["reviews"].append((aid*2+j,aid,reviewer["id"],vote,rationale,ev.strip() or "No source reference supplied.",_iso(when)))
                data["ledger"].append((line_id+1+j,project,task,aid,reviewer["id"],"cost",round(reviewer["base"]*(4+difficulty)/60),_iso(when),f"review:{aid}:{j}"))
                decision_time=when
            if status=="accepted" and rating.random()<.79:
                delivered=min(decision_time+timedelta(minutes=12),deadline)
                client_vote=rating.choices(("accepted","returned",None),(.93,.035,.035))[0]
                decided=min(delivered+timedelta(minutes=24),deadline) if client_vote else None
                if ev.strip():
                    data["world_deliveries"].append((task,aid,_iso(delivered),client_vote,_iso(decided) if decided else None))
                    if client_vote=="accepted":
                        data["ledger"].append((line_id+3,project,task,aid,None,"revenue",3000 if project==1 else 2450,_iso(decided),f"delivery:{task}"))
        if slot==0:
            first=dict(task=task,worker=worker,returned=status=="rework",decision_time=decision_time,difficulty=difficulty,family=family)
    return data


def _repair_evaluation(conn, config, total, context, cutoff):
    # Separate database files can reach different checkpoints after a host power
    # failure. Restore missing deterministic truth rows before signing the census.
    count, first, last = conn.execute("SELECT count(*),min(attempt_id),max(attempt_id) FROM instructor.truth").fetchone()
    if (count, first, last) != (total, 1, total):
        with conn:
            conn.execute("DELETE FROM instructor.truth WHERE attempt_id<1 OR attempt_id>?", (total,))
        for start in range(0, total//10, 250):
            stop = min(start+250, total//10)
            existing = conn.execute("SELECT count(*) FROM instructor.truth WHERE attempt_id BETWEEN ? AND ?", (start*10+1,stop*10)).fetchone()[0]
            if existing != (stop-start)*10:
                with conn:
                    for group in range(start,stop):
                        rows = _group(group, config, total, context, cutoff)["instructor.truth"]
                        conn.executemany("INSERT OR REPLACE INTO instructor.truth VALUES(?,?,?)", rows)
    with conn:
        for code, earliest, latest, cohort, cause, symptom in _events(None):
            conn.execute("INSERT OR IGNORE INTO instructor.injections VALUES(?,?,?,?,?,?)",
                (code,(cutoff-timedelta(days=earliest)).isoformat(),(cutoff-timedelta(days=latest)).isoformat(),cohort,cause,symptom))


def _dimensions_digest(conn):
    """Canonical fingerprint excludes host clocks, sqlite page layout and checkpoint size."""
    digest = hashlib.sha256()
    tables=("clients","domains","users","projects","work_items","attempts","reviews","ledger","payments","world_settlements","world_deliveries")
    if json.loads(conn.execute("SELECT value FROM world_meta WHERE key='generator_config'").fetchone()[0])["generator_version"]>=3:
        tables+=("world_schedule",)
    for table in tables:
        digest.update(table.encode())
        for row in conn.execute(f"SELECT * FROM {table} ORDER BY 1,2"):
            digest.update(json.dumps(tuple(row),ensure_ascii=False,separators=(",",":")).encode()+b"\n")
    return digest.hexdigest()


def baseline_counts(conn):
    counts = {name: conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0] for name in
              ("clients","projects","domains","work_items","attempts","reviews","payments","ledger","world_deliveries")}
    counts["workers_by_role"] = dict(conn.execute("SELECT role,count(*) FROM users GROUP BY role"))
    counts["reviewed_attempts"] = conn.execute("SELECT count(*) FROM (SELECT attempt_id FROM reviews GROUP BY attempt_id)").fetchone()[0]
    counts["unreviewed_attempts"] = counts["attempts"]-counts["reviewed_attempts"]
    counts["additional_reviews"] = counts["reviews"]-counts["reviewed_attempts"]
    counts["months"] = conn.execute("SELECT COUNT(DISTINCT substr(day,1,7)) FROM world_calendar").fetchone()[0]
    return counts


def seed(conn, profile="demo", seed=42, *, end_date="2026-11-30", volume=None, locale="en",
         defect_rate=.085, time_sigma=.42, chunk_size=2000, progress=None, cancel=None, chronological=None,generator_version=None):
    """Resume committed groups by rerunning with identical parameters; an existing completed seed is immutable."""
    if profile not in PROFILES:
        raise ValueError(f"Unknown profile: {profile}")
    shape = PROFILES[profile]
    n = shape[0] if volume is None else int(volume)
    if n<10 or n%10 or chunk_size<10 or not 0<=defect_rate<=1 or not 0<time_sigma<=2:
        raise ValueError("Volume must be a positive multiple of ten, chunk_size at least ten, and distributions valid.")
    if n!=shape[0] and profile in ("full","stress","demo"):
        raise ValueError("Fixed demo/full/stress counts cannot be overridden. Use tiny for custom volumes.")
    end = date.fromisoformat(str(end_date))
    if end.day!=calendar.monthrange(end.year,end.month)[1]:
        raise ValueError("A closed 18-month window requires a month-end cutoff.")
    start,cutoff = _window(end),end+timedelta(days=1)
    init_db(conn)
    prior=conn.execute("SELECT last_group,config FROM world_seed_log WHERE stage='attempts'").fetchone()
    if generator_version is None:
        if chronological is None:
            generator_version=json.loads(prior["config"])["generator_version"] if prior else (5 if profile in ("full","stress") else 2)
        else:generator_version=3 if chronological else 2
    if generator_version not in (2,3,4,5):raise ValueError("Choose generator version 2, 3, 4 or 5.")
    chronological=generator_version>=3
    config = dict(profile=profile,seed=seed,end_date=end.isoformat(),volume=n,locale=locale,
                  defect_rate=defect_rate,time_sigma=time_sigma,generator_version=generator_version)
    if chronological:config["clearance_days"]=(6 if shape[4]<10 else 0) if generator_version>=4 else 10
    config_text=json.dumps(config,sort_keys=True)
    if prior and prior[1]!=config_text:
        raise ValueError("Namespace already contains a different generation configuration. Choose a fresh path.")
    manifest=conn.execute("SELECT payload FROM world_manifest WHERE id=1").fetchone()
    _evaluation(conn)
    try:
        if manifest:
            if str(truth_path(conn)) != ":memory:":
                _repair_evaluation(conn,config,n,_context(conn,cutoff),cutoff)
            return json.loads(manifest[0])
        if not prior:
            with conn:
                _dimensions(conn,config,shape,start,cutoff)
                conn.execute("INSERT INTO world_seed_log VALUES('attempts',0,?)",(config_text,))
        pos=prior[0] if prior else 0
        context=_context(conn,cutoff)
        batch_groups=max(1,chunk_size//10)
        tables=("work_items","attempts","reviews","ledger","payments","world_settlements","world_deliveries","instructor.truth")
        scheduler=None
        if chronological:
            from .chronological_world import Scheduler
            scheduler=Scheduler(conn,context,_utc(cutoff),generator_version)
            tables+=("world_schedule",)
        while pos<n//10:
            if cancel and cancel():
                raise InterruptedError(f"Generation paused after {pos*10} attempts; rerun to resume.")
            blocks=defaultdict(list)
            last=min(pos+batch_groups,n//10)
            for g in range(pos,last):
                intent=_group(g,config,n,context,cutoff)
                if scheduler:scheduler.book(intent)
                for table,rows in intent.items():
                    blocks[table].extend(rows)
            with conn:
                for table in tables:
                    rows=blocks[table]
                    if rows:
                        verb="INSERT OR REPLACE" if table=="instructor.truth" else "INSERT"
                        conn.executemany(f"{verb} INTO {table} VALUES({','.join('?'*len(rows[0]))})",rows)
                conn.execute("UPDATE world_seed_log SET last_group=? WHERE stage='attempts'",(last,))
            pos=last
            if progress:
                progress(pos*10,n)
        _repair_evaluation(conn,config,n,context,cutoff)
        with conn:
            if generator_version>=4:
                from .world_v4 import pay_accruals
                pay_accruals(conn,n,_utc(cutoff))
            # Empty open work is separate from the historical attempt census.
            for i in range(1,min(100,shape[3])+1):
                p=1+(i-1)%shape[2]
                domain=context[-1][p][i%len(context[-1][p])]
                conn.execute("""INSERT INTO work_items(id,project_id,domain_id,title,status,created_at,due_at,template_id)
                  VALUES(?,?,?,?,'open',?,?,?)""", (n+i,p,domain,f"New evidence request {i:03} · {DOMAINS[domain-1]}",
                  _iso(_utc(end)),_iso(_utc(cutoff+timedelta(days=2+i%5))),(domain-1)*len(FAMILIES)+1))
            payload={"label":LABEL,"config":config,"counts":baseline_counts(conn),"window_start":_iso(_utc(start)),
                     "exclusive_cutoff":_iso(_utc(cutoff)),"signoff":"Simulated project lead accepted generator census before interactive actions."}
            # Canonical data checksum across all operational rows for every profile.
            payload["content_sha256"]=_dimensions_digest(conn)
            body=json.dumps(payload,sort_keys=True)
            conn.execute("INSERT INTO world_manifest VALUES(1,?,?,(SELECT min(id) FROM users WHERE role='lead'),?)",
                         (body,hashlib.sha256(body.encode()).hexdigest(),_iso(_utc(cutoff))))
        conn.execute("ANALYZE")
        conn.commit()
        return payload
    finally:
        conn.execute("DETACH DATABASE instructor")

def restore_labels(database):
    """Reconstruct missing protected rows from a signed, read-only native source."""
    path=Path(database).resolve()
    conn=sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)
    conn.row_factory=sqlite3.Row
    try:
        row=conn.execute("SELECT payload,sha256 FROM world_manifest WHERE id=1").fetchone()
        if not row or hashlib.sha256(row[0].encode()).hexdigest()!=row[1]:
            raise ValueError("Cannot restore labels without a valid baseline manifest.")
        manifest=json.loads(row[0])
        cfg=manifest["config"]
        cutoff=date.fromisoformat(manifest["exclusive_cutoff"][:10])
        _evaluation(conn)
        _repair_evaluation(conn,cfg,cfg["volume"],_context(conn,cutoff),cutoff)
        verified=conn.execute("SELECT count(*) FROM instructor.truth").fetchone()[0]
        return {"generator_version":cfg["generator_version"],"signed_content_sha256":manifest["content_sha256"],
                "verified_label_rows":verified,"expected_label_rows":cfg["volume"],"passed":verified==cfg["volume"]}
    finally:
        conn.close()

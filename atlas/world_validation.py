"""Independent read-only checks on the seeded operational ledger and census."""
from __future__ import annotations
import csv
import hashlib
import json
import sqlite3
from collections import Counter
from pathlib import Path
from .world import LABEL, ROOT, baseline_counts

# Queries return zero for a valid population. They never join a review to a payment to aggregate money.
CHECKS = {
    "submission before work creation": """SELECT count(*) FROM attempts a JOIN work_items w ON w.id=a.task_id WHERE a.submitted_at<w.created_at""",
    "review before submission": """SELECT count(*) FROM reviews r JOIN attempts a ON a.id=r.attempt_id WHERE r.created_at<a.submitted_at""",
    "own or unqualified review": """SELECT count(*) FROM reviews r JOIN attempts a ON a.id=r.attempt_id JOIN users u ON u.id=r.reviewer_id
                                     WHERE r.reviewer_id=a.contributor_id OR u.role NOT IN ('reviewer','expert','qa','lead')""",
    "correction without prior return": """SELECT count(*) FROM attempts a WHERE a.attempt_no>1 AND NOT EXISTS(
                                         SELECT 1 FROM attempts earlier JOIN reviews r ON r.attempt_id=earlier.id WHERE
                                         earlier.task_id=a.task_id AND earlier.attempt_no=a.attempt_no-1 AND
                                         r.created_at<=a.submitted_at AND r.decision='return')""",
    "accepted without human support": """SELECT count(*) FROM attempts a WHERE a.status='accepted' AND NOT EXISTS(
                                       SELECT 1 FROM reviews r WHERE r.attempt_id=a.id AND r.decision='accept')""",
    "historical delivery without evidence": """SELECT count(*) FROM world_deliveries d JOIN attempts a ON a.id=d.attempt_id WHERE trim(a.evidence)=''""",
    "wrong delivery grain": """SELECT count(*) FROM world_deliveries d JOIN attempts a ON a.id=d.attempt_id WHERE d.task_id!=a.task_id
                               OR a.status!='accepted' OR d.delivered_at<a.submitted_at""",
    "payment differs from earning allocations": """SELECT count(*) FROM (SELECT p.id,p.amount_cents,coalesce(sum(l.amount_cents),0) line_total
                               FROM payments p LEFT JOIN world_settlements s ON s.payment_id=p.id LEFT JOIN ledger l ON l.id=s.ledger_id
                               GROUP BY p.id HAVING p.amount_cents!=line_total)""",
    "wrong beneficiary or premature payment": """SELECT count(*) FROM world_settlements s JOIN ledger l ON l.id=s.ledger_id
                               JOIN payments p ON p.id=s.payment_id WHERE p.user_id!=l.user_id OR p.event_at<l.event_at OR l.kind!='cost'""",
    "wrong recognized historical revenue": """SELECT count(*) FROM (SELECT d.task_id,d.client_decision, COUNT(l.id) matched
                               FROM world_deliveries d LEFT JOIN ledger l ON l.source_key=('delivery:'||d.task_id)
                               GROUP BY d.task_id HAVING matched != CASE WHEN client_decision='accepted' THEN 1 ELSE 0 END)""",
    "quota mismatch": """SELECT count(*) FROM (SELECT p.id,p.target,sum(q.target) total FROM projects p LEFT JOIN world_quotas q
                               ON q.project_id=p.id GROUP BY p.id HAVING total IS NULL OR total!=p.target)""",
    "attempt outside workforce schedule": """SELECT count(*) FROM attempts a JOIN world_workers w ON w.user_id=a.contributor_id
                               WHERE a.submitted_at<w.start_at OR (w.end_at IS NOT NULL AND a.submitted_at>=w.end_at)""",
    "attempt outside project window": """SELECT count(*) FROM attempts a JOIN work_items w ON w.id=a.task_id JOIN projects p ON p.id=w.project_id
                               WHERE a.submitted_at<p.start_at OR a.submitted_at>p.due_at""",
}


def inspect_world(conn, *, baseline=False):
    m=conn.execute("SELECT payload,sha256 FROM world_manifest WHERE id=1").fetchone()
    if not m:
        raise ValueError("Incomplete generation; resume before validating.")
    manifest=json.loads(m[0])
    counts=baseline_counts(conn)
    failures={k:conn.execute(sql).fetchone()[0] for k,sql in CHECKS.items()}
    failures["foreign key violations"]=len(conn.execute("PRAGMA foreign_key_check").fetchall())
    failures["manifest checksum mismatch"]=int(hashlib.sha256(m[0].encode()).hexdigest()!=m[1])
    if baseline:
        n=manifest["config"]["volume"]
        expected={"attempts":n,"reviewed_attempts":n*6//10,"additional_reviews":n//10,
                  "unreviewed_attempts":n*4//10,"payments":n//5,"reviews":n*7//10}
        failures["manifest/population mismatch"]=int(counts!=manifest["counts"])
        failures["size/allocation mismatch"]=sum(counts[k]!=v for k,v in expected.items())
    schedule={}
    if baseline and manifest["config"]["generator_version"]>=3:
        from .chronological_world import validate_schedule
        checks,schedule=validate_schedule(conn)
        failures.update(checks)
    if baseline:
        from .world import _dimensions_digest
        failures["signed operational and schedule content mismatch"]=int(_dimensions_digest(conn)!=manifest["content_sha256"])
    summaries={}
    for key,sql in {
        "active_minutes_histogram": """SELECT CASE WHEN active_minutes<10 THEN 'a. 0–10' WHEN active_minutes<20 THEN 'b. 10–20'
                WHEN active_minutes<40 THEN 'c. 20–40' WHEN active_minutes<80 THEN 'd. 40–80' ELSE 'e. 80+' END bin,count(*) n
                FROM attempts GROUP BY bin ORDER BY bin""",
        "cohort_version_reviewed": """SELECT w.cohort,w.guideline_version,count(*) decisions,sum(r.decision='return') returns
                FROM work_items w JOIN attempts a ON a.task_id=w.id JOIN reviews r ON r.attempt_id=a.id GROUP BY 1,2 ORDER BY 1,2""",
        "attempts_by_month": """SELECT substr(submitted_at,1,7) month,count(*) n FROM attempts GROUP BY 1 ORDER BY 1""",
        "agreement_distribution": """SELECT agreement,count(*) people FROM world_workers GROUP BY agreement ORDER BY agreement""",
        "domain_coverage": """SELECT d.name,count(DISTINCT w.id) tasks,sum(CASE WHEN w.status='accepted' THEN 1 ELSE 0 END) accepted
                             FROM domains d LEFT JOIN work_items w ON w.domain_id=d.id GROUP BY d.id ORDER BY d.id""",
        "backlog": """SELECT w.status,count(*) n,round(max(julianday((SELECT value FROM world_meta WHERE key='demo_clock'))-julianday(w.created_at)),1) oldest_days
                     FROM work_items w WHERE w.status!='accepted' GROUP BY w.status ORDER BY w.status""",
    }.items():
        summaries[key]=[dict(r) for r in conn.execute(sql)]
    return {"label":LABEL,"profile":manifest["config"]["profile"],"generator_version":manifest["config"]["generator_version"],
            "source_content_sha256":manifest["content_sha256"],"baseline_check":baseline,
            "passed":not any(failures.values()),"violations":failures,"schedule":schedule,"counts":counts,"distributions":summaries}


def quarantine_preview(path):
    """Decode the quarantined import fixtures without mutating the operational store."""
    path=Path(path)
    if path.suffix!=".csv":
        return [{"row":0,"errors":["unsupported or corrupt file; expected UTF-8 CSV"]}]
    with path.open(encoding="utf-8", newline="") as handle:
        rows=list(csv.DictReader(handle))
    ids=Counter(r["id"].strip() for r in rows if r["id"].strip())
    labels={}
    for row in rows:
        labels.setdefault(row["id"].strip(),set()).add(row["label"])
    result=[]
    for i,row in enumerate(rows,2):
        key=row["id"].strip()
        errors=[]
        if not key: errors.append("missing ID")
        if row["id"]!=key: errors.append("ID has surrounding whitespace")
        if ids[key]>1: errors.append("duplicate normalized ID")
        if len(labels[key])>1: errors.append("contradictory labels")
        if row["project_id"]!="1": errors.append("unknown project in this import scope")
        if row["unit"] not in ("hours","minutes"): errors.append("invalid unit")
        if row["currency"]!="USD": errors.append("unsupported currency")
        if row["submitted_at"]<row["created_at"]: errors.append("timestamp inversion")
        if errors: result.append({"row":i,"errors":errors})
    return result


def export_sample(conn, folder, limit=100):
    import pyarrow as pa
    import pyarrow.parquet as pq
    if not 1<=limit<=10000: raise ValueError("Sample must contain between 1 and 10,000 rows.")
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    cols=("attempt_id","task_id","project","domain","submitted_at","attempt_no","status","active_minutes","source","answer")
    rows=list(conn.execute("""SELECT a.id,a.task_id,p.name,d.name,a.submitted_at,a.attempt_no,a.status,a.active_minutes,a.evidence,a.answer
      FROM attempts a JOIN work_items w ON w.id=a.task_id JOIN projects p ON p.id=w.project_id JOIN domains d ON d.id=w.domain_id
      ORDER BY a.id LIMIT ?""",(limit,)))
    records=[dict(zip(cols,r)) for r in rows]
    with (folder/"attempts-v1.csv").open("w",encoding="utf8",newline="") as f:
        w=csv.writer(f);w.writerow(cols)
        for r in rows:
            w.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v for v in r])
    (folder/"attempts-v1.jsonl").write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in records))
    pq.write_table(pa.Table.from_pylist(records),folder/"attempts-v1.parquet")
    hashes={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(folder.glob("attempts-v1.*"))}
    source=json.loads(conn.execute("SELECT payload FROM world_manifest WHERE id=1").fetchone()[0])
    provenance={"profile":source["config"]["profile"],"generator_version":source["config"]["generator_version"],
                "seed":source["config"]["seed"],"baseline_content_sha256":source["content_sha256"],"selection":"attempt_id ascending","limit":limit}
    manifest={"source":provenance,"label":LABEL,"schema_version":1,"rows":len(rows),"columns":list(cols),"sha256":hashes,
              "purpose":"Engineering sample from ordered historical attempts, including unresolved cases. Internal simulation only."}
    (folder/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    return manifest


def verify_sample(folder):
    import pyarrow.parquet as pq
    folder=Path(folder)
    m=json.loads((folder/"manifest.json").read_text())
    for name,checksum in m["sha256"].items():
        if hashlib.sha256((folder/name).read_bytes()).hexdigest()!=checksum: raise ValueError("Checksum mismatch: "+name)
    records=[json.loads(line) for line in (folder/"attempts-v1.jsonl").read_text().splitlines()]
    if len(records)!=m["rows"] or records!=pq.read_table(folder/"attempts-v1.parquet").to_pylist(): raise ValueError("Parquet/JSONL mismatch")
    with (folder/"attempts-v1.csv").open(newline="") as f:
        values=list(csv.DictReader(f))
    if len(values)!=len(records) or any(row["attempt_id"]!=str(record["attempt_id"]) for row,record in zip(values,records)):
        raise ValueError("CSV identity mismatch")
    return len(records)

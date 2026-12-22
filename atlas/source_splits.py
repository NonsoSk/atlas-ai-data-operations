"""Offline source-disjoint candidate snapshot. Does not publish a customer release."""
import hashlib
import json
import re
from .world import LABEL

REFERENCE=re.compile(r"#case=(\d+)(?:;|$)")

def split_for(identity,seed):
    code=hashlib.blake2b(f"{seed}/{identity}".encode(),person=b"atlas-source-v1",digest_size=8).digest()
    bucket=int.from_bytes(code,"big")%100
    return "train" if bucket<80 else "validation" if bucket<90 else "test"


def build(source,target,seed=42):
    if target.execute("SELECT 1 FROM sqlite_master WHERE type='table'").fetchone():
        raise ValueError("Candidate split materialization requires an empty destination.")
    baseline=json.loads(source.execute("SELECT payload FROM world_manifest").fetchone()[0])
    target.executescript("""
        CREATE TABLE membership(task_id INTEGER PRIMARY KEY,attempt_id INTEGER NOT NULL UNIQUE, project_id INTEGER NOT NULL,
        domain_id INTEGER NOT NULL,template_id INTEGER NOT NULL,source_case INTEGER NOT NULL,source_reference TEXT NOT NULL,
        guideline_version INTEGER NOT NULL,rubric_version INTEGER NOT NULL,naive_split TEXT NOT NULL,group_split TEXT NOT NULL);
        CREATE INDEX catalog_source ON membership(source_case,task_id);
        CREATE TABLE split_manifest(payload TEXT NOT NULL);
    """)
    missing=0
    rows=[]
    fingerprint=hashlib.sha256()
    for r in source.execute("""SELECT w.id,a.id,w.project_id,w.domain_id,w.template_id,a.evidence,w.guideline_version,w.rubric_version
         FROM work_items w JOIN attempts a ON a.task_id=w.id WHERE w.status='accepted' AND a.status='accepted'
         AND a.id<=? ORDER BY w.id""",(baseline["config"]["volume"],)):
        tid,aid,pid,domain,template,ref,guideline,rubric=r
        match=REFERENCE.search(ref or "")
        if not match or template is None:
            missing+=1
            continue
        case=int(match.group(1))
        row=(tid,aid,pid,domain,template,case,ref.strip(),guideline,rubric,split_for(tid,seed),split_for(case,seed))
        fingerprint.update((json.dumps(row,separators=(",",":"))+"\n").encode())
        rows.append(row)
        if len(rows)==2000:
            target.executemany("INSERT INTO membership VALUES(?,?,?,?,?,?,?,?,?,?,?)",rows)
            rows.clear()
    if rows:
        target.executemany("INSERT INTO membership VALUES(?,?,?,?,?,?,?,?,?,?,?)",rows)
    def collisions(column):
        return target.execute(f"SELECT count(*) FROM (SELECT source_case FROM membership GROUP BY source_case HAVING count(DISTINCT {column})>1)").fetchone()[0]
    examples=[]
    for case, in target.execute("SELECT source_case FROM membership GROUP BY source_case HAVING count(DISTINCT naive_split)>1 ORDER BY source_case LIMIT 5"):
        fields=("task_id","attempt_id","project_id","source_reference","naive_split","group_split")
        examples.append({"source_case":case,"members":[dict(zip(fields,r)) for r in target.execute("SELECT "+",".join(fields)+" FROM membership WHERE source_case=? ORDER BY task_id",(case,))]})
    report={"label":LABEL,"dataset":"Internal source-disjoint candidate v1","profile":baseline["config"]["profile"],"seed":seed,
      "signed_population_sha256":baseline["content_sha256"],"membership_sha256":fingerprint.hexdigest(),
      "eligible_records":target.execute("SELECT count(*) FROM membership").fetchone()[0],"excluded_without_traceable_source":missing,
      "source_groups":target.execute("SELECT count(DISTINCT source_case) FROM membership").fetchone()[0],
      "naive_cross_split_groups":collisions("naive_split"),"grouped_cross_split_groups":collisions("group_split"),
      "reassigned_records":target.execute("SELECT count(*) FROM membership WHERE naive_split!=group_split").fetchone()[0],
      "split_counts":dict(target.execute("SELECT group_split,count(*) FROM membership GROUP BY group_split")),
      "domain_slices":[{"domain_id":d,"split":s,"records":n} for d,s,n in target.execute("SELECT domain_id,group_split,count(*) FROM membership GROUP BY 1,2 ORDER BY 1,2")],
      "examples":examples,
      "method":"Compare a seeded 80/10/10 task-ID split with a seeded 80/10/10 source-case split. Source IDs are parsed from submitted public references. One task and accepted attempt per candidate row. Store the original and repaired memberships side by side.",
      "limits":"This is an internal research split, separate from release authorization, rights verification, client quotas and independent release audits. Source-case identity prevents exact source reuse across splits; it does not prove semantic independence or unseen template families."}
    if report["grouped_cross_split_groups"] or sum(report["split_counts"].values())!=report["eligible_records"]:
        raise ValueError("Group invariants failed")
    target.execute("INSERT INTO split_manifest VALUES(?)",(json.dumps(report),))
    target.commit()
    return report

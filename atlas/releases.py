"""Frozen, independently sampled delivery manifests and immutable client packages."""
from .language_consent import GRANT, ineligible_release_samples
import csv
import hashlib
import io
import json
import math
import random
import re
import zipfile
from .op_common import *
from .release_policy import policy,invalid_records,source_identity,source_overlap,repair_splits

PII=re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b|\b\d{3}-\d{2}-\d{4}\b')

def wilson_lower(correct,n,z=1.6448536269514722):
    if n == 0:
        return None
    p=correct/n
    return (p+z*z/(2*n)-z*math.sqrt(p*(1-p)/n+z*z/(4*n*n)))/(1+z*z/n)

def csv_bytes(rows):
    if not rows:
        return b""
    buf=io.StringIO(newline="")
    writer=csv.DictWriter(buf,fieldnames=list(rows[0]))
    writer.writeheader()
    for row in rows:
        safe={k:("'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@","\t","\r")) else v) for k,v in row.items()}
        writer.writerow(safe)
    return buf.getvalue().encode()

def release_gates(c,p,rid):
    r=record(c,"op_releases",rid,p)
    rows=list(c.execute("""SELECT i.*,a.status attempt_status,w.status task_status,a.evidence,w.cohort,
        (SELECT z.id FROM attempts z WHERE z.task_id=w.id ORDER BY z.attempt_no DESC LIMIT 1) latest_id,COALESCE(m.rights,1) rights,COALESCE(m.required_reviews,1) required_reviews,
        (SELECT count(*) FROM reviews v WHERE v.attempt_id=i.attempt_id AND v.decision!='abstain') decisions,
        (SELECT count(*) FROM reviews v WHERE v.attempt_id=i.attempt_id AND v.decision='accept') approvals,
        EXISTS(SELECT 1 FROM op_disputes s WHERE s.attempt_id=i.attempt_id AND s.status='adjudicated' AND s.decision='accept') adjudicated,
        EXISTS(SELECT 1 FROM op_disputes s WHERE s.attempt_id=i.attempt_id AND s.status IN ('open','appealed')) dispute_open,
        EXISTS(SELECT 1 FROM op_findings f WHERE f.attempt_id=i.attempt_id AND f.status IN ('open','appealed') AND f.severity='critical') critical,
        EXISTS(SELECT 1 FROM op_incidents n WHERE n.project_id=w.project_id AND n.status IN ('held','remediating') AND n.batch IN (w.cohort,'*')) on_hold
        FROM op_items i JOIN attempts a ON a.id=i.attempt_id JOIN work_items w ON w.id=i.task_id
        LEFT JOIN op_task_meta m ON m.task_id=i.task_id WHERE i.release_id=? ORDER BY i.id""",(rid,)))
    manifest=json.loads(r["manifest"])
    checks=[]
    def check(code,failures,remedy):
        checks.append(dict(criterion=code,passed=not failures,affected_ids=failures[:100],affected_count=len(failures),remedy=remedy))
    sealed=manifest.get("contract_policy") or policy(c,p)
    broken,forbidden=invalid_records(rows,sealed)
    check("Schema and required tool evidence",broken,"Correct missing required fields using the schema pinned to the submitted attempt; freeze a new version.")
    check("Contract tool allowlist",forbidden,"Replace prohibited tools and submit a new trace for independent review.")
    check("Independent approvals",[x["task_id"] for x in rows if x["latest_id"]!=x["attempt_id"] or x["attempt_status"]!="accepted" or x["task_status"]!="accepted" or x["dispute_open"] or (x["approvals"]<x["required_reviews"] and not (x["adjudicated"] and x["decisions"]+1>=x["required_reviews"]))],"Complete reviews against the pinned rubric.")
    returned=c.execute("""SELECT i.task_id FROM op_items i WHERE i.release_id=? AND (
        EXISTS(SELECT 1 FROM world_deliveries d WHERE d.task_id=i.task_id AND d.attempt_id=i.attempt_id AND d.client_decision='returned')
        OR EXISTS(SELECT 1 FROM op_items past WHERE past.task_id=i.task_id AND past.attempt_id=i.attempt_id AND past.client_decision='rejected'))
        ORDER BY i.task_id""",(rid,))
    check("Corrected client returns",[v[0] for v in returned],"Submit and approve a corrected attempt before freezing a new version.")
    missing_sources=c.execute("""SELECT task_id FROM op_items WHERE release_id=? AND (
        json_extract(record_json,'$.source_payload_json') IS NULL OR
        json_extract(record_json,'$.source_path') IS NOT ('sources/task-'||task_id||'.json')) ORDER BY task_id""",(rid,))
    check("Frozen task source inputs",[v[0] for v in missing_sources],"Pin a new approved attempt with its source inputs and freeze a new version.")
    check("Critical findings and prohibited identifiers",[x["task_id"] for x in rows if x["critical"] or PII.search(x["record_json"])],"Resolve the documented defect.")
    check("Active rights and consent",[x["task_id"] for x in rows if not x["rights"]]+ineligible_release_samples(c,p,rid),"Remove withdrawn samples from a new snapshot.")
    check("Batch containment",[x["task_id"] for x in rows if x["on_hold"]],"Verify remediation before lifting the affected cohort hold.")
    check("Disjoint split groups",[x[0] for x in c.execute("SELECT min(task_id) FROM op_items WHERE release_id=? GROUP BY split_group HAVING count(DISTINCT split)>1",(rid,))],"Assign each template group to one split.")
    check("Disjoint canonical source identities",source_overlap(rows),"Freeze a corrected version using source-and-template component splits.")
    counts={}
    for x in rows:
        counts[str(x["domain_id"])]=counts.get(str(x["domain_id"]),0)+1
    check("Contracted release quotas",[int(k) for k,v in manifest["quotas"].items() if counts.get(k,0)<v],"Include accepted records for every contracted release domain.")
    selected=[x for x in rows if x["selected"]]
    observed=[x for x in selected if x["correct"] is not None]
    k=sum(x["correct"] for x in observed)
    n=len(observed)
    census=len(rows)==len(selected)
    bound=(k/n if n else None) if census else wilson_lower(k,n)
    fresh=all(x["audited_at"] and x["audited_at"]>=r["frozen_at"] and shift(x["audited_at"],days=7)>=clock(c) for x in observed)
    passed=n==len(selected)==r["sample_size"] and n>0 and fresh and bound is not None and bound>=r["threshold"]
    checks.append(dict(criterion="Fresh independent probability audit",passed=passed,affected_ids=[x["task_id"] for x in selected if x["correct"]!=1][:100],remedy="Complete the frozen sample. A failed audit requires material correction and a new freeze.",correct=k,audited=n,sample_size=r["sample_size"],confidence_bound=bound,method="census" if census else "one-sided 95% Wilson",threshold=r["threshold"]))
    return dict(passed=all(x["passed"] for x in checks),checks=checks,population=len(rows))

def freeze(c,u,p,b):
    role(u,"lead","qa","admin")
    name=txt(b,"name",1,120)
    proj=c.execute("SELECT * FROM projects WHERE id=?",(p,)).fetchone()
    limit=max(5000,proj["target"])
    ids=b.get("task_ids",[])
    if isinstance(ids,str):
        try:
            ids=[int(x.strip()) for x in ids.split(",") if x.strip()]
        except ValueError:
            raise ApiError(422,"Enter comma-separated task IDs.")
    need(isinstance(ids,list) and 0<len(ids)<=limit and all(type(x) is int and 0<x<2**63 for x in ids),f"Select 1–{limit:,} distinct task IDs.")
    need(len(ids)==len(set(ids)),"Duplicate task IDs in selection.")
    ids=sorted(ids)
    parent=b.get("parent_id")
    if parent:
        old=record(c,"op_releases",int(parent),p)
        need(old['name']==name,"Use the same series name for a correction.")
    current=c.execute("SELECT id,version FROM op_releases WHERE project_id=? AND name=? ORDER BY version DESC LIMIT 1",(p,name)).fetchone()
    prev=current["version"] if current else 0
    if parent:
        need(current and int(parent)==current["id"],"Base correction on the most recent version.",409)
    need(not prev or parent,"Link the previous version to create a correction.",409)
    rev=(prev or 0)+1
    snapshots=[]
    from .release_sources import freeze_source
    config=json.loads(c.execute("SELECT value FROM world_meta WHERE key='generator_config'").fetchone()[0])
    templates={r["id"]:r for r in c.execute("SELECT * FROM world_templates")}
    rows=c.execute("""SELECT w.id task_id,w.domain_id,w.title,w.template_id,m.source authored_source,json_extract(m.source,'$.file') source_file,a.id attempt_id,a.answer,a.tool,a.evidence,
        coalesce(m.split_group,'template-'||coalesce(w.template_id,'custom')) split_group,
        coalesce(ac.schema_revision,w.guideline_version) schema_version,
        coalesce(ac.guideline_revision,w.guideline_version) guideline,
        coalesce(ac.rubric_revision,w.rubric_version) rubric,coalesce(ac.fields_json,'{}') contract_fields_json,
        (SELECT count(*) FROM reviews v WHERE v.attempt_id=a.id AND v.decision='accept') approvals,
        (SELECT json_group_array(id) FROM (SELECT v.id FROM reviews v WHERE v.attempt_id=a.id ORDER BY v.id)) approval_ids_json
        FROM json_each(?) picked JOIN work_items w ON w.id=picked.value
        JOIN attempts a ON a.id=(SELECT z.id FROM attempts z WHERE z.task_id=w.id ORDER BY z.attempt_no DESC LIMIT 1)
        LEFT JOIN op_task_meta m ON m.task_id=w.id LEFT JOIN op_attempt_contract ac ON ac.attempt_id=a.id
        WHERE w.project_id=? ORDER BY w.id""",(js(ids),p))
    for row in rows:
        rec=dict(row)
        rec["source_payload_json"]=freeze_source(rec["task_id"],rec["title"],rec.pop("template_id"),rec.pop("authored_source"),config,templates)
        rec["source_path"]=f"sources/task-{rec['task_id']}.json"
        group=rec.pop("split_group")
        rec["source_identity"]=source_identity(rec["evidence"],rec.pop("source_file"))
        bucket=int(hashlib.sha256(group.encode()).hexdigest()[:8],16)%10
        rec["split"]="test" if bucket==0 else "validation" if bucket==1 else "train"
        snapshots.append((rec,group))
    need(len(snapshots)==len(ids),"Every selected task must belong to this project and have a submitted attempt.")
    split_policy=choice({"split_policy":b.get("split_policy","template")},"split_policy",["template","source-and-template"])
    if split_policy=="source-and-template":repair_splits(snapshots)
    sample_ids=b.get("sample_ids",[])
    if isinstance(sample_ids,str):
        sample_ids=[i.strip() for i in sample_ids.split(",") if i.strip()]
    need(isinstance(sample_ids,list) and len(sample_ids)<=1000,"Select up to 1,000 language samples.")
    samples=[]
    for sid in sorted(set(int(x) for x in sample_ids)):
        item=c.execute("SELECT s.id,s.transcript,s.translation,s.intent,v.language,v.split,v.consent_version,v.purpose,1 AS client_release_consent FROM op_samples s JOIN op_speakers v ON v.id=s.speaker_id WHERE s.id=? AND s.project_id=? AND v.project_id=s.project_id AND v.consent_status='active' AND s.status='verified' AND "+GRANT,(sid,p)).fetchone()
        need(item,"Language sample requires independent verification and active, purpose-bound client release consent.",409)
        value=dict(item)
        audio=c.execute("SELECT sha256,duration_ms,byte_count FROM op_audio WHERE sample_id=?",(sid,)).fetchone()
        if audio:
            value["audio"]={**dict(audio),"path":f"audio/sample-{sid}.wav"}
            value["segments"]=[dict(z) for z in c.execute("SELECT start_ms,end_ms,transcript,translation FROM op_segments WHERE sample_id=? ORDER BY start_ms,id",(sid,))]
        samples.append(value)
    fingerprint=hashlib.sha256(js([snapshots,samples]).encode()).hexdigest()
    membership=[(v["task_id"],v["attempt_id"],v["split"]) for v,_ in snapshots]
    language_ids=[v["id"] for v in samples]
    population_key=digest(js([membership,language_ids]))
    prior=c.execute("SELECT id FROM op_releases WHERE project_id=? AND (json_extract(manifest,'$.population_key')=? OR json_extract(manifest,'$.fingerprint')=?)",(p,population_key,fingerprint)).fetchone()
    if not prior:
        # Earlier signed archives predate population_key. Changing the package format must never reopen an unchanged audit draw.
        for old in c.execute("SELECT id,manifest FROM op_releases WHERE project_id=? AND json_extract(manifest,'$.population_key') IS NULL",(p,)):
            if sorted(v["id"] for v in json.loads(old["manifest"]).get("samples",[]))!=language_ids:continue
            if c.execute("SELECT count(*) FROM op_items WHERE release_id=?",(old["id"],)).fetchone()[0]!=len(ids):continue
            previous=[tuple(v) for v in c.execute("SELECT task_id,attempt_id,split FROM op_items WHERE release_id=? ORDER BY task_id",(old["id"],))]
            if previous==membership:
                prior=old;break
    need(not prior,"This frozen population already has an audit. Resume its release or materially correct it.",409)
    purpose=b.get("scope","pilot")
    need(purpose in ("pilot","contract"),"Choose the contracted milestone or the evidence pilot.")
    quotas={str(proj['domain_id']):1} if purpose=="pilot" else {str(k):v for k,v in c.execute("SELECT domain_id,target FROM op_quotas WHERE project_id=?",(p,))}
    need(quotas,"No agreed quotas found for this contract.")
    simulation_seed=json.loads(c.execute("SELECT value FROM world_meta WHERE key='generator_config'").fetchone()[0])["seed"]
    seed=int(digest(js(["release-audit-v1",simulation_seed,[(task,attempt) for task,attempt,_ in membership]]))[:8],16)
    n=min(len(ids),500)
    selected=set(random.Random(seed).sample(ids,n))
    manifest=dict(population_key=population_key,split_policy=split_policy,contract_policy=policy(c,p),fingerprint=fingerprint,scope=purpose,quotas=quotas,samples=samples,audit_plan="Census through 500 items. Otherwise one frozen simple random sample of 500, 95% one-sided Wilson lower bound ≥ 98%. Decisions expire after seven demo days.")
    rid=ins(c,"op_releases",project_id=p,name=name,version=rev,status="frozen",created_at=clock(c),frozen_at=clock(c),seed=seed,sample_size=n,threshold=.98,notes=str(b.get("reason","Frozen for independent audit")),parent_id=parent or None,manifest=js(manifest))
    c.executemany("""INSERT INTO op_items(release_id,task_id,attempt_id,domain_id,split,split_group,record_json,selected)
        VALUES(?,?,?,?,?,?,?,?)""",((rid,rec["task_id"],rec["attempt_id"],rec["domain_id"],rec["split"],group,js(rec),int(rec["task_id"] in selected)) for rec,group in snapshots))
    c.executemany("INSERT INTO op_sample_releases VALUES(?,?)",[(rid,x["id"]) for x in samples])
    event(c,p,u,"freeze","datasets",rid,manifest["audit_plan"],after={"population":len(ids),"sample_size":n,"fingerprint":fingerprint})
    return dict(message="Snapshot frozen and probability sample recorded.",id=rid,sample_size=n)

def audit_item(c,u,p,b):
    role(u,"qa","expert")
    rid=integer(b,"record_id")
    r=record(c,"op_releases",rid,p)
    need(r["status"]=="frozen","This audit is closed.",409)
    tid=integer(b,"task_id")
    item=c.execute("SELECT * FROM op_items WHERE release_id=? AND task_id=? AND selected=1",(rid,tid)).fetchone()
    need(item,"Task is outside this frozen sample.")
    need(item["correct"] is None,"The audit decision is already recorded.",409)
    a=c.execute("SELECT contributor_id FROM attempts WHERE id=?",(item["attempt_id"],)).fetchone()
    prior=c.execute("SELECT 1 FROM reviews WHERE attempt_id=? AND reviewer_id=?",(item["attempt_id"],u["id"])).fetchone()
    adjudicator=c.execute("SELECT 1 FROM op_disputes WHERE attempt_id=? AND expert_id=?",(item["attempt_id"],u["id"])).fetchone()
    need(a[0]!=u["id"] and not prior and not adjudicator,"Independent auditor required.",403)
    outcome=choice(b,"outcome",["correct","incorrect"])
    reason=txt(b,"reason")
    c.execute("UPDATE op_items SET correct=?,auditor_id=?,audited_at=? WHERE id=?",(int(outcome=="correct"),u["id"],clock(c),item["id"]))
    from .labor import charge
    charge(c,p,tid,item['attempt_id'],u,f"audit-{item['id']}")
    event(c,p,u,"audit","datasets",rid,reason,after={"task_id":tid,"outcome":outcome})
    return dict(message="Independent audit decision recorded.",id=rid)

def publish(c,u,p,b):
    role(u,"lead","admin")
    rid=integer(b,"record_id")
    r=record(c,"op_releases",rid,p)
    need(r["status"]=="frozen","Only a frozen release can be published.",409)
    gate=release_gates(c,p,rid)
    need(gate["passed"],"Blocked by "+", ".join(x["criterion"] for x in gate["checks"] if not x["passed"]),409)
    from .package_writer import write_package
    checksum=write_package(c,r,gate['checks'])
    event(c,p,u,"publish","datasets",rid,txt(b,"reason"),after={"sha256":checksum,"population":gate["population"]})
    return dict(message="Immutable sandbox package published.",id=rid,sha256=checksum)

def feedback(c,u,p,b):
    role(u,"client")
    rid=integer(b,"record_id")
    r=record(c,"op_releases",rid,p)
    need(r["status"]=="published","Published release required.",409)
    tid=integer(b,"task_id")
    outcome=choice(b,"decision",["accepted","rejected"])
    reason=txt(b,"reason")
    item=c.execute("SELECT * FROM op_items WHERE release_id=? AND task_id=?",(rid,tid)).fetchone()
    need(item,"Item unavailable.",404)
    need(item["client_decision"] is None,"Feedback already recorded for this version.",409)
    newer=c.execute("""SELECT 1 FROM op_items i JOIN op_releases d ON d.id=i.release_id
        WHERE i.task_id=? AND d.project_id=? AND d.status='published' AND d.id>? AND i.attempt_id!=?""",(tid,p,rid,item["attempt_id"])).fetchone()
    need(not newer,"A later published correction replaces this item. Decide on that version.",409)
    c.execute("UPDATE op_items SET client_decision=?,feedback=? WHERE id=?",(outcome,reason,item["id"]))
    if outcome=="accepted":
        contract=c.execute("SELECT target,contract_cents FROM projects WHERE id=?",(p,)).fetchone()
        cents=(contract[1]+contract[0]//2)//contract[0] if contract[0] else 0
        # Historical recognized revenue also prevents billing an already-delivered task.
        prior=c.execute("SELECT 1 FROM ledger WHERE project_id=? AND task_id=? AND kind='revenue'",(p,tid)).fetchone()
        posted=c.execute("INSERT OR IGNORE INTO op_client_billing VALUES(?,?,?)",(tid,item["id"],0 if prior else cents)).rowcount
        if posted and not prior:
            ins(c,"ledger",project_id=p,task_id=tid,attempt_id=item["attempt_id"],user_id=u["id"],kind="revenue",amount_cents=cents,event_at=clock(c),source_key=f"client-accept-{tid}")
    else:
        c.execute("UPDATE work_items SET status='rework',version=version+1 WHERE id=?",(tid,))
    event(c,p,u,outcome,"client",rid,reason,after={"task_id":tid})
    return dict(message="Feedback recorded and simulated billing reconciled.",id=rid)

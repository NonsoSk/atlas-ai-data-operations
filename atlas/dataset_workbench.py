"""Scoped import preview, immutable candidate versions and source-grouped splits."""
from collections import Counter,defaultdict
import csv
import hashlib
from datetime import datetime,timezone
import io
import json
import re
from .op_common import ApiError,clock,event,integer,js,need,project,role,txt
from .source_splits import REFERENCE,split_for
from .world import ROOT

FIELDS=("external_id","domain","source_reference","prompt","answer","task_id","attempt_id","split","sample_id","currency","time_unit","created_at","submitted_at")
REQUIRED=FIELDS[:5]
SPLITS=("train","validation","test")
PII=re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b|\b\d{3}-\d{2}-\d{4}\b")
MEMBER_COLS=("external_id","domain_id","task_id","attempt_id","source_reference","source_group","prompt","answer","lineage","proposed_split","split")


def init_workbench(c):
    c.executescript((ROOT/"migrations/050_datasets.sql").read_text())
    if "lineage" not in {r["name"] for r in c.execute("PRAGMA table_info(dataset_members)")}:
        c.execute("ALTER TABLE dataset_members ADD COLUMN lineage TEXT NOT NULL DEFAULT '{}'")
    c.execute("DROP INDEX IF EXISTS dataset_preview_identity")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def norm(value):
    return " ".join(value.split()).casefold()


def head(c,p,name):
    r=c.execute("SELECT id,revision FROM dataset_versions WHERE project_id=? AND name=? ORDER BY revision DESC LIMIT 1",(p,name)).fetchone()
    return (r["id"],r["revision"]) if r else (None,0)


def format_rows(raw,kind):
    if kind=="csv":
        try:
            reader=csv.DictReader(io.StringIO(raw,newline=""),strict=True)
            names=reader.fieldnames or []
            need(names and all(isinstance(k,str) and k.strip() for k in names) and len(set(names))==len(names),"Use a CSV header with unique named columns.")
            return names,[(i,r) for i,r in enumerate(reader,2)]
        except csv.Error as e:
            raise ApiError(422,"Malformed CSV: "+str(e)) from e
    rows=[]
    names=set()
    for i,line in enumerate(raw.splitlines(),1):
        if not line.strip():continue
        try:r=json.loads(line)
        except (ValueError,RecursionError):r=None
        if isinstance(r,dict):names.update(r)
        rows.append((i,r))
    return sorted(names),rows


def source_group(ref):
    match=REFERENCE.search(ref)
    return match.group(1) if match else "asset:"+norm(ref.split("#",1)[0])


def historical_rows(c,p,n):
    rows=list(c.execute("""SELECT w.id,w.domain_id,w.title,a.id aid,a.evidence,a.answer FROM work_items w JOIN attempts a ON a.task_id=w.id
        WHERE w.project_id=? AND w.status='accepted' AND a.status='accepted'
        AND NOT EXISTS(SELECT 1 FROM attempts later WHERE later.task_id=w.id AND later.attempt_no>a.attempt_no)
        ORDER BY w.id LIMIT ?""",(p,n)))
    return [{"external_id":f"task-{r['id']}","domain":r["domain_id"],"source_reference":r["evidence"],"prompt":r["title"],
             "answer":r["answer"],"task_id":r["id"],"attempt_id":r["aid"]} for r in rows]


def language_source(c,p,sid):
    return c.execute("""SELECT s.id,s.transcript,s.translation,v.id speaker_id,v.consent_version,v.split
       FROM op_samples s JOIN op_speakers v ON v.id=s.speaker_id WHERE s.id=? AND s.project_id=? AND v.project_id=?
       AND s.status='verified' AND v.consent_status='active'""",(sid,p,p)).fetchone()


def protect_samples(c,p,rows):
    for row in rows:
        lineage=json.loads(row.get("lineage") or "{}")
        if lineage.get("sample_id"):
            live=language_source(c,p,lineage["sample_id"])
            if not live or live["consent_version"]!=lineage["consent_version"]:
                for k in ("source_reference","prompt","answer"):row[k]="Withheld after consent or verification change"
                row["withheld"]=True
    return rows


def normalize_row(c,p,row,cols,domains,seed):
    need(isinstance(row,dict) and None not in row,"Invalid object or mismatched CSV columns.")
    values={}
    for key in FIELDS:
        v=row.get(cols.get(key,key))
        need(v is None or type(v) in (str,int,float),f"{key} must be text or numeric.")
        values[key]="" if v is None else str(v).strip()
    for k in REQUIRED:
        need(values[k],f"Missing {k.replace('_',' ')}.")
    need(len(values["external_id"])<=160 and len(values["source_reference"])<=500 and
         max(len(values["prompt"]),len(values["answer"]))<=8000,"Field exceeds the import limit.")
    need(not any("\0" in v or "\ufffd" in v for v in values.values()),"Corrupted text encoding.")
    if values["currency"]:
        need(values["currency"].upper()=="USD","Unsupported currency for the USD portfolio.")
    if values["time_unit"]:
        need(values["time_unit"].lower() in ("seconds","minutes","hours"),"Unsupported handling-time unit.")
    times={}
    for k in ("created_at","submitted_at"):
        if values[k]:
            try:
                stamp=datetime.fromisoformat(values[k].replace("Z","+00:00"))
                if stamp.tzinfo is None:
                    need(len(values[k])==10,"Timestamp needs a UTC offset.")
                    stamp=stamp.replace(tzinfo=timezone.utc)
                times[k]=stamp.astimezone(timezone.utc)
            except ValueError as exc:
                raise ApiError(422,"Invalid source timestamp.") from exc
    if len(times)==2:need(times["submitted_at"]>=times["created_at"],"Submission precedes source creation.")
    need(not PII.search(" ".join(values.values())),"Identifier-like content requires quarantine.")
    domain=domains.get(norm(values["domain"]))
    need(domain is not None,"Unknown professional domain.")
    key=norm(values["external_id"])
    tid,aid=values["task_id"],values["attempt_id"]
    need(bool(tid)==bool(aid),"Link both task ID and attempt ID, or leave both empty.")
    lineage={"origin":"external input"}
    if tid:
        need(tid.isdecimal() and aid.isdecimal() and max(len(tid),len(aid))<=15,"Invalid source IDs.")
        record=c.execute("""SELECT a.evidence,a.answer,w.title,w.guideline_version,w.rubric_version FROM attempts a JOIN work_items w ON w.id=a.task_id WHERE w.project_id=?
             AND w.id=? AND a.id=? AND w.domain_id=? AND w.status='accepted' AND a.status='accepted'""",(p,int(tid),int(aid),domain)).fetchone()
        need(record and record["evidence"].strip()==values["source_reference"] and record["answer"].strip()==values["answer"] and record["title"].strip()==values["prompt"],"Source lineage is unavailable or does not match the accepted project attempt.")
        pinned=c.execute("SELECT schema_revision,guideline_revision,rubric_revision FROM op_attempt_contract WHERE attempt_id=?",(int(aid),)).fetchone()
        decisions=[dict(r) for r in c.execute("SELECT id,decision,created_at FROM reviews WHERE attempt_id=? ORDER BY created_at,id",(int(aid),))]
        lineage={"origin":"accepted attempt","guideline_version":pinned["guideline_revision"] if pinned else record["guideline_version"],
                 "rubric_version":pinned["rubric_revision"] if pinned else record["rubric_version"],"decisions":decisions}
    group=source_group(values["source_reference"])
    need(group!="asset:","A reference must identify a source.")
    sample_id=values["sample_id"]
    ref_sample=re.match(r"^language-sample:(\d+)(?:#.*)?$",values["source_reference"],re.I)
    if ref_sample:
        need(not sample_id or sample_id==ref_sample.group(1),"Source reference and sample ID differ.")
        sample_id=ref_sample.group(1)
    if domain==domains.get("language services") and not tid:
        need(sample_id,"Participant language inputs require a verified sample ID and active consent.")
    sample=None
    if sample_id:
        need(not tid and sample_id.isdecimal() and len(sample_id)<=15,"Use one verified language source or one accepted attempt.")
        sample=language_source(c,p,int(sample_id))
        need(sample and values["answer"] in (sample["transcript"],sample["translation"]),"Language source is unavailable, unverified, withdrawn or mismatched.")
        need(sample["split"] in SPLITS,"Speaker split is unavailable.")
        group="speaker:"+str(sample["speaker_id"])
        lineage={"origin":"verified language sample","sample_id":sample["id"],"speaker_id":sample["speaker_id"],"consent_version":sample["consent_version"]}
    split=values["split"].lower() or split_for(tid or key,seed)
    need(split in SPLITS,"Unrecognized proposed split.")
    for field in ("currency","time_unit","created_at","submitted_at"):
        if values[field]:lineage[field]=values[field]
    return dict(external_id=key,domain_id=domain,task_id=int(tid) if tid else None,attempt_id=int(aid) if aid else None,
                source_reference=values["source_reference"],source_group=group,prompt=values["prompt"],answer=values["answer"],
                lineage=js(lineage),proposed_split=split,split=sample["split"] if sample else split_for(group,seed))


def split_stats(rows):
    groups=defaultdict(set)
    out=Counter()
    for row in rows:
        groups[row["source_group"]].add(row["proposed_split"])
        out[row["split"]]+=1
    return {"split_counts":dict(out),"source_groups":len(groups),"proposed_cross_split_groups":sum(len(v)>1 for v in groups.values()),
            "grouped_cross_split_groups":sum(len(places)>1 for places in _groups(rows).values())}


def _groups(rows):
    groups=defaultdict(set)
    for r in rows:groups[r["source_group"]].add(r["split"])
    return groups


def preview(c,u,p,b,from_history):
    name=txt(b,"name",1,80)
    seed=integer({"seed":b.get("seed",42)},"seed",0,2**31-1)
    if from_history:
        data=historical_rows(c,p,integer({"limit":b.get("limit",100)},"limit",1,500))
        raw="\n".join(js(r) for r in data)
        kind="accepted work"
        columns=list(FIELDS);rows=list(enumerate(data,1));mapping={}
    else:
        kind=b.get("format","csv")
        need(kind in ("csv","jsonl"),"Choose CSV or JSONL.")
        raw=txt(b,"text",1,350000)
        columns,rows=format_rows(raw.lstrip("\ufeff"),kind)
        mapping=b.get("mapping") or {}
        need(isinstance(mapping,dict) and set(mapping)<=set(FIELDS) and all(isinstance(v,str) and v in columns for v in mapping.values()),"Map fields to actual input columns.")
        if not rows:
            raise ApiError(422,"Input contains no records.")
        missing=[k for k in REQUIRED if mapping.get(k,k) not in columns]
        if missing and columns:
            return {"requires_mapping":True,"columns":columns,"required_fields":list(REQUIRED),"optional_fields":list(FIELDS[5:]),"missing":missing}
    need(0<len(rows)<=500,"Preview between one and 500 records at a time.")
    domains={}
    for r in c.execute("SELECT id,name FROM domains"):
        domains[str(r["id"])]=domains[norm(r["name"])]=r["id"]
    checked=[];bad=[];payloads=defaultdict(set)
    for number,row in rows:
        try:
            cleaned=normalize_row(c,p,row,mapping,domains,seed)
            signature=(cleaned["domain_id"],cleaned["source_group"],norm(cleaned["prompt"]),norm(cleaned["answer"]))
            payloads[cleaned["external_id"]].add(signature)
            checked.append((number,cleaned,signature))
        except ApiError as e:
            bad.append({"row_num":number,"external_id":"","reason":str(e)})
    keep=[];seen=set();seen_keys=set()
    for number,r,sig in checked:
        key=r["external_id"]
        why="Conflicting payloads share this normalized external ID." if len(payloads[key])>1 else (
            "Duplicate normalized record." if key in seen_keys or sig in seen else "")
        if why:bad.append({"row_num":number,"external_id":key,"reason":why})
        else:
            keep.append(r);seen.add(sig);seen_keys.add(key)
    bad.sort(key=lambda r:r["row_num"])
    baseline,_=head(c,p,name)
    marker=digest(raw)
    params=(p,u["id"],name,kind,marker,js(mapping),seed,baseline,js(keep),js(bad))
    prior=c.execute("""SELECT id FROM dataset_previews WHERE project_id=? AND owner_id=? AND name=? AND source_format=?
         AND source_sha256=? AND mapping=? AND seed=? AND base_version_id IS ? AND candidates=? AND quarantine=?""",params).fetchone()
    if prior:
        pid=prior["id"]
    else:
        pid=c.execute("""INSERT INTO dataset_previews(project_id,owner_id,name,source_format,original_text,mapping,base_version_id,seed,candidates,quarantine,input_count,created_at,source_sha256)
             VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",(p,u["id"],name,kind,raw,js(mapping),baseline,seed,js(keep),js(bad),len(rows),clock(c),marker)).lastrowid
        event(c,p,u,"preview","dataset preview",pid,f"{len(keep)} valid candidate rows and {len(bad)} quarantined rows.")
    return {"preview_id":pid,"name":name,"format":kind,"input_count":len(rows),"valid_count":len(keep),"quarantine":bad,
            "sample":keep[:10],"source_sha256":digest(raw),"base_version_id":baseline,"columns":columns,**split_stats(keep)}


def commit(c,u,p,b,rollback):
    key=txt(b,"request_key",3,140)
    why=txt(b,"reason",3,1000)
    target=integer(b,"version_id" if rollback else "preview_id")
    old_request=c.execute("SELECT * FROM dataset_versions WHERE project_id=? AND request_key=?",(p,key)).fetchone()
    if old_request:
        need(old_request["owner_id"]==u["id"] and old_request["restored_from" if rollback else "preview_id"]==target and old_request["reason"]==why,"Request key already refers to another operation.",409)
        return {"version_id":old_request["id"],"revision":old_request["revision"],"replayed":True}
    if rollback:
        old=c.execute("SELECT * FROM dataset_versions WHERE project_id=? AND id=?",(p,target)).fetchone()
        need(old,"Version unavailable.",404)
        name=old["name"]
        parent,rev=head(c,p,name)
        need(integer(b,"expected_head")==parent,"The active version changed. Refresh the history.",409)
        need(target!=parent,"This version is already active.",409)
        rows=[dict(r) for r in c.execute("SELECT "+",".join(MEMBER_COLS)+" FROM dataset_members WHERE version_id=? ORDER BY external_id",(target,))]
        bad=[dict(r) for r in c.execute("SELECT row_num,external_id,reason FROM dataset_quarantine WHERE version_id=? ORDER BY row_num",(target,))]
        preview_id=None
    else:
        pr=c.execute("SELECT * FROM dataset_previews WHERE project_id=? AND owner_id=? AND id=?",(p,u["id"],target)).fetchone()
        need(pr,"Preview unavailable.",404)
        prior=c.execute("SELECT id,revision,reason FROM dataset_versions WHERE preview_id=?",(target,)).fetchone()
        if prior:
            need(prior["reason"]==why,"This preview already produced a version with a different note.",409)
            return {"version_id":prior["id"],"revision":prior["revision"],"replayed":True}
        name=pr["name"];parent,rev=head(c,p,name)
        need(parent==pr["base_version_id"],"The source head changed. Create a fresh preview before committing.",409)
        rows=json.loads(pr["candidates"]);bad=json.loads(pr["quarantine"]);preview_id=target
        need(rows,"All rows were quarantined; correct the source and preview again.")
        for row in rows:
            if row["attempt_id"]:
                eligible=c.execute("""SELECT 1 FROM work_items w JOIN attempts a ON w.id=a.task_id WHERE w.project_id=? AND w.id=? AND a.id=? AND w.status='accepted' AND a.status='accepted' AND trim(a.evidence)=?""",
                                   (p,row["task_id"],row["attempt_id"],row["source_reference"])).fetchone()
                need(eligible,"A linked attempt changed eligibility. Preview the current source.",409)
    for row in rows:
        row.setdefault("lineage","{}")
        pin=json.loads(row["lineage"])
        if pin.get("sample_id"):
            live=language_source(c,p,pin["sample_id"])
            need(live and live["consent_version"]==pin["consent_version"],"Consent or verification changed. Build a fresh version without this source.",409)
    rows.sort(key=lambda r:r["external_id"])
    sha=digest(js({"records":rows,"quarantine":bad}))
    new=c.execute("""INSERT INTO dataset_versions(project_id,name,revision,parent_id,restored_from,preview_id,owner_id,reason,created_at,sha256,record_count,quarantine_count,request_key)
             VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",(p,name,rev+1,parent,target if rollback else None,preview_id,u["id"],why,clock(c),sha,len(rows),len(bad),key)).lastrowid
    c.executemany("INSERT INTO dataset_members(version_id,"+",".join(MEMBER_COLS)+") VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",((new,*(r[k] for k in MEMBER_COLS)) for r in rows))
    c.executemany("INSERT INTO dataset_quarantine VALUES(?,?,?,?)",((new,r["row_num"],r["external_id"],r["reason"]) for r in bad))
    event(c,p,u,"rollback" if rollback else "commit","candidate version",new,why,after={"digest":sha,"count":len(rows),"quarantine":len(bad)})
    return {"version_id":new,"revision":rev+1,"sha256":sha,"record_count":len(rows)}


def handoff(c,u,p,b):
    from .releases import freeze,release_gates
    role(u,"lead","qa","admin")
    version_id=integer(b,"version_id")
    name=txt(b,"release_name",1,120)
    why=txt(b,"reason",3,1000)
    key=txt(b,"request_key",3,140)
    scope=b.get("scope","pilot")
    need(scope in ("pilot","contract"),"Choose the pilot or full-contract release scope.")
    signature=digest(js([u["id"],version_id,name,why,scope]))
    prior=c.execute("SELECT * FROM dataset_release_links WHERE project_id=? AND request_key=?",(p,key)).fetchone()
    if prior:
        need(prior["input_hash"]==signature,"Request key refers to a different handoff.",409)
        return {"release_id":prior["release_id"],"version_id":version_id,"replayed":True}
    version=c.execute("SELECT * FROM dataset_versions WHERE project_id=? AND id=?",(p,version_id)).fetchone()
    need(version,"Candidate version unavailable.",404)
    need(head(c,p,version["name"])[0]==version_id,"Restore the selected historical version before initiating a new handoff.",409)
    need(not c.execute("SELECT 1 FROM dataset_release_links WHERE version_id=?",(version_id,)).fetchone(),"This candidate version already has a frozen release.",409)
    task_ids=[];sample_ids=[]
    for row in c.execute("SELECT * FROM dataset_members WHERE version_id=? ORDER BY external_id",(version_id,)):
        lineage=json.loads(row["lineage"])
        if row["attempt_id"]:
            bound=c.execute("""SELECT a.id,a.status,a.evidence,a.answer,w.status task_status FROM attempts a JOIN work_items w ON w.id=a.task_id
                WHERE w.project_id=? AND w.id=? AND a.id=(SELECT id FROM attempts WHERE task_id=w.id ORDER BY attempt_no DESC LIMIT 1)""",(p,row["task_id"])).fetchone()
            need(bound and bound["id"]==row["attempt_id"] and bound["status"]==bound["task_status"]=="accepted"
                 and bound["evidence"].strip()==row["source_reference"] and bound["answer"].strip()==row["answer"],
                 "An accepted source changed. Capture a fresh candidate version.",409)
            task_ids.append(row["task_id"])
        elif lineage.get("sample_id"):
            live=language_source(c,p,lineage["sample_id"])
            need(live and live["consent_version"]==lineage["consent_version"] and live["split"]==row["split"],
                 "Language rights, speaker membership or verification changed. Rebuild the candidate version.",409)
            sample_ids.append(live["id"])
        else:
            raise ApiError(409,"Every candidate needs an accepted project attempt or verified consented language sample before handoff.")
    need(task_ids,"At least one accepted project task is required for the contracted release audit.",409)
    need(len(task_ids)==len(set(task_ids)) and len(sample_ids)==len(set(sample_ids)),"A release source appears more than once in the candidate.",409)
    frozen=freeze(c,u,p,{"name":name,"scope":scope,"task_ids":task_ids,"sample_ids":sample_ids,"reason":why,
                         "split_policy":"source-and-template"})
    rid=frozen["id"]
    changed=c.execute("""SELECT count(*) FROM dataset_members m JOIN op_items i ON i.task_id=m.task_id
                      WHERE m.version_id=? AND i.release_id=? AND m.split!=i.split""",(version_id,rid)).fetchone()[0]
    frozen_manifest=json.loads(c.execute("SELECT manifest FROM op_releases WHERE id=?",(rid,)).fetchone()[0])
    frozen_manifest["candidate_version"]={"id":version_id,"name":version["name"],"revision":version["revision"],
        "sha256":version["sha256"],"candidate_records":version["record_count"],"contract_split_changes":changed}
    c.execute("UPDATE op_releases SET manifest=? WHERE id=? AND status='frozen'",(js(frozen_manifest),rid))
    c.execute("INSERT INTO dataset_release_links VALUES(?,?,?,?,?,?,?,?,?)",
              (version_id,rid,p,u["id"],key,signature,version["sha256"],changed,clock(c)))
    event(c,p,u,"handoff","candidate version",version_id,why,after={"release_id":rid,"candidate_sha256":version["sha256"],"split_changes":changed})
    gates=release_gates(c,p,rid)
    return {"release_id":rid,"version_id":version_id,"sha256":version["sha256"],"status":"frozen",
            "contract_split_changes":changed,"passed":gates["passed"],"checks":gates["checks"]}


def overview(c,u,p,b):
    versions=[dict(r) for r in c.execute("""SELECT id,name,revision,parent_id,restored_from,reason,created_at,record_count,quarantine_count,sha256,owner_id
            FROM dataset_versions WHERE project_id=? ORDER BY id DESC LIMIT 150""",(p,))]
    out={"versions":versions,"domains":[dict(r) for r in c.execute("SELECT id,name FROM domains ORDER BY id")],"required_fields":list(REQUIRED),
         "optional_fields":list(FIELDS[5:]),"selected":None}
    out["previews"]=[dict(r) for r in c.execute("""SELECT p.id,p.name,p.source_format,p.input_count,p.created_at FROM dataset_previews p
                     WHERE p.project_id=? AND p.owner_id=? AND NOT EXISTS(SELECT 1 FROM dataset_versions v WHERE v.preview_id=p.id)
                     ORDER BY p.id DESC LIMIT 8""",(p,u["id"]))]
    if b.get("preview_id"):
        previous=c.execute("SELECT * FROM dataset_previews WHERE id=? AND project_id=? AND owner_id=?",
                           (integer(b,"preview_id"),p,u["id"])).fetchone()
        need(previous,"Preview unavailable.",404)
        candidates=json.loads(previous["candidates"])
        out["resumed_preview"]={"preview_id":previous["id"],"name":previous["name"],"format":previous["source_format"],
            "input_count":previous["input_count"],"valid_count":len(candidates),"quarantine":json.loads(previous["quarantine"]),
            "sample":protect_samples(c,p,candidates[:10]),"source_sha256":previous["source_sha256"],"base_version_id":previous["base_version_id"],**split_stats(candidates)}
    if not versions and not b.get("version_id"):return out
    vid=integer({"version_id":b.get("version_id") or versions[0]["id"]},"version_id")
    active=c.execute("SELECT * FROM dataset_versions WHERE project_id=? AND id=?",(p,vid)).fetchone()
    need(active,"Version unavailable.",404)
    page=integer({"page":b.get("page",1)},"page",1,100000)
    records=[dict(r) for r in c.execute("SELECT "+",".join(MEMBER_COLS)+" FROM dataset_members WHERE version_id=? ORDER BY external_id LIMIT 30 OFFSET ?",(vid,(page-1)*30))]
    coverage=[dict(r) for r in c.execute("""SELECT d.id,d.name,coalesce(q.target,0) project_target,
           (SELECT count(*) FROM dataset_members m WHERE m.version_id=? AND m.domain_id=d.id) records FROM domains d
           LEFT JOIN world_quotas q ON q.project_id=? AND q.domain_id=d.id ORDER BY d.id""",(vid,p))]
    stats=c.execute("""SELECT count(DISTINCT source_group) groups,count(attempt_id) linked FROM dataset_members WHERE version_id=?""",(vid,)).fetchone()
    split=dict(c.execute("SELECT split,count(*) FROM dataset_members WHERE version_id=? GROUP BY split",(vid,)))
    out["selected"]={"id":vid,"name":active["name"],"revision":active["revision"],"record_count":active["record_count"],"sha256":active["sha256"],
                     "head":head(c,p,active["name"])[0],"records":protect_samples(c,p,records),"page":page,"page_size":30,"coverage":coverage,
                     "linked_records":stats["linked"],"source_groups":stats["groups"],"split_counts":split,
                     "quarantine":[dict(r) for r in c.execute("SELECT row_num,external_id,reason FROM dataset_quarantine WHERE version_id=? ORDER BY row_num",(vid,))]}
    linked=c.execute("SELECT release_id,split_changes,source_sha256 FROM dataset_release_links WHERE version_id=?",(vid,)).fetchone()
    out["selected"]["release"]=dict(linked) if linked else None
    out["selected"]["can_handoff"]=u["role"] in ("lead","qa","admin") and not linked and out["selected"]["head"]==vid
    return out


def request(c,u,p,action,b):
    role(u,"lead","operations","qa","admin")
    project(c,u,p)
    if not c.execute("SELECT 1 FROM sqlite_master WHERE name='dataset_versions'").fetchone():init_workbench(c)
    if action=="overview":return overview(c,u,p,b)
    if not c.in_transaction:c.execute("BEGIN IMMEDIATE")
    if action in ("preview","seed-preview"):return preview(c,u,p,b,action=="seed-preview")
    if action in ("commit","rollback"):return commit(c,u,p,b,action=="rollback")
    if action=="handoff":return handoff(c,u,p,b)
    raise ApiError(404,"Unknown candidate dataset action.")

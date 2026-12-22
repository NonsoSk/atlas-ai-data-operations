"""Transactional project, assignment, evidence, review and remediation commands."""
import base64
import binascii
import csv
import io
import re
from .op_common import *
from .releases import PII
from .world_assets import task_source
from .annotation_sources import source_for, validate_annotation
from . import blind_assignments
from .labor import charge
from .release_policy import policy as release_contract

SOURCE={"file":"northstar-ledger.csv","currency":"USD","cells":{"B2":12050,"B3":8750,"B4":-1250},"instruction":"Sum signed invoice line amounts in minor units, including the credit in B4. Cite the range reviewed."}
MODES=("spreadsheet","text classification","evidence spans","pairwise preference","scoring rubric","chart QA","image regions","audio segments","screen actions")

def item(c,p,b):
    w=record(c,"work_items",integer(b,"record_id"),p)
    version(w,b)
    return w
def meta(c,w):
    existing=c.execute("SELECT * FROM op_task_meta WHERE task_id=?",(w["id"],)).fetchone()
    if existing:return existing
    kind,src=task_source(c,w) if w['template_id'] else ("spreadsheet",SOURCE)
    c.execute("INSERT INTO op_task_meta(task_id,source,kind,split_group) VALUES(?,?,?,?)",(w['id'],js(src),kind,f"template-{w['template_id']}"))
    return c.execute("SELECT * FROM op_task_meta WHERE task_id=?",(w["id"],)).fetchone()
def outcome(msg,id,**kwargs):
    return dict(message=msg,id=id,**kwargs)

def can_work(c,p,uid,domain):
    blocked=c.execute("SELECT status FROM op_qualifications WHERE project_id=? AND worker_id=? AND domain_id=? AND status!='qualified'",(p,uid,domain)).fetchone()
    need(not blocked,"A human qualification decision requires training or review before assignment.",409)
    off=c.execute("SELECT 1 FROM op_shifts WHERE project_id=? AND worker_id=? AND start_at<=? AND end_at>? AND hours=0",(p,uid,clock(c),clock(c))).fetchone()
    need(not off,"Worker has zero availability for this interval.",409)

def create_task(c,u,p,b):
    role(u,"lead","operations","admin")
    title=txt(b,"title",2,240)
    domain=integer(b,"domain_id")
    need(c.execute("SELECT 1 FROM domains WHERE id=?",(domain,)).fetchone(),"Select a valid domain.")
    due=date_value(b,"due_at")
    need(due>=clock(c),"Choose a future deadline.")
    kind=b.get("kind","spreadsheet")
    need(kind in MODES,"Unsupported annotation type.")
    owner=b.get("owner_id")
    if owner:
        assigned_user(c,p,int(owner),["contributor"])
        can_work(c,p,int(owner),domain)
    cohort=str(b.get("cohort") or "Pilot")[:60]
    rev=c.execute("SELECT max(revision) FROM op_versions WHERE project_id=? AND pilot_cohort=?",(p,cohort)).fetchone()[0] or 1
    tid=ins(c,"work_items",project_id=p,domain_id=domain,title=title,status="claimed" if owner else "open",owner_id=owner or None,version=1,guideline_version=rev,rubric_version=rev,cohort=cohort,created_at=clock(c),due_at=due)
    source=SOURCE if kind=="spreadsheet" else source_for(kind)
    ins(c,"op_task_meta",task_id=tid,source=js(source),kind=kind,required_reviews=integer({"n":b.get("required_reviews",1)},"n",1,2),lock_until=shift(clock(c),hours=8) if owner else None,split_group=f"{kind}-northstar",priority=integer({"n":b.get("priority",2)},"n",1,5))
    event(c,p,u,"create","tasks",tid,title,after={"owner_id":owner,"guideline":rev,"due_at":due})
    return outcome("Task created.",tid)
def task_action(c,u,p,b,action):
    if action=="create":
        return create_task(c,u,p,b)
    if action in ("preview","import"):
        role(u,"lead","operations","admin")
        text=txt(b,"csv",1,120000)
        lines=list(csv.DictReader(io.StringIO(text)))
        need(0<len(lines)<=200,"Import 1–200 rows at a time.")
        errors=[]
        valid=[]
        for i,row in enumerate(lines,2):
            try:
                need(row.get("title","").strip() and len(row["title"])<=240,"Title required (240 characters maximum).")
                d=integer(row,"domain_id")
                need(c.execute("SELECT 1 FROM domains WHERE id=?",(d,)).fetchone(),"Unknown domain.")
                need(date_value(row,"due_at")>=clock(c),"Deadline has passed.")
                valid.append({k:row[k] for k in ("title","domain_id","due_at")})
            except ApiError as e:
                errors.append({"line":i,"error":str(e)})
        if action=="preview":
            preview=ins(c,"op_imports",project_id=p,actor_id=u['id'],fingerprint=digest(text),row_count=len(lines),errors_json=js(errors),created_at=clock(c))
            event(c,p,u,"preview","imports",preview,"Validated import rows.",after={"valid_rows":len(valid),"errors":len(errors)})
            return dict(message=f"{len(valid)} valid rows, {len(errors)} row errors.",valid=valid,errors=errors)
        inspected=c.execute("SELECT 1 FROM op_imports WHERE project_id=? AND actor_id=? AND fingerprint=?",(p,u["id"],digest(text))).fetchone()
        need(inspected,"Preview this exact CSV before import.",409)
        need(not errors,"Import blocked. Fix the preview errors before submitting.")
        ids=[create_task(c,u,p,row)["id"] for row in valid]
        return dict(message=f"Created {len(ids)} tasks.",ids=ids)
    w=item(c,p,b)
    tid=w["id"]
    m=meta(c,w)
    now=clock(c)
    if action=="claim":
        role(u,"contributor")
        can_work(c,p,u["id"],w["domain_id"])
        available=w["status"] in ("open","rework") and w["owner_id"] in (None,u["id"])
        expired=w["status"]=="claimed" and m["lock_until"] and m["lock_until"]<=now
        need(available or expired,"Task is unavailable to claim.",409)
        c.execute("UPDATE work_items SET status='claimed',owner_id=?,version=version+1 WHERE id=?",(u["id"],tid))
        c.execute("UPDATE op_task_meta SET lock_until=? WHERE task_id=?",(shift(now,hours=8),tid))
    elif action=="assign":
        role(u,"lead","operations","admin")
        uid=integer(b,"owner_id")
        assigned_user(c,p,uid,["contributor"])
        can_work(c,p,uid,w["domain_id"])
        need(w["status"] in ("open","claimed","rework"),"Only editable work can be reassigned.",409)
        c.execute("UPDATE work_items SET status='claimed',owner_id=?,version=version+1 WHERE id=?",(uid,tid))
        c.execute("UPDATE op_task_meta SET lock_until=? WHERE task_id=?",(shift(now,hours=8),tid))
    elif action in ("draft","submit","attach"):
        if action=="attach":
            role(u,"lead","operations","contributor","admin")
        else:
            role(u,"contributor")
        if u["role"]=="contributor":
            can_work(c,p,u["id"],w["domain_id"])
            need(w["owner_id"]==u["id"],"Only the current assignee may edit this task.",403)
        need(w["status"] in ("claimed","rework","open") and (not m["lock_until"] or m["lock_until"]>now or w["status"]=="rework"),"Claim expired or task is outside editing.",409)
        if action=="draft":
            content=txt(b,"content",0,50000)
            c.execute("INSERT INTO op_drafts VALUES(?,?,?,?) ON CONFLICT(task_id,user_id) DO UPDATE SET content=excluded.content,updated_at=excluded.updated_at",(tid,u["id"],content,now))
            c.execute("UPDATE work_items SET version=version+1 WHERE id=?",(tid,))
        elif action=="attach":
            filename=txt(b,"filename",1,100)
            need(re.fullmatch(r"[\w -]+\.(csv|txt|json|wav|png)",filename,re.I),"Use a plain CSV, JSON, text, WAV or PNG filename.")
            try:
                data=base64.b64decode(txt(b,"base64",1,720000),validate=True)
            except (binascii.Error,ValueError):
                raise ApiError(422,"Invalid base64 payload.")
            need(len(data)<=512000,"File exceeds 512 KB.")
            ext=filename.lower().rsplit(".",1)[-1]
            if ext=="png":
                need(data.startswith(b"\x89PNG\r\n\x1a\n"),"PNG signature missing.")
            elif ext=="wav":
                need(data[:4]==b"RIFF" and data[8:12]==b"WAVE","Invalid WAV header.")
            else:
                try:
                    decoded=data.decode("utf-8")
                    if ext=="json":
                        json.loads(decoded)
                except (UnicodeError,ValueError):
                    raise ApiError(422,"File did not parse.")
                need("\0" not in decoded,"Text upload contains binary data.")
            mime={"png":"image/png","wav":"audio/wav","txt":"text/plain","csv":"text/csv","json":"application/json"}[ext]
            aid=ins(c,"op_attachments",project_id=p,task_id=tid,name=filename,mime=mime,content=data,sha256=hashlib.sha256(data).hexdigest(),uploader_id=u["id"],created_at=now)
            event(c,p,u,action,"tasks",tid,filename,after={"attachment_id":aid})
            return outcome("Attachment stored.",tid,attachment_id=aid)
        else:
            answer=txt(b,"answer")
            evidence=txt(b,"evidence",0,3000)
            tool=choice(b,"tool",release_contract(c,p)["allowed_tools"])
            minutes=integer(b,"active_minutes",1,1440)
            policy=c.execute("SELECT schema_json FROM op_versions WHERE project_id=? AND revision=?",(p,w['guideline_version'])).fetchone()
            pinned={}
            if policy:
                for field in json.loads(policy[0]).get("required",[]):
                    if field not in ("answer","evidence"):
                        pinned[field]=txt(b,field,1,2000)
            no=c.execute("SELECT coalesce(max(attempt_no),0)+1 FROM attempts WHERE task_id=?",(tid,)).fetchone()[0]
            aid=ins(c,"attempts",task_id=tid,contributor_id=u["id"],attempt_no=no,status="submitted",submitted_at=now,active_minutes=minutes,queue_minutes=0,evidence=evidence,answer=answer,tool=tool)
            ins(c,"op_attempt_contract",attempt_id=aid,schema_revision=w["guideline_version"],guideline_revision=w["guideline_version"],rubric_revision=w["rubric_version"],fields_json=js(pinned))
            checks=[]
            if not evidence:
                checks.append(("tool-evidence-v1","critical","Required tool evidence is missing."))
            if m["kind"]=="spreadsheet":
                values=json.loads(m["source"]).get("cells",{})
                if values and answer!=str(sum(values.values())) and not re.search(r"(?<![0-9-])"+str(sum(values.values()))+r"(?![0-9])",answer):
                    checks.append(("signed-range-v1","critical","Recalculate signed cells B2:B4 against the source workbook."))
            if PII.search(answer+" "+evidence):
                checks.append(("prohibited-identifier-v1","critical","An identifier-like pattern requires redaction."))
            if c.execute("SELECT 1 FROM attempts a JOIN work_items w ON w.id=a.task_id WHERE w.project_id=? AND a.task_id!=? AND a.answer=? AND a.evidence=? LIMIT 1",(p,tid,answer,evidence)).fetchone():
                checks.append(("matching-evidence-v1","warning","Identical claim and evidence on another task. Inspect source identity."))
            for rule,sev,why in checks:
                ins(c,"op_findings",project_id=p,attempt_id=aid,rule=rule,severity=sev,evidence=why,status="open")
            c.execute("UPDATE work_items SET status='submitted',version=version+1 WHERE id=?",(tid,))
            c.execute("UPDATE op_task_meta SET lock_until=NULL WHERE task_id=?",(tid,))
            charge(c,p,tid,aid,u,f"handling-{aid}",minutes)
            event(c,p,u,"submit","tasks",tid,"Demonstration submitted.",after={"attempt_id":aid,"findings":len(checks)})
            return outcome("Submitted for independent review.",tid,attempt_id=aid,findings=len(checks))
    elif action=="migrate":
        role(u,"lead","admin")
        need(w["status"] in ("open","rework"),"Migrate only open work or returned work.",409)
        new=integer(b,"revision")
        need(c.execute("SELECT 1 FROM op_versions WHERE project_id=? AND revision=?",(p,new)).fetchone() and new>w["guideline_version"],"Select a newer approved version.")
        c.execute("UPDATE work_items SET guideline_version=?,rubric_version=?,version=version+1 WHERE id=?",(new,new,tid))
    else:
        raise ApiError(404,"Unknown task action.")
    event(c,p,u,action,"tasks",tid,str(b.get("reason",action)),before={"version":w["version"]},after={"version":w["version"]+1})
    return outcome("Task updated.",tid,version=w["version"]+1)

def review_action(c,u,p,b,action):
    role(u,"reviewer","expert","qa")
    aid=integer(b,"record_id")
    a=c.execute("SELECT a.*,w.project_id,w.rubric_version,w.version FROM attempts a JOIN work_items w ON w.id=a.task_id WHERE a.id=? AND w.project_id=?",(aid,p)).fetchone()
    need(a,"Attempt unavailable.",404)
    if action=="unreserve":
        assignment=blind_assignments.relinquish(c,u,p,aid)
        return outcome("Independent review slot released.",aid,assignment_id=assignment)
    assignment=blind_assignments.reserve(c,u,p,aid)
    if action=="reserve":return outcome("Independent review slot reserved for up to two hours.",aid,assignment_id=assignment)
    if action=="annotate":
        kind=choice(b,"kind",MODES)
        ref=txt(b,"reference",1,500)
        val=txt(b,"value")
        conf=integer(b,"confidence",0,100)/100
        if kind in ("audio segments","screen actions","evidence spans"):
            need(re.fullmatch(r'\d+(?:\.\d+)?-\d+(?:\.\d+)?',ref) and float(ref.split("-")[0])<float(ref.split("-")[1]),"Enter an increasing start-end interval.")
        if kind=="image regions":
            try:
                box=[float(i.strip()) for i in ref.split(",")]
            except ValueError:
                box=[]
            need(len(box)==4 and 0<=box[0]<box[2]<=1 and 0<=box[1]<box[3]<=1,"Use normalized left,top,right,bottom bounds.")
        material=meta(c,record(c,"work_items",a["task_id"],p))
        source=json.loads(material["source"])
        if source.get("file")=="fixture" and material["kind"]!="spreadsheet":source=source_for(material["kind"])
        try:
            validate_annotation(source,kind,ref,val)
        except (TypeError,ValueError) as exc:
            raise ApiError(422,str(exc)) from exc
        nid=ins(c,"op_annotations",attempt_id=aid,user_id=u["id"],kind=kind,reference=ref,value_json=js(val),confidence=conf,created_at=clock(c))
        event(c,p,u,"annotate","review",aid,ref,after={"annotation_id":nid})
        return outcome("Evidence annotation recorded.",aid)
    if action=="escalate":
        why=txt(b,"reason")
        ev=txt(b,"evidence")
        vote=ins(c,"reviews",attempt_id=aid,reviewer_id=u["id"],decision="abstain",rationale=why,evidence=ev,created_at=clock(c))
        blind_assignments.complete(c,u,aid,vote,True)
        rid=ins(c,"op_disputes",project_id=p,attempt_id=aid,status="open",decision="",reason=why+" | "+ev,created_at=clock(c))
        c.execute("UPDATE attempts SET status='disputed' WHERE id=?",(aid,))
        c.execute("UPDATE work_items SET status='disputed',version=version+1 WHERE id=?",(a['task_id'],))
        charge(c,p,a["task_id"],aid,u,f"review-{aid}-{u['id']}")
        event(c,p,u,action,"review",aid,why,after={"evidence":ev,"dispute_id":rid})
        return outcome("Submitted to expert adjudication.",rid)
    need(action=="vote","Unknown review action.",404)
    dec=choice(b,"decision",["accept","return","abstain"])
    why=txt(b,"reason")
    ev=txt(b,"evidence")
    critical=c.execute("SELECT 1 FROM op_findings WHERE attempt_id=? AND severity='critical' AND status IN ('open','appealed')",(aid,)).fetchone()
    need(not critical or dec!="accept","Resolve the critical finding or request correction.",409)
    vote=ins(c,"reviews",attempt_id=aid,reviewer_id=u["id"],decision=dec,rationale=why,evidence=ev,created_at=clock(c))
    votes=[r[0] for r in c.execute("SELECT decision FROM reviews WHERE attempt_id=? AND decision!='abstain'",(aid,))]
    w=record(c,"work_items",a["task_id"],p)
    required=meta(c,w)["required_reviews"]
    status="submitted"
    if len(set(votes))>1:
        status="disputed"
        ins(c,"op_disputes",project_id=p,attempt_id=aid,status="open",decision="",reason="Conflicting independent votes.",created_at=clock(c))
    elif len(votes)>=required:
        status="accepted" if votes[0]=="accept" else "rework"
    blind_assignments.complete(c,u,aid,vote,status!="submitted")
    c.execute("UPDATE attempts SET status=? WHERE id=?",(status,aid))
    c.execute("UPDATE work_items SET status=?,version=version+1 WHERE id=?",(status,w["id"]))
    charge(c,p,w["id"],aid,u,f"review-{aid}-{u['id']}")
    event(c,p,u,"vote","review",aid,why,after={"decision":dec,"evidence":ev,"rubric":w["rubric_version"]})
    return outcome("Blind review recorded.",aid,status=status)

def dispute_action(c,u,p,b,action):
    rid=integer(b,"record_id")
    d=record(c,"op_disputes",rid,p)
    version(d,b)
    why=txt(b,"reason")
    if action=="appeal":
        role(u,"contributor","reviewer","lead","operations")
        if u["role"] in ("contributor","reviewer"):
            participant=c.execute("SELECT 1 FROM attempts a LEFT JOIN reviews r ON r.attempt_id=a.id WHERE a.id=? AND (a.contributor_id=? OR r.reviewer_id=?)",(d['attempt_id'],u['id'],u['id'])).fetchone()
            need(participant,"Appeals are limited to case participants.",403)
        need(d["status"]=="adjudicated","Only closed decisions may be appealed.",409)
        c.execute("UPDATE op_disputes SET status='appealed',version=version+1 WHERE id=?",(rid,))
    else:
        role(u,"expert")
        need(d["status"] in ("open","appealed"),"Dispute already closed.",409)
        if d["status"]=="appealed":
            need(d["expert_id"]!=u["id"],"Appeal must be heard by another expert.",403)
        aid=d["attempt_id"]
        need(not c.execute("SELECT 1 FROM reviews WHERE attempt_id=? AND reviewer_id=?",(aid,u["id"])).fetchone(),"Independent expert required.",403)
        decision=choice(b,"decision",["accept","return"])
        ref=txt(b,"evidence")
        if decision=="accept":
            need(not c.execute("SELECT 1 FROM op_findings WHERE attempt_id=? AND status IN ('open','appealed') AND severity='critical'",(aid,)).fetchone(),"Resolve critical findings first.",409)
        revision=c.execute("SELECT coalesce(ac.rubric_revision,w.rubric_version) FROM attempts a JOIN work_items w ON w.id=a.task_id LEFT JOIN op_attempt_contract ac ON ac.attempt_id=a.id WHERE a.id=?",(aid,)).fetchone()[0]
        judgement=ins(c,"op_adjudications",dispute_id=rid,attempt_id=aid,expert_id=u["id"],decision=decision,evidence=ref,reason=why,rubric_revision=revision,created_at=clock(c))
        c.execute("UPDATE op_disputes SET status='adjudicated',decision=?,reason=?,expert_id=?,version=version+1 WHERE id=?",(decision,why,u["id"],rid))
        status="accepted" if decision=="accept" else "rework"
        c.execute("UPDATE attempts SET status=? WHERE id=?",(status,aid))
        c.execute("UPDATE work_items SET status=?,version=version+1 WHERE id=(SELECT task_id FROM attempts WHERE id=?)",(status,aid))
        task=c.execute("SELECT task_id FROM attempts WHERE id=?",(aid,)).fetchone()[0]
        charge(c,p,task,aid,u,f"adjudication-{judgement}",multiplier=2)
        why=why+" | "+ref
    event(c,p,u,action,"adjudication",rid,why)
    return outcome("Dispute decision saved.",rid)

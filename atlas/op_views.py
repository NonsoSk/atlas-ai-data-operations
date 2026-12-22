"""Bounded read projections. A single scope predicate powers lists, searches, counts and details."""
from .op_common import *
from .op_catalog import TITLES,actions
from .releases import release_gates
from .world_assets import task_source
from . import blind_assignments
from .annotation_sources import source_for

def query(c,u,p,s):
    where=[p]
    easy={
        "requirements":("op_changes","id,title,status,version"),
        "projects":("op_milestones","id,title,status,due_at,criterion,version" if u["role"]=="client" else "id,title,status,owner_id,due_at,version"),
        "incidents":("op_incidents","id,title,status,batch,owner_id,next_update,version"),
        "quality":("op_findings","id,rule,severity,evidence,status,attempt_id,version"),
        "audit":("op_events","id,action,resource,resource_id,actor_id,role,event_at,reason"),
        "finance":("ledger","id,kind,amount_cents,task_id,source_key,event_at"),
        "datasets":("op_releases","id,name,version,status,frozen_at,sample_size"),
        "client":("op_releases","id,name,version,status,published_at,sha256"),
    }
    if s in easy:
        table,fields=easy[s]
        sql=f"SELECT {fields} FROM {table} WHERE project_id=?"
        if s=="finance":
            sql+=" AND event_at<=?"
            where.append(clock(c))
        if s=="audit" and u["role"]=="qa":
            sql+=""" AND NOT(resource='review' AND actor_id!=? AND EXISTS(
                SELECT 1 FROM attempts pending WHERE pending.id=op_events.resource_id AND pending.status='submitted'))"""
            where.append(u["id"])
        if s=="projects" and u["role"]=="client":
            sql+=" AND EXISTS(SELECT 1 FROM op_milestone_sharing h WHERE h.milestone_id=op_milestones.id AND h.shared_version=op_milestones.version)"
        if s=="datasets" and u["role"]=="contributor":sql+=" AND 0=1"
        if s=="client":
            sql+=" AND status IN ('published','withdrawn')"
    elif s=="tasks":
        sql="SELECT id,title,status,cohort,domain_id,owner_id,guideline_version,version,due_at FROM work_items WHERE project_id=?"
        if u["role"]=="contributor":
            sql+=" AND (owner_id=? OR status='open' OR (status='claimed' AND EXISTS(SELECT 1 FROM op_task_meta m WHERE m.task_id=work_items.id AND m.lock_until<=?)))"
            where+= [u["id"],clock(c)]
    elif s=="review":
        sql="""SELECT a.id,w.title,a.status,a.task_id,a.attempt_no,w.rubric_version,a.submitted_at FROM attempts a
            JOIN work_items w ON w.id=a.task_id WHERE w.project_id=?"""
        if u["role"] in ("reviewer","expert","qa"):
            sql+=""" AND a.contributor_id!=? AND a.status='submitted' AND a.id=(SELECT z.id FROM attempts z WHERE z.task_id=w.id ORDER BY z.attempt_no DESC LIMIT 1)
                       AND NOT EXISTS(SELECT 1 FROM reviews v WHERE v.attempt_id=a.id AND v.reviewer_id=?)"""
            where += [u["id"],u["id"]]
            # A queue exposes availability, never another reviewer's identity or verdict.
            sql+=""" AND (EXISTS(SELECT 1 FROM op_blind_assignments mine WHERE mine.attempt_id=a.id AND mine.reviewer_id=?
                          AND mine.status='reserved' AND mine.expires_at>? AND mine.system_expires>?)
                         OR (SELECT count(*) FROM op_blind_assignments used WHERE used.attempt_id=a.id AND used.status='reserved' AND used.expires_at>? AND used.system_expires>?)
                           +(SELECT count(*) FROM reviews v WHERE v.attempt_id=a.id AND v.decision IN ('accept','return'))
                            <coalesce((SELECT required_reviews FROM op_task_meta m WHERE m.task_id=w.id),1))
                       AND NOT EXISTS(SELECT 1 FROM op_qualifications q WHERE q.project_id=w.project_id AND q.worker_id=? AND q.domain_id=w.domain_id AND q.status!='qualified')
                       AND NOT EXISTS(SELECT 1 FROM op_shifts h WHERE h.project_id=w.project_id AND h.worker_id=? AND h.start_at<=? AND h.end_at>? AND h.hours=0)"""
            now=clock(c);system_now=utc()
            where += [u['id'],now,system_now,now,system_now,u['id'],u['id'],now,now]
    elif s=="adjudication":
        sql="SELECT d.id,w.title,d.attempt_id,d.status,d.decision,d.version,d.created_at FROM op_disputes d JOIN attempts a ON a.id=d.attempt_id JOIN work_items w ON w.id=a.task_id WHERE d.project_id=?"
        if u["role"] in ("reviewer","contributor"):
            sql+=" AND d.status IN ('adjudicated','appealed') AND (a.contributor_id=? OR EXISTS(SELECT 1 FROM reviews v WHERE v.attempt_id=a.id AND v.reviewer_id=?))"
            where += [u["id"],u["id"]]
    elif s=="workforce":
        if u["role"] in ("contributor","reviewer"):
            sql="SELECT id,revision,status,reason FROM op_training WHERE project_id=? AND user_id=?"
            where.append(u['id'])
        else:
            sql="SELECT id,name,stage,language,domain_id,reason,version FROM op_enrollments WHERE project_id=?"
    elif s in ("assistant","benchmark"):
        exists=c.execute("SELECT 1 FROM sqlite_master WHERE name='research_runs'").fetchone()
        if exists:
            if s=="benchmark":
                sql="SELECT id,name,kind,created_at FROM research_runs WHERE project_id=? AND kind='trace'"
            else:
                sql="SELECT id,action,reason,event_at FROM op_events WHERE project_id=? AND action='research.ask'"
        else:
            sql="SELECT id,action,reason,event_at FROM op_events WHERE project_id=? AND 0=1"
    else:
        raise ApiError(404,"Unknown workspace.")
    return sql,where

def list_view(c,u,p,s,params):
    sql,vals=query(c,u,p,s)
    keys=[x[0] for x in c.execute("SELECT * FROM ("+sql+") LIMIT 0",vals).description]
    q=str(params.get("q","")).strip()[:200]
    if q:
        esc=q.replace("\\","\\\\").replace("%","\\%").replace("_","\\_")
        sql="SELECT * FROM ("+sql+") WHERE "+" OR ".join(f"CAST({k} AS TEXT) LIKE ? ESCAPE '\\'" for k in keys)
        vals+=["%"+esc+"%"]*len(keys)
    order=params.get("sort","id")
    if order not in keys:
        order="id"
    dr="ASC" if params.get("direction","desc")=="asc" else "DESC"
    size=integer({"n":params.get("page_size",20)},"n",1,100)
    page=integer({"n":params.get("page",1)},"n",1,1000000)
    total=c.execute("SELECT count(*) FROM ("+sql+")",vals).fetchone()[0]
    rows=[dict(r) for r in c.execute("SELECT * FROM ("+sql+f") ORDER BY {order} {dr},id DESC LIMIT ? OFFSET ?",[*vals,size,(page-1)*size])]
    columns=keys[1:]+[keys[0]]
    extra={}
    if s=="adjudication" and u["role"] in ("lead","expert","qa","admin","operations"):
        resolved=c.execute("SELECT count(*) FROM op_disputes WHERE project_id=? AND status='adjudicated'",(p,)).fetchone()[0]
        again=c.execute("""SELECT count(*) FROM op_disputes d JOIN attempts a ON a.id=d.attempt_id
            WHERE d.project_id=? AND d.status='adjudicated' AND EXISTS(SELECT 1 FROM attempts later
            JOIN op_disputes next ON next.attempt_id=later.id WHERE later.task_id=a.task_id AND later.attempt_no>a.attempt_no)""",(p,)).fetchone()[0]
        over=c.execute("""WITH comparable AS (
            SELECT d.decision,(SELECT r.decision FROM reviews r WHERE r.attempt_id=d.attempt_id AND r.decision IN ('accept','return') ORDER BY r.created_at,r.id LIMIT 1) original
            FROM op_disputes d WHERE d.project_id=? AND d.status='adjudicated' AND d.expert_id IS NOT NULL AND d.decision IN ('accept','return'))
            SELECT coalesce(sum(decision!=original),0),count(original) FROM comparable WHERE original IS NOT NULL""",(p,)).fetchone()
        extra={"post_adjudication_recurrence":{"recurred":again,"adjudicated":resolved,"rate":again/resolved if resolved else None,"definition":"A later attempt on the same task enters dispute, through the current demo clock."},
               "overturn":{"overturned":over[0],"comparable":over[1],"rate":over[0]/over[1] if over[1] else None,"definition":"The completed expert decision differs from the earliest substantive blind vote."}}
    if s=="workforce":
        from .qualifications import summary
        extra=summary(c,u,p)
    if s=="projects":
        extra={"notifications":[dict(r) for r in c.execute("SELECT id,resource_id,message,created_at,read_at FROM op_notifications WHERE project_id=? AND user_id=? ORDER BY id DESC LIMIT 30",(p,u["id"]))]}
    if s=="tasks" and u["role"] in ("lead","operations","admin"):
        extra={"import_previews":[{**dict(r),"errors":json.loads(r["errors_json"])} for r in c.execute("SELECT id,row_count,errors_json,created_at FROM op_imports WHERE project_id=? AND actor_id=? ORDER BY id DESC LIMIT 10",(p,u["id"]))]}
    if s=="client":
        extra={"historical_deliveries":[dict(v) for v in c.execute("SELECT d.task_id,d.delivered_at,d.client_decision,d.decided_at FROM world_deliveries d JOIN work_items w ON w.id=d.task_id WHERE w.project_id=? ORDER BY delivered_at DESC LIMIT 20",(p,))]}
    return dict(summary=extra,title=TITLES[s],columns=[{"key":k,"label":k.replace("_"," ").capitalize()} for k in columns if k!="version"],rows=rows,actions=actions(s,u["role"],"list"),total=total,page=page,page_size=size)

def detail_view(c,u,p,s,rid):
    sql,vals=query(c,u,p,s)
    r=c.execute("SELECT * FROM ("+sql+") WHERE id=?",[*vals,rid]).fetchone()
    need(r,"Record unavailable in this workspace.",404)
    fields=dict(r)
    visible=actions(s,u["role"],"detail",fields)
    download=None
    def arr(sql,*params):
        return [dict(x) for x in c.execute(sql,params)]
    if s=="tasks":
        w=record(c,"work_items",rid,p)
        m=c.execute("SELECT source,kind,priority,required_reviews,lock_until FROM op_task_meta WHERE task_id=?",(rid,)).fetchone()
        if m:
            fields.update(dict(m))
            fields["source"]=json.loads(m["source"])
            if fields["source"].get("file")=="fixture" and m["kind"]!="spreadsheet":
                fields["source"]=source_for(m["kind"])
        elif w["template_id"]:
            fields["kind"],fields["source"]=task_source(c,w)
        contract=c.execute("SELECT schema_json FROM op_versions WHERE project_id=? AND revision=?",(p,w["guideline_version"])).fetchone()
        if contract:
            required=json.loads(contract[0]).get("required",[])
            for act in visible:
                if act["id"]=="submit":
                    act["fields"]=[*act["fields"],*[dict(key=k,label=k.replace("_"," ").capitalize(),type="text",required=True) for k in required if k not in ("answer","evidence")]]
        fields["attempts"]=arr("SELECT id,attempt_no,status,answer,evidence,tool,submitted_at FROM attempts WHERE task_id=? ORDER BY attempt_no DESC",rid)
        fields["attachments"]=arr("SELECT id,name,mime,sha256 FROM op_attachments WHERE task_id=?",rid)
        draft=c.execute("SELECT content,updated_at FROM op_drafts WHERE task_id=? AND user_id=?",(rid,u["id"])).fetchone()
        if draft:fields["draft"]=dict(draft)
        if u["role"]=="contributor" and w["owner_id"]!=u["id"]:
            visible=[a for a in visible if a["id"]=="claim"]
    elif s in ("review","quality","adjudication"):
        aid=rid if s=="review" else fields["attempt_id"]
        info=c.execute("SELECT a.id,a.task_id,a.answer,a.evidence,a.tool,a.attempt_no,w.title,w.rubric_version,w.guideline_version,w.template_id FROM attempts a JOIN work_items w ON w.id=a.task_id WHERE a.id=? AND w.project_id=?",(aid,p)).fetchone()
        if info:
            fields["attempt"]=dict(info)
            src=c.execute("SELECT source,kind FROM op_task_meta WHERE task_id=?",(info['task_id'],)).fetchone()
            if src:
                fields["kind"]=src["kind"]
                material=json.loads(src["source"])
                if material.get("file")=="fixture" and src["kind"]!="spreadsheet":material=source_for(src["kind"])
                fields["source"]={"kind":src["kind"],"source":material}
            elif info["template_id"]:
                mode,source=task_source(c,{"id":info['task_id'],"title":info["title"],"template_id":info["template_id"]})
                fields["kind"]=mode
                fields["source"]=source
            fields["scoring_anchors"]=arr("SELECT revision,guideline,rubric FROM op_versions WHERE project_id=? AND revision=?",p,info['rubric_version'])
            fields["findings"]=arr("SELECT id,rule,severity,evidence,status FROM op_findings WHERE attempt_id=?",aid)
            if s=="adjudication":
                fields["expert_decisions"]=arr("SELECT decision,evidence,reason,rubric_revision,created_at FROM op_adjudications WHERE dispute_id=? ORDER BY id",rid)
                fields["anonymous_votes"]=arr("SELECT decision,rationale,evidence FROM reviews WHERE attempt_id=? ORDER BY id",aid)
            elif s=="review":
                own=blind_assignments.current(c,u,aid)
                if own:
                    fields["your_assignment"]=dict(own)
                visible=[a for a in visible if a["id"]!=("reserve" if own else "unreserve")]
                fields["my_annotations"]=arr("SELECT kind,reference,value_json,confidence FROM op_annotations WHERE attempt_id=? AND user_id=?",aid,u["id"])
    elif s=="requirements":
        fields.update(record(c,"op_changes",rid,p))
        for key in ("signed_by",):
            if u["role"]=="client":fields.pop(key,None)
        briefs=arr("SELECT revision,status,content FROM op_briefs WHERE project_id=? ORDER BY revision",p)
        for brief in briefs:brief["content"]=json.loads(brief["content"])
        fields["brief_versions"]=briefs
        fields["thread"]=arr("SELECT body,created_at FROM op_notes WHERE project_id=? AND resource='requirements' AND resource_id=? ORDER BY id",p,rid)
    elif s=="workforce" and u["role"] not in ("contributor","reviewer"):
        member=c.execute("SELECT worker_id FROM op_enrollment_workers WHERE enrollment_id=?",(rid,)).fetchone()
        if member:fields["onboarded_worker_id"]=member["worker_id"]
    elif s=="projects":
        item=record(c,"op_milestones",rid,p)
        fields.update({k:item[k] for k in ("criterion","raci","dependency_id")})
        dep=record(c,"op_milestones",item["dependency_id"],p) if item["dependency_id"] else None
        fields["risk"]="Blocked by prerequisite" if dep and dep["status"]!="complete" else "Overdue" if item["due_at"]<clock(c) and item["status"]!="complete" else "On schedule"
    elif s=="incidents":
        fields.update(record(c,"op_incidents",rid,p))
        fields["actions"]=arr("SELECT title,owner_id,status,due_at FROM op_actions WHERE incident_id=? ORDER BY id",rid)
        fields["affected_task_examples"]=arr("SELECT id,title,status,domain_id,guideline_version FROM work_items WHERE project_id=? AND cohort=? ORDER BY id DESC LIMIT 10",p,fields['batch'])
    elif s in ("datasets","client"):
        if s=="datasets":
            fields["release_gates"]=release_gates(c,p,rid)
            from .audit_statistics import release_domain_report
            fields["domain_audit_estimate"]=release_domain_report(c,rid)
            series=record(c,"op_releases",rid,p)
            if series["parent_id"]:
                parent={r["task_id"]:r["attempt_id"] for r in c.execute("SELECT task_id,attempt_id FROM op_items WHERE release_id=?",(series["parent_id"],))}
                current={r["task_id"]:r["attempt_id"] for r in c.execute("SELECT task_id,attempt_id FROM op_items WHERE release_id=?",(rid,))}
                fields["changes_from_parent"]={"parent_release":series["parent_id"],"added":sorted(current.keys()-parent.keys()),"removed":sorted(parent.keys()-current.keys()),"corrected":[{"task_id":k,"previous_attempt":parent[k],"new_attempt":current[k]} for k in sorted(current.keys() & parent.keys()) if current[k]!=parent[k]]}
            fields["sample"]=arr("SELECT task_id,attempt_id,correct,audited_at,record_json FROM op_items WHERE release_id=? AND selected=1 ORDER BY task_id LIMIT 500",rid)
            fields["language_samples"]=arr("SELECT s.id,s.transcript,s.status,v.id speaker_id,v.alias,v.language,v.consent_status,v.split FROM op_samples s JOIN op_speakers v ON v.id=s.speaker_id WHERE s.project_id=? AND v.consent_status='active' ORDER BY s.id LIMIT 50",p)
            fields["collection_languages"]=["Synthetic English","Ehugbo (empty collection for future contributors)"]
        else:
            fields["items"]=arr("SELECT task_id,domain_id,client_decision,feedback FROM op_items WHERE release_id=? ORDER BY task_id LIMIT 500",rid)
        fields["remediation"]=arr("SELECT reason,created_at FROM op_withdrawals WHERE release_id=?",rid)
        from .language_consent import ineligible_release_samples
        if fields["status"]=="published" and not fields["remediation"] and not ineligible_release_samples(c,p,rid):download=f"/api/package/{rid}?project_id={p}"
    elif s=="audit":
        fields.update(record(c,"op_events",rid,p))
    elif s=="benchmark":
        run=c.execute("SELECT result FROM research_runs WHERE id=? AND project_id=?",(rid,p)).fetchone()
        if run:fields['replay']=json.loads(run[0])
    if s in ("tasks","projects","incidents") and u["role"]!="client":
        fields["comments"]=arr("SELECT body,created_at FROM op_notes WHERE project_id=? AND resource=? AND resource_id=? ORDER BY id",p,s,rid)
    history=arr("SELECT action,role,event_at,reason FROM op_events WHERE project_id=? AND resource=? AND resource_id=? ORDER BY id DESC LIMIT 50",p,s,rid)
    if u["role"] in ("client","reviewer","contributor") or (s=="review" and u["role"] in ("qa","expert")):
        history=[] # Scoped customer fields, own drafts and blind review projections provide their permitted history.
    governed=c.execute("SELECT 1 FROM sqlite_master WHERE name='rubric_dimensions'").fetchone()
    if governed and s in ('review','adjudication') and fields.get('attempt'):
        fields['rubric_dimensions']=arr("SELECT d.dimension,d.weight,a.score,a.anchor FROM rubric_dimensions d JOIN rubric_anchors a ON a.dimension_id=d.id WHERE d.project_id=? AND d.revision=? ORDER BY d.id,a.score",p,fields['attempt']['rubric_version'])
    if governed and s=='audit':
        fields['actor_organization']=c.execute("SELECT o.name FROM event_organizations e JOIN organizations o ON o.id=e.organization_id WHERE e.event_id=?",(rid,)).fetchone()
        fields['actor_organization']=fields['actor_organization'][0] if fields['actor_organization'] else None
    return dict(title=str(fields.get("title") or fields.get("name") or fields.get("rule") or TITLES[s]),fields=fields,version=fields.get("version",1),history=history,actions=visible,download=download)

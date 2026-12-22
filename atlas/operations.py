"""Session-scoped operations API independent of HTTP transport."""
import sqlite3
from .op_common import *
from .op_catalog import ACCESS,CAT,TITLES
from .op_seed import init_ops,provision_demo,seed_ops
from .op_views import list_view,detail_view
from .metrics import dashboard
from . import workflows as wf
from . import project_flows as pf
from . import releases as rel

def _login(c,b):
    login=txt(b,"login" if b.get("login") else "role",1,40).lower()
    if login=="administrator":login="admin"
    pw=txt(b,"password",1,1024)
    account=c.execute("SELECT a.*,u.name,u.role,u.client_id FROM op_accounts a JOIN users u ON u.id=a.user_id WHERE a.login=?",(login,)).fetchone()
    c.execute("DELETE FROM op_login_fail WHERE first_at<=?",(shift(utc(),minutes=-5),))
    throttled=c.execute("SELECT count,first_at FROM op_login_fail WHERE key=?",(login,)).fetchone()
    if throttled and shift(throttled["first_at"],minutes=5)>utc():
        need(throttled["count"]<12,"Sign-in limit reached. Retry after five minutes.",429)
    elif throttled:
        c.execute("DELETE FROM op_login_fail WHERE key=?",(login,))
    if not account or not verify_password(pw,account["password_hash"]):
        c.execute("INSERT INTO op_login_fail VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET count=count+1",(login,utc()))
        c.commit()
        raise ApiError(401,"Invalid sign-in.")
    token=secrets.token_urlsafe(36)
    c.execute("DELETE FROM op_login_fail WHERE key=?",(login,))
    c.execute("DELETE FROM op_sessions WHERE expires<=?",(utc(),))
    c.execute("INSERT INTO op_sessions VALUES(?,?,?)",(digest(token),account["user_id"],shift(utc(),hours=8)))
    c.commit()
    return dict(token=token,user=identity(c,token))

def _mutation(c,u,p,s,key,b):
    allowed=next((a for a in CAT.get(s,[]) if a["id"]==key),None)
    need(allowed is not None,"Unknown action.",404)
    role(u,*allowed["roles"])
    if key=="comment":
        rid=integer(b,"record_id")
        detail_view(c,u,p,s,rid)
        msg=txt(b,"comment")
        ins(c,"op_notes",project_id=p,resource=s,resource_id=rid,author_id=u["id"],body=msg,created_at=clock(c))
        event(c,p,u,"comment",s,rid,msg)
        return dict(message="Comment saved.",id=rid)
    if s=="tasks":return wf.task_action(c,u,p,b,key)
    if s=="review":return wf.review_action(c,u,p,b,key)
    if s=="adjudication":return wf.dispute_action(c,u,p,b,key)
    if s=="requirements":return pf.change(c,u,p,b,key)
    if s=="projects":return pf.project_flow(c,u,p,b,key)
    if s=="workforce":
        if key in ("assess","answer-assessment","qualification","appeal-restriction","schedule"):
            from .qualifications import workforce_extra
            return workforce_extra(c,u,p,b,key)
        return pf.workforce(c,u,p,b,key)
    if s=="incidents":return pf.incident(c,u,p,b,key)
    if s=="client":return rel.feedback(c,u,p,b)
    if s=="datasets":
        if key in ("freeze","audit","publish"):
            return {"freeze":rel.freeze,"audit":rel.audit_item,"publish":rel.publish}[key](c,u,p,b)
        if key=="rollback":
            rid=integer(b,"record_id")
            r=record(c,"op_releases",rid,p)
            need(r["status"]=="published","Only a published version may be withdrawn.",409)
            c.execute("UPDATE op_releases SET status='withdrawn' WHERE id=?",(rid,))
            event(c,p,u,key,s,rid,txt(b,"reason"))
            return dict(message="Release withdrawn. Immutable package retained for traceability.",id=rid)
        from .language_collection import collect
        return collect(c,u,p,b,key)
    if s=="quality":
        rid=integer(b,"record_id")
        row=record(c,"op_findings",rid,p)
        version(row,b)
        state=choice(b,"disposition",["resolved","false positive","appealed"])
        c.execute("UPDATE op_findings SET status=?,resolved_by=?,version=version+1 WHERE id=?",(state,u["id"],rid))
        event(c,p,u,key,s,rid,txt(b,"reason"),before={"status":row["status"]},after={"status":state})
        return dict(message="Finding disposition recorded.",id=rid)
    if s=="audit":
        when=shift(clock(c),hours=integer(b,"hours",1,24*90))
        c.execute("UPDATE world_meta SET value=? WHERE key='demo_clock'",(when,))
        event(c,p,u,key,s,None,txt(b,"reason"),after={"demo_clock":when})
        return dict(message="Demo clock advanced.",demo_clock=when)
    raise ApiError(404,"No matching operation.")

def dispatch(c,method,path,params=None,body=None,session=None):
    params=params or {}
    b=body or {}
    path=path.rstrip("/")
    if path.startswith("/api/"):path=path[4:]
    if method=="POST" and path=="/login":return _login(c,b)
    u=identity(c,session)
    permitted=ACCESS[u["role"]]
    if path=="/me" and method=="GET":return dict(user=u,modules=[{"id":k,"slug":k,"label":TITLES[k]} for k in permitted],clock=clock(c))
    if path=="/logout" and method=="POST":
        c.execute("DELETE FROM op_sessions WHERE digest=?",(digest(session),))
        c.commit()
        return {"message":"Signed out."}
    if path=="/projects" and method=="GET":
        return {"rows":[dict(r) for r in c.execute("SELECT p.id,p.name,p.client_id,p.domain_id FROM projects p JOIN op_members m ON m.project_id=p.id WHERE m.user_id=? AND (?!='client' OR p.client_id=?) ORDER BY p.id",(u["id"],u["role"],u["client_id"]))]}
    p=project(c,u,b.get("project_id",params.get("project_id",1)))
    if path=="/dashboard" and method=="GET":
        need("dashboard" in permitted,"Dashboard unavailable for your role.",403)
        return dashboard(c,p,params)
    if path=="/dashboard-evidence" and method=="GET":
        from .dashboard_evidence import evidence
        need("dashboard" in permitted,"Dashboard unavailable for your role.",403)
        return evidence(c,p,params,permitted)
    segments=path.strip("/").split("/")
    if segments==["language"] and method=="GET":
        from .language_collection import overview
        return overview(c,u,p)
    if segments[0]=="audio" and len(segments)==2 and method=="GET":
        from .language_collection import audio
        return audio(c,p,u,integer({"id":segments[1]},"id"))
    if segments[0]=="package" and len(segments)==2 and method=="GET":
        from .downloads import open_release, registry_enabled, release_meta
        rid=integer({"id":segments[1]},"id")
        meta=release_meta(c,u,p,rid)
        if registry_enabled():
            db_path=next(row[2] for row in c.execute("PRAGMA database_list") if row[1]=="main")
            need(db_path,"The release registry requires a named database.",503)
            meta,chunks=open_release(db_path,session,p,rid)
            data=b"".join(chunks)
        else:
            data=c.execute("SELECT package FROM op_releases WHERE id=?",(rid,)).fetchone()[0]
        return Binary(data,"application/zip",f"atlas-release-{rid}-v{meta['version']}.zip")
    if segments[0]=="attachments" and len(segments)==2 and method=="GET":
        role(u,"lead","admin","operations","qa","expert","reviewer","contributor")
        a=record(c,"op_attachments",integer({"id":segments[1]},"id"),p)
        w=record(c,"work_items",a["task_id"],p)
        if u['role']=="contributor":need(w['owner_id']==u['id'],"Attachment unavailable.",404)
        return Binary(a["content"],a["mime"],a["name"])
    need(len(segments)>=2 and segments[0]=="modules","Unknown operation.",404)
    s=segments[1]
    need(s in TITLES,"Unknown module.",404)
    need(s in permitted,"Module unavailable for your role.",403)
    if method=="GET" and len(segments)==2:return list_view(c,u,p,s,params)
    if method=="GET" and len(segments)==3:return detail_view(c,u,p,s,integer({"id":segments[2]},"id"))
    need(method=="POST" and len(segments)==4 and segments[2]=="actions","Unsupported operation.",405)
    key=segments[3]
    req=b.get("request_id")
    if req is not None:need(isinstance(req,str) and 1<=len(req)<=160,"Invalid idempotency key.")
    try:
        if not c.in_transaction:c.execute("BEGIN IMMEDIATE")
        sig=digest(js([p,path,b]))
        if req:
            prior=c.execute("SELECT signature,response FROM op_requests WHERE user_id=? AND request_key=?",(u["id"],req)).fetchone()
            if prior:
                need(prior["signature"]==sig,"This request key was used with different input.",409)
                c.commit()
                return json.loads(prior["response"])
        # Snapshot only after role and project authorization. Extra actions may use IDs of subsidiary resources.
        approved=next((form for form in CAT.get(s,[]) if form["id"]==key),None)
        need(approved is not None,"Unknown action.",404)
        role(u,*approved["roles"])
        handle=audit_context(c,s,b.get("record_id"),key)
        try:result=_mutation(c,u,p,s,key,b)
        finally:end_context(handle)
        if req:c.execute("INSERT INTO op_requests VALUES(?,?,?,?)",(u["id"],req,sig,js(result)))
        c.commit()
        return result
    except sqlite3.IntegrityError as exc:
        c.rollback()
        raise ApiError(409,"The request conflicts with a stored record or database constraint.") from exc
    except Exception:
        c.rollback()
        raise

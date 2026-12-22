"""Shared validation, session identity and transaction evidence for local operations."""
import base64
import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone

class ApiError(Exception):
    def __init__(self,status,message):
        super().__init__(message)
        self.status=status
        self.message=message

@dataclass
class Binary:
    data: bytes
    mime: str
    filename: str

def utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
def clock(c):
    r=c.execute("SELECT value FROM world_meta WHERE key='demo_clock'").fetchone()
    return r[0] if r else "2026-12-01T00:00:00Z"
def shift(s,**kwargs):
    d=datetime.fromisoformat(s.replace("Z","+00:00"))
    if d.tzinfo is None:
        d=d.replace(tzinfo=timezone.utc)
    return (d+timedelta(**kwargs)).isoformat(timespec="seconds").replace("+00:00","Z")
def js(v):
    return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False)
def need(ok,msg,status=422):
    if not ok:
        raise ApiError(status,msg)
def txt(body,key,minimum=1,maximum=10000):
    s=body.get(key,"")
    need(isinstance(s,str) and minimum<=len(s.strip())<=maximum,f"Provide {key.replace('_',' ')} ({minimum}–{maximum} characters).")
    return s.strip()
def integer(body,key,lo=1,hi=2**53):
    try:
        original=body.get(key)
        if isinstance(original,bool) or isinstance(original,float) and not original.is_integer():
            raise ValueError
        v=int(original)
    except (ValueError,TypeError,OverflowError):
        raise ApiError(422,f"Enter a whole number for {key}.")
    need(lo<=v<=hi,f"{key} must be between {lo} and {hi}.")
    return v
def date_value(b,key):
    val=txt(b,key)
    try:
        d=datetime.fromisoformat(val.replace("Z","+00:00"))
        if d.tzinfo is None:
            d=d.replace(tzinfo=timezone.utc)
        return d.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
    except ValueError:
        raise ApiError(422,"Use an ISO calendar date or timestamp.")
def choice(b,key,allowed):
    val=txt(b,key)
    need(val in allowed,f"Choose a valid {key}.")
    return val
def role(user,*roles):
    need(user["role"] in roles,"This action requires an authorized role.",403)
def record(c,table,rid,project_id):
    row=c.execute(f"SELECT * FROM {table} WHERE id=? AND project_id=?",(rid,project_id)).fetchone()
    need(row is not None,"Record unavailable in this project.",404)
    return dict(row)
def version(row,b):
    need(integer(b,"version")==row["version"],"A newer version exists. Reload before saving.",409)
_action_context=ContextVar("atlas_action",default=None)
_RESOURCE={
    "tasks":("work_items","status,owner_id,version,guideline_version,rubric_version,due_at"),
    "review":("attempts","status,task_id,attempt_no"),
    "quality":("op_findings","status,severity,version,resolved_by"),
    "adjudication":("op_disputes","status,decision,expert_id,version"),
    "requirements":("op_changes","status,version,cost_cents,days,signed_by"),
    "projects":("op_milestones","status,version,owner_id,due_at,dependency_id"),
    "workforce":("op_enrollments","stage,version,owner_id"),
    "incidents":("op_incidents","status,version,batch,owner_id,due_at,next_update"),
    "datasets":("op_releases","name,version,status,sample_size,sha256"),
    "client":("op_releases","version,status,sha256")
}
def summary_state(c,resource,rid):
    if not isinstance(rid,(int,str)) or not str(rid).isdigit() or len(str(rid))>18 or resource not in _RESOURCE:return {}
    table,fields=_RESOURCE[resource]
    r=c.execute(f"SELECT {fields} FROM {table} WHERE id=?",(rid,)).fetchone()
    return dict(r) if r else {}
def audit_context(c,resource,rid,action):
    return _action_context.set((resource,str(rid),action,summary_state(c,resource,rid)))
def end_context(handle):
    _action_context.reset(handle)
def event(c,p,u,action,resource,rid,reason,before=None,after=None):
    context=_action_context.get()
    if context and context[0]==resource and context[2]==action:
        if context[1]==str(rid):before={**context[3],**(before or {})}
        if context[1]==str(rid) or (context[1]=="None" and action in ("create","declare","intake","request","freeze")):
            after={**summary_state(c,resource,rid),**(after or {})}
    c.execute("INSERT INTO op_events(project_id,actor_id,role,action,resource,resource_id,reason,before_json,after_json,event_at,system_at,correlation_id) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
              (p,u.get("id"),u["role"],action,resource,rid,str(reason)[:2000],js(before or {}),js(after or {}),clock(c),utc(),secrets.token_hex(12)))
def ins(c,table,**values):
    names=','.join(values)
    holes=','.join('?' for _ in values)
    return c.execute(f"INSERT INTO {table}({names}) VALUES({holes})",list(values.values())).lastrowid
def hash_password(pw):
    salt=secrets.token_bytes(16)
    digest=hashlib.pbkdf2_hmac("sha256",pw.encode(),salt,600000)
    return f"pbkdf2_sha256$600000${salt.hex()}${digest.hex()}"
def verify_password(pw,encoded):
    try:
        name,rounds,salt,digest=encoded.split("$")
        return name=="pbkdf2_sha256" and hmac.compare_digest(bytes.fromhex(digest),hashlib.pbkdf2_hmac("sha256",pw.encode(),bytes.fromhex(salt),int(rounds)))
    except (ValueError,TypeError):
        return False
def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()
def identity(c,token):
    if not isinstance(token,str) or len(token)>256:
        raise ApiError(401,"Sign in to Atlas.")
    r=c.execute("SELECT u.id,u.name,u.role,u.client_id,a.login FROM op_sessions s JOIN users u ON u.id=s.user_id JOIN op_accounts a ON a.user_id=u.id WHERE s.digest=? AND s.expires>?",(digest(token),utc())).fetchone()
    need(r is not None,"Session expired. Sign in again.",401)
    user = dict(r)
    # The portfolio account has a display name; the simulated worker keeps its recorded name.
    if user["login"] == "lead" and user["role"] == "lead" and user["name"] == "Ari Lake 001":
        user["name"] = "Emmanuel Ibe"
    return user
def project(c,u,p):
    try:
        p=int(p)
    except (ValueError,TypeError):
        raise ApiError(422,"Select a project.")
    r=c.execute("SELECT p.* FROM projects p JOIN op_members m ON m.project_id=p.id WHERE p.id=? AND m.user_id=? AND (?!='client' OR p.client_id=?)",(p,u["id"],u["role"],u["client_id"])).fetchone()
    need(r is not None,"Project unavailable.",404)
    return p
def first(c,role):
    row=c.execute("SELECT id FROM users WHERE role=? ORDER BY id LIMIT 1",(role,)).fetchone()
    return row[0] if row else None
def assigned_user(c,p,uid,roles=None):
    row=c.execute("SELECT u.* FROM users u LEFT JOIN op_members m ON m.user_id=u.id AND m.project_id=? WHERE u.id=? AND (m.user_id IS NOT NULL OR EXISTS(SELECT 1 FROM work_items w WHERE w.project_id=? AND w.owner_id=u.id))",(p,uid,p)).fetchone()
    need(row and (not roles or row['role'] in roles),"Select an eligible project member.")
    return row

"""Contract validation against the versioned schema and sealed tool policy."""
import json
from .op_common import need

TOOLS=("spreadsheet","sql","document","browser","annotation","python")
# Historical fixture values name operations of the signed annotation tool family.
FAMILIES={"chart":"annotation","image":"annotation","audio":"annotation","screen":"annotation"}

def policy(c,p):
    brief=c.execute("SELECT revision,content FROM op_briefs WHERE project_id=? AND status='approved' ORDER BY revision DESC LIMIT 1",(p,)).fetchone()
    need(brief,"An approved project contract is required.",409)
    contract=json.loads(brief["content"])
    allowed=contract.get("tools",list(TOOLS))
    need(isinstance(allowed,list) and all(isinstance(t,str) for t in allowed),"Contract tool allowlist is invalid.",409)
    schemas={}
    for r in c.execute("SELECT revision,schema_json FROM op_versions WHERE project_id=? ORDER BY revision",(p,)):
        schemas[str(r["revision"])]=json.loads(r["schema_json"])
    return dict(approved_brief_revision=brief["revision"],allowed_tools=allowed,tool_family_map=FAMILIES,schemas=schemas)

def invalid_records(rows,contract):
    schema_errors=[];tool_errors=[]
    for row in rows:
        tid=row["task_id"]
        try:
            obj=json.loads(row["record_json"])
            rev=str(obj.get("schema_version",obj.get("guideline")))
            schema=contract['schemas'].get(rev)
            extra=json.loads(obj.get("contract_fields_json","{}"))
            structural=isinstance(extra,dict) and schema and all(obj.get(k) for k in ("task_id","attempt_id","domain_id","rubric","guideline","split"))
            if structural:
                vals={**extra,**obj}
                structural=all(isinstance(vals.get(key),str) and bool(vals[key].strip()) for key in schema.get("required",[]))
            if not structural:schema_errors.append(tid)
            tool=obj.get("tool")
            family=contract["tool_family_map"].get(tool,tool)
            if not tool or (tool not in contract["allowed_tools"] and family not in contract["allowed_tools"]):tool_errors.append(tid)
        except (ValueError,AttributeError,TypeError,KeyError):
            schema_errors.append(tid)
    return schema_errors,tool_errors

def source_identity(evidence,source_file=None):
    from .source_splits import REFERENCE
    match=REFERENCE.search((evidence or "").strip())
    if match:
        return "case:"+str(int(match.group(1)))
    value=(source_file or (evidence or "").split("#",1)[0].split("!",1)[0]).strip().casefold()
    return "asset:"+" ".join(value.split()) if value else None

def source_overlap(rows):
    splits={}
    by_source={}
    for row in rows:
        try:
            obj=json.loads(row["record_json"])
        except ValueError:
            continue
        identity=obj.get("source_identity") or source_identity(obj.get("evidence"))
        if identity:
            splits.setdefault(identity,set()).add(row["split"])
            by_source.setdefault(identity,[]).append(row["task_id"])
    return sorted(tid for key,v in splits.items() if len(v)>1 for tid in by_source[key])

def repair_splits(snapshots):
    from hashlib import sha256
    parents={}
    def root(k):
        parents.setdefault(k,k)
        while parents[k]!=k:
            parents[k]=parents[parents[k]];k=parents[k]
        return k
    for row,template in snapshots:
        if not row["source_identity"]:continue
        a=root("template/"+template);b=root("source/"+row["source_identity"])
        if a!=b:parents[max(a,b)]=min(a,b)
    for row,template in snapshots:
        canonical=root("template/"+template)
        slot=int(sha256(canonical.encode()).hexdigest()[:8],16)%10
        row["split"]="test" if slot==0 else "validation" if slot==1 else "train"

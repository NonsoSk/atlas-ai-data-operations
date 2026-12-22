"""Role-specific navigation and forms. The transaction handlers enforce the same permissions."""
from .workflows import MODES

TITLES=dict(dashboard="Operations overview",requirements="Client briefs",projects="Milestones & planning",workforce="Workforce operations",tasks="Task queue",review="Independent review",quality="Quality findings",adjudication="Expert adjudication",benchmark="Agent benchmarks",finance="Finance & planning",incidents="Risk & incidents",datasets="Dataset releases",client="Client portal",assistant="Operations assistant",audit="Audit trail")
ACCESS={
"admin":list(TITLES),"lead":list(TITLES),"executive":["dashboard","projects","incidents","finance","client","assistant"],
"operations":["dashboard","requirements","projects","workforce","tasks","review","quality","incidents","datasets","client","assistant","audit"],
"contributor":["tasks","workforce","adjudication","datasets"],"reviewer":["review","workforce","adjudication"],"expert":["adjudication","review","datasets","quality","benchmark","assistant"],
"qa":["quality","review","adjudication","incidents","datasets","benchmark","dashboard","assistant","audit"],
"finance":["finance","dashboard","projects","assistant","audit"],"client":["client","requirements","projects"]}

def f(key,label=None,type="text",options=None,required=True,**kwargs):
    return dict(key=key,label=label or key.replace("_"," ").capitalize(),type=type,required=required,**({"options":list(options)} if options else {}),**kwargs)
def n(k,**kw):return f(k,type="number",**kw)
def d(k,**kw):return f(k,type="date",**kw)
def sel(k,opts,**kw):return f(k,options=opts,**kw)
def a(key,label,roles,fields=(),where="list",**kw):
    return dict(id=key,label=label,roles=roles.split(),fields=list(fields),where=where,**kw)
LEAD="lead operations admin"
REASON=f("reason")
CAT={
"requirements":[a("request","Request a change","client "+LEAD,[f("title"),f("downstream","Downstream use")]),a("clarify","Add clarification","lead client operations",[f("clarification")],"detail"),a("estimate","Estimate alternatives","lead operations",[n("cost_cents"),n("days"),f("immediate","Immediate rollout impact"),f("phased","Phased rollout impact"),f("decision","Decision and rationale")],"detail"),a("sign","Sign proposal","client",[],"detail"),a("pilot","Launch training pilot","lead",[f("cohort"),f("schema_field"),f("guideline"),f("rubric")],"detail")],
"projects":[a("create","Add milestone",LEAD,[f("title"),n("owner_id"),d("due_at"),f("criterion"),n("dependency_id",required=False),f("raci",required=False)]),a("subscribe","Subscribe to alerts","lead operations admin executive finance client"),a("update","Update milestone",LEAD,[sel("status",["planned","active","blocked","complete"]),n("owner_id"),d("due_at"),REASON],"detail")],
"workforce":[a("intake","Register candidate",LEAD,[f("name"),n("domain_id"),f("language"),REASON]),a("allocate","Allocate qualified worker",LEAD,[n("task_id"),n("version"),f("language"),n("max_cost_cents",required=False)]),a("complete-training","Complete assigned training","contributor",[n("training_id"),REASON]),a("qualify","Record qualification",LEAD,[sel("stage",["trial","qualified","training","active","requalification","appeal","restricted"]),n("hourly_rate_cents",required=False),n("weekly_hours",required=False),f("evidence",required=False),REASON],"detail")],
"tasks":[a("create","Create task",LEAD,[f("title"),n("domain_id"),d("due_at"),sel("kind",MODES),f("cohort",required=False),n("required_reviews",required=False),n("owner_id",required=False)]),a("preview","Preview CSV",LEAD,[f("csv","CSV with title,domain_id,due_at",type="textarea")]),a("import","Import CSV",LEAD,[f("csv","Validated CSV",type="textarea")]),a("claim","Claim task","contributor",[],"detail"),a("assign","Assign worker",LEAD,[n("owner_id"),REASON],"detail"),a("draft","Save draft","contributor",[f("content")],"detail"),a("submit","Submit demonstration","contributor",[f("answer"),f("evidence",required=False),sel("tool",["spreadsheet","sql","document","browser","annotation","python"]),n("active_minutes")],"detail"),a("attach","Attach source",LEAD+" contributor",[f("filename"),f("base64","Base64 file content",type="textarea")],"detail"),a("migrate","Migrate task version","lead admin",[n("revision"),REASON],"detail")],
"review":[a("vote","Record blind review","reviewer expert qa",[sel("decision",["accept","return","abstain"]),f("evidence"),REASON],"detail"),a("annotate","Add annotation","reviewer expert qa",[sel("kind",MODES),f("reference","Source reference or coordinates"),f("value"),f("confidence","Confidence (0–100)",type="number")],"detail")],
"quality":[a("resolve","Record disposition","lead qa expert",[sel("disposition",["resolved","false positive","appealed"]),REASON],"detail")],
"adjudication":[a("decide","Adjudicate","expert",[sel("decision",["accept","return"]),f("evidence"),REASON],"detail"),a("appeal","Appeal decision","contributor reviewer lead operations",[REASON],"detail")],
"finance":[],"benchmark":[],"assistant":[],
"incidents":[a("declare","Declare incident","lead qa operations admin",[f("title"),f("batch","Affected cohort"),n("owner_id"),d("due_at"),d("next_update"),REASON]),a("hold","Hold affected cohort","lead qa operations admin",[d("next_update"),REASON],"detail"),a("remediate","Assign remediation","lead qa operations admin",[f("title"),n("owner_id"),d("due_at"),d("next_update"),REASON],"detail"),a("verify","Verify recovery","lead qa operations admin",[f("evidence"),d("next_update"),REASON],"detail"),a("reopen","Reopen incident","lead qa operations admin",[d("next_update"),REASON],"detail")],
"datasets":[a("freeze","Freeze release","lead qa admin",[f("name"),f("task_ids","Task IDs (comma-separated)"),sel("scope",["pilot","contract"]),sel("split_policy",["template","source-and-template"],required=False),n("parent_id",required=False),f("sample_ids","Language sample IDs",required=False),REASON]),a("speaker","Register synthetic speaker","lead operations qa expert admin contributor",[f("alias"),f("language"),f("dialect"),f("purpose"),n("consent_version"),sel("collection_kind",["synthetic fixture","participant collection"],required=False),sel("client_release_consent",["no","yes"],label="Client delivery and transferable project archives for this purpose",required=False)]),a("sample","Collect language sample","lead operations qa expert admin contributor",[n("speaker_id"),f("transcript"),f("translation"),f("intent"),f("source")]),a("verify-sample","Verify synthetic sample","expert qa",[n("sample_id"),REASON]),a("withdraw","Withdraw consent","lead operations admin contributor",[n("speaker_id"),f("reason",required=False)]),a("audit","Record sample audit","qa expert",[n("task_id"),sel("outcome",["correct","incorrect"]),REASON],"detail"),a("publish","Publish eligible release","lead admin",[REASON],"detail"),a("rollback","Withdraw release","lead admin",[REASON],"detail")],
"client":[a("feedback","Decide on release item","client",[n("task_id"),sel("decision",["accepted","rejected"]),REASON],"detail")],
"audit":[a("advance","Advance demo clock","admin",[n("hours"),REASON])]
}
CAT["projects"].extend([
    a("share","Approve for client","lead admin",[REASON],"detail"),
    a("read-alert","Mark alert read","lead operations admin executive finance client",[n("notification_id")])
])
CAT["review"].extend([a("reserve","Reserve blind review","reviewer expert qa",[],"detail"),
                      a("unreserve","Release reservation","reviewer expert qa",[],"detail")])
CAT["review"].append(a("escalate","Escalate to expert","reviewer expert qa",[f("evidence"),REASON],"detail"))
CAT["datasets"].extend([
    a("segment","Annotate recording","lead operations qa expert admin contributor",[n("sample_id"),n("start_ms"),n("end_ms"),f("transcript"),f("translation")]),
    a("adjudicate-sample","Adjudicate language sample","expert",[n("sample_id"),sel("decision",["verify","return"]),f("evidence")])
])
CAT["workforce"].extend([
    a("assess","Assign blind assessment",LEAD,[n("worker_id"),n("domain_id"),REASON]),
    a("answer-assessment","Submit assigned assessment","contributor reviewer",[n("assessment_id"),n("value"),f("evidence")]),
    a("qualification","Review qualification",LEAD,[n("worker_id"),n("domain_id"),sel("qualification",["qualified","training","restricted"]),f("evidence",required=False),n("version",required=False),REASON]),
    a("appeal-restriction","Appeal restriction","contributor reviewer",[n("domain_id"),n("version"),REASON]),
    a("schedule","Set availability",LEAD,[n("worker_id"),d("start_at"),d("end_at"),n("hours"),REASON]),
])
for workspace,roles in (("tasks",LEAD+" contributor"),("projects",LEAD+" executive finance"),("incidents",LEAD+" qa"),("requirements",LEAD+" client")):
    CAT[workspace].append(a("comment","Add comment",roles,[f("comment",type="textarea")],"detail"))

def actions(slug,role,where,r=None):
    out=[]
    for x in CAT.get(slug,[]):
        if role not in x['roles'] or where!=x["where"]:
            continue
        if r:
            status=r.get("status")
            allowed={"claim":("open","rework","claimed"),"submit":("claimed","rework"),"assign":("open","claimed","rework"),"draft":("claimed","rework"),"migrate":("open","rework"),"vote":("submitted",),"escalate":("submitted",),"annotate":("submitted",),"decide":("open","appealed"),"appeal":("adjudicated",),"sign":("proposed",),"pilot":("approved",),"estimate":("clarifying",),"clarify":("requested","clarifying"),"audit":("frozen",),"publish":("frozen",),"rollback":("published",),"resolve":("open","appealed"),"hold":("investigating","remediating"),"reopen":("verified","closed"),"verify":("investigating","held","remediating")}
            if x['id'] in allowed and status not in allowed[x['id']]:
                continue
        out.append({k:v for k,v in x.items() if k not in ("where","roles")})
    return out

CAT["datasets"].append(a("linguistic-qualification","Record verifier qualification","lead admin",[n("verifier_id"),f("language"),f("dialect"),sel("decision",["recognize","revoke"]),f("evidence","Qualification evidence reference")]))

"""Offline research entry points for the CLI, durable worker and scoped web API."""
import json
from dataclasses import asdict
from .common import LABEL,current_utc,init_research,save
from .planning import DEFAULTS,Plan,simulate,run_simulations
from .benchmark import LEGACY_VERSION,case,execute,run_benchmark
from .quality import run_training,relational_signals,route_risk,scan_project
from .agreement import project_agreement
from .assistant import QUESTIONS,ask

INTERNAL={"admin","lead","operations","qa","expert","finance","executive"}


def seed_research(conn):
    init_research(conn)
    for name,p in DEFAULTS.items():
        scope=None if name.startswith("Standalone") else 1
        found=conn.execute("SELECT 1 FROM research_runs WHERE kind='simulation' AND project_id IS ? AND name=?",(scope,name)).fetchone()
        if not found:
            save(conn,scope,"simulation",name,asdict(p),simulate(p),"Reference planning assumptions")
    conn.commit()


def _rows(conn,kind,p):
    rows=conn.execute("""SELECT id,name,rationale,parameters,result,created_at FROM research_runs
        WHERE kind=? AND project_id IS ? ORDER BY id DESC LIMIT 12""",(kind,p))
    return [{**dict(r),"parameters":json.loads(r["parameters"]),"result":json.loads(r["result"])} for r in rows]


def research_request(conn, role, project_id, action, payload, actor_id=None):
    if role not in INTERNAL:
        raise PermissionError("Internal research permission required")
    if not conn.execute("SELECT 1 FROM projects WHERE id=?",(project_id,)).fetchone():
        raise PermissionError("Project is outside the research scope")
    init_research(conn)
    if action=="overview":
        counts=conn.execute("""SELECT count(*),sum(rt.passed<>json_extract(r.result,'$.success')) FROM research_ratings rt
            JOIN research_runs r ON r.id=rt.run_id WHERE r.project_id=?""",(project_id,)).fetchone()
        return {"label":LABEL,"mode":"offline","scenarios":_rows(conn,"simulation",project_id),
            "benchmarks":_rows(conn,"benchmark",None),"models":_rows(conn,"training",None) if role in ("admin","qa","lead") else [],
            "standalone":_rows(conn,"simulation",None) if role in ("admin","finance","lead","executive") else [],
            "parameters":asdict(Plan()),"questions":list(QUESTIONS),
            "human_comparison":{"ratings":counts[0],"disagreements":counts[1],"disagreement_rate":counts[1]/counts[0] if counts[0] else None}}
    request_key=payload.get("request_key")
    if request_key is not None and action in ("simulate","benchmark_case","risk_bands","disposition","rate_trace","scan"):
        if not actor_id or not isinstance(request_key,str) or not 1<=len(request_key)<=128: raise ValueError("Invalid request key")
        signature=json.dumps([project_id,action,payload],sort_keys=True,separators=(",",":"))
        if not conn.in_transaction: conn.execute("BEGIN IMMEDIATE")
        prior=conn.execute("SELECT signature,response FROM research_requests WHERE user_id=? AND request_key=?",(actor_id,request_key)).fetchone()
        if prior:
            if signature!=prior["signature"]:raise ValueError("This key was used for a different research operation")
            conn.commit()
            return json.loads(prior["response"])
    else:
        request_key=None
    if action=="simulate":
        if role not in ("admin","finance","lead","operations"):
            raise PermissionError("Scenario planning requires finance, operations or lead permission")
        name=payload.get("name","")
        rationale=payload.get("rationale","")
        if not isinstance(name,str) or not 1<=len(name.strip())<=120 or not isinstance(rationale,str) or not 1<=len(rationale.strip())<=1000:
            raise ValueError("Enter a scenario name and rationale")
        p=Plan.from_dict(payload.get("parameters",{}))
        start=conn.execute("SELECT value FROM world_meta WHERE key='demo_clock'").fetchone()[0][:10]
        out=simulate(p,start=start)
        rid=save(conn,project_id,"simulation",name,asdict(p),out,rationale)
        result={"id":rid,"name":name,"result":out,"parameters":asdict(p)}
    elif action=="ask":
        result=ask(conn,project_id,payload.get("question",""))
    elif action=="benchmark_case":
        cid=payload.get("case_id",1)
        if not isinstance(cid,(str,int)) or isinstance(cid,bool): raise ValueError("Invalid case ID")
        c=case(int(cid))
        run,_=execute(c,payload.get("agent","careful"))
        run_id=save(conn,project_id,"trace",f'Case {cid}',{"agent":run["agent"],"contract":c},run)
        if actor_id is not None:
            conn.execute("INSERT INTO research_trace_authors VALUES (?,?)",(run_id,actor_id))
        result={"case":c,"run":run,"id":run_id}
    elif action in ("blind_trace","rate_trace"):
        if role not in ("expert","qa","lead") or actor_id is None:
            raise PermissionError("Authenticated independent evaluator required")
        sql="""SELECT r.id,r.result,r.parameters FROM research_runs r JOIN research_trace_authors u ON u.run_id=r.id
          WHERE r.kind='trace' AND r.project_id=? AND u.user_id<>? AND NOT EXISTS (
          SELECT 1 FROM research_ratings t WHERE t.run_id=r.id AND t.user_id=?)"""
        if action=="blind_trace":
            row=conn.execute(sql+" ORDER BY r.id LIMIT 1",(project_id,actor_id,actor_id)).fetchone()
            if row:
                r=json.loads(row["result"])
                version=r.get("suite_version",LEGACY_VERSION)
                c=json.loads(row["parameters"]).get("contract") or case(r["case_id"],version)
                result={"status":"awaiting independent rating","trace_id":row["id"],"prompt":c["prompt"],"criteria":c["human_criteria"],"suite_version":version,"workflow":c.get("workflow"),
                        "source_rows":c["rows"],"claim":r["claim"],"trace":r["trace"]}
            else: result={"status":"No unrated trace from another operator is available."}
        else:
            rid=payload.get("trace_id")
            row=conn.execute(sql+" AND r.id=?",(project_id,actor_id,actor_id,rid)).fetchone()
            rating=payload.get("rating");reason=payload.get("rationale","")
            if not row or rating not in ("pass","fail") or not isinstance(reason,str) or not 4<=len(reason)<=1000:
                raise ValueError("An eligible independent trace, rating and rationale are required")
            conn.execute("INSERT INTO research_ratings(run_id,user_id,passed,rationale,created_at) VALUES(?,?,?,?,?)",
                (rid,actor_id,int(rating=="pass"),reason,current_utc()))
            result={"id":rid,"status":"Independent rating recorded","agrees_with_automated_check":(rating=="pass")==json.loads(row["result"])["success"]}
    elif action=="replay":
        row=conn.execute("SELECT result FROM research_runs WHERE id=? AND project_id=? AND kind='trace'",(int(payload["id"]),project_id)).fetchone()
        if not row: raise ValueError("Replay unavailable")
        run=json.loads(row[0])
        run.setdefault("suite_version",LEGACY_VERSION)
        run.setdefault("scoring_version","legacy grader version unrecorded")
        result={"mode":"stored replay","run":run}
    elif action=="agreement":
        result=project_agreement(conn,project_id)
    elif action=="scan":
        if role not in ("admin","lead","qa"): raise PermissionError("Authorized QA scan operator required")
        result=scan_project(conn,project_id)
    elif action in ("quality","risk_bands","disposition"):
        if role not in ("admin","qa","lead","expert") and not (action=="quality" and role=="operations"):
            raise PermissionError("Quality authorization required")
        if action=="risk_bands":
            boundaries=payload.get("thresholds",[])
            route_risk(50,thresholds=boundaries)
            conn.execute("INSERT INTO research_bands VALUES (?,?) ON CONFLICT(project_id) DO UPDATE SET boundaries=excluded.boundaries",(project_id,json.dumps(boundaries)))
        if action=="disposition":
            attempt=conn.execute("SELECT attempt_id FROM research_risk WHERE project_id=? AND attempt_id=?",(project_id,payload.get("attempt_id"))).fetchone()
            decision=payload.get("decision")
            reason=payload.get("reason","")
            if not actor_id or not attempt or decision not in ("false positive","appeal","override","confirmed") or not isinstance(reason,str) or not 4<=len(reason)<=1000:
                raise ValueError("Supply an eligible attempt, disposition, actor and reason")
            conn.execute("INSERT INTO research_dispositions(attempt_id,user_id,decision,reason,created_at) VALUES(?,?,?,?,?)",(attempt[0],actor_id,decision,reason,current_utc()))
        bands=conn.execute("SELECT boundaries FROM research_bands WHERE project_id=?",(project_id,)).fetchone()
        bands=json.loads(bands[0]) if bands else [20,40,60,80]
        result=relational_signals(conn,project_id)
        result["thresholds"]=bands
        result["risk_queue"]=[{**dict(r),"route":route_risk(r["score"],r["hard_failure"],bands)} for r in conn.execute(
          """SELECT s.attempt_id,s.score,(s.hard_failure OR EXISTS(SELECT 1 FROM op_findings f
             WHERE f.project_id=s.project_id AND f.attempt_id=s.attempt_id AND f.severity='critical' AND f.status='open')) hard_failure,s.model,s.independent_sample,
           (SELECT decision FROM research_dispositions x WHERE x.attempt_id=s.attempt_id ORDER BY x.id DESC LIMIT 1) disposition
           FROM research_risk s WHERE s.project_id=? ORDER BY hard_failure DESC,s.score DESC,s.attempt_id LIMIT 50""",(project_id,))]
        result["independent_quality_sample_n"]=conn.execute("SELECT count(*) FROM research_risk WHERE project_id=? AND independent_sample=1",(project_id,)).fetchone()[0]
    else: raise ValueError("Unknown research action")
    if actor_id is not None:
        from atlas.op_common import event
        event(conn,project_id,{"id":actor_id,"role":role},"research."+action,"research",result.get("id",0),
            result.get("intent") or action)
    if request_key is not None:
        conn.execute("INSERT INTO research_requests VALUES (?,?,?,?,?)",(actor_id,project_id,request_key,signature,json.dumps(result,allow_nan=False)))
    conn.commit()
    return result

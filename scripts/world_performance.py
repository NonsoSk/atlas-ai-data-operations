"""Independent full-profile reconciliation and warm ten-session API measurements."""
import argparse
import asyncio
import json
import math
import platform
import sqlite3
import socket
import statistics
import sys
import tempfile
import time
from contextlib import ExitStack, closing
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from atlas.runtime import copy_db,credentials
from atlas.world import LABEL,connect
from atlas.schema_upgrade import upgrade
from atlas.jobs import init_jobs
from atlas.dataset_workbench import init_workbench, request as dataset_request
from atlas.finance_tools import init_finance
from atlas.planning import init_plans
from atlas.briefs import init_briefs
from atlas.snapshots import init_snapshots
from atlas.governance import init_governance
from atlas.research import seed_research


def check_metrics(db, scope, rows):
    """Build aggregates independently; first decision comes from a scalar lookup per task."""
    filters,values=["w.project_id=?"],[1]
    for k in ("domain","cohort","version","start"):
        if k in scope:
            column={"domain":"domain_id","cohort":"cohort","version":"guideline_version","start":"created_at"}[k]
            filters.append(f"w.{column}"+(">=" if k=="start" else "=")+"?")
            values.append(scope[k])
    pred=" AND ".join(filters)
    cte="WITH cohort_rows AS (SELECT w.id,w.status FROM work_items w WHERE "+pred+") "
    def q(sql):
        return db.execute(cte+sql,values).fetchone()[0]
    accepted=q("SELECT count(*) FROM cohort_rows WHERE status='accepted'")
    gross=q("SELECT count(*) FROM attempts WHERE task_id IN (SELECT id FROM cohort_rows)")
    first=q("""SELECT count(*) FROM cohort_rows t WHERE EXISTS(
      SELECT 1 FROM attempts a WHERE a.task_id=t.id AND a.attempt_no=1 AND a.status='accepted'
      AND EXISTS(SELECT 1 FROM reviews r WHERE r.attempt_id=a.id AND r.decision='accept')
      AND NOT EXISTS(SELECT 1 FROM reviews r WHERE r.attempt_id=a.id AND r.decision='return')
      AND NOT EXISTS(SELECT 1 FROM op_adjudications j WHERE j.attempt_id=a.id))""")
    decided=q("""SELECT count(*) FROM cohort_rows t WHERE EXISTS(
      SELECT 1 FROM attempts a JOIN reviews r ON a.id=r.attempt_id WHERE a.task_id=t.id AND r.decision IN ('accept','return')) OR EXISTS(SELECT 1 FROM op_adjudications j JOIN attempts a ON a.id=j.attempt_id WHERE a.task_id=t.id)""")
    rework=q("""SELECT count(*) FROM cohort_rows t WHERE EXISTS(
      SELECT 1 FROM attempts a JOIN reviews r ON a.id=r.attempt_id WHERE a.task_id=t.id AND a.status IN ('rework','rejected') AND r.decision='return') OR EXISTS(SELECT 1 FROM op_adjudications j JOIN attempts a ON a.id=j.attempt_id WHERE a.task_id=t.id AND j.decision='return')""")
    costs=q("SELECT coalesce(sum(amount_cents),0) FROM ledger WHERE kind='cost' AND task_id IN (SELECT id FROM cohort_rows)")
    rev=q("SELECT coalesce(sum(amount_cents),0) FROM ledger WHERE kind='revenue' AND task_id IN (SELECT id FROM cohort_rows)")
    timed="(SELECT value FROM world_meta WHERE key='demo_clock')"
    historical=db.execute(cte+f"""SELECT sum(d.client_decision='accepted'),count(d.client_decision)
        FROM world_deliveries d JOIN cohort_rows t ON t.id=d.task_id
        WHERE d.delivered_at<={timed} AND d.decided_at<={timed}""",values).fetchone()
    released=db.execute(cte+f"""SELECT sum(i.client_decision='accepted'),count(i.client_decision) FROM cohort_rows t
        JOIN op_items i ON i.task_id=t.id JOIN op_releases rel ON rel.id=i.release_id
        WHERE rel.published_at<={timed} AND i.client_decision IS NOT NULL AND NOT EXISTS(
          SELECT 1 FROM op_events e WHERE e.resource='client' AND e.resource_id=rel.id AND e.action=i.client_decision
          AND e.project_id=rel.project_id AND json_extract(e.after_json,'$.task_id')=t.id AND e.event_at>{timed})""",values).fetchone()
    client_counts=tuple((a or 0)+(b or 0) for a,b in zip(historical,released))
    registry={r["key"]:r for r in rows}
    expect={"throughput":(accepted,None),"gross_submissions":(gross,None),"first_pass_yield":(first,decided),"rework_rate":(rework,decided),
            "cost":(costs,100),"recognized_revenue":(rev,100),"margin":(rev-costs,rev),"client_acceptance":client_counts}
    return {key:{"numerator":n,"denominator":d,"api_numerator":registry[key]["numerator"],"api_denominator":registry[key]["denominator"],
                 "match":registry[key]["numerator"]==n and (d is None or registry[key]["denominator"]==d)} for key,(n,d) in expect.items()}


async def measure(app,db,logins,requests_per_route=100,base_url=None,suite="main"):
    import httpx
    clients=[]
    for i in range(10):
        transport=None if base_url else httpx.ASGITransport(app=app,client=("127.0.0.1",50000+i))
        clients.append(httpx.AsyncClient(transport=transport,base_url=base_url or "http://127.0.0.1",timeout=120,trust_env=False))
    try:
        # Establish ten distinct authenticated sessions and warm each route before timing.
        user_ids=set()
        for client,login in zip(clients,logins):
            response=await client.post("/api/demo-login",json={"login":login})
            response.raise_for_status()
            user_ids.add(response.json()["user"]["id"])
        if len(user_ids)!=10:raise ValueError("Benchmark requires ten distinct authenticated worker identities")
        slices={}
        for label,params in (("all",{}),("domain",{"domain":"2"}),("cohort",{"cohort":"Juniper"}),("version_and_period",{"version":"2","start":"2026-11-01"})):
            res=await clients[0].get("/api/dashboard",params={"project_id":1,**params})
            res.raise_for_status()
            slices[label]=check_metrics(db,params,res.json()["metrics"])
        measurements={}
        routes=(("paginated_list","/api/modules/tasks?project_id=1&page=1",500),("dashboard","/api/dashboard?project_id=1",2000))
        if suite=="lists":
            from atlas.op_catalog import TITLES
            routes=[(k,f"/api/modules/{k}?project_id=1&page=1",500) for k in TITLES if k!="dashboard"]
        for name,path,target in routes:
            warm=await clients[0].get(path)
            warm.raise_for_status()
            async def run(client,count):
                timings=[]
                errors=[]
                for i in range(count):
                    start=time.perf_counter()
                    try:
                        res=await client.get(path)
                        res.raise_for_status()
                        res.json()
                    except (ValueError,httpx.HTTPError) as e:
                        errors.append(str(e))
                    timings.append((time.perf_counter()-start)*1000)
                return timings,errors
            started=time.perf_counter()
            results=await asyncio.gather(*[run(client,requests_per_route//10+int(i<requests_per_route%10)) for i,client in enumerate(clients)])
            times=sorted(v for ts,_ in results for v in ts)
            errors=[v for _,es in results for v in es]
            p95=times[math.ceil(.95*len(times))-1]
            measurements[name]=dict(path=path,sessions=10,distinct_authenticated_workers=len(user_ids),available_rows=warm.json().get("total"),page_rows=len(warm.json().get("rows",[])) if "rows" in warm.json() else None,requests=len(times),errors=len(errors),error_examples=errors[:2],
                      p50_ms=round(statistics.median(times),2),p95_ms=round(p95,2),max_ms=round(times[-1],2),
                      target_p95_ms=target,target_met=p95<target and not errors,wall_seconds=round(time.perf_counter()-started,3))
            print(name,measurements[name],flush=True)
        return slices,measurements
    finally:
        await asyncio.gather(*(client.aclose() for client in clients))

async def transport_run(app,db,logins,count,transport,suite):
    if transport=="asgi":
        return await measure(app,db,logins,count,suite=suite)
    import uvicorn
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(app,host="127.0.0.1",port=port,log_level="error",access_log=False))
        running=asyncio.create_task(server.serve(sockets=[sock]))
        try:
            while not server.started:
                if running.done():
                    await running
                    raise RuntimeError("The loopback benchmark server stopped before readiness.")
                await asyncio.sleep(.05)
            return await measure(app,db,logins,count,f"http://127.0.0.1:{port}",suite)
        finally:
            server.should_exit=True
            await running


def main():
    from atlas.operations import init_ops,seed_ops,provision_demo
    from atlas.server import app_for
    parser=argparse.ArgumentParser()
    parser.add_argument("db",type=Path)
    parser.add_argument("--report",type=Path,default=ROOT/"evidence/world/full-performance.json")
    parser.add_argument("--requests",type=int,default=100)
    parser.add_argument("--suite",choices=("main","lists"),default="main")
    parser.add_argument("--transport",choices=("tcp","asgi"),default="tcp")
    opt=parser.parse_args()
    if not opt.db.is_file() or opt.requests<10:parser.error("Supply an existing population and at least ten requests per route.")
    with tempfile.TemporaryDirectory(prefix="atlas-api-load-") as tmp:
        path=Path(tmp)/"load.sqlite"
        copy_db(opt.db.resolve(),path.resolve())
        schema_revision=upgrade(path)
        with closing(connect(path)) as db:
            init_ops(db);seed_ops(db);init_jobs(db);init_finance(db);init_plans(db);init_briefs(db)
            init_snapshots(db);init_workbench(db);init_governance(db);seed_research(db)
            provision_demo(db,credentials(path.parent));db.commit()
            lead=dict(db.execute("SELECT * FROM users WHERE role='lead' ORDER BY id LIMIT 1").fetchone())
            preview=dataset_request(db,lead,1,"seed-preview",{"name":"Load test candidate","limit":12})
            candidate=dataset_request(db,lead,1,"commit",{"preview_id":preview["preview_id"],"reason":"Exercise the release list on real source rows","request_key":"load-candidate"})
            dataset_request(db,lead,1,"handoff",{"version_id":candidate["version_id"],"release_name":"Frozen load test","reason":"Measure read paths on a governed frozen release","request_key":"load-release"})
            db.commit()
            workers=db.execute("SELECT id FROM users WHERE role='lead' ORDER BY id LIMIT 10").fetchall()
            if len(workers)!=10:raise ValueError("Use a full or stress profile with ten distinct project leads.")
            password_hash=db.execute("SELECT password_hash FROM op_accounts WHERE login='lead'").fetchone()[0]
            logins=["lead"]
            for i,w in enumerate(workers[1:],2):
                name=f"load-lead-{i}"
                db.execute("INSERT INTO op_accounts(user_id,login,password_hash) VALUES(?,?,?)",(w["id"],name,password_hash))
                logins.append(name)
            db.commit()
            index_queries={"project list":"SELECT id FROM work_items WHERE project_id=1 ORDER BY id DESC LIMIT 25",
                "scope totals":"SELECT kind,sum(amount_cents) FROM ledger WHERE project_id=1 GROUP BY kind",
                "review lookup":"SELECT decision FROM reviews WHERE attempt_id=10 ORDER BY created_at,id"}
            plans={n:[r[3] for r in db.execute("EXPLAIN QUERY PLAN "+q)] for n,q in index_queries.items()}
            started=time.perf_counter()
            slices,results=asyncio.run(transport_run(app_for(path,local_demo=True),db,logins,opt.requests,opt.transport,opt.suite))
            method=("Full FastAPI service over HTTP/1.1 TCP loopback through Uvicorn with background worker active."
                    if opt.transport=="tcp" else "Full FastAPI ASGI stack through HTTPX in-process transport; excludes TCP and idle background worker.")
            source_manifest=json.loads(db.execute("SELECT payload FROM world_manifest WHERE id=1").fetchone()[0])
            report=dict(label=LABEL,native_schema_revision=schema_revision,source_generator_version=source_manifest["config"]["generator_version"],
                        source_content_sha256=source_manifest["content_sha256"],suite=opt.suite,transport=opt.transport,method=method+" Ten separate authenticated lead sessions; response body parsed; SQLite warm cache; excludes browser rendering.",
                        platform=platform.platform(),python=platform.python_version(),sqlite=sqlite3.sqlite_version,
                        attempts=db.execute("SELECT count(*) FROM attempts").fetchone()[0],checks=slices,measurements=results,
                        explain_query_plan=plans,elapsed_seconds=round(time.perf_counter()-started,3))
            report["passed"]=all(c["match"] for rows in slices.values() for c in rows.values()) and all(r["target_met"] for r in results.values())
            opt.report.parent.mkdir(parents=True,exist_ok=True)
            opt.report.write_text(json.dumps(report,indent=2)+"\n")
            print("Report",opt.report,"pass",report["passed"])
            return int(not report["passed"])

if __name__=="__main__":
    sys.exit(main())

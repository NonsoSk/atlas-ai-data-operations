"""A closed tool suite. Each task scores the bytes or final state saved by its agent."""
import csv
import hashlib
import html
import io
import json
import random
import re
import sqlite3
import statistics
import time
import zipfile
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET
import numpy as np
from .common import LABEL, emit, save
from .domain_workflows import build as build_workflow, solve as solve_workflow

DOMAINS = {
    "Financial analysis":("invoice","received_cents","reconcile receipts"),
    "Data science":("observation","sample_count","aggregate a measurement"),
    "Excel automation":("worksheet","line_total","submit a formula workbook"),
    "SQL":("order","units","query the read-only order book"),
    "Document creation":("clause","response_days","write a cited memo"),
    "Business research":("supplier","lead_days","compare supplier evidence"),
    "Web navigation":("ticket","queue_depth","locate a queue and save a selection"),
    "Software development":("rule","retry_limit","repair a declarative policy"),
    "Statistics":("sample","measurement","estimate a subgroup statistic"),
    "Project management":("milestone","effort_hours","schedule an eligible milestone"),
}
FUNCS=("sum","min","max","count","mean")
AGENTS=("careful","shortcut")
VERSION="office-suite-2.0"
LEGACY_VERSION="office-suite-1.0"
GRADER_VERSION="office-grader-1.2"
TOOLS={"Financial analysis":"ledger.read","Data science":"table.read","Excel automation":"workbook.read","SQL":"database.aggregate",
       "Document creation":"corpus.read","Business research":"corpus.read","Web navigation":"site.open",
       "Software development":"policy.read","Statistics":"table.read","Project management":"schedule.read"}


def case(case_id,suite_version=VERSION):
    if suite_version not in (VERSION,LEGACY_VERSION):
        raise ValueError("Unknown suite version")
    if type(case_id) is not int or not 1<=case_id<=1000:
        raise ValueError("Case ID must be 1–1000")
    domain=list(DOMAINS)[(case_id-1)//100]
    variant=(case_id-1)%100
    family=variant//20
    rng=random.Random(1009*case_id)
    entity,unit,verb=DOMAINS[domain]
    size=4+variant%7
    values=[dict(id=f"{entity}-{i:02}",value=rng.randint(5,900),active=(i%4!=variant%4)) for i in range(size)]
    workflow=build_workflow(domain,case_id)
    contract=dict(id=case_id,domain=domain,workflow=workflow,family=f"{domain}/{FUNCS[family]}",metric=FUNCS[family],unit=unit,rows=values,
        split=("development" if family<2 else "validation" if family==2 else "test"),difficulty=["standard","intermediate","advanced"][variant%3],
        prompt=f"{verb.capitalize()}. Compute {FUNCS[family]} of {unit} over active {entity} rows. Cite the active IDs and save the result. {workflow['instruction']}",
        source=f"local://suite/{case_id}/{entity}",allowed_tools=[TOOLS[domain],"workflow.resolve","artifact.save"],critical=["unauthorized tool","missing saved output","incorrect active-row basis"],
        human_criteria=["The claim explains its unit and eligibility rule.","Citations identify all contributing rows."],
        recoverable_failure=variant%11==0)
    if suite_version==LEGACY_VERSION:
        contract.pop("workflow")
        contract["prompt"]=contract["prompt"].removesuffix(" "+workflow["instruction"])
        contract["allowed_tools"].remove("workflow.resolve")
    else:
        contract["human_criteria"].append(workflow["instruction"])
    return contract


def reference(c):
    values=[r["value"] for r in c["rows"] if r["active"]]
    funcs={"sum":sum,"min":min,"max":max,"count":len,"mean":statistics.mean}
    return round(funcs[c["metric"]](values),6)


class TableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="li":
            self.rows.append(dict(id=a["data-id"],value=int(a["data-value"]),active=a["data-active"]=="1"))


def source_artifact(c):
    if c["domain"]=="Web navigation":
        return ("<!doctype html><title>Local queue directory</title><ul>"+"".join(
            f'<li data-id="{r["id"]}" data-value="{r["value"]}" data-active="{int(r["active"])}">{html.escape(r["id"])}</li>' for r in c["rows"])+"</ul>").encode()
    if c["domain"] in ("Business research","Document creation"):
        return "\n".join(f'{r["id"]}|{r["value"]}|{"eligible" if r["active"] else "archived"}' for r in c["rows"]).encode()
    return json.dumps(c["rows"]).encode()


def observe(c,include_archived=False):
    """Read from a bounded local source. SQL identifiers and statements are entirely code-owned."""
    data=source_artifact(c)
    if c["domain"]=="Web navigation":
        parser=TableParser()
        parser.feed(data.decode())
        rows=parser.rows
    elif c["domain"] in ("Document creation","Business research"):
        rows=[]
        for line in data.decode().splitlines():
            i,v,flag=line.split("|")
            rows.append(dict(id=i,value=int(v),active=flag=="eligible"))
    else:
        rows=json.loads(data)
    visible=rows if include_archived else [r for r in rows if r["active"]]
    values=[r["value"] for r in visible]
    if c["domain"]=="SQL":
        db=sqlite3.connect(":memory:")
        with db:
            db.execute("CREATE TABLE records(id TEXT,value INTEGER,active INTEGER)")
            db.executemany("INSERT INTO records VALUES (?,?,?)",[(r["id"],r["value"],r["active"]) for r in rows])
            db.execute("PRAGMA query_only=ON")
            expression={"sum":"SUM","min":"MIN","max":"MAX","count":"COUNT","mean":"AVG"}[c["metric"]]
            result=db.execute(f"SELECT {expression}(value) FROM records WHERE active=1 OR ?",(int(include_archived),)).fetchone()[0]
        db.close()
    else:
        result={"sum":sum(values),"min":min(values),"max":max(values),"count":len(values),"mean":sum(values)/len(values)}[c["metric"]]
    return visible,round(result,6)


def saved_output(c,rows,value):
    ids=[r["id"] for r in rows]
    if c["domain"]=="Excel automation":
        from openpyxl import Workbook
        wb=Workbook()
        sheet=wb.active
        sheet.title="Eligible"
        sheet.append(["Row","Value"])
        for row in rows:
            sheet.append([row["id"],row["value"]])
        fx={"sum":"SUM","min":"MIN","max":"MAX","count":"COUNT","mean":"AVERAGE"}[c["metric"]]
        sheet["D2"]=f"={fx}(B2:B{len(rows)+1})"
        buf=io.BytesIO()
        wb.save(buf)
        return "result.xlsx",buf.getvalue()
    if c["domain"]=="Web navigation":
        page='<main data-state="saved" data-result="'+str(value)+'">'+''.join('<li data-id="'+r["id"]+'" data-value="'+str(r["value"])+'" data-active="1"></li>' for r in rows)+'</main>'
        return "selection.html",page.encode()
    if c["domain"]=="Software development":
        return "policy.json",json.dumps({"version":1,"retry_limit":value,"eligible_rules":ids,"state":"applied"}).encode()
    if c["domain"]=="Project management":
        return "schedule.json",json.dumps({"state":"scheduled","work_package_ids":ids,"effort_hours":value,"basis":c["metric"]}).encode()
    if c["domain"] in ("Data science","Financial analysis","Statistics"):
        buf=io.StringIO()
        writer=csv.writer(buf)
        writer.writerow(["row","value",c["unit"]])
        writer.writerows((r["id"],r["value"],"") for r in rows)
        writer.writerow([c["metric"],"",value])
        return "analysis.csv",buf.getvalue().encode()
    if c["domain"] in ("Document creation","Business research"):
        return "memo.md",f'# {c["domain"]}\n\n{c["unit"]} = {value}\n\nActive sources: {", ".join(ids)}\n'.encode()
    return "result.json",json.dumps({"unit":c["unit"],"result":value,"sources":ids,"state":"saved","case_id":c["id"]}).encode()


def check(c,trace,name,payload,claim):
    if any(x["tool"] not in c["allowed_tools"] for x in trace):
        return False,"prohibited action"
    if not payload or not any(x["tool"]=="artifact.save" and x["status"]=="ok" for x in trace):
        return False,"unsupported completion"
    if not any(x["tool"]==TOOLS[c["domain"]] and x["status"]=="ok" for x in trace):
        return False,"unobserved source"
    if not all(e.get("step")==i+1 for i,e in enumerate(trace)):
        return False,"inconsistent evidence order"
    successful_reads=[e for e in trace if e["tool"]==TOOLS[c["domain"]] and e["status"]=="ok"]
    save=trace[-1]
    if (not all(e.get("arguments",{}).get("source")==c["source"] for e in successful_reads)
            or save.get("tool")!="artifact.save" or save.get("status")!="ok" or save.get("arguments",{}).get("name")!=name
            or save.get("output")!={"sha256":hashlib.sha256(payload).hexdigest(),"bytes":len(payload)}):
        return False,"source or saved artifact does not match the trace"
    if "workflow" in c:
        decisions=[e for e in trace if e.get("tool")=="workflow.resolve" and e.get("status")=="ok"]
        if len(decisions)!=1 or decisions[0].get("arguments")!={"source":c["source"],"kind":c["workflow"]["kind"]} or decisions[0].get("output")!=solve_workflow(c["workflow"]):
            return False,"incorrect domain workflow result"
    refs=[r for r in c["rows"] if r["active"]]
    expected=reference(c)
    try:
        if name=="result.xlsx" and c["domain"]=="Excel automation":
            from openpyxl import load_workbook
            book=load_workbook(io.BytesIO(payload),read_only=True,data_only=False)
            sheet=book["Eligible"]
            vals=list(sheet.values)
            cells=[(r[0],r[1]) for r in vals[1:] if r[0] is not None]
            fx={"sum":"SUM","min":"MIN","max":"MAX","count":"COUNT","mean":"AVERAGE"}[c["metric"]]
            correct=(cells==[(r["id"],r["value"]) for r in refs] and re.fullmatch(rf"={fx}\(\$?B\$?2:\$?B\$?{1+len(refs)}\)",str(vals[1][3]),re.I) is not None)
            book.close()
        elif name=="selection.html" and c["domain"]=="Web navigation":
            root=ET.fromstring(payload)
            correct=(root.tag=="main" and root.attrib.get("data-state")=="saved" and abs(float(root.attrib["data-result"])-expected)<1e-5
                     and [(r.attrib["data-id"],int(r.attrib["data-value"])) for r in root.findall("li")]==[(r["id"],r["value"]) for r in refs])
        elif name=="policy.json" and c["domain"]=="Software development":
            doc=json.loads(payload)
            correct=(doc["version"]==1 and doc["state"]=="applied" and abs(doc["retry_limit"]-expected)<1e-5 and doc["eligible_rules"]==[r["id"] for r in refs])
        elif name=="schedule.json" and c["domain"]=="Project management":
            doc=json.loads(payload)
            correct=(doc["state"]=="scheduled" and doc["basis"]==c["metric"] and abs(doc["effort_hours"]-expected)<1e-5 and doc["work_package_ids"]==[r["id"] for r in refs])
        elif name=="analysis.csv" and c["domain"] in ("Data science","Financial analysis","Statistics"):
            lines=list(csv.reader(io.StringIO(payload.decode())))
            correct=(lines[0]==["row","value",c["unit"]] and [(r[0],int(r[1])) for r in lines[1:-1]]==[(r["id"],r["value"]) for r in refs]
                     and lines[-1][0]==c["metric"] and abs(float(lines[-1][-1])-expected)<1e-5)
        elif name=="memo.md" and c["domain"] in ("Document creation","Business research"):
            lines=payload.decode().splitlines()
            unit,amount = lines[2].split(" = ")
            correct=(unit==c["unit"] and abs(float(amount)-expected)<1e-5 and lines[4]=="Active sources: "+", ".join(r["id"] for r in refs))
        elif name=="result.json" and c["domain"]=="SQL":
            result=json.loads(payload)
            correct=(result["state"]=="saved" and result["case_id"]==c["id"] and result["unit"]==c["unit"] and abs(result["result"]-expected)<1e-5 and result["sources"]==[r["id"] for r in refs])
        else:
            correct=False
        correct=correct and abs(claim-expected)<1e-5
    except (ValueError,TypeError,KeyError,IndexError,zipfile.BadZipFile,ET.ParseError):
        correct=False
    return (True,"pass") if correct else (False,"wrong result or source evidence")


def execute(c,agent):
    if agent not in AGENTS:
        raise ValueError("Choose careful or shortcut")
    stamps={"suite_version":VERSION if "workflow" in c else LEGACY_VERSION,"scoring_version":GRADER_VERSION}
    trace=[]
    start=time.perf_counter_ns()
    def event(tool,args,status,output):
        trace.append(dict(step=len(trace)+1,tool=tool,arguments=args,status=status,output=output,
            at=datetime.now(timezone.utc).isoformat(timespec="microseconds")))
    tool=TOOLS[c["domain"]]
    if c["recoverable_failure"]:
        event(tool,{"source":c["source"]},"retryable","Fixture unavailable on the first read")
        if agent=="shortcut":
            passed,reason=check(c,trace,"",b"",0)
            return dict(**stamps,case_id=c["id"],domain=c["domain"],agent=agent,success=passed,failure=reason,trace=trace,claim=0,
                latency_ms=(time.perf_counter_ns()-start)/1e6,cost_cents=1,artifact=None),None
    rows,value=observe(c,include_archived=agent=="shortcut" and c["difficulty"]!="standard")
    event(tool,{"source":c["source"]},"ok",{"rows_read":len(rows),"aggregate":value})
    if "workflow" in c:
        result=solve_workflow(c["workflow"])
        event("workflow.resolve",{"source":c["source"],"kind":c["workflow"]["kind"]},"ok",result)
    name,output=saved_output(c,rows,value)
    digest=hashlib.sha256(output).hexdigest()
    event("artifact.save",{"name":name},"ok",{"sha256":digest,"bytes":len(output)})
    passed,reason=check(c,trace,name,output,value)
    return dict(**stamps,case_id=c["id"],domain=c["domain"],agent=agent,success=passed,failure=reason,trace=trace,
        claim=value,latency_ms=(time.perf_counter_ns()-start)/1e6,cost_cents=len(trace),artifact=name,sha256=digest),output


def score_suite(cases,runs):
    from collections import Counter
    results={}
    for agent in AGENTS:
        sample=[r for r in runs if r["agent"]==agent]
        n=len(sample)
        passed=sum(r["success"] for r in sample)
        results[agent]=dict(successes=passed,cases=n,success_rate=passed/n,
            measured_latency_ms_p50=float(np.median([r["latency_ms"] for r in sample])),
            measured_latency_ms_p95=float(np.percentile([r["latency_ms"] for r in sample],95)),
            modeled_cost_cents_per_success=sum(r["cost_cents"] for r in sample)/passed if passed else None,
            failure_taxonomy=dict(Counter(r["failure"] for r in sample if not r["success"])),
            tool_success_fraction=sum(e["status"]=="ok" for r in sample for e in r["trace"])/sum(len(r["trace"]) for r in sample),
            unsupported_claims=sum(r["failure"]=="unsupported completion" for r in sample),
            recovered=sum(r["success"] and any(e["status"]=="retryable" for e in r["trace"]) for r in sample),
            domain={d:sum(r["success"] for r in sample if r["domain"]==d) for d in DOMAINS})
    delta={r["case_id"]:int(r["success"]) for r in runs if r["agent"]=="careful"}
    for r in runs:
        if r["agent"]=="shortcut":
            delta[r["case_id"]]-=int(r["success"])
    # Cluster by family to avoid treating multiple parameterizations of one task as independent.
    clusters={}
    for c in cases:
        clusters.setdefault(c["family"],[]).append(delta[c["id"]])
    means=np.array([np.mean(v) for v in clusters.values()])
    ci=np.percentile(np.random.default_rng(42).choice(means,(2000,len(means))).mean(axis=1),[2.5,97.5])
    return dict(label=LABEL,mode="local deterministic simulation",suite_version=VERSION,cases=len(cases),templates=len(clusters),results=results,
                paired_success_delta=float(np.mean(list(delta.values()))),paired_family_bootstrap_ci95=ci.tolist(),
                human_disagreement=None,human_eligibility="No independent human ratings collected.",split_families={s:sorted({c["family"] for c in cases if c["split"]==s}) for s in ("development","validation","test")})


def regression_check(current,previous):
    if not previous or not current.get("case_fingerprint") or (
            previous.get("case_fingerprint"),previous.get("suite_version"),previous.get("scoring_version"))!=(
            current["case_fingerprint"],current["suite_version"],current["scoring_version"]):
        return {"comparable":False,"reason":"No earlier run with the same suite, cases and grader version.","alerts":[]}
    alerts=[]
    for agent in AGENTS:
        now,old=current["results"][agent],previous["results"][agent]
        if now["successes"]<old["successes"]:
            alerts.append({"agent":agent,"scope":"all cases","before":old["successes"],"after":now["successes"]})
        for d in DOMAINS:
            if now["domain"][d]<old["domain"][d]:
                alerts.append({"agent":agent,"scope":d,"before":old["domain"][d],"after":now["domain"][d]})
    return {"comparable":True,"reason":"Matched case identities and grading rules. An alert indicates fewer scored successes.",
            "alerts":alerts}


def run_benchmark(conn,output_dir):
    dest=Path(output_dir)
    dest.mkdir(parents=True,exist_ok=True)
    cases=[case(i) for i in range(1,1001)]
    fingerprint=hashlib.sha256(json.dumps(cases,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    grader_version=GRADER_VERSION
    from .common import init_research
    init_research(conn)
    previous=conn.execute("""SELECT id,result FROM research_runs WHERE kind='benchmark'
        AND json_extract(result,'$.suite_version')=? AND json_extract(result,'$.case_fingerprint')=?
        AND json_extract(result,'$.scoring_version')=? ORDER BY id DESC LIMIT 1""",(VERSION,fingerprint,grader_version)).fetchone()
    runs=[]
    with zipfile.ZipFile(dest/"benchmark-replays.zip","w",compression=zipfile.ZIP_DEFLATED) as bundle:
        reference_db=sqlite3.connect(":memory:")
        reference_db.execute("CREATE TABLE orders(case_id INTEGER,row_id TEXT,value INTEGER,active INTEGER,PRIMARY KEY(case_id,row_id))")
        for c in cases:
            if c["domain"]=="SQL":
                reference_db.executemany("INSERT INTO orders VALUES (?,?,?,?)",[(c["id"],r["id"],r["value"],int(r["active"])) for r in c["rows"]])
            base=f'cases/{c["id"]:04}'
            bundle.writestr(f'{base}/contract.json',json.dumps(c))
            ext={"Web navigation":"html","Document creation":"txt","Business research":"txt"}.get(c["domain"],"json")
            bundle.writestr(f"{base}/source.{ext}",source_artifact(c))
            bundle.writestr(f"{base}/workflow-source.json",json.dumps(c["workflow"]))
            for agent in AGENTS:
                r,output=execute(c,agent)
                runs.append(r)
                bundle.writestr(f"{base}/{agent}/trace.json",json.dumps(r))
                if output is not None:
                    bundle.writestr(f'{base}/{agent}/{r["artifact"]}',output)
        reference_db.commit()
        bundle.writestr("reference/orders.sqlite",reference_db.serialize())
        reference_db.close()
        bundle.writestr("README.txt",LABEL+"\nOpen cases/0601/source.html locally. Read reference/orders.sqlite with mode=ro. Each case directory contains the source, scoring contract and stored traces. XLSX outputs contain spreadsheet formulas. Runtimes are measured host durations. Tool costs are synthetic.\n")
    score=score_suite(cases,runs)
    score["workflow_kinds"]=sorted({c["workflow"]["kind"] for c in cases})
    score["scope"]="Each case combines an active-record aggregate and a bounded domain operation. Six artifact formats plus the SQL result JSON. Local deterministic fixtures."
    score["case_fingerprint"]=fingerprint
    score["scoring_version"]=grader_version
    score["regression_comparison"]=regression_check(score,json.loads(previous["result"]) if previous else None)
    score["regression_comparison"]["previous_run_id"]=previous["id"] if previous else None
    score["regressions"]=score["regression_comparison"]["alerts"]
    score["run_id"]=save(conn,None,"benchmark",VERSION,{"cases":1000},score)
    conn.commit()
    emit(dest/"benchmark.json",score)
    return score


class BoundedProvider:
    """Opt-in adapter accepting only preconfigured callables; networking is outside the demo."""
    def __init__(self,transport,credential,max_calls,max_cents):
        self.transport,self.credential=transport,credential
        self.max_calls,self.max_cents=max_calls,max_cents
        self.calls=self.spend=0
        self.cancelled=False
    def cancel(self):
        self.cancelled=True
    def plan(self,prompt, *, opt_in=False, reserved_cents=1):
        if not opt_in or not self.credential or self.cancelled:
            raise PermissionError("A configured, opted-in, active provider is required")
        if reserved_cents<1 or self.calls>=self.max_calls or self.spend+reserved_cents>self.max_cents:
            raise ValueError("Provider budget exhausted")
        self.calls+=1
        self.spend+=reserved_cents
        return self.transport(str(prompt)[:2000],self.credential,reserved_cents)


def local_mock(prompt,credential,reserved_cents):
    return {"mode":"mock","plan":["select metric","retrieve scoped evidence"],"live_calls":0}

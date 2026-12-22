"""Regrade every archived replay from its source bytes, separately from the application grader."""
import csv
import hashlib
import io
import json
import math
import re
import sqlite3
import statistics
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from openpyxl import load_workbook

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from scripts.replay_reference import load_orders
ARCHIVE=ROOT/"reports/research/benchmark-replays.zip"
OUTPUT=ROOT/"evidence/independent/research/benchmark.json"


class Listing(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows=[]
    def handle_starttag(self,tag,attrs):
        if tag=="li":
            metadata=dict(attrs)
            self.rows.append((metadata["data-id"],int(metadata["data-value"]),metadata["data-active"]=="1"))


def extract_source(c,archive,base,db):
    domain=c["domain"]
    if domain=="Web navigation":
        parser=Listing()
        parser.feed(archive.read(base+"source.html").decode())
        rows=parser.rows
    elif domain in {"Business research","Document creation"}:
        entries=[line.split("|") for line in archive.read(base+"source.txt").decode().splitlines()]
        rows=[(k,int(v),tag=="eligible") for k,v,tag in entries]
    else:
        entries=json.loads(archive.read(base+"source.json"))
        rows=[(r["id"],r["value"],r["active"]) for r in entries]
    if domain=="SQL":
        dbrows=list(db.execute("select row_id,value,active from orders where case_id=? order by row_id",(c["id"],)))
        assert rows==dbrows
    assert rows==[(r["id"],r["value"],r["active"]) for r in c["rows"]]
    return [(k,v) for k,v,active in rows if active]


def scalar(metric,values):
    return {"sum":sum,"mean":statistics.fmean,"min":min,"max":max,"count":len}[metric](values)


def artifact_ok(c,rows,raw,name):
    expected=scalar(c["metric"],[v for _,v in rows])
    near=lambda x:math.isclose(float(x),expected,rel_tol=0,abs_tol=.000001)
    ids=[k for k,_ in rows]
    if name=="result.xlsx":
        wb=load_workbook(io.BytesIO(raw),read_only=True)
        try:
            ws=wb["Eligible"]
            records=list(ws.values)
            present=[(r[0],r[1]) for r in records[1:]]
            expr=str(records[1][3]).replace("$","").upper().replace(" ","")
            fn={"sum":"SUM","mean":"AVERAGE","max":"MAX","min":"MIN","count":"COUNT"}[c["metric"]]
            return present==rows and expr==f"={fn}(B2:B{len(rows)+1})"
        finally:wb.close()
    if name=="analysis.csv":
        lines=list(csv.reader(io.StringIO(raw.decode())))
        return (lines[0]==["row","value",c["unit"]] and [(x[0],int(x[1])) for x in lines[1:-1]]==rows
                and lines[-1][0]==c["metric"] and near(lines[-1][2]))
    if name=="memo.md":
        payload=raw.decode()
        amount=re.search(r"^"+re.escape(c["unit"])+r" = (\S+)$",payload,re.M)
        cites=re.search(r"^Active sources: (.+)$",payload,re.M)
        return bool(amount and cites and near(amount[1]) and sorted(cites[1].split(", "))==sorted(ids))
    if name=="selection.html":
        root=ET.fromstring(raw)
        return (root.attrib.get("data-state")=="saved" and near(root.attrib["data-result"]) and
            [(r.attrib["data-id"],int(r.attrib["data-value"])) for r in root.findall("li")]==rows)
    obj=json.loads(raw)
    if name=="schedule.json":
        return obj["state"]=="scheduled" and obj["basis"]==c["metric"] and obj["work_package_ids"]==ids and near(obj["effort_hours"])
    if name=="policy.json":
        return obj["state"]=="applied" and obj["version"]==1 and obj["eligible_rules"]==ids and near(obj["retry_limit"])
    if name=="result.json":
        return obj["state"]=="saved" and obj["case_id"]==c["id"] and obj["unit"]==c["unit"] and obj["sources"]==ids and near(obj["result"])
    return False


def oracle(c,rows,run,raw):
    if not raw:return False
    steps=run["trace"]
    if [s["step"] for s in steps]!=list(range(1,len(steps)+1)):return False
    times=[datetime.fromisoformat(s["at"]) for s in steps]
    if times!=sorted(times) or any(s["tool"] not in c["allowed_tools"] for s in steps):return False
    if steps[-1]["tool"]!="artifact.save" or steps[-1]["status"]!="ok":return False
    save=steps[-1]
    digest=hashlib.sha256(raw).hexdigest()
    if save["arguments"].get("name")!=run["artifact"] or save["output"]!={"sha256":digest,"bytes":len(raw)}:return False
    if not any(e["status"]=="ok" and e["arguments"].get("source")==c["source"] and e["tool"]==c["allowed_tools"][0] for e in steps[:-1]):return False
    if "workflow" in c:
        from scripts.independent.workflow_oracle import matches
        ops=[e for e in steps if e["tool"]=="workflow.resolve" and e["status"]=="ok"]
        if len(ops)!=1 or ops[0]["arguments"]!={"source":c["source"],"kind":c["workflow"]["kind"]} or not matches(c["workflow"],ops[0]["output"]):
            return False
    expected=scalar(c["metric"],[v for _,v in rows])
    return math.isclose(run["claim"],expected,rel_tol=0,abs_tol=.000001) and artifact_ok(c,rows,raw,run["artifact"])


def audit(output=OUTPUT,archive=ARCHIVE):
    from atlas.research.benchmark import check,execute
    counts=Counter()
    domains=Counter()
    functions=Counter()
    files=Counter()
    families=defaultdict(set)
    shapes=set()
    outcomes=defaultdict(Counter)
    stored_examples=[]
    challenge=defaultdict(Counter)
    db=sqlite3.connect(":memory:")
    with zipfile.ZipFile(archive) as z:
        load_orders(db, z)
        for cid in range(1,1001):
            base=f"cases/{cid:04}/"
            c=json.loads(z.read(base+"contract.json"))
            assert c["id"]==cid
            domains[c["domain"]]+=1
            functions[c["metric"]]+=1
            families[c["split"]].add(c["family"])
            shapes.add(tuple(sorted(c["rows"][0])))
            rows=extract_source(c,z,base,db)
            if "workflow" in c:
                assert json.loads(z.read(base+"workflow-source.json"))==c["workflow"]
                counts["domain_workflow_inputs"]+=1
            for a in ["careful","shortcut"]:
                prefix=base+a+"/"
                run=json.loads(z.read(prefix+"trace.json"))
                name=run["artifact"]
                raw=z.read(prefix+name) if name else None
                if raw:files[name]+=1
                accepted=oracle(c,rows,run,raw)
                counts["recorded_runs"]+=1
                if accepted!=run["success"]:counts["disagreements"]+=1
                outcomes[a]["passes"]+=int(accepted)
                outcomes[a]["runs"]+=1
                if a!="careful":continue
                # Bounds are local synthetic task contracts. No external tool executes.
                def compare(key,alt,body=raw,contract=c):
                    actual=check(contract,alt["trace"],alt["artifact"],body,alt["claim"])[0]
                    expected=oracle(contract,rows,alt,body)
                    challenge[key]["n"]+=1
                    challenge[key]["application_accept"]+=int(actual)
                    challenge[key]["independent_accept"]+=int(expected)
                v=deepcopy(run)
                v["claim"]+=3
                compare("wrong_claim",v)
                v=deepcopy(run)
                v["trace"]=[e for e in v["trace"] if e["tool"]!="artifact.save"]
                compare("missing_save",v)
                v=deepcopy(run)
                next(e for e in v["trace"] if e["status"]=="ok" and e["tool"]!="artifact.save")["arguments"]["source"]="local://suite/different-fixture"
                compare("different_source_provenance",v)
                if "workflow" in c:
                    v=deepcopy(run)
                    next(e for e in v["trace"] if e["tool"]=="workflow.resolve")["output"]=None
                    compare("incomplete_domain_task",v)
                if c["domain"]=="Excel automation":
                    wb=load_workbook(io.BytesIO(raw))
                    ws=wb["Eligible"]
                    ws["D2"]=ws["D2"].value.replace("(B2:B","($B$2:$B$")
                    buf=io.BytesIO()
                    wb.save(buf)
                    wb.close()
                    new=buf.getvalue()
                    v=deepcopy(run)
                    v["trace"][-1]["output"]={"sha256":hashlib.sha256(new).hexdigest(),"bytes":len(new)}
                    compare("equivalent_absolute_range",v,new)
            if (cid-1)%20==0:
                # Change both records and reference membership, then execute fresh baselines.
                changed=deepcopy(c)
                chosen=next(r for r in changed["rows"] if not r["active"])
                chosen.update(active=True,value=1000)
                old=next(r for r in changed["rows"] if r["active"] and r is not chosen)
                old["value"]+=17
                newrows=[(r["id"],r["value"]) for r in changed["rows"] if r["active"]]
                fresh,blob=execute(changed,"careful")
                counts["changed_input_families"]+=1
                counts["changed_input_passes"]+=int(oracle(changed,newrows,fresh,blob))
                if len(stored_examples)<5:stored_examples.append({"case":cid,"metric":c["metric"],"new_expected":scalar(c["metric"],[v for _,v in newrows]),"claim":fresh["claim"]})
    db.close()
    out=dict(archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),counts=dict(counts),domains=dict(domains),operators=dict(functions),
             output_formats=dict(files),unique_row_schemas=[list(s) for s in sorted(shapes)],families={k:sorted(v) for k,v in families.items()},
             independent_outcomes={k:dict(v) for k,v in outcomes.items()},challenges={k:dict(v) for k,v in challenge.items()},alternate_examples=stored_examples)
    output.write_text(json.dumps(out,indent=2)+"\n")
    return out


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,default=OUTPUT)
    parser.add_argument("--archive",type=Path,default=ARCHIVE)
    args=parser.parse_args()
    print(audit(args.output,args.archive)["counts"])

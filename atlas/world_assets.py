"""Replayable synthetic task inputs; shared assets contain no real human data."""
from __future__ import annotations

import csv
import io
import json
import math
import sqlite3
import struct
import wave
import zlib
from pathlib import Path


def case_source(case, seed=42):
    """Recompute the task input independently of submissions and reviewer decisions."""
    cents = 1000 + (case * 8731 + seed * 19) % 280000
    freight = 100 + case % 400
    return {"case": case, "lines": [{"sku": "A", "net_cents": cents-freight}, {"sku": "B", "net_cents": freight}],
            "currency":"USD","cutoff_one":12+case%16,"cutoff_two":17+case%13,
            "approved_rows":2+case%7,"exception":"A receipt is missing." if case%2 else "The order lacks approval.",
            "source":"Procedure §2. Verify receipt and approval before release.",
            "inspection_box":[18,14,60,40],"tone_ms":[150,430],"first_saved_state":"Confirmed"}


def correct_answer(family, case, seed=42):
    raw = case_source(case,seed)
    result = (f"{sum(x['net_cents'] for x in raw['lines'])/100:.2f} USD",
              raw["exception"],f"{raw['approved_rows']} eligible rows",
              f"{raw['cutoff_two'] - raw['cutoff_one']:+d} observations",
              "region [18,14,60,40]", "tone segment 150–430 ms", "Confirmed",
              raw["source"])
    return result[family]


def incorrect_answer(family, case, seed=42):
    raw=case_source(case,seed)
    return (f"{(sum(x['net_cents'] for x in raw['lines'])+75)/100:.2f} USD",
            "All receipts and approvals present.",f"{raw['approved_rows']+1} eligible rows",
            f"{raw['cutoff_two']-raw['cutoff_one']+3:+d} observations",
            "region [6,4,32,20]","tone segment 15–43 ms","Draft",
            "The procedure permits release without approval.")[family]


def _image():
    def chunk(kind,data):
        return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data))
    width,height=96,64
    data=bytearray()
    for y in range(height):
        data.append(0)
        for x in range(width):
            edge=18<=x<=60 and 14<=y<=40 and (x in (18,60) or y in (14,40))
            data.extend((15,72,70) if edge else (230,239,237))
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack(">IIBBBBB",width,height,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(data))+chunk(b'IEND',b'')


def materialize(folder):
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    with (folder/"invoice.csv").open("w",newline="") as f:
        out=csv.writer(f); out.writerow(("case","line","sku","net_cents","currency"))
        for case in range(1,13):
            for i,row in enumerate(case_source(case)["lines"],1):
                out.writerow((case,i,row["sku"],row["net_cents"],"USD"))
    (folder/"policy.txt").write_text("Synthetic data • Portfolio simulation\n\nProcedure §1. Identify the order and its source.\nProcedure §2. Verify receipt and approval before release.\nProcedure §3. Record a decision and source reference.\n")
    (folder/"trend.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="320" height="120" role="img" aria-label="Synthetic example. Case 1 rose from 13 to 18 observations."><rect width="320" height="120" fill="#ecf4f1"/><path d="M42 80 L250 30" fill="none" stroke="#115450" stroke-width="4"/><g font-family="sans-serif" font-size="14"><text x="18" y="103">Cutoff 1 · 13</text><text x="206" y="20">Cutoff 2 · 18</text></g></svg>')
    (folder/"inspection.png").write_bytes(_image())
    with wave.open(str(folder/"signal.wav"),"wb") as f:
        f.setparams((1,2,8000,0,"NONE","not compressed"))
        f.writeframes(b"".join(struct.pack("<h",round(5000*math.sin(2*math.pi*440*i/8000)) if 1200<=i<3440 else 0) for i in range(4800)))
    (folder/"actions.json").write_text(json.dumps({"label":"Synthetic data • Portfolio simulation", "frames":[
        {"ms":0,"action":"open","state":"Draft"},{"ms":500,"action":"edit","state":"Edited"},
        {"ms":900,"action":"save","state":"Confirmed"}]},indent=2))
    with sqlite3.connect(folder/"inventory.sqlite") as c:
        c.execute("CREATE TABLE IF NOT EXISTS inventory(case_id INTEGER, row_id INTEGER, approved INTEGER,PRIMARY KEY(case_id,row_id))")
        c.executemany("INSERT OR REPLACE INTO inventory VALUES(?,?,?)",((case,k,int(k<case_source(case)["approved_rows"])) for case in range(1,13) for k in range(10)))
    return sorted(p.name for p in folder.iterdir() if p.is_file())


if __name__=="__main__":
    print(materialize(Path(__file__).resolve().parents[1]/"fixtures/media"))


def source_reference(family,asset,case,version):
    if version<4:return f"{asset}#case={case};line={2+case%9}"
    locations=("cells=B2:B3","fields=receipt,approval","rows=1-10","series=prior,current","image=full",
               "ms=0-600","frames=0-2","section=2")
    return f"{asset}#case={case};{locations[family]}"


def task_source(conn, task):
    """Resolve public source material by template, independent of the attempt or its hidden label."""
    import re
    template = conn.execute("SELECT * FROM world_templates WHERE id=?", (task["template_id"],)).fetchone()
    if template is None:
        raise ValueError("Generated source requires a registered task template.")
    config=json.loads(conn.execute("SELECT value FROM world_meta WHERE key='generator_config'").fetchone()[0])
    return public_case_source(task["id"],task["title"],template,config)


def public_case_source(task_id,title,template,config):
    import re
    match=re.search(r"/ case (\d+)$",title)
    case=int(match.group(1)) if match else task_id
    raw = case_source(case, config["seed"])
    family = (template["id"] - 1) % 8
    modes = ("spreadsheet", "evidence spans", "text classification", "chart QA",
             "image regions", "audio segments", "screen actions", "evidence spans")
    source = {"case": case, "file": template["asset"], "instruction": template["prompt"],
              "source_reference": source_reference(family,template["asset"],case,config["generator_version"])}
    if family == 0:
        source.update(currency="USD", units="integer cents", cells={"B2":raw["lines"][0]["net_cents"],"B3":raw["lines"][1]["net_cents"]})
    elif family == 1:
        source.update(receipt="absent" if case%2 else "attached", approval="approved" if case%2 else "pending",
                      policy="Release the purchase only after both the receipt and the approval are present.")
    elif family == 2:
        source["instruction"]="Read the inventory rows, select rows with approved=1, and report the count."
        source["rows"]=[{"row_id":i+1,"approved":int(i<raw["approved_rows"])} for i in range(10)]
    elif family == 3:
        source["observations"]=[{"cutoff":"prior","count":raw["cutoff_one"]},{"cutoff":"current","count":raw["cutoff_two"]}]
    elif family in (4,5):
        source["media"]="/api/fixtures/"+template["asset"]
    elif family == 6:
        source["frames"]=[{"ms":0,"action":"open","state":"Draft"},{"ms":500,"action":"edit","state":"Edited"},
                          {"ms":900,"action":"save","state":"Confirmed"}]
    else:
        source["passages"]=["§1. Identify the order and its source.","§2. Verify receipt and approval before release.",
                            "§3. Record a decision and source reference."]
    return modes[family],source

"""Read release bytes, executive PDFs and their supporting JSON independently of Atlas exporters."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import zipfile
import pyarrow.parquet as pq

ROOT=Path(__file__).resolve().parents[2]

def digest(b):return hashlib.sha256(b).hexdigest()

def read_package(blob,con,rid):
    failures=[]
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        names=z.namelist()
        checks={name:expected for expected,name in (line.split('  ',1) for line in z.read('SHA256SUMS').decode().splitlines())}
        if set(checks)!=set(names)-{'SHA256SUMS'}:failures.append('member inventory')
        failures.extend(name for name,h in checks.items() if digest(z.read(name))!=h)
        canonical=[json.loads(s) for s in z.read('records.jsonl').splitlines()]
        pqrows=pq.read_table(io.BytesIO(z.read('records.parquet'))).to_pylist()
        csvrows=list(csv.DictReader(io.StringIO(z.read('records.csv').decode())))
        required={'README.md','DATASET_CARD.md','release-notes.txt','previous-client-rejections.json','schema.json','release.json','language.jsonl'}
        if not required<=set(names):failures.append('missing documentation')
        if canonical!=pqrows or len(canonical)!=len(csvrows):failures.append('row counts or Parquet values')
        release=json.loads(z.read('release.json'))
        for x,y in zip(canonical,csvrows,strict=True):
            for k,v in x.items():
                value=str(v) if v is not None else ''
                if isinstance(v,str) and re.match(r'^\s*[=+@-]',v):value="'"+v
                if y.get(k)!=value:failures.append(f"CSV {x['task_id']} {k}")
        records=con.execute('SELECT task_id,attempt_id,record_json FROM op_items WHERE release_id=? ORDER BY task_id',(rid,)).fetchall()
        if canonical!=[json.loads(r[2]) for r in records]:failures.append('frozen population')
        for r in canonical:
            actual=con.execute('SELECT a.task_id,a.answer,a.tool,a.evidence,w.domain_id,w.title FROM attempts a JOIN work_items w ON w.id=a.task_id WHERE a.id=?',(r['attempt_id'],)).fetchone()
            if tuple(actual)!=tuple(r[k] for k in ['task_id','answer','tool','evidence','domain_id','title']):failures.append('operational lineage')
            votes=[v[0] for v in con.execute("SELECT id FROM reviews WHERE attempt_id=? AND decision='accept' ORDER BY id",(r['attempt_id'],))]
            if 'approval_ids_json' in r and json.loads(r['approval_ids_json'])!=votes:failures.append('approval identifiers')
        return {'id':rid,'sha256':digest(blob),'members':len(names),'distinct_tasks':len({r['task_id'] for r in canonical}),'rows':len(canonical),'member_hashes_checked':len(checks),'version':release['version'],'failures':failures}

def main():
    p=argparse.ArgumentParser();p.add_argument('--db',required=True,type=Path);p.add_argument('--report',required=True,type=Path,action='append');p.add_argument('--output',required=True,type=Path);p.add_argument('--historical-pilot',action='store_true',help='Compare the original signed browser download to a recreated original pilot (release 3)');a=p.parse_args()
    out={'packages':[],'reports':[]}
    with sqlite3.connect(a.db.resolve().as_uri()+'?mode=ro',uri=True) as con:
        for rid,sha,b in con.execute("SELECT id,sha256,package FROM op_releases WHERE package IS NOT NULL ORDER BY id"):
            row=read_package(b,con,rid)
            if digest(b)!=sha:row['failures'].append('signed database digest')
            out['packages'].append(row)
        handover=ROOT/'evidence/browser/release.zip'
        reference=read_package(handover.read_bytes(),con,3) if a.historical_pilot else None
        out['historical_download_checked_against_recreated_pilot']=reference
    for d in a.report:
        raw=(d/'report-data.json').read_bytes();facts=json.loads(raw)
        text=subprocess.check_output(['pdftotext','-layout',str(d/'executive-report.pdf'),'-']).decode()
        pdf_lines=[re.sub(r'\s+',' ',s.strip()) for s in text.splitlines()]
        values={};failed=[]
        for m in facts['metrics']:
            if m['key'] not in {'throughput','first_pass_yield','rework_rate','recognized_revenue','cost','margin','audit_accuracy','client_acceptance'}:continue
            v=m['value']; fmt='Insufficient data' if v is None else f'${v:,.2f}' if m['unit']=='USD' else f'{v:,.2f}%' if m['unit']=='%' else f'{v:,}'
            values[m['label']]=fmt
            if m['label']+' '+fmt not in pdf_lines:failed.append(m['key'])
        run=digest(raw)[:16]
        if any(run not in (d/name).read_text() for name in ('client-update.md','incident-review.md')) or run not in text:failed.append('source digest in report set')
        client=(d/'client-update.md').read_text()
        for m in facts['milestones']:
            if m['title'] not in client:failed.append('client milestone')
        out['reports'].append({'folder':d.name,'source_digest':run,'pdf_values':values,'milestones':len(facts['milestones']),'failures':failed})
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(out,indent=2)+'\n')
    print([(r['id'],r['rows'],r['failures']) for r in out['packages']],[(r['folder'],r['failures']) for r in out['reports']])
if __name__=='__main__':main()

"""Reconcile browser-created CSV files using the standard CSV parser."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

def main():
    ap=argparse.ArgumentParser();ap.add_argument('phase');a=ap.parse_args()
    base=Path('data/independent-audit-exports')/a.phase
    out=[]
    for r in json.loads((base/'inventory.json').read_text()):
        if 'skipped' in r:out.append(r);continue
        s=r['s'];payload=json.loads((base/(s+'.json')).read_text());path=base/(s+'.csv')
        source=payload['series' if s=='dashboard' else 'rows']
        headers=list(source[0]) if s=='dashboard' else [c['key'] for c in payload['columns']]
        with path.open(newline='',encoding='utf8') as file:
            reader=csv.DictReader(file);actual=list(reader);diff=[]
            if reader.fieldnames!=headers:diff.append('headers')
        if len(actual)!=len(source):diff.append('rows')
        for i,(row,export) in enumerate(zip(source,actual)):
            for h in headers:
                value=row[h]
                expected='' if value is None else str(value).lower() if isinstance(value,bool) else str(value)
                if isinstance(value,str) and expected.lstrip().startswith(('=','+','-','@')):expected="'"+expected
                if isinstance(value,float) and value.is_integer():expected=str(int(value))
                if export.get(h)!=expected:diff.append({'row':i+1,'field':h,'expected':expected,'csv':export.get(h)})
        out.append({**r,'rows':len(actual),'cells':len(actual)*len(headers),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'differences':diff})
    dest=Path('evidence/independent/exports')/(a.phase+'-pages.json');dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(json.dumps(out,indent=2)+'\n')
    print([(r['s'],len(r.get('differences',[]))) for r in out])
if __name__=='__main__':main()

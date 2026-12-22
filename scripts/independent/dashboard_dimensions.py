"""Verify creation cohorts, queue groups, open incidents and dashboard drill-through rows."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import json
import sqlite3
import subprocess
import sys
import types

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from atlas import metrics
from scripts.independent.finance_dashboard import Population


def check(source,baseline=False):
    c=sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True)
    c.row_factory=sqlite3.Row;c.execute('PRAGMA query_only=ON')
    service=metrics
    if baseline:
        service=types.ModuleType('atlas_prior_finance_metrics')
        commit='22976ea'
        data=subprocess.check_output(['git','show',commit+':atlas/metrics.py'],cwd=ROOT,text=True)
        exec(compile(data,commit+':atlas/metrics.py','exec'),service.__dict__)
    pop=Population(c,1)
    domains=dict(c.execute('SELECT id,name FROM domains'))
    open_ids=sorted(r[0] for r in c.execute('SELECT id FROM op_incidents WHERE project_id=1 AND status NOT IN (?,?)',('verified','closed')))
    scopes=[{}, {'domain':1},{'cohort':'Juniper','language':'en'},{'version':2,'start':'2026-11-05','end':'2026-11-18'},{'client':1},{'risk':'critical'},{'cohort':'absent fixture'}]
    results=[]
    for f in scopes:
        service_view=service.dashboard(c,1,f)
        expected=pop.calculate(f)
        tasks=expected[2]
        groups=defaultdict(Counter);months=defaultdict(Counter)
        for w in tasks.values():
            groups[w['domain_id'],w['cohort'],w['guideline_version']][w['status']]+=1
            months[w['created_at'][:7]][w['status']]+=1
        actual_groups={(g['domain_id'],g['cohort'],g['guideline_version']):(g['total'],g['accepted'],g['domain']) for g in service_view['groups']}
        ref_groups={k:(sum(v.values()),v['accepted'],domains[k[0]]) for k,v in groups.items()}
        actual_month={r['period']:(r['total'],r['accepted'],r['rework']) for r in service_view['trend']}
        ref_month={k:(sum(v.values()),v['accepted'],v['rework']) for k,v in months.items()}
        results.append(dict(filters=f,groups=len(groups),months=len(months),groups_match=ref_groups==actual_groups,months_match=ref_month==actual_month,
                            open_incident_count=len(open_ids),open_incident_ids_match=sorted(a['id'] for a in service_view['alerts'])==open_ids,
                            filter_echo_matches=service_view['filters']==f,clock_matches=service_view['cutoff']==pop.clock))
    c.close()
    return dict(source='22976ea' if baseline else 'current',slices=results)


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--db',type=Path,default=ROOT/'data/full/atlas.sqlite');ap.add_argument('--baseline',action='store_true');ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args();r=check(args.db,args.baseline)
    args.output.write_text(json.dumps(r,indent=2)+'\n');print(r)

"""Exercise the public question interface using a fresh, authorized local session."""
import argparse
import json
from pathlib import Path
import sqlite3
from urllib.request import build_opener,HTTPCookieProcessor
from http.cookiejar import CookieJar
from native_check import endpoint

QUESTIONS=[
 ('deadline','Which deliveries are likely to miss their deadline, and why?'),
 ('yield','Why did first-pass yield decline last week?'),
 ('overturn','Which rubric version has the most overturned decisions?'),
 ('reviewers','What changes if we add 12 reviewers?'),
 ('quota','Which domains are below quota?'),
 ('hold','Draft a client update for the current hold.'),
 ('reviewers','What changes if we add 0 reviewers?'),
 ('reviewers','What changes if we add 24 reviewers?'),
 ('unknown','Which partnership should I propose?')]

def main():
    p=argparse.ArgumentParser();p.add_argument('origin');p.add_argument('db',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    client=build_opener(HTTPCookieProcessor(CookieJar()))
    s,_=endpoint(client,a.origin+'/api/demo-login',{'role':'lead'});assert s==200
    results=[]
    with sqlite3.connect(a.db.resolve().as_uri()+'?mode=ro',uri=True) as con:
        dates=[x[0] for x in con.execute("SELECT value FROM world_meta WHERE key='demo_clock'")]
        for intent,question in QUESTIONS:
            status,out=endpoint(client,a.origin+'/api/research/ask',{'question':question,'project_id':1})
            if status!=200: raise ValueError(out)
            ok=out['intent']==intent and out['cutoff'] in dates
            if intent=='reviewers':
                n=int(question.split('add ')[1].split()[0])
                ok=ok and ('Adding '+str(n)+' reviewers') in out['answer']
                if n==0 and len(out.get('rows',[]))==2:
                    baseline,changed=out['rows'];ok=ok and baseline['expected_accepted']==changed['expected_accepted']
            if intent=='quota':
                actual={r[0]:r[1] for r in con.execute("SELECT domain_id,count(*) FROM work_items WHERE project_id=1 AND status='accepted' GROUP BY domain_id")}
                ok=ok and all(row['accepted']==actual.get(row['domain_id'],0) for row in out['rows'])
            results.append({'question':question,'expected_intent':intent,'response':out,'pass':ok})
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(results,indent=2)+'\n')
    print(len(results),'questions;',sum(not r['pass'] for r in results),'mismatches')
if __name__=='__main__':main()

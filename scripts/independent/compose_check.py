"""Run inside a local Docker host from the repository root. Never log passwords or session cookies."""
import argparse
import hashlib
import json
from http.cookiejar import CookieJar
from pathlib import Path
import subprocess
import time
from urllib.error import HTTPError,URLError
from urllib.request import build_opener,HTTPCookieProcessor,Request

def service_states(output):
    """Retain service health evidence without container IDs, labels or host mounts."""
    rows = [json.loads(line) for line in output.splitlines() if line.strip()]
    if len(rows) == 1 and isinstance(rows[0], list):
        rows = rows[0]
    return [
        {key: row[key] for key in ('Service', 'State', 'Health', 'ExitCode') if key in row}
        for row in rows
    ]


def main():
    p=argparse.ArgumentParser();p.add_argument('--project',required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--registry',action='store_true');p.add_argument('--sudo',action='store_true');args=p.parse_args()
    command=(['sudo'] if args.sudo else [])+['docker','compose','-p',args.project,'-f','compose.yaml']
    if args.registry:command+=['-f','compose.postgres.yaml']
    def compose(*cmd):
        return subprocess.check_output([*command,*cmd],text=True).strip()
    client=build_opener(HTTPCookieProcessor(CookieJar()))
    def call(path,data=None,binary=False):
        req=Request('http://127.0.0.1:8765/api/'+path,data=json.dumps(data).encode() if data is not None else None,headers={'Content-Type':'application/json'})
        try:
            with client.open(req,timeout=15) as r:
                b=r.read();return r.status,(hashlib.sha256(b).hexdigest() if binary else json.loads(b))
        except HTTPError as e:return e.code,None
    def ready():
        end=time.monotonic()+200
        while time.monotonic()<end:
            try:
                status,h=call('health')
                if status==200 and h['status']=='ready':return h
            except (URLError,TimeoutError,ConnectionError):pass
            time.sleep(1)
        raise RuntimeError('Waiting for Atlas readiness timed out')
    h=ready()
    checks={'health':h['status'],'local_demo':h['local_demo'],'role_picker_http':call('demo-login',{'role':'lead'})[0]}
    password=compose('exec','-T','atlas','cat','/data/demo/demo-password.txt')
    checks['password_login']=call('login',{'role':'lead','password':password})[0]
    marker='Independent Compose recovery'
    checks['saved_filter']=call('views',{'project_id':1,'name':marker,'filters':{'cohort':'Juniper'}})[0]
    before=call('package/1?project_id=1',binary=True)
    checks['release_before']={'status':before[0],'sha256':before[1]}
    compose('restart','atlas')
    ready()
    checks['session_after_restart']=call('me')[0]
    checks['view_after_restart']=any(v['name']==marker and v['filters']=={'cohort':'Juniper'} for v in call('views?project_id=1')[1]['rows'])
    after=call('package/1?project_id=1',binary=True)
    checks['release_after']={'status':after[0],'sha256':after[1]}
    result={'compose':compose('version'),'services':service_states(compose('ps','--format','json')),'registry_overlay':args.registry,'checks':checks}
    if args.registry:
        result['registry_rows']=int(compose('exec','-T','registry','psql','-U','atlas_registry_owner','-d','atlas_release','-Atc','SELECT count(*) FROM atlas_registry.release_objects'))
    result['passed']=all([not h['local_demo'],checks['role_picker_http']==403,checks['password_login']==200,checks['saved_filter']==200,checks['session_after_restart']==200,checks['view_after_restart'],before==after,before[0]==200,not args.registry or result.get('registry_rows',0)>0])
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print('Compose check passed:',result['passed'])
    return 0 if result['passed'] else 1
if __name__=='__main__':raise SystemExit(main())

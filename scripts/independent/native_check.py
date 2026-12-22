"""Exercise a fresh local checkout through real HTTP, role sessions, process restarts and a restored DB."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.request import build_opener, HTTPCookieProcessor, Request

ROLES = ['admin','lead','executive','operations','contributor','reviewer','expert','qa','finance','client']
SLUGS = 'dashboard requirements projects workforce tasks review quality adjudication benchmark finance incidents datasets client assistant audit'.split()

def endpoint(client,url,data=None):
    req=Request(url, data=json.dumps(data).encode() if data is not None else None, headers={'Content-Type':'application/json'})
    try:
        with client.open(req,timeout=45) as response:
            return response.status, json.load(response)
    except HTTPError as e:
        return e.code, json.load(e)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--checkout',type=Path,default=Path('.'));p.add_argument('--output',type=Path,required=True)
    p.add_argument('--with-artifacts',action='store_true',help='Exercise independent recovery of completed report downloads')
    p.add_argument('--profile',default='tiny',choices=['tiny','demo'])
    args=p.parse_args(); repo=args.checkout.resolve();out=args.output.resolve();out.parent.mkdir(parents=True,exist_ok=True)
    revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()
    receipt={'platform':platform.platform(),'python':platform.python_version(),'revision':revision,'profile':args.profile,'commands':[],'checks':[]}
    files=subprocess.check_output(['git','ls-files','-co','--exclude-standard','-z','--','atlas','web/src','migrations','atlasctl.py','requirements.lock'],cwd=repo).decode().strip('\0').split('\0')
    signature=hashlib.sha256()
    for name in sorted(set(files)):
        path=repo/name
        if path.is_file():
            signature.update(name.encode()+b'\0'+hashlib.sha256(path.read_bytes()).digest())
    receipt['application_source_sha256']=signature.hexdigest()
    def save():out.write_text(json.dumps(receipt,indent=2)+'\n')
    def check(name,got,expected):
        receipt['checks'].append({'check':name,'actual':got,'expected':expected,'pass':got==expected});save()
    with tempfile.TemporaryDirectory(prefix='atlas-audit-') as tmp:
        root=Path(tmp)
        env={**os.environ,'ATLAS_DATA_DIR':str(root)}
        with socket.socket() as port_socket:
            port_socket.bind(('127.0.0.1',0));port=port_socket.getsockname()[1]
        url=f'http://127.0.0.1:{port}/api'
        def cli(command,*extra):
            now=time.perf_counter()
            r=subprocess.run([sys.executable,str(repo/'atlasctl.py'),command,'--name','audit','--port',str(port),*extra],cwd=repo,env=env,capture_output=True,text=True)
            receipt['commands'].append({'command':command,'returncode':r.returncode,'seconds':round(time.perf_counter()-now,3),'stderr_tail':r.stderr[-500:]});save()
            if r.returncode:raise RuntimeError(r.stderr[-1200:])
            return r.stdout
        def login(role):
            client=build_opener(HTTPCookieProcessor(CookieJar()))
            status,data=endpoint(client,url+'/demo-login',{'role':role})
            check(role+' sign-in',[status,data.get('user',{}).get('role')],[200,role])
            return client,data['user']
        db=root/'audit/atlas.sqlite'
        cli('demo','--profile',args.profile)
        try:
            # The published permission matrix is an independently consumable contract.
            rows=[line.split('|')[2:-1] for line in (repo/'docs/access.md').read_text().splitlines() if line.startswith('| ') and ('Yes' in line or '—' in line)][:15]
            with sqlite3.connect(db) as conn:
                for i,role in enumerate(ROLES):
                    client,user=login(role)
                    _,info=endpoint(client,url+'/me')
                    expected=[s for s,r in zip(SLUGS,rows,strict=True) if r[i].strip()=='Yes']
                    check(role+' navigation',sorted(x['slug'] for x in info['modules']),sorted(expected))
                    for s in SLUGS:
                        target='/dashboard' if s=='dashboard' else '/modules/'+s
                        status,_=endpoint(client,url+target+'?project_id=1')
                        check(role+' GET '+s,status,200 if s in expected else 403)
                    if role=='lead':lead=client
                    if role=='client':
                        want=[x[0] for x in conn.execute('SELECT id FROM projects WHERE client_id=? AND id IN (SELECT project_id FROM op_members WHERE user_id=?) ORDER BY id',(user['client_id'],user['id']))]
                        got=endpoint(client,url+'/projects')[1]['rows']
                        check('client project directory',[x['id'] for x in got],want)
                        foreign=conn.execute('SELECT id FROM projects WHERE client_id<>? LIMIT 1',(user['client_id'],)).fetchone()
                        if foreign:
                            for path in ['/modules/projects','/modules/requirements','/modules/client','/package/1','/insights']:
                                status=endpoint(client,url+path+f'?project_id={foreign[0]}')[0]
                                check('unassigned tenant '+path+' returned '+str(status),status in (403,404),True)
                        check('client milestone read-only',endpoint(client,url+'/modules/projects/actions/create',{'project_id':1,'title':'Synthetic fixture'})[0],403)
            check('anonymous task access',endpoint(build_opener(),url+'/modules/tasks?project_id=1')[0],401)
            marker='Independent restore fixture'
            check('persist scoped filter',endpoint(lead,url+'/views',{'name':marker,'project_id':1,'filters':{'cohort':'Harbor'}})[0],200)
            def readback(which,client):
                rows=endpoint(client,url+'/views?project_id=1')[1]['rows']
                check(which,[r['filters'] for r in rows if r['name']==marker],[{'cohort':'Harbor'}])
            if args.with_artifacts:
                status,job=endpoint(lead,url+'/jobs',{'project_id':1,'kind':'report','request_key':'disaster-recovery-fixture'})
                check('enqueue scoped report',status,200)
                artifact=f"/jobs/{job['id']}/report-data.json?project_id=1"
                deadline=time.monotonic()+90
                while time.monotonic()<deadline:
                    status,report=endpoint(lead,url+artifact)
                    if status==200:break
                    time.sleep(.2)
                check('original report is downloadable',status,200)
            cli('backup');cli('restore-test');cli('stop')
            cli('demo','--profile',args.profile);readback('same session after process restart',lead)
            cli('stop')
            # Replace only the fixture database with its SQLite online backup in this disposable directory.
            db.rename(db.with_name('before-restore.sqlite'))
            with sqlite3.connect(root/'audit/backup.sqlite') as original,sqlite3.connect(db) as restored:
                original.backup(restored)
                check('restored foreign keys',restored.execute('PRAGMA foreign_key_check').fetchall(),[])
                check('restored pages',restored.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            if args.with_artifacts:
                (root/'audit/jobs').rename(root/'discarded-fixture-job-files')
                # Use the version's documented recovery command when available.
                if (repo/'atlas/backup.py').exists():
                    cli('restore-artifacts')
            cli('demo','--profile',args.profile)
            recovered=login('lead')[0]
            readback('filter after restored DB boot',recovered)
            if args.with_artifacts:
                status,after=endpoint(recovered,url+artifact)
                check('restored report HTTP',status,200)
                check('restored report agrees with original',after==report,True)
        finally:cli('stop')
    receipt['passed']=all(x['pass'] for x in receipt['checks']);save()
    print(len(receipt['checks']),'checks;',sum(not x['pass'] for x in receipt['checks']),'mismatches')
    return 0 if receipt['passed'] else 1
if __name__=='__main__':raise SystemExit(main())

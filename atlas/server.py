"""Loopback-first FastAPI transport for the Atlas domain services."""
import asyncio
from collections import defaultdict, deque
from contextlib import asynccontextmanager, closing
from datetime import date
import io
import ipaddress
import json
import re
import logging
import sqlite3
import os
from pathlib import Path
import threading
import time
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from . import operations as ops
from . import jobs
from .insights import overview
from .runtime import ROOT, BANNER, credentials
from .world import connect

ROLES=['lead','executive','operations','contributor','reviewer','expert','qa','finance','client','admin']

def app_for(db_path,local_demo=False):
    db_path=Path(db_path); stopped=threading.Event(); throttle=defaultdict(deque); lock=threading.Lock()
    def worker():
        while not stopped.is_set():
            try:
                if jobs.work_once(db_path,stopped): continue
            except Exception: logging.exception('Local worker temporarily unavailable')
            stopped.wait(1)
    @asynccontextmanager
    async def lifespan(app):
        thread=threading.Thread(target=worker,name='atlas-jobs',daemon=True); thread.start()
        yield
        stopped.set(); await asyncio.to_thread(thread.join,2)
    app=FastAPI(title='Atlas Operations API',version='1.0.0',description=BANNER,lifespan=lifespan,docs_url=None,redoc_url=None)
    @app.middleware('http')
    async def boundary(req,call_next):
        host=req.url.hostname
        if host not in ('127.0.0.1','localhost','::1','testserver'): return JSONResponse({'detail':'Local host required'},status_code=403)
        if req.method not in ('GET','HEAD','OPTIONS'):
            origin=req.headers.get('origin')
            if origin and urlsplit(origin).netloc!=req.headers.get('host'): return JSONResponse({'detail':'Origin mismatch'},status_code=403)
            if req.headers.get('sec-fetch-site')=='cross-site': return JSONResponse({'detail':'Cross-site write denied'},status_code=403)
        response=await call_next(req)
        response.headers['X-Content-Type-Options']='nosniff'; response.headers['Referrer-Policy']='same-origin'
        response.headers['X-Frame-Options']='DENY'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; media-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
        if req.url.path.startswith('/api'): response.headers['Cache-Control']='no-store'
        return response
    @app.get('/api/health')
    def health():
        with closing(connect(str(db_path))) as c: c.execute('SELECT 1').fetchone()
        return {'status':'ready','instance':os.environ.get('ATLAS_INSTANCE','foreground'),'pid':os.getpid(),'local_demo':local_demo,'label':BANNER}
    def handle(req,path,body):
        if not isinstance(body,dict): return JSONResponse({'detail':'Expected a JSON object'},400)
        method=req.method; p='/'+path; params=dict(req.query_params); session=req.cookies.get('atlas_session')
        def error(status,msg): return JSONResponse({'detail':str(msg)},status_code=status)
        with closing(connect(str(db_path))) as c:
            try:
                if p in ('/login','/demo-login') and method=='POST':
                    key=req.client.host if req.client else 'local'; now=time.monotonic()
                    with lock:
                        times=throttle[key]
                        while times and times[0]<now-60: times.popleft()
                        if len(times)>=60: return error(429,'Too many sign-in attempts. Retry after one minute.')
                        times.append(now)
                    if p=='/demo-login':
                        if not local_demo or key not in ('127.0.0.1','::1','testclient'): return error(403,'Role chooser is available only in local demo mode')
                        body={**body,'password':credentials(db_path.parent)}
                    result=ops.dispatch(c,'POST','/login',{},body,None)
                    response=JSONResponse({'user':result['user']}); response.set_cookie('atlas_session',result['token'],httponly=True,samesite='strict',max_age=8*3600,path='/'); return response
                if p.startswith('/package/') and method=='GET':
                    from .downloads import open_release
                    from starlette.background import BackgroundTask
                    parts=path.split('/')
                    if len(parts)!=2 or not re.fullmatch(r'[1-9][0-9]{0,17}',parts[1]):return error(404,'Unknown package')
                    rid=int(parts[1]);meta,chunks=open_release(db_path,session,params.get('project_id',1),rid)
                    return StreamingResponse(chunks,media_type='application/zip',background=BackgroundTask(chunks.close),headers={'Content-Length':str(meta['bytes']),'ETag':'"'+meta['sha256']+'"','Content-Disposition':f'attachment; filename="atlas-release-{rid}-v{meta["version"]}.zip"'})
                if p.startswith('/fixtures/') and method=='GET':
                    ops.dispatch(c,'GET','/me',{}, {},session)
                    asset=p.rsplit('/',1)[-1]
                    if asset not in ('inspection.png','signal.wav'): return error(404,'Unknown fixture')
                    return FileResponse(ROOT/'fixtures/media'/asset)
                if p.startswith(('/dataset-workbench/','/briefs/','/incident-analysis/','/planning/','/finance-tools/','/research/')) or p in ('/portfolio','/dataset-workbench','/insights','/views','/snapshots','/extended-metrics','/jobs') or p.startswith('/jobs/'):
                    me=ops.dispatch(c,'GET','/me',{}, {},session)['user']; role=me['role']
                    projects=ops.dispatch(c,'GET','/projects',{}, {},session)['rows']; allowed={int(x['id']) for x in projects}
                    project=int(params.get('project_id') or body.get('project_id') or (projects[0]['id'] if projects else 0))
                    if project not in allowed: return error(403,'Project outside session scope')
                    if p=='/dataset-workbench' or p.startswith('/dataset-workbench/'):
                        from .dataset_workbench import request as dataset_request
                        action='overview' if p=='/dataset-workbench' else path.split('/')[1]
                        if method!=('GET' if action=='overview' else 'POST'):return error(405,'Invalid workbench request method')
                        result=dataset_request(c,me,project,action,params if method=='GET' else body)
                        c.commit();return result
                    if p.startswith('/briefs/'):
                        from .briefs import briefs
                        return briefs(c,me,project,path.split('/')[1],body,method)
                    if role in ('client','contributor','reviewer'): return error(403,'Internal analytics permission required')
                    if p.startswith('/incident-analysis/') and method=='GET':
                        from .world_diagnostics import diagnose
                        from .op_common import record
                        incident=record(c,'op_incidents',int(path.split('/')[1]),project)
                        if incident['batch'] not in ('Juniper','Meridian'): return {'interpretation':'Insufficient comparable history for this incident.'}
                        return diagnose(c,'within_cohort' if incident['batch']=='Juniper' else 'mix',[project] if incident['batch']=='Juniper' else sorted(allowed))
                    if p.startswith('/planning/'):
                        from .planning import workspace
                        return workspace(c,me,project,path.split('/')[1],body,method)
                    if p=='/extended-metrics' and method=='GET':
                        from .extended_metrics import extended_metrics
                        return extended_metrics(c,project,params)
                    if p=='/snapshots' and method in ('GET','POST'):
                        from .snapshots import snapshot
                        return snapshot(c,me,project,method,body if method=='POST' else params)
                    if p=='/views' and method in ('GET','POST'):
                        from .insights import saved_views
                        return saved_views(c,me,project,method,body)
                    if p.startswith('/finance-tools/'):
                        from .finance_tools import finance
                        result=finance(c,me,project,path.split('/')[1],body if method=='POST' else params,method)
                        if hasattr(result,'data'): return Response(result.data,media_type=result.mime,headers={'Content-Disposition':f'attachment; filename="{result.filename}"'})
                        return result
                    if p=='/portfolio' and method=='GET':
                        from .insights import portfolio
                        return portfolio(c,allowed,params)
                    if p=='/insights' and method=='GET': return overview(c,project,params.get('cutoff','2026-11-30'),int(params.get('months',6)),params)
                    if p=='/jobs' and method=='GET': return {'rows':[dict(r) for r in c.execute('SELECT id,kind,status,progress,tries,detail,created_at FROM app_jobs WHERE project_id=? AND owner=? ORDER BY id DESC LIMIT 100',(project,me['id']))]}
                    if p=='/jobs' and method=='POST':
                        if role not in ('admin','administrator','lead','qa','finance','operations'): return error(403,'Job operator required')
                        from .contracts import JobRequest
                        from pydantic import ValidationError
                        try: command=JobRequest.model_validate(body)
                        except ValidationError as exc:
                            field='.'.join(str(s) for s in exc.errors(include_input=False)[0]['loc'])
                            return error(422,'Invalid or missing job field: '+field)
                        kind=command.kind; payload=command.parameters
                        rights={'import':('lead','operations','admin'),'generate':('admin',),'audit':('lead','qa','admin'),'train':('lead','qa','admin'),'benchmark':('lead','qa','admin'),'simulate':('lead','finance','admin'),'report':('lead','finance','admin'),'validate':('lead','qa','admin')}
                        if role not in rights.get(kind,()):return error(403,'This job requires a different operator role')
                        if kind=='generate' and payload.get('profile') not in ('tiny','demo','full','stress'):return error(422,'Choose an explicit population profile')
                        if kind=='audit' and not str(payload.get('release_id','')).isdigit():return error(422,'Provide a release ID')
                        if kind=='import' and not isinstance(payload.get('csv'),str):return error(422,'Provide a CSV body')
                        job=jobs.enqueue(c,project,me['id'],kind,command.request_key,payload); return {'id':job['id'],'status':job['status']}
                    if p.startswith('/jobs/') and method=='GET':
                        segments=path.split('/')
                        if len(segments)!=3:return error(404,'Unknown download')
                        row=c.execute("SELECT id,tries,kind,status FROM app_jobs WHERE project_id=? AND owner=? AND id=?",(project,me['id'],int(segments[1]))).fetchone()
                        filename=segments[2]
                        from .backup import filenames
                        if not row or row['status']!='complete' or filename not in filenames(row['kind']):return error(404,'Completed artifact unavailable')
                        from .storage import LocalArtifactStore
                        store=LocalArtifactStore(db_path.parent/'jobs');key=f"{row['id']}/{row['tries']}/{filename}"
                        try:info=store.head(key)
                        except FileNotFoundError:return error(404,'Job artifact missing')
                        return StreamingResponse(store.chunks(key),media_type=info['mime'],headers={'Content-Disposition':f'attachment; filename="{filename}"','Content-Length':str(info['size']),'ETag':'"'+info['sha256']+'"'})
                    if p.startswith('/jobs/') and method=='POST':
                        segments=path.split('/')
                        if len(segments)!=3 or segments[2] not in ('cancel','retry'):return error(404,'Unknown job operation')
                        changed=(jobs.cancel if segments[2]=='cancel' else jobs.retry)(c,int(segments[1]),me['id'])
                        if not changed:return error(409,'Job is outside the permitted state or retry limit')
                        return {'message':'Job '+('cancelled' if segments[2]=='cancel' else 'queued for retry')}
                    if p.startswith('/research/') and method in ('GET','POST'):
                        action=path.split('/')[1]
                        if method=='GET' and action!='overview': return error(405,'Submit this action using POST')
                        from .research import research_request
                        return research_request(c,role,project,action,body,actor_id=me['id'])
                    return error(405,'Unsupported method')
                result=ops.dispatch(c,method,p,params,body,session); c.commit()
                if hasattr(result,'data') and hasattr(result,'filename'):
                    if p.startswith('/audio/') and result.mime=='audio/wav':
                        data=result.data; size=len(data); header=req.headers.get('range')
                        if not header:return Response(data,media_type=result.mime,headers={'Accept-Ranges':'bytes','Content-Disposition':'inline'})
                        bounds=re.fullmatch(r'bytes=(\d*)-(\d*)',header)
                        if not bounds or not any(bounds.groups()):return Response(status_code=416,headers={'Content-Range':f'bytes */{size}'})
                        first,last=bounds.groups()
                        lo=int(first) if first else max(0,size-int(last));hi=min(size-1,int(last)) if first and last else size-1
                        if not 0<=lo<=hi<size:return Response(status_code=416,headers={'Content-Range':f'bytes */{size}'})
                        return Response(data[lo:hi+1],status_code=206,media_type=result.mime,headers={'Content-Range':f'bytes {lo}-{hi}/{size}','Accept-Ranges':'bytes','Content-Disposition':'inline'})
                    return StreamingResponse(io.BytesIO(result.data),media_type=result.mime,headers={'Content-Disposition':'attachment; filename="'+Path(result.filename).name.replace('"','')+'"'})
                if p=='/logout':
                    response=JSONResponse(result); response.delete_cookie('atlas_session'); return response
                return result
            except ops.ApiError as exc: c.rollback(); return error(exc.status,str(exc))
            except sqlite3.IntegrityError: c.rollback(); return error(409,'A stored record conflicts with this change.')
            except PermissionError as exc: c.rollback(); return error(403,exc)
            except (ValueError,TypeError) as exc: c.rollback(); return error(422,exc)
    @app.api_route('/api/{path:path}',methods=['GET','POST'])
    async def api(req:Request,path:str):
        data=bytearray()
        async for chunk in req.stream():
            data.extend(chunk)
            if len(data)>1024*1024: return JSONResponse({'detail':'JSON request exceeds one MiB'},413)
        try: body=json.loads(data) if data else {}
        except (ValueError,UnicodeError): return JSONResponse({'detail':'Invalid JSON'},400)
        return await run_in_threadpool(handle,req,path,body)
    from .contracts import specification
    app.openapi=specification
    dist=ROOT/'web/dist'
    if dist.is_dir(): app.mount('/',StaticFiles(directory=dist,html=True),name='console')
    return app

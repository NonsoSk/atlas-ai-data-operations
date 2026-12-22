"""Build OpenAPI from the same action catalog consumed by the interactive forms."""
from .op_catalog import CAT,TITLES
from .runtime import BANNER
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class JobRequest(BaseModel):
    """External job envelope shared by live validation and the OpenAPI contract."""
    model_config=ConfigDict(coerce_numbers_to_str=True)
    project_id:int=Field(default=1,ge=1)
    kind:Literal['simulate','benchmark','train','report','validate','generate','import','audit']
    request_key:str=Field(min_length=1,max_length=128)
    parameters:dict=Field(default_factory=dict)

def specification():
    standard={'200':{'description':'Scoped JSON result or documented artifact'},'401':{'description':'Sign in'},'403':{'description':'Role or scope denied'},'409':{'description':'Stale revision, duplicate or failed prerequisite'},'422':{'description':'Invalid fields'}}
    def op(title,method='get',props=None,required=None,scoped=True):
        props=props or {};required=required or [];out={'summary':title,'responses':standard,'security':[{'session':[]}]}
        if method=='post':
            if scoped:props={'project_id':{'type':'integer'},'request_id':{'type':'string'},**props}
            out['requestBody']={'required':True,'content':{'application/json':{'schema':{'type':'object','properties':props,'required':required}}}}
        elif scoped:out['parameters']=[{'in':'query','name':'project_id','schema':{'type':'integer'},'description':'Authorized project ID'}]
        return {method:out}
    paths={}
    def add(path,*ops):
        paths[path]={}
        for operation in ops:paths[path].update(operation)
    add('/api/health',op('Read readiness',scoped=False));paths['/api/health']['get']['security']=[]
    for path,schema in [('login',{'role':{'type':'string'},'password':{'type':'string','format':'password'}}),('demo-login',{'role':{'type':'string'}})]:
        add('/api/'+path,op('Open session','post',schema,list(schema),False));paths['/api/'+path]['post']['security']=[]
    add('/api/logout',op('Revoke session','post',scoped=False));add('/api/me',op('Current identity and navigation',scoped=False));add('/api/projects',op('Authorized projects',scoped=False))
    for path in ['dashboard','insights','extended-metrics','portfolio','language','dataset-workbench']:add('/api/'+path,op('Read '+path))
    add('/api/dashboard-evidence',op('Paginated authorized source rows for a filtered metric'))
    paths['/api/dashboard-evidence']['get']['parameters'] += [dict(name='metric', **{'in':'query'}, required=True, schema={'type':'string','enum':['throughput','first_pass_yield','recognized_revenue','backlog_age']})] + [dict(name=k, **{'in':'query'}, schema={'type':'string'}) for k in ('client','domain','cohort','language','version','risk','start','end','page')]
    add('/api/views',op('Read saved scopes'),op('Save a dashboard scope','post',{'name':{'type':'string'},'filters':{'type':'object'}},['name','filters']))
    for mod,title in TITLES.items():
        if mod=='dashboard':continue
        base='/api/modules/'+mod;add(base,op('List '+title));add(base+'/{id}',op('Inspect '+title))
        for action in CAT.get(mod,[]):
            fields={};required=[]
            if action['where']=='detail':fields.update(record_id={'type':'integer'},version={'type':'integer'})
            for f in action['fields']:
                ty={'number':'number','json':'object'}.get(f['type'],'string')
                fields[f['key']]={'type':ty,'description':f['label']}
                if 'options' in f:fields[f['key']]['enum']=f['options']
                if f['required']:required.append(f['key'])
            add(base+'/actions/'+action['id'],op(action['label'],'post',fields,required))
    for action in ['overview','ask','simulate','benchmark_case','agreement','quality','risk_bands','disposition','scan','blind_trace','rate_trace','replay']:add('/api/research/'+action,op('Offline research '+action,'get' if action=='overview' else 'post'))
    for action in ('overview','request','approve','reverse','invoice','settle','invoice-pdf'):add('/api/finance-tools/'+action,op('Simulated finance '+action,'get' if action in ('overview','invoice-pdf') else 'post'))
    add('/api/jobs',op('List owned jobs'),op('Enqueue a durable job','post'));add('/api/jobs/{id}/cancel',op('Cancel an owned job','post'))
    paths['/api/jobs']['post']['requestBody']['content']['application/json']['schema']=JobRequest.model_json_schema()
    add('/api/package/{id}',op('Download a signed immutable release'));add('/api/attachments/{id}',op('Download authorized attachment'));add('/api/fixtures/{name}',op('Read a synthetic media fixture',scoped=False))
    add('/api/audio/{id}',op('Play consent-scoped audio with optional byte range'))
    add('/api/incident-analysis/{id}',op('Compare scoped case-mix and within-cohort windows'))
    add('/api/snapshots',op('Read immutable metric snapshots'),op('Freeze a named metric snapshot','post'))
    for prefix,names in {'briefs':['overview','draft','approve','package'],'planning':['board','risks','risk','update-risk','sprint','assign-sprint'],'dataset-workbench':['preview','seed-preview','commit','rollback','handoff']}.items():
        for name in names:add('/api/'+prefix+'/'+name,op(prefix+' '+name,'get' if name in ('overview','board','risks') else 'post'))
    add('/api/jobs/{id}/retry',op('Retry an owned failed or cancelled job','post'))
    add('/api/jobs/{id}/{name}',op('Download an owned completed job artifact'))
    for path,verbs in paths.items():
        for param,kind in [('id','integer'),('name','string')]:
            if '{'+param+'}' in path:
                for val in verbs.values():val.setdefault('parameters',[]).append({'name':param,'in':'path','required':True,'schema':{'type':kind}})
    return {'openapi':'3.1.0','info':{'title':'Atlas operations','version':'1.0.0','description':BANNER},'components':{'securitySchemes':{'session':{'type':'apiKey','in':'cookie','name':'atlas_session'}}},'paths':paths}

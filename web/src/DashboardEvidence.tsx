import React,{useState} from 'react';
import {useQuery,useQueryClient} from '@tanstack/react-query';
import {api,Badge,Busy,Err,human,money,Panel,Row,value} from './shared';

export function scopeLabel(project:number,filters:Row){
  const labels:Record<string,string>={domain:'Domain ID',client:'Client ID',version:'Guideline',start:'Created from',end:'Created through'};
  return ['Project '+project,...Object.entries(filters).filter(([,v])=>v).map(([k,v])=>(labels[k]||human(k))+' '+v)].join(' · ');
}

export function EvidenceDrawer({project,metric,filters,close}:{project:number,metric:string,filters:Row,close:()=>void}){
  const [page,setPage]=useState(1);
  const query=new URLSearchParams({...filters,project_id:String(project),metric,page:String(page)});
  const data=useQuery({queryKey:['dashboard-evidence',project,metric,filters,page],queryFn:()=>api('/dashboard-evidence?'+query)});
  const payload=data.data;
  return <Panel title="Metric source records" onClose={close}>
    <p className="scopeNote">{scopeLabel(project,filters)}</p>
    {data.error?<Err error={data.error} retry={data.refetch}/>:data.isPending?<Busy/>:<>
      <h3>{payload.label}</h3><p>{value(payload.total)} matching records · page {page}</p>
      {!payload.rows.length?<p className="empty">No records match this measure and scope.</p>:<div className="tablewrap"><table>
        <thead><tr><th>Source</th><th>Cohort</th><th>Guideline</th><th>{metric==='recognized_revenue'?'Amount':metric==='first_pass_yield'?'First pass':'State'}</th></tr></thead>
        <tbody>{payload.rows.map((r:Row)=><tr key={r.id}><td><a href={'#'+new URLSearchParams({view:payload.module,project:String(project),id:String(r.source_id)}).toString()}>#{r.id} · {r.title}</a></td>
          <td>{r.cohort||'Project posting'}</td><td>{r.guideline_version??'—'}</td><td>{metric==='recognized_revenue'?money(r.amount_cents/100):metric==='first_pass_yield'?(r.first_pass?'Yes':'No'):<Badge v={r.status}/>}</td></tr>)}</tbody>
      </table></div>}
      <div className="cardFoot"><button className="outline" disabled={page===1} onClick={()=>setPage(page-1)}>Previous records</button>
        <button className="outline" disabled={page*payload.page_size>=payload.total} onClick={()=>setPage(page+1)}>Next records</button></div>
    </>}
  </Panel>;
}

export function AlertAction({project,incident,filters,close}:{project:number,incident:number,filters:Row,close:()=>void}){
  const qc=useQueryClient();
  const record=useQuery({queryKey:['alert-source',project,incident],queryFn:()=>api('/modules/incidents/'+incident+'?project_id='+project)});
  const [err,error]=useState<Error|null>(null),[busy,setBusy]=useState(false),[saved,setSaved]=useState('');
  const [request,setRequest]=useState(()=>crypto.randomUUID());
  const r=record.data?.fields,canEdit=record.data?.actions?.some((a:Row)=>a.id==='remediate');
  const link='#'+new URLSearchParams({view:'incidents',project:String(project),id:String(incident)});
  async function submit(e:React.FormEvent<HTMLFormElement>){
    e.preventDefault();
    const fields=Object.fromEntries(new FormData(e.currentTarget));const title=String(fields.title);
    setBusy(true);error(null);
    try{
      await api('/modules/incidents/actions/remediate',{project_id:project,record_id:incident,version:r.version,request_id:request,...fields,
        owner_id:Number(fields.owner_id),reason:String(fields.reason)+' | Dashboard scope: '+scopeLabel(project,filters)});
      await qc.invalidateQueries();setRequest(crypto.randomUUID());setSaved(title);
    }catch(ex){error(ex as Error)}finally{setBusy(false)}
  }
  return <Panel title="Corrective action" onClose={close}>
    <p className="scopeNote">{scopeLabel(project,filters)}</p>
    {record.error?<Err error={record.error} retry={record.refetch}/>:record.isPending?<Busy/>:<>
      <p><a href={link}>Incident #{incident} · {r.title}</a></p><p>Affected cohort · {r.batch}</p>
      {saved&&<p role="status">Saved corrective action · {saved}</p>}
      {r.actions?.length>0&&<><h3>Assigned actions</h3><ul>{r.actions.map((a:Row,i:number)=><li key={i}><strong>{a.title}</strong> · owner #{a.owner_id} · due {a.due_at.slice(0,10)} · {a.status}</li>)}</ul></>}
      {!saved&&canEdit&&<form className="actionForm" onSubmit={submit}>
        <label>Action title<input name="title" required maxLength={120}/></label><label>Owner ID<input name="owner_id" type="number" min="1" required defaultValue={r.owner_id}/></label>
        <label>Action due date<input name="due_at" type="date" required defaultValue={r.due_at?.slice(0,10)}/></label>
        <label>Next client update<input name="next_update" type="date" required defaultValue={r.next_update?.slice(0,10)}/></label>
        <label>Evidence and reason<textarea name="reason" required maxLength={500}/></label>
        {err&&<Err error={err}/>}<button className="primary" disabled={busy}>Assign corrective action</button>
      </form>}
    </>}
  </Panel>;
}

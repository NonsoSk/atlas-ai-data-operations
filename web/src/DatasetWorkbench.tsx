import React, {useState} from 'react';
import {useQuery, useQueryClient} from '@tanstack/react-query';
import {api, Busy, Err, human, Panel, Row, value} from './shared';
import './workbench.css';

const labels: Record<string,string> = {external_id:'External ID', domain:'Domain name or ID', source_reference:'Source reference', prompt:'Prompt', answer:'Answer', task_id:'Accepted task ID', attempt_id:'Accepted attempt ID', split:'Proposed split', sample_id:'Verified language sample ID',currency:'Currency',time_unit:'Handling-time unit',created_at:'Source creation time',submitted_at:'Submission time'};
function Quarantine({rows}:{rows:Row[]}) {
  return rows.length ? <details><summary>{rows.length} quarantined {rows.length===1?'row':'rows'}</summary><div className="tablewrap"><table><thead><tr><th>Input row</th><th>Issue</th></tr></thead><tbody>{rows.map(r=><tr key={r.row_num}><td>{r.row_num}</td><td>{r.reason}</td></tr>)}</tbody></table></div></details> : null;
}
function Members({rows,project}:{rows:Row[],project:number}) {
  return <div className="tablewrap"><table><thead><tr><th>External ID</th><th>Source</th><th>Split</th><th>Lineage</th></tr></thead><tbody>{rows.map(r=><tr key={r.external_id}><td>{r.external_id}</td><td>{r.source_reference}</td><td>{r.split}</td><td>{r.task_id?<a href={'#view=tasks&project='+project+'&id='+r.task_id}>Task {r.task_id} · attempt {r.attempt_id}</a> :JSON.parse(r.lineage||'{}').sample_id?'Language sample '+JSON.parse(r.lineage).sample_id:'External candidate'}</td></tr>)}</tbody></table></div>;
}
function Workspace({project}:{project:number}) {
  const cache=useQueryClient();
  const [selected,select]=useState<number|null>(null),[page,setPage]=useState(1);
  const [mode,setMode]=useState(''),[name,setName]=useState('Evidence candidates'),[format,setFormat]=useState('csv');
  const [text,setText]=useState(''),[mapping,setMapping]=useState<Record<string,string>>({}),[cols,setCols]=useState<string[]>([]);
  const [mappingOpen,setMappingOpen]=useState(false);
  const [preview,setPreview]=useState<Row|null>(null),[limit,setLimit]=useState(100),[reason,setReason]=useState('');
  const [busy,setBusy]=useState(false),[error,setError]=useState<any>(null),[notice,setNotice]=useState('');
  const [requestKey,setKey]=useState(''),[releaseName,setReleaseName]=useState(''),[releaseScope,setReleaseScope]=useState('pilot');
  const path='/dataset-workbench?project_id='+project;
  const view=useQuery({queryKey:['dataset-workbench',project,selected,page],queryFn:()=>api(path+'&page='+page+(selected?'&version_id='+selected:''))});
  function open(kind:string) {
    setMode(kind);setReason('');setError(null);setNotice('');setPreview(null);setMapping({});setCols([]);setText('');
    setMappingOpen(false);setKey(crypto.randomUUID());
  }
  async function run(action:string,body:Row) {
    setBusy(true);setError(null);
    try {
      const result=await api('/dataset-workbench/'+action,{project_id:project,...body});
      if(action==='handoff') {
        setMode('');setNotice('Release '+result.release_id+' frozen for independent audit.');await cache.invalidateQueries({queryKey:['dataset-workbench',project]});
      } else if(action==='commit'||action==='rollback') {
        select(result.version_id);setPage(1);setNotice('Candidate version '+result.revision+' saved.');
        setMode('');await cache.invalidateQueries({queryKey:['dataset-workbench',project]});
      } else {
        setPreview(result);
        if(result.columns)setCols(result.columns);
        if(result.requires_mapping)setMappingOpen(true);
        await cache.invalidateQueries({queryKey:['dataset-workbench',project]});
      }
    } catch(e) {setError(e);}
    finally {setBusy(false);}
  }
  async function resume(id:number) {
    open('resume');setBusy(true);
    try {const r=await api(path+'&preview_id='+id);setPreview(r.resumed_preview);setName(r.resumed_preview.name);}
    catch(e){setError(e);}finally{setBusy(false);}
  }
  async function loadFile(event:React.ChangeEvent<HTMLInputElement>) {
    const file=event.target.files?.[0];if(!file)return;
    if(file.size>350000){setError(Error('Choose a file up to 350 KB.'));return;}
    try {setText(await file.text());setFormat(file.name.toLowerCase().endsWith('.jsonl')?'jsonl':'csv');setPreview(null);setCols([]);setMapping({});setError(null);}
    catch(e){setError(e);}
  }
  if(view.isPending)return <Busy/>;
  if(view.error)return <Err error={view.error} retry={view.refetch}/>;
  const d=view.data, current=d.selected, versions:Row[]=d.versions||[];
  const eligible=preview?.preview_id;
  return <section className="card research workbenchCard" aria-label="Candidate dataset workbench"><div className="cardHead"><div><h2>Candidate datasets</h2><p>Each version contains the records in its preview. Source groups stay together across splits.</p></div><small className="workbenchStatus">Synthetic data • Portfolio simulation</small></div>
    <div className="workbenchActions"><button className="primary" onClick={()=>open('import')}>Import records</button><button className="outline" onClick={()=>open('seed')}>Preview accepted work</button></div>
    {notice&&<p className="workbenchNotice" role="status">{notice}</p>}
    {d.previews?.length>0&&<details><summary>Your pending previews ({d.previews.length})</summary>{d.previews.map((p:Row)=><div key={p.id} className="evidenceRow"><span>{p.name} · {p.input_count} rows</span> <button className="textBtn" onClick={()=>resume(p.id)}>Resume preview {p.id}</button></div>)}</details>}
    {current?<><label className="workbenchSelector">Candidate version <select value={current.id} onChange={e=>{select(Number(e.target.value));setPage(1);}}>{versions.map(v=><option key={v.id} value={v.id}>{v.name} · v{v.revision} · {v.record_count} rows</option>)}</select></label>
      <p className="workbenchSummary">{current.record_count} records · {current.source_groups} {current.source_groups===1?'source':'sources'} · {current.linked_records} accepted attempt links</p>
      <p className="workbenchSummary">{['train','validation','test'].map(s=>human(s)+' '+(current.split_counts[s]||0)).join(' · ')}</p>
      <Members rows={current.records} project={project}/>
      {current.record_count>current.page_size&&<div className="cardFoot"><span>Page {page}</span><button className="outline" disabled={page===1} onClick={()=>setPage(page-1)}>Previous</button><button className="outline" disabled={page*current.page_size>=current.record_count} onClick={()=>setPage(page+1)}>Next</button></div>}
      <details><summary>Domain coverage</summary><div className="tablewrap"><table><thead><tr><th>Domain</th><th>Candidate rows</th><th>Project target</th></tr></thead><tbody>{current.coverage.filter((r:Row)=>r.records||r.project_target).map((r:Row)=><tr key={r.id}><td>{r.name}</td><td>{r.records}</td><td>{value(r.project_target)}</td></tr>)}</tbody></table></div></details>
      <Quarantine rows={current.quarantine}/><details><summary>Version history</summary>{versions.filter(v=>v.name===current.name).map(v=><p key={v.id}>v{v.revision} · {value(v.created_at)} · {v.reason}{v.restored_from?' · restored snapshot #'+v.restored_from:''}</p>)}<small>Selected SHA-256 {current.sha256}</small></details>
      {current.release&&<p className="workbenchSummary"><a href={'#view=datasets&project='+project+'&id='+current.release.release_id}>Inspect frozen release {current.release.release_id}</a> · {current.release.split_changes} records reassigned under contract split rules</p>}
      {current.can_handoff&&current.linked_records>0&&<div className="workbenchActions"><button className="outline" onClick={()=>{open('handoff');setReleaseName(current.name+' v'+current.revision);setReleaseScope('pilot');}}>Prepare release handoff</button></div>}
      {current.head!==current.id&&<button className="outline" onClick={()=>open('rollback')}>Restore selected version</button>}
    </>:<p className="empty">Import a file or select accepted work to create the first candidate version.</p>}
    {mode&&<Panel title={mode==='handoff'?'Freeze candidate handoff':mode==='rollback'?'Restore candidate version':mode==='seed'?'Preview accepted work':mode==='resume'?'Saved import preview':'Import candidate records'} onClose={()=>setMode('')}>
      {mode==='handoff'?<><p>Freeze {current.name} v{current.revision} for independent audit. Contract split rules keep both source and template groups together.</p>
          <label>Release name<input value={releaseName} maxLength={120} onChange={e=>setReleaseName(e.target.value)}/></label>
          <label>Release quota scope<select value={releaseScope} onChange={e=>setReleaseScope(e.target.value)}><option value="pilot">Evidence pilot</option><option value="contract">Full contract</option></select></label>
          <label>Handoff reason<textarea value={reason} onChange={e=>setReason(e.target.value)}/></label>
          <button className="primary" disabled={busy||!releaseName.trim()||reason.trim().length<3} onClick={()=>run('handoff',{version_id:current.id,release_name:releaseName,scope:releaseScope,reason,request_key:requestKey})}>Freeze for independent audit</button></>:
       mode==='rollback'?<><p>Restore v{current.revision} of {current.name} as a new version in its history.</p><label>Reason<textarea value={reason} onChange={e=>setReason(e.target.value)}/></label><button className="primary" disabled={busy||reason.trim().length<3} onClick={()=>run('rollback',{version_id:current.id,expected_head:current.head,reason,request_key:requestKey})}>Restore version</button></>:
      <>{mode!=='resume'&&<><label>Dataset name<input value={name} maxLength={80} onChange={e=>{setName(e.target.value);setPreview(null);}}/></label>
        {mode==='seed'?<label>Accepted work items (1–500)<input type="number" min={1} max={500} value={limit} onChange={e=>{setLimit(Number(e.target.value));setPreview(null);}}/></label>:
        <><label>Source file<input type="file" accept=".csv,.jsonl,text/csv,application/x-ndjson" onChange={loadFile}/></label>
          <label>Format<select value={format} onChange={e=>{setFormat(e.target.value);setPreview(null);setCols([]);}}><option value="csv">CSV</option><option value="jsonl">JSONL</option></select></label>
          <label>File contents<textarea rows={5} value={text} onChange={e=>{setText(e.target.value);setPreview(null);setCols([]);setMapping({});}} placeholder="external_id,domain,source_reference,prompt,answer"/></label>
          {cols.length>0&&<details open={mappingOpen} onToggle={e=>setMappingOpen(e.currentTarget.open)}><summary>Column mapping</summary><div className="researchInputs">{Object.entries(labels).map(([k,n])=><label key={k}>{n}{d.required_fields.includes(k)?' *':''}<select value={mapping[k]??(cols.includes(k)?k:'')} onChange={e=>{const v=e.target.value;setMapping(m=>{const next={...m};if(v)next[k]=v;else delete next[k];return next;});setPreview(null);}}><option value="">Choose field</option>{cols.map(col=><option key={col}>{col}</option>)}</select></label>)}</div></details>}
        </>}
        <button className="outline" disabled={busy||!name.trim()||(mode==='import'&&!text.trim())} onClick={()=>run(mode==='seed'?'seed-preview':'preview',mode==='seed'?{name,limit}:{name,format,text,mapping})}>Preview candidate rows</button></>}
        {preview?.requires_mapping&&<p role="status">Map {preview.missing.map((s:string)=>labels[s]).join(', ')} and preview again.</p>}
        {eligible&&<><h3>Preview {eligible}</h3><p>{preview.valid_count} eligible of {preview.input_count} input rows. {preview.quarantine.length} quarantined.</p>
          <p>{preview.proposed_cross_split_groups} {preview.proposed_cross_split_groups===1?'source group crossed':'source groups crossed'} proposed splits. {preview.grouped_cross_split_groups} cross the grouped split.</p>
          <Members rows={preview.sample} project={project}/><Quarantine rows={preview.quarantine}/>
          <label>Version note<textarea value={reason} onChange={e=>setReason(e.target.value)} placeholder="Describe this source or correction."/></label>
          <button className="primary" disabled={busy||!preview.valid_count||reason.trim().length<3} onClick={()=>run('commit',{preview_id:eligible,reason,request_key:requestKey})}>Save candidate version</button></>}
      </>}
      {busy&&<p role="status">Processing candidate records…</p>}{error&&<Err error={error}/>}
    </Panel>}
  </section>;
}
export default function DatasetWorkbench({project}:{project:number}) {
  const me=useQuery({queryKey:['me'],queryFn:()=>api('/me')});
  if(!['admin','lead','operations','qa'].includes(me.data?.user?.role))return null;
  return <Workspace key={project} project={project}/>;
}

import React,{useState} from 'react';
import {useQuery} from '@tanstack/react-query';
import {api,Row,Err,Busy,DataView} from './shared';
export default function Investigation({project,id}:{project:number,id:number}){
 const [active,load]=useState(false);const q=useQuery({queryKey:['analysis',project,id],queryFn:()=>api('/incident-analysis/'+id+'?project_id='+project),enabled:active});
 return <section className="studio"><h3>Compare incident windows</h3>{!active?<button className="outline" onClick={()=>load(true)}>Run matched-slice investigation</button>:q.error?<Err error={q.error} retry={q.refetch}/>:q.isPending?<Busy/>:<><p>{q.data.interpretation}</p><DataView data={{windows:q.data.windows,decomposition:q.data.decomposition,guideline_counts:q.data.guideline_counts}}/>{q.data.source_examples?.map((r:Row,i:number)=><a key={i} className="textBtn" href={'#view=tasks&project='+r.project_id+'&id='+r.task_id}>Inspect task #{r.task_id}</a>)}</>}</section>
}

import React,{useEffect,useRef,useState} from "react";
import {useQueryClient} from "@tanstack/react-query";
import {api,Err,human,Row} from "./shared";
import "./annotation.css";

type Box=[number,number,number,number];
type Candidate={id:string,text:string};
type AnnotationDraft={kind:string,reference:string,note:string,confidence:number,box:Box|null,range:[number,number],selection:string,score:number,classification?:string,chartAnswer?:string};
const anchors=["Unsupported or incorrect","Partially supported","Complete and supported"];

export function presented(candidates:Candidate[],user:number,attempt:number):Candidate[]{
  const copy=candidates.map(c=>({...c}));
  let s=(Math.imul(user+31,1597334677)^Math.imul(attempt+7,3812015801))>>>0;
  // The assignment is reproducible for the same reviewer and item, independent of a vote.
  for(let i=copy.length-1;i>0;i--){s=(Math.imul(s^(s>>>15),2246822507)+3266489909)>>>0;const j=s%(i+1);[copy[i],copy[j]]=[copy[j],copy[i]]}
  return copy;
}
export function normalBox(x1:number,y1:number,x2:number,y2:number):Box{
  const bound=(n:number)=>Math.round(Math.max(0,Math.min(1,n))*10000)/10000;
  return [bound(Math.min(x1,x2)),bound(Math.min(y1,y2)),bound(Math.max(x1,x2)),bound(Math.max(y1,y2))];
}
function Region({url,box,change}:{url:string,box:Box|null,change:(b:Box)=>void}){
  const start=useRef<[number,number]|null>(null);
  const [zoom,setZoom]=useState(1);
  const pos=(e:React.PointerEvent)=>{const r=e.currentTarget.getBoundingClientRect();return [(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height] as [number,number]};
  const values=box??[0,0,0,0];
  return <><label>Image zoom<select value={zoom} onChange={e=>setZoom(+e.target.value)}>{[1,1.5,2].map(n=><option key={n} value={n}>{n*100}%</option>)}</select></label>
    <div className="annotationViewport"><div className="regionCanvas" style={{width:240*zoom}} onPointerDown={e=>{start.current=pos(e);e.currentTarget.setPointerCapture(e.pointerId)}}
      onPointerMove={e=>{if(start.current){const [x,y]=pos(e);change(normalBox(...start.current,x,y))}}}
      onPointerUp={e=>{if(start.current){const [x,y]=pos(e);change(normalBox(...start.current,x,y));start.current=null}}} onPointerCancel={()=>{start.current=null}}>
      <img src={url} alt="Inspection panel. Drag to select a region or enter bounds below." draggable={false}/>
      {box&&<span className="regionBounds" style={{left:box[0]*100+"%",top:box[1]*100+"%",width:(box[2]-box[0])*100+"%",height:(box[3]-box[1])*100+"%"}}/>}</div></div>
    <div className="coordInputs">{["Left","Top","Right","Bottom"].map((label,i)=><label key={label}>{label}<input type="number" min="0" max="1" step=".0001" value={values[i]}
      onChange={e=>{const next=[...values] as Box;next[i]=Number(e.target.value);change(next)}}/></label>)}</div></>;
}
function Segment({src,frames,interval,change}:{src?:string,frames?:Row[],interval:[number,number],change:(r:[number,number])=>void}){
  const audio=useRef<HTMLAudioElement>(null);
  const [duration,setDuration]=useState(0),[cursor,setCursor]=useState(0);
  const end=frames?.at(-1)?.ms??duration;
  function seek(n:number){setCursor(n);if(audio.current&&Number.isFinite(audio.current.duration))audio.current.currentTime=n/1000}
  const frame=frames?.filter(x=>x.ms<=cursor).at(-1);
  return <>{src&&<audio ref={audio} controls preload="metadata" src={src} aria-label="Segment source recording"
    onLoadedMetadata={()=>setDuration(Math.round(1000*(audio.current?.duration||0)))} onTimeUpdate={()=>setCursor(Math.round(1000*(audio.current?.currentTime||0)))}/>}
    {frame&&<p><b>{frame.state}</b> · {frame.action}</p>}<label>Playhead ({cursor} ms)<input type="range" min="0" max={end||1} value={cursor} step="1" onChange={e=>seek(+e.target.value)}/></label>
    <div className="coordInputs">{["Start","End"].map((s,i)=><label key={s}>{s} (ms)<input type="number" min="0" max={end||undefined} step="1" value={interval[i]} onChange={e=>{const n:[number,number]=[...interval];n[i]=+e.target.value;change(n)}}/>
      <button type="button" className="textBtn" onClick={()=>{const n:[number,number]=[...interval];n[i]=cursor;change(n)}}>Set {s.toLowerCase()} at playhead</button></label>)}</div></>;
}
function sourceText(source:Row){
  if(typeof source.text==="string")return source.text;
  if(Array.isArray(source.passages))return source.passages.join("\n");
  if(source.policy)return [source.policy,"Receipt: "+source.receipt,"Approval: "+source.approval].join("\n");
  if(source.rows)return JSON.stringify(source.rows,null,2);
  return [source.instruction,source.source_reference].filter(Boolean).join("\n");
}

export default function Annotate({project,record,fields}:{project:number,record:number,fields:Row}){
  const qc=useQueryClient();
  const uid=qc.getQueryData<Row>(["me"])?.user?.id;
  const src:Row=fields.source?.source||fields.source||{};
  const mode=fields.kind||fields.source?.kind;
  const text=sourceText(src), candidates:Candidate[]=Array.isArray(src.candidates)?presented(src.candidates,uid,record):[];
  const kinds=Array.from(new Set([mode,text&&"evidence spans",text&&"text classification",candidates.length>=2&&"pairwise preference",
    src.cells&&"spreadsheet",src.observations&&"chart QA",src.media?.endsWith("inspection.png")&&"image regions",src.media?.endsWith("signal.wav")&&"audio segments",
    src.frames&&"screen actions","scoring rubric"].filter(Boolean))) as string[];
  const cacheKey="atlas:annotation:"+project+":"+record+":"+uid;
  const [draft,setDraft]=useState<AnnotationDraft>(()=>{
    try{const d=JSON.parse(sessionStorage.getItem(cacheKey)||"null");if(d&&kinds.includes(d.kind))return d}catch{}
    return {kind:kinds[0],reference:"",note:"",confidence:75,box:null,range:[0,0],selection:"",score:1};
  });
  const [busy,setBusy]=useState(false),[message,setMessage]=useState(""),[err,error]=useState<any>(),[closed,close]=useState(false);
  const change=(props:Partial<AnnotationDraft>)=>{setMessage("");setDraft(d=>({...d,...props}))};
  useEffect(()=>{try{sessionStorage.setItem(cacheKey,JSON.stringify(draft))}catch{}},[draft,cacheKey]);
  const {kind,range,box}=draft;
  const evidence=kind==="image regions"?box?.join(",")||"":["audio segments","screen actions","evidence spans"].includes(kind)?range.join("-"):
    kind==="pairwise preference"?src.file+"#"+draft.selection:kind==="scoring rubric"?"rubric-v"+(fields.attempt?.rubric_version||fields.rubric_version||1):draft.reference.trim();
  const missing=kind==="image regions"&&!src.media||kind==="audio segments"&&!src.media||kind==="screen actions"&&!src.frames?.length||
    kind==="pairwise preference"&&candidates.length<2||kind==="evidence spans"&&!text;
  const valid=!!evidence&&!!draft.note.trim()&&!missing&&
    (kind!=="image regions"||!!box&&(box[0]>=0&&box[1]>=0&&box[0]<box[2]&&box[1]<box[3]&&box[2]<=1&&box[3]<=1))&&
    (!["audio segments","screen actions","evidence spans"].includes(kind)||range[0]>=0&&range[1]>range[0])&&
    (kind!=="audio segments"||range[1]<=(src.duration_ms??600))&&(kind!=="screen actions"||range[1]<=src.frames?.at(-1)?.ms)&&
    (kind!=="chart QA"||!!draft.chartAnswer?.trim())&&(kind!=="evidence spans"||range[1]<=Array.from(text).length)&&(kind!=="pairwise preference"||!!draft.selection);
  async function save(action:"annotate"|"abstain"|"escalate"){
    setBusy(true);error(null);
    const valuePayload={rationale:draft.note,source_file:src.file,kind,...(kind==="scoring rubric"?{score:draft.score,anchor:anchors[draft.score]}:{}),
      ...(kind==="text classification"?{classification:draft.classification||"Supported"}:{}),
      ...(kind==="chart QA"?{answer:draft.chartAnswer}:{}),
      ...(kind==="pairwise preference"?{chosen:draft.selection,presentation:candidates.map(c=>c.id)}:{}),
      ...(kind==="evidence spans"?{unit:"Unicode code point",quote:Array.from(text).slice(...range).join("")}:{}),
      ...(["audio segments","screen actions"].includes(kind)?{unit:"milliseconds"}:{})};
    try{
      const path=action==="abstain"?"vote":action;
      const response=await api("/modules/review/actions/"+path,{project_id:project,record_id:record,request_id:crypto.randomUUID(),kind,
        reference:evidence,value:JSON.stringify(valuePayload),confidence:draft.confidence,decision:"abstain",evidence:evidence||src.file||"Source unavailable",reason:draft.note});
      setMessage(response.message);if(action!=="annotate"){close(true);sessionStorage.removeItem(cacheKey)}
      await qc.invalidateQueries({queryKey:["detail","review",project,record]});await qc.invalidateQueries({queryKey:["module","review",project]});
    }catch(e){error(e)}finally{setBusy(false)}
  }
  if(closed)return <div role="status" className="studio">{message}</div>;
  return <section className="studio annotationEditor"><h3>Evidence annotation</h3><small>Synthetic data • Portfolio simulation</small>
    <label>Annotation type<select value={kind} onChange={e=>change({kind:e.target.value,reference:"",range:[0,0],selection:""})}>{kinds.map(k=><option key={k} value={k}>{human(k)}</option>)}</select></label>
    {missing?<p role="status">This source version lacks the required material. Escalate with a reason or choose a supported evidence type.</p>:
      kind==="image regions"?<Region url={src.media} box={box} change={b=>change({box:b})}/>:
      kind==="audio segments"||kind==="screen actions"?<Segment src={kind==="audio segments"?src.media:undefined} frames={src.frames} interval={range} change={r=>change({range:r})}/>:
      kind==="evidence spans"?<><label>Select an evidence span<textarea readOnly value={text} rows={5} onSelect={e=>{const el=e.currentTarget;
        change({range:[Array.from(text.slice(0,el.selectionStart)).length,Array.from(text.slice(0,el.selectionEnd)).length]})}}/></label>
        <p className="muted">Selected characters {range[0]}–{range[1]}</p></>:
      kind==="pairwise preference"?<fieldset><legend>Preferred answer</legend>{candidates.map((c,i)=><label key={c.id}><input type="radio" name={"candidate-"+record} value={c.id} checked={draft.selection===c.id} onChange={()=>change({selection:c.id})}/>Option {i+1} · {c.text}</label>)}</fieldset>:
      kind==="scoring rubric"?<><p>{fields.scoring_anchors?.[0]?.rubric||"Use the rubric version assigned to this task."}</p><label>Evidence support score<select value={draft.score} onChange={e=>change({score:+e.target.value})}>{anchors.map((s,i)=><option key={i} value={i}>{i} · {s}</option>)}</select></label></>:
      <label>Source reference<input value={draft.reference} onChange={e=>change({reference:e.target.value})} placeholder={kind==="spreadsheet"?"Sheet and cell range":kind==="chart QA"?"Observation or chart axis":"Passage or row identifier"}/></label>}
    {kind==="text classification"&&<label>Claim classification<select value={draft.classification||"Supported"} onChange={e=>change({classification:e.target.value})}>
      {["Supported","Contradicted","Insufficient evidence"].map(x=><option key={x}>{x}</option>)}</select></label>}
    {kind==="chart QA"&&<label>Answer from the chart<input value={draft.chartAnswer||""} onChange={e=>change({chartAnswer:e.target.value})}/></label>}
    <label>Confidence ({draft.confidence}%)<input type="range" min="0" max="100" value={draft.confidence} onChange={e=>change({confidence:+e.target.value})}/></label>
    <label>Evidence rationale<textarea rows={2} value={draft.note} onChange={e=>change({note:e.target.value})}/></label>
    <p className="muted">Unsubmitted edits recover in this tab.</p><div className="annotationActions">
      <button className="primary" disabled={busy||!valid} onClick={()=>save("annotate")}>Save evidence annotation</button>
      <button className="outline" disabled={busy||!draft.note.trim()} onClick={()=>save("abstain")}>Abstain</button>
      <button className="outline" disabled={busy||!draft.note.trim()} onClick={()=>save("escalate")}>Escalate to expert</button>
    </div>{err&&<Err error={err}/>}<p role="status">{message}</p></section>;
}

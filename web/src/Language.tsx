import React,{useEffect,useRef,useState} from 'react';
import {useQuery,useQueryClient} from '@tanstack/react-query';
import {AudioLines,ChevronRight,Mic,PauseCircle,Plus,Upload} from 'lucide-react';
import {api,Busy,DataView,Err,Panel,Row} from './shared';

function pcmFile(parts:Float32Array[],rate:number):File {
  const length=parts.reduce((sum,x)=>sum+x.length,0), joined=new Float32Array(length);
  let start=0;
  for(const chunk of parts){joined.set(chunk,start);start+=chunk.length}
  const outRate=16000,n=Math.floor(length*outRate/rate),buffer=new ArrayBuffer(44+n*2),view=new DataViewNative(buffer);
  const str=(offset:number,s:string)=>[...s].forEach((x,i)=>view.setUint8(offset+i,x.charCodeAt(0)));
  str(0,'RIFF');view.setUint32(4,36+2*n,true);str(8,'WAVE');str(12,'fmt ');view.setUint32(16,16,true);view.setUint16(20,1,true);view.setUint16(22,1,true);view.setUint32(24,outRate,true);view.setUint32(28,outRate*2,true);view.setUint16(32,2,true);view.setUint16(34,16,true);str(36,'data');view.setUint32(40,n*2,true);
  for(let j=0;j<n;j++){const value=joined[Math.floor(j*rate/outRate)];view.setInt16(44+j*2,Math.round(Math.max(-1,Math.min(1,value))*32767),true)}
  return new File([buffer],'captured-sample.wav',{type:'audio/wav'});
}
const DataViewNative=globalThis.DataView;
async function encode(file:File){if(file.size>512000)throw Error('Choose a PCM WAV no larger than 512 KB.');const b=new Uint8Array(await file.arrayBuffer());let s='';for(let i=0;i<b.length;i+=8192)s+=String.fromCharCode(...b.subarray(i,i+8192));return btoa(s)}
type Save=(action:string,body:Row)=>Promise<Row>;
function Capture({speakers,save,onClose}:{speakers:Row[],save:Save,onClose:()=>void}){
 const [file,choose]=useState<File|null>(null),[recording,record]=useState(false),[stage,setStage]=useState(''),[err,error]=useState<any>(),[busy,work]=useState(false);
 const stop=useRef<null|((save:boolean)=>void)>(null);
 useEffect(()=>()=>{stop.current?.(false)},[]);
 async function begin(){
  let stream:MediaStream|undefined;
  try{
    error(null);setStage('Requesting microphone access…');
    stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1},video:false});
    const mime=['audio/webm;codecs=opus','audio/mp4','audio/webm'].find(t=>MediaRecorder.isTypeSupported(t));
    const recorder=new MediaRecorder(stream,mime?{mimeType:mime}:undefined),chunks:BlobPart[]=[];
    let keep=true;
    recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)};
    recorder.onstop=async()=>{
      stream?.getTracks().forEach(t=>t.stop());stop.current=null;
      if(!keep)return;
      try{
        setStage('Encoding local PCM audio…');
        const audio=await new OfflineAudioContext(1,16000,16000).decodeAudioData(await new Blob(chunks,{type:recorder.mimeType}).arrayBuffer());
        choose(pcmFile([audio.getChannelData(0)],audio.sampleRate));
      }catch(ex){error(ex)}finally{setStage('')}
    };
    recorder.start();record(true);setStage('');
    const timer=window.setTimeout(()=>stop.current?.(true),10000);
    stop.current=(save)=>{keep=save;window.clearTimeout(timer);if(recorder.state!=='inactive')recorder.stop();if(save)record(false)};
  }catch(e){stream?.getTracks().forEach(t=>t.stop());error(e);record(false);setStage('')}
 }
 return <Panel title="Collect a language sample" onClose={onClose}><form onSubmit={async e=>{e.preventDefault();const body=Object.fromEntries(new FormData(e.currentTarget));try{work(true);error(null);if(!file)throw Error('Choose a WAV file or record a clip.');await save('sample',{...body,speaker_id:Number(body.speaker_id),required_reviews:2,source:file.name,audio_base64:await encode(file)});onClose()}catch(ex){error(ex)}finally{work(false)}}}>
 <label>Speaker with active consent<select name="speaker_id" required>{speakers.map(s=><option key={s.id} value={s.id}>{s.alias} · {s.language} · consent v{s.consent_version}</option>)}</select></label>
 <label>PCM WAV file<input aria-label="PCM WAV file" type="file" accept="audio/wav,.wav" onChange={e=>choose(e.target.files?.[0]||null)}/></label>
 <button type="button" className="outline" disabled={Boolean(stage)} onClick={()=>recording?stop.current?.(true):void begin()}>{recording?<PauseCircle size={15}/>:<Mic size={15}/>} {recording?'Stop recording':'Record up to 10 seconds'}</button><p role="status">{recording?'Recording from the selected microphone…':stage?stage:file?file.name+' · '+file.size.toLocaleString()+' bytes':'The recording stays on this local workspace.'}</p>
 {['transcript','translation','intent'].map(k=><label key={k}>{k.charAt(0).toUpperCase()+k.slice(1)}<input name={k} required maxLength={3000}/></label>)}
 {err&&<Err error={err}/>}<button className="primary" disabled={busy||recording||!speakers.length}><Upload size={15}/>Save sample</button></form></Panel>
}
export default function Language({project,role}:{project:number,role?:string}){
 const qc=useQueryClient(),[tab,show]=useState('Samples'),[mode,setMode]=useState(''),[active,setActive]=useState<number|undefined>(),[msg,message]=useState(''),[err,error]=useState<any>(),[busy,work]=useState(false);
 const me=useQuery({queryKey:['me'],queryFn:()=>api('/me')});
 const current=role||me.data?.user?.role,query=useQuery({queryKey:['language',project,current],queryFn:()=>api('/language?project_id='+project)});
 const data=query.data||{},samples:Row[]=data.samples||[],speakers:Row[]=data.speakers||[],eligible=speakers.filter(x=>x.consent_status==='active'),sample=samples.find(s=>s.id===active);
 useEffect(()=>{setMode('');setActive(undefined);message('');error(null)},[project,current]);
 async function save(action:string,values:Row){const r=await api('/modules/datasets/actions/'+action,{project_id:project,...values,request_id:crypto.randomUUID()});await qc.invalidateQueries({queryKey:['language',project]});await qc.invalidateQueries({queryKey:['module','datasets',project]});message(r.message);return r;}
 async function form(e:React.FormEvent<HTMLFormElement>,action:string,extra:Row={},close=true){
  e.preventDefault();const values=Object.fromEntries(new FormData(e.currentTarget));try{work(true);error(null);await save(action,{...values,...extra});if(close)setMode('')}catch(ex){error(ex)}finally{work(false)}
 }
 const formError=err?<Err error={err}/>:null;
 return <section className="card"><div className="cardHead"><div><h2><AudioLines size={19}/> Language collection</h2><p>Consent, speaker-disjoint splits and independent transcript review.</p></div><button className="outline" onClick={()=>{error(null);setMode('speaker')}}><Plus size={15}/>Register speaker</button></div>
 {query.isPending?<Busy/>:query.error?<Err error={query.error} retry={query.refetch}/>:<><div className="actionStrip">{['Samples','Speakers','Coverage'].map(x=><button key={x} aria-pressed={tab===x} className="textBtn" onClick={()=>show(x)}>{x}</button>)}<button className="outline" disabled={!eligible.length} onClick={()=>{error(null);setMode('capture')}}><Mic size={15}/>Collect audio</button></div>
 {tab==='Samples'?<div className="tablewrap"><table><thead><tr><th>Sample</th><th>Language</th><th>Intent</th><th>Review</th><th>Source</th></tr></thead><tbody>{samples.map(s=><tr key={s.id}><td>#{s.id} · {s.alias}</td><td>{s.language}</td><td>{s.intent}</td><td>{s.status}</td><td><button className="textBtn" onClick={()=>{setActive(s.id);setMode('sample');error(null)}}>Inspect<ChevronRight size={13}/></button></td></tr>)}</tbody></table>{!samples.length&&<p className="empty">No active-consent samples in your scope.</p>}</div>:tab==='Speakers'?<div className="tablewrap"><table><thead><tr><th>Speaker</th><th>Language</th><th>Split</th><th>Consent</th><th>Purpose</th><th>Client delivery and transfer</th></tr></thead><tbody>{speakers.map(s=><tr key={s.id}><td>#{s.id} · {s.alias}</td><td>{s.language}</td><td>{s.split}</td><td>{s.consent_status} · v{s.consent_version}</td><td>{s.purpose}</td><td>{s.client_release_consent?"Permitted":"Withheld"}</td></tr>)}</tbody></table></div>:<div className="tablewrap"><table><thead><tr><th>Language</th><th>Split</th><th>Consenting speakers</th></tr></thead><tbody>{(data.coverage||[]).map((r:Row,i:number)=><tr key={i}><td>{r.language}</td><td>{r.split||'Empty collection'}</td><td>{r.speakers}</td></tr>)}</tbody></table><details><summary>Consented demographic coverage</summary><DataView data={data.opt_in_demographics}/></details></div>}
 <div className="cardFoot"><small>{msg||data.scope}</small></div></>}
 {mode==='capture'&&<Capture speakers={eligible} save={save} onClose={()=>setMode('')}/>}
 {mode==='speaker'&&<Panel title="Register a speaker" onClose={()=>setMode('')}><form onSubmit={e=>form(e,'speaker')}>
 {['alias','language','dialect','purpose'].map(k=><label key={k}>{k==='alias'?'Pseudonymous speaker alias':k.charAt(0).toUpperCase()+k.slice(1)}<input required name={k}/></label>)}<label>Collection type<select name="collection_kind"><option>synthetic fixture</option><option>participant collection</option></select></label><label>Consent version<input required type="number" min={1} defaultValue={1} name="consent_version"/></label><label><input type="checkbox" name="client_release_consent" value="yes"/> Speaker permits this project to include the sample in client deliveries and transferable project archives for the stated purpose</label><label><input type="checkbox" name="coverage_opt_in" value="yes"/> Consent to aggregate age-band coverage</label><label>Optional coverage group<select name="coverage_group">{['undisclosed','18–34','35–54','55+'].map(x=><option key={x}>{x}</option>)}</select></label>{formError}<button disabled={busy} className="primary">Save speaker consent</button></form></Panel>}
 {mode==='sample'&&sample&&<Panel title={'Language sample '+sample.id} onClose={()=>setMode('')}>{sample.audio_url&&<audio key={sample.id} aria-label="Consented sample recording" src={sample.audio_url} controls preload="metadata"/>}<DataView data={{collection:"Synthetic data • Portfolio simulation",speaker:sample.alias,language:sample.language,transcript:sample.transcript,translation:sample.translation,intent:sample.intent,source:sample.source,split:sample.split,status:sample.status,segments:sample.segments,...(sample.anonymous_reviews?{anonymous_reviews:sample.anonymous_reviews}:{})}}/>
 {sample.audio_url&&sample.status==='unverified'&&<details><summary>Annotate a segment</summary><form onSubmit={e=>form(e,'segment',{sample_id:sample.id},false)}><label>Start (ms)<input name="start_ms" type="number" min="0" max={sample.duration_ms} required/></label><label>End (ms)<input name="end_ms" type="number" min="1" max={sample.duration_ms} required/></label><label>Segment transcript<input name="transcript" required/></label><label>Segment translation<input name="translation" required/></label><button disabled={busy} className="outline">Save interval</button></form></details>}
 {['expert','qa'].includes(current)&&['unverified','in review'].includes(sample.status)&&<form onSubmit={e=>form(e,'verify-sample',{sample_id:sample.id})}><label>Independent decision<select name="decision"><option>verify</option><option>return</option></select></label><label>Evidence and rationale<textarea name="reason" required/></label><button disabled={busy} className="primary">Submit independent decision</button></form>}
 {current==='expert'&&sample.status==='disputed'&&<form onSubmit={e=>form(e,'adjudicate-sample',{sample_id:sample.id})}><label>Expert decision<select name="decision"><option>verify</option><option>return</option></select></label><label>Rubric and evidence<textarea name="evidence" required/></label><button className="primary" disabled={busy}>Adjudicate sample</button></form>}{formError}</Panel>}
 </section>
}

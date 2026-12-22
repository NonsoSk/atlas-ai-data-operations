import React from 'react';
import { AlertCircle, ChevronRight, X, LoaderCircle } from 'lucide-react';
export type Row=Record<string,any>;
export const roleNames:Record<string,string>={admin:'Administrator',lead:'Project lead',executive:'Executive',operations:'Operations manager',contributor:'Contributor',reviewer:'Reviewer',expert:'Expert',qa:'QA analyst',finance:'Finance',client:'Client',expert2:'Second expert',reviewer2:'Second reviewer',client2:'Second client',contributor2:'Second contributor'};
export const human=(s:unknown)=>String(s??'').replace(/[_-]/g,' ').replace(/^./,x=>x.toUpperCase());
export function value(v:any):string{
 if(v===null||v===undefined||v==='') return '—';
 if(typeof v==='boolean')return v?'Yes':'No';
 if(typeof v==='object')return JSON.stringify(v,null,2);
 if(typeof v==='number')return v.toLocaleString('en-US',{maximumFractionDigits:2});
 if(/^\d{4}-\d{2}-\d{2}T\d\d:\d\d/.test(v)){const d=new Date(v); if(!isNaN(+d))return d.toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'});}
 return String(v);
}
export async function api(path:string,body?:Row){const r=await fetch('/api'+path,{method:body?'POST':'GET',credentials:'same-origin',headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined}); const d=await r.json().catch(()=>({detail:'The local service returned an unreadable response.'})); if(!r.ok)throw Object.assign(new Error(d.detail||d.message||r.statusText),{status:r.status}); return d;}
export function money(n:number){return n.toLocaleString('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0});}
export function Err({error,retry}:{error:any,retry?:()=>void}){return <div className="error" role="alert"><AlertCircle size={18}/><span>{error?.message||String(error)}</span>{retry&&<button onClick={retry}>Retry</button>}</div>}
export function Busy(){return <p className="busy" role="status"><LoaderCircle className="spin" size={17}/> Loading workspace data…</p>}
export function Badge({v}:{v:any}){return <span className={'badge '+String(v).toLowerCase()}><i/>{human(v)}</span>}
export function initialChartCutoff(){
 const selected=new URLSearchParams(location.hash.slice(1)).get('cutoff')||'';
 if(/^\d{4}-\d{2}-\d{2}$/.test(selected)){
   const date=new Date(selected+'T00:00:00Z');
   if(Number.isFinite(date.valueOf())&&date.toISOString().slice(0,10)===selected)return selected;
 }
 return '2026-11-30';
}
export function Panel({title,onClose,children}:{title:string,onClose:()=>void,children:React.ReactNode}){
 const ref=React.useRef<HTMLDialogElement>(null);
 React.useLayoutEffect(()=>{
   const panel=ref.current;
   if(!panel)return;
   const opener=document.activeElement;
   panel.showModal();
   panel.querySelector<HTMLElement>('[data-dialog-autofocus]')?.focus();
   return ()=>{
     panel.close();
     if(opener instanceof HTMLElement&&opener.isConnected)opener.focus({preventScroll:true});
   };
 },[]);
 return <dialog className="drawer" aria-label={title} ref={ref} onCancel={e=>{e.preventDefault();onClose()}}>
   <header><h2>{title}</h2><button className="icon" aria-label="Close panel" onClick={onClose}><X size={18}/></button></header>{children}
 </dialog>;
}
export function DataView({data}:{data:any}){if(typeof data==='string'&&data.startsWith('{')){try{return <DataView data={JSON.parse(data)}/>}catch{}}
if(data==='/api/fixtures/inspection.png')return <a href={data} target="_blank" rel="noreferrer"><img src={data} alt="Synthetic inspection panel" style={{width:'100%',maxWidth:320,imageRendering:'pixelated'}}/></a>;
if(data==='/api/fixtures/signal.wav')return <audio controls src={data} aria-label="Synthetic tone segment"/>;
if(data==null)return <p className="empty">No observations in this scope.</p>;if(Array.isArray(data)){if(!data.length)return <p className="empty">No records in this scope.</p>;return <div className="recordList">{data.slice(0,100).map((x,i)=><details key={i}><summary><ChevronRight size={14}/>{value(x?.label??x?.title??x?.name??x?.action??x?.case_id??x?.id??('Record '+(i+1)))}</summary><DataView data={x}/></details>)}</div>;}if(typeof data==='object')return <dl className="facts">{Object.entries(data).map(([k,v])=><div key={k}><dt>{human(k)}</dt><dd>{typeof v==='object'&&v!==null?<DataView data={v}/>:value(v)}</dd></div>)}</dl>;return <span>{value(data)}</span>}
export function csvDownload(name:string,rows:Row[]){
  if(!rows.length)return;
  const keys=Array.from(new Set(rows.flatMap(row=>Object.keys(row))));
  const escape=(v:any)=>{
    let text=v==null?'':typeof v==='object'?JSON.stringify(v):String(v);
    if(typeof v==='string'&&/^\s*[=+@-]/.test(v))text="'"+text;
    return '"'+text.replaceAll('"','""')+'"';
  };
  const lines=[keys,...rows.map(row=>keys.map(key=>row[key]))];
  const bytes=lines.map(line=>line.map(escape).join(',')).join('\r\n');
  const url=URL.createObjectURL(new Blob([bytes],{type:'text/csv;charset=utf-8'}));
  const link=document.createElement('a');link.href=url;link.download=name;link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
}

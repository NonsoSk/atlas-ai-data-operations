import React, {FormEvent, useState} from "react";
import {useQuery, useQueryClient} from "@tanstack/react-query";
import {Activity, Play, Send} from "lucide-react";
import {api, Busy, DataView, Err, human, money, Row, value} from "./shared";

import "./research.css";

type Execute = (path:string, body:Row)=>Promise<void>;
const percent=(n:number|null)=>n===null?"Insufficient data":(n*100).toFixed(1)+"%";
const data=(e:FormEvent<HTMLFormElement>)=>{e.preventDefault();return Object.fromEntries(new FormData(e.currentTarget));};
const titles:Record<string,string>={assistant:"Ask Atlas",finance:"Staffing scenarios",benchmark:"Case runner",quality:"Quality routing",adjudication:"Reviewer agreement"};
const paramLabels:Record<string,string>={target:"Accepted task target",days:"Working days",contributors:"Contributors",reviewers:"Reviewers",
  expert_fraction:"Specialist workforce share",complex_fraction:"Complex attempt share",hours:"Regular hours per day",overtime:"Overtime hours per day",
  minutes:"Simple attempt minutes",review_minutes:"Minutes per review",productivity:"Productivity multiplier",yield_rate:"Acceptance per attempt",
  attrition:"Attrition share",audit_fraction:"Audit coverage",training_days:"Training days",hourly_cents:"Contributor hourly rate ($)",
  reviewer_cents:"Reviewer hourly rate ($)",contract_cents:"Contract value ($)",budget_cents:"Cost budget ($)",fixed_cents:"Fixed overhead ($)",
  piece_rate_cents:"Per-attempt bonus ($)",penalty_cents_per_day:"Daily lateness penalty ($)"};

function FactsTable({headers,rows}:{headers:string[],rows:React.ReactNode[][]}){
  return <div className="tablewrap" tabIndex={0}><table><thead><tr>{headers.map(h=><th key={h} scope="col">{h}</th>)}</tr></thead>
    <tbody>{rows.map((row,i)=><tr key={i}>{row.map((v,j)=><td key={j}>{v}</td>)}</tr>)}</tbody></table></div>;
}

function ScenarioPanel({overview,execute,busy,canEdit}:{overview:Row,execute:Execute,busy:boolean,canEdit:boolean}){
  const [template,choose]=useState("default");
  const all=[...overview.scenarios,...overview.standalone] as Row[];
  const config=all.find(x=>String(x.id)===template)?.parameters??overview.parameters;
  return <>{all.length>0&&<FactsTable headers={["Plan","Expected accepted","On time","Cost","Margin","Binding constraint"]} rows={all.map(x=>[
     x.name,value(x.result.expected_accepted),percent(x.result.deadline_probability),money(x.result.forecast_cost_cents/100),
     percent(x.result.margin),x.result.binding_constraints.join(", ")])}/>}
    {canEdit&&<form key={template} onSubmit={e=>{const v=data(e);const parameters:Row={};for(const k of Object.keys(config)){
      parameters[k]=k.includes("cents")?Math.round(Number(v[k])*100):Number(v[k]);}
      execute("/research/simulate",{name:v.name,rationale:v.rationale,parameters});}}>
      <label>Starting assumptions<select value={template} onChange={e=>choose(e.target.value)}><option value="default">Northstar reference</option>{all.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
      <div className="inlineForm"><label>Plan name<input name="name" required defaultValue="Phased recovery"/></label>
        <label>Decision rationale<input name="rationale" required defaultValue="Increase independent review capacity"/></label></div>
      <details><summary>Capacity, contract and cost inputs</summary><div className="researchInputs">{Object.entries(config).map(([key,v])=>
        <label key={key}>{paramLabels[key]||human(key)}<input name={key} type="number" step="any" min="0" required
          defaultValue={key.includes("cents")?Number(v)/100:Number(v)}/></label>)}</div></details>
      <button className="primary" disabled={busy}><Play size={14}/> Save scenario</button></form>}</>;
}

function AssistantResult({result,project}:{result:Row,project:number}){
  const rows=result.rows||[];
  return <div className="result" aria-live="polite"><h3>Investigation</h3><p>{result.answer}</p>
    <p className="muted">{result.limitations}</p><small>Reporting cutoff {value(result.cutoff)}</small>
    {rows.length>0&&<details><summary>Source records and denominators ({rows.length})</summary>
      {rows.map((r:Row,i:number)=>{const id=r.id||r.example_task_id||r.example_dispute_id;
        const href="#"+new URLSearchParams({view:r.module,project:String(project),...(id?{id:String(id)}:{})});
        return <div key={i} className="evidenceRow"><a href={href}>{r.title||r.name||r.scenario||r.cohort||r.start||"Source record"}{id?" #"+id:""}</a><DataView data={r}/></div>;})}</details>}</div>;
}

function TraceView({run}:{run:Row}){
  return <div className="result"><h3>{run.success?"Passed":"Failed"} · Case {run.case_id}</h3>
    <p>{human(run.agent)} baseline · {run.suite_version||"office-suite-1.0"} · {run.scoring_version||"legacy grader version unrecorded"} · {run.domain} · {run.latency_ms.toFixed(2)} ms measured</p>
    <p>{run.success?"Saved output passed the case contract.":human(run.failure)}</p>
    <FactsTable headers={["Step","Tool","State","Observation or output"]} rows={run.trace.map((s:Row)=>[
      s.step,s.tool,human(s.status),typeof s.output==="string"?s.output:Object.entries(s.output).map(([k,v])=>k+" "+v).join(" · ")])}/>
    <details><summary>Recorded arguments, timestamps and artifact</summary><DataView data={run}/></details></div>;
}

function QualityPanel({result,overview,execute,busy,canEdit,canScan}:{result:Row|null,overview:Row,execute:Execute,busy:boolean,canEdit:boolean,canScan:boolean}){
  const queue:Row[]=result?.risk_queue??[];
  const [modelId,chooseModel]=useState("");
  const model=(overview.models.find((r:Row)=>String(r.id)===modelId)||overview.models[0])?.result;
  const [attempt,pick]=useState("");
  return <>{model&&<><label>Model evaluation<select value={modelId||String(overview.models[0].id)} onChange={e=>chooseModel(e.target.value)}>{overview.models.map((r:Row)=><option key={r.id} value={r.id}>{r.result.model_version||r.name} · run {r.id}</option>)}</select></label><p>Held-out evaluation · {value(model.split.test)} attempts</p>
    <FactsTable headers={["Triage method","Review slots","Defects found","False positives"]} rows={Object.entries(model.equal_review_capacity as Record<string,Row>).map(([key,v])=>[human(key),v.review_slots,v.detected,v.false_positives])}/></>}
    <button className="outline" disabled={busy} onClick={()=>execute("/research/quality",{})}>Inspect routing queue</button>
    {canScan&&<button className="textBtn" disabled={busy} onClick={()=>execute("/research/scan",{})}>Scan recent submissions</button>}
    {result?.risk_queue&&<><p className="muted">{result.independent_quality_sample_n} project attempts selected for independent sampling.</p>
      {queue.length===0?<p>Run model training to populate the routing queue.</p>:<FactsTable headers={["Attempt","Risk","Route","Disposition"]} rows={queue.map(r=>[
        <button className="textBtn" onClick={()=>pick(String(r.attempt_id))}>#{r.attempt_id}</button>,r.score,r.route,r.disposition??"Awaiting review"])}/>}
      {canEdit&&<><details><summary>Configure routing bands</summary><form onSubmit={e=>{const v=data(e);execute("/research/risk_bands",{thresholds:[0,1,2,3].map(n=>Number(v["t"+n]))})}}>
        <div className="researchInputs">{result.thresholds.map((n:number,i:number)=><label key={i}>{["Routine","Increased","Human","Senior"][i]} upper bound<input name={"t"+i} type="number" min={0} max={99} required defaultValue={n}/></label>)}</div>
        <button className="outline" disabled={busy}>Save thresholds</button></form></details>
        {attempt&&<form onSubmit={e=>{const v=data(e);execute("/research/disposition",{attempt_id:Number(attempt),decision:v.decision,reason:v.reason})}}>
          <h3>Human disposition for attempt #{attempt}</h3><label>Decision<select name="decision">{["confirmed","false positive","override","appeal"].map(v=><option key={v}>{v}</option>)}</select></label>
          <label>Evidence and reason<input name="reason" minLength={4} required/></label><button className="primary" disabled={busy}>Record disposition</button></form>}</>}
      <details><summary>Reviewer pairing and disagreement evidence</summary><DataView data={{pairing:result.pairing_flags,comparisons:result.reviewer_comparisons}}/></details></>}</>;
}

export default function Research({slug,project}:{slug:string,project:number}){
  const [result,show]=useState<Row|null>(null),[err,setError]=useState<any>(),[busy,run]=useState(false);
  const qc=useQueryClient();
  const me=qc.getQueryData<Row>(["me"])?.user;
  const role=me?.role;
  const overview=useQuery({queryKey:["research",project],queryFn:()=>api("/research/overview?project_id="+project)});
  const jobs=useQuery({queryKey:["jobs",project],queryFn:()=>api("/jobs?project_id="+project),refetchInterval:4000});
  const kind=({finance:"simulate",benchmark:"benchmark",quality:"train"} as Record<string,string>)[slug];
  const lab=overview.data;
  const [suiteId,chooseSuite]=useState("");
  const suite=(lab?.benchmarks||[]).find((r:Row)=>String(r.id)===suiteId)||lab?.benchmarks[0];
  async function execute(path:string,body:Row){
    run(true);setError(null);
    try{show(await api(path,{request_key:crypto.randomUUID(),...body,project_id:project}));await Promise.all([qc.invalidateQueries({queryKey:["jobs",project]}),qc.invalidateQueries({queryKey:["research",project]})]);}
    catch(e){setError(e)}finally{run(false)}
  }
  if(overview.isPending)return <Busy/>;
  if(overview.error)return <Err error={overview.error} retry={overview.refetch}/>;
  return <section className="card research"><div className="cardHead"><div><h2>{titles[slug]}</h2><p>{slug==="assistant"?"Offline evidence functions":"Local computation · synthetic observations"}</p></div><Activity size={20}/></div>
    {slug==="finance"&&<ScenarioPanel overview={lab} execute={execute} busy={busy} canEdit={["admin","finance","lead","operations"].includes(role)}/>}
    {slug==="assistant"&&<form onSubmit={e=>execute("/research/ask",data(e))}><label>Question<input name="question" list="research-questions" required defaultValue={lab.questions[0]}/><datalist id="research-questions">{lab.questions.map((q:string)=><option key={q} value={q}/>)}</datalist></label><button className="primary" disabled={busy}><Send size={14}/> Investigate</button></form>}
    {slug==="benchmark"&&<><form onSubmit={e=>{const v=data(e);execute("/research/benchmark_case",{case_id:Number(v.case_id),agent:v.agent})}}>
      <div className="inlineForm"><label>Case ID<input name="case_id" type="number" min="1" max="1000" defaultValue="1" required/></label>
      <label>Agent<select name="agent"><option value="careful">Careful baseline</option><option value="shortcut">Shortcut baseline</option></select></label></div>
      <button className="primary" disabled={busy}><Play size={14}/> Run case</button></form>
      {["lead","expert","qa"].includes(role)&&<div><button className="textBtn" onClick={()=>execute("/research/blind_trace",{})} disabled={busy}>Inspect an independent trace</button>
        <p className="muted">{lab.human_comparison.ratings?lab.human_comparison.disagreements+" disagreements across "+lab.human_comparison.ratings+" independent ratings.":"No independent trace ratings in this project."}</p></div>}
      {result?.trace_id&&<form onSubmit={e=>{const v=data(e);execute("/research/rate_trace",{trace_id:result.trace_id,...v})}}>
        <p>{result.prompt}</p><DataView data={{suite:result.suite_version,criteria:result.criteria,source_rows:result.source_rows,...(result.workflow?{domain_task:result.workflow}:{}),trace:result.trace,claim:result.claim}}/>
        <label>Independent rating<select name="rating"><option value="pass">Pass</option><option value="fail">Fail</option></select></label>
        <label>Rating rationale<input name="rationale" required minLength={4}/></label><button className="primary" disabled={busy}>Record independent rating</button></form>}
      {suite&&<><label>Benchmark evaluation<select value={suite.id} onChange={e=>chooseSuite(e.target.value)}>{lab.benchmarks.map((r:Row)=><option key={r.id} value={r.id}>{r.result.suite_version||r.name} · {r.result.scoring_version||"legacy grader version unrecorded"} · run {r.id}</option>)}</select></label><div className="result"><h3>Regression check</h3>
        <p>{!suite.result.regression_comparison?.comparable?"An earlier run with matching cases and scoring rules is required.":
          suite.result.regressions.length===0?"No measured regression against the previous comparable run.":
          suite.result.regressions.length+" regressions in matched scores."}</p>
        {!!suite.result.regressions?.length&&<DataView data={suite.result.regressions}/>}</div>
        <details><summary>Selected suite scorecard</summary><DataView data={suite.result}/></details></>}</>}
    {slug==="quality"&&<QualityPanel overview={lab} result={result} execute={execute} busy={busy} canEdit={["admin","qa","lead","expert"].includes(role)} canScan={["admin","qa","lead"].includes(role)}/>}
    {slug==="adjudication"&&<button className="outline" disabled={busy} onClick={()=>execute("/research/agreement",{})}>Measure agreement</button>}
    {kind&&["admin","lead","qa","finance"].includes(role)&&<button className="textBtn" disabled={busy} onClick={()=>execute("/jobs",{kind,request_key:crypto.randomUUID()})}>Queue {kind==="train"?"model training":kind==="simulate"?"scenario comparison":"full suite"} <Play size={13}/></button>}
    {err&&<Err error={err}/>}
    {result?.answer?<AssistantResult result={result} project={project}/>:result?.run?.trace?<><TraceView run={result.run}/>
      {result.id&&<button className="textBtn" disabled={busy} onClick={()=>execute("/research/replay",{id:result.id})}>View stored replay</button>}</>:
      result&&!result.risk_queue&&!result.trace_id&&<div className="result"><h3>{result.name||"Result"}</h3><DataView data={result}/></div>}
    {jobs.data?.rows?.some((r:Row)=>r.kind===kind)&&<details><summary>Recent jobs</summary>{jobs.data.rows.filter((r:Row)=>r.kind===kind).map((r:Row)=><div className="job" key={r.id}>#{r.id} · {human(r.status)} {r.detail}<span/>{["running","queued"].includes(r.status)&&<button className="textBtn" onClick={()=>execute("/jobs/"+r.id+"/cancel",{})}>Cancel</button>}</div>)}</details>}
  </section>;
}

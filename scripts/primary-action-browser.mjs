import {verifyDashboardEvidence} from './dashboard-drill-browser.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {chromium} from 'playwright';

const origin=process.env.ATLAS_PRIMARY_URL, fixture=JSON.parse(process.env.ATLAS_PRIMARY_CASE||'null');
if(!fixture||!/^http:\/\/127\.0\.0\.1:\d+$/.test(origin||''))throw Error('Run scripts/primary_action_browser.py on the temporary loopback test namespace.');
const executablePath=[process.env.ATLAS_CHROME,'/Applications/Google Chrome Beta.app/Contents/MacOS/Google Chrome Beta','/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','/usr/bin/google-chrome'].find(f=>f&&fs.existsSync(f));
const browser=await chromium.launch({headless:true,executablePath});
const pages=new Map(), submissions=[], errors=[];
const deadline='2026-12-15', next='2026-12-03', reason='Review the documented source evidence in this isolated exercise.';
let last='';
async function session(role){
  if(pages.has(role))return pages.get(role);
  const context=await browser.newContext({viewport:{width:1440,height:900}});
  const p=await context.newPage();p.setDefaultTimeout(5000);
  p.on('pageerror',e=>errors.push(e.message));
  await p.goto(origin);await p.locator('[name=role]').selectOption(role);
  await p.getByRole('button',{name:'Open workspace'}).click();await p.locator('aside .account').waitFor();
  pages.set(role,p);return p;
}
async function get(role,path){
  const p=await session(role);const r=await p.request.get(origin+'/api'+path+(path.includes('?')?'&':'?')+'project_id=1');
  assert.ok(r.ok(),r.status()+' '+path);return r.json();
}
async function go(role,slug,id){
  const p=await session(role);
  await p.goto(origin+'/#view='+slug+'&project=1'+(id?'&id='+id:''));
  await p.reload();await p.locator('main h1').waitFor();return p;
}
async function fill(form,values){
  for(const [key,v] of Object.entries(values)){
    const input=form.locator('[name="'+key+'"]');assert.equal(await input.count(),1,'field '+key+' on '+last);
    if(await input.evaluate(el=>el.tagName)==='SELECT')await input.selectOption(String(v));
    else await input.fill(String(v));
  }
}
async function submit(p,role,path,key,click){
  last=role+' '+key;
  const [res]=await Promise.all([
    p.waitForResponse(r=>new URL(r.url()).pathname==='/api'+path&&r.request().method()==='POST',{timeout:8000}),click()
  ]);
  const data=await res.json();assert.ok(res.ok(),last+' '+res.status()+' '+JSON.stringify(data));
  submissions.push({role,action:key,status:res.status(),...(data.id?{record_id:data.id}:{})});
  return data;
}
async function transaction(role,slug,action,values={},id){
  last=role+' '+slug+'/'+action;
  const p=await go(role,slug,id);
  const trigger=p.locator('[data-atlas-action="'+action+'"]').first();await trigger.click();
  const form=p.locator('dialog form.actionForm');await fill(form,values);
  return submit(p,role,'/modules/'+slug+'/actions/'+action,slug+'/'+action,()=>form.locator('button.primary').click());
}
async function planning(verb,body,open){
  const slug=verb.includes('sprint')?'projects':'incidents',p=await go('lead',slug);last='planning/'+verb;
  await open(p);const form=p.locator('dialog form');await fill(form,body);
  return submit(p,'lead','/planning/'+verb,last,()=>form.locator('button.primary').click());
}
async function finance(role,verb,body){
  const p=await go(role,'finance');last='finance-tools/'+verb;
  const form=p.locator('section').filter({has:p.getByRole('heading',{name:'Billing and expense approvals'})}).locator('form').first();
  await form.getByLabel('Action').selectOption(verb);await fill(form,body);
  return submit(p,role,'/finance-tools/'+verb,last,()=>form.getByRole('button',{name:'Record decision'}).click());
}
async function milestones(owner_id){
  await transaction('client','projects','subscribe');
  const m=(await transaction('lead','projects','create',{title:'Browser handover',owner_id,due_at:deadline,criterion:'Deliver independent record checks.'})).id;
  await transaction('lead','projects','comment',{comment:'Independent audit owner confirmed.'},m);
  await transaction('lead','projects','update',{status:'complete',owner_id,due_at:deadline,reason},m);
  await transaction('lead','projects','share',{reason},m);
  const client=await get('client','/modules/projects');
  const n=client.summary.notifications.find(n=>n.resource_id===m);assert.ok(n);
  await transaction('client','projects','read-alert',{notification_id:n.id});
  assert.equal((await get('client','/modules/projects/'+m)).fields.status,'complete');
}
async function incidents(owner_id){
  const id=(await transaction('lead','incidents','declare',{title:'Browser QA incident',batch:'Browser hold',owner_id,due_at:deadline,next_update:next,reason})).id;
  await transaction('lead','incidents','comment',{comment:'QA has the isolated record.'},id);
  await transaction('lead','incidents','hold',{next_update:next,reason},id);
  await transaction('lead','incidents','remediate',{title:'Recheck source batch',owner_id,due_at:deadline,next_update:next,reason},id);
  await transaction('qa','incidents','verify',{evidence:'Signed source comparison was independently repeated.',next_update:next,reason},id);
  await transaction('lead','incidents','reopen',{next_update:next,reason:'A new source record arrived.'},id);
  assert.equal((await get('lead','/modules/incidents/'+id)).fields.status,'investigating');
}
async function workers(worker_id,domain_id){
  const candidate=(await transaction('lead','workforce','intake',{name:'Browser trial candidate',domain_id,language:'English',reason})).id;
  await transaction('lead','workforce','qualify',{stage:'trial',reason},candidate);
  const ass=(await transaction('lead','workforce','assess',{worker_id,domain_id,reason})).id;
  await transaction('contributor','workforce','answer-assessment',{assessment_id:ass,value:0,evidence:'B2:B4'});
  await transaction('lead','workforce','qualification',{worker_id,domain_id,qualification:'restricted',evidence:'Check trial B2:B4',reason});
  await transaction('contributor','workforce','appeal-restriction',{domain_id,version:1,reason});
  await transaction('operations','workforce','qualification',{worker_id,domain_id,qualification:'qualified',version:2,evidence:'Second independent check',reason});
  await transaction('lead','workforce','schedule',{worker_id,start_at:'2026-12-12',end_at:'2026-12-14',hours:4,reason});
}
async function tasks(worker_id,domain_id){
  const csv='title,domain_id,due_at\nBrowser assignment,'+domain_id+','+deadline+'\nBrowser allocation,'+domain_id+','+deadline;
  const preview=await transaction('lead','tasks','preview',{csv});assert.equal(preview.errors.length,0);
  const imported=await transaction('lead','tasks','import',{csv});const [task,allocated]=imported.ids;
  await transaction('operations','workforce','allocate',{task_id:allocated,version:1,language:fixture.language,max_cost_cents:100000});
  await transaction('lead','tasks','assign',{owner_id:worker_id,reason},task);
  await transaction('contributor','tasks','draft',{content:'Check the purchase order and signed range.'},task);
  await transaction('contributor','tasks','attach',{filename:'browser-source.txt',base64:Buffer.from('Independent source').toString('base64')},task);
  await transaction('contributor','tasks','comment',{comment:'Source is attached.'},task);
  const detail=await get('contributor','/modules/tasks/'+task);assert.equal(detail.fields.draft.content,'Check the purchase order and signed range.');
  const op=await transaction('contributor','tasks','submit',{answer:'20800',evidence:'Invoice B2:B4',tool:'spreadsheet',active_minutes:11},task);
  const findings=(await get('qa','/modules/quality?page_size=100')).rows;
  const f=findings.find(r=>r.attempt_id===op.attempt_id)||findings.find(r=>r.status==='open');assert.ok(f);
  await transaction('qa','quality','resolve',{disposition:'resolved',reason:'Source corrected by the separate revision process.'},f.id);
  return task;
}
async function changeAndDecision(worker_id,domain_id){
  const c=(await transaction('client','requirements','request',{title:'Browser evidence range',downstream:'Preserve the exact evidence range.'})).id;
  await transaction('client','requirements','comment',{comment:'Use the recorded synthetic file.'},c);
  await transaction('lead','requirements','clarify',{clarification:'Store the original cells for replay.'},c);
  await transaction('lead','requirements','estimate',{cost_cents:7000,days:2,immediate:'One training shift and reporting delay',phased:'One cohort at a time',decision:'Pilot the qualifying group.'},c);
  await transaction('client','requirements','sign',{},c);
  const old=(await transaction('lead','tasks','create',{title:'Browser old pinned task',domain_id,due_at:deadline,kind:'spreadsheet',cohort:fixture.cohort})).id;
  const pilot=await transaction('lead','requirements','pilot',{cohort:fixture.cohort,schema_field:'source_cells',guideline:'Preserve signed cells.',rubric:'Compare exact ranges.'},c);
  const training=(await get('contributor','/modules/workforce')).rows[0];assert.ok(training);
  await transaction('contributor','workforce','complete-training',{training_id:training.id,reason});
  const revision=training.revision??pilot.revision;
  assert.ok(revision,JSON.stringify(pilot));
  await transaction('lead','tasks','migrate',{revision,reason},old);
  await transaction('contributor','tasks','claim',{},old);
  const a=await transaction('contributor','tasks','submit',{answer:'19550',evidence:'Signed cell C3',source_cells:'B2:B4',tool:'spreadsheet',active_minutes:11},old);
  return a;
}
async function audioDisagreement(){
  const language=await get('lead','/language');
  const sample=language.samples.find(s=>s.audio_url&&s.status==='unverified');
  assert.ok(sample,'Seeded synthetic tone with two required independent reviews');
  await transaction('lead','datasets','segment',{sample_id:sample.id,start_ms:10,end_ms:90,transcript:'[tone]',translation:'[tone]'});
  for(const [role,decision] of [['qa','verify'],['expert','return']]){
    const p=await go(role,'datasets');
    const section=p.locator('section').filter({has:p.getByRole('heading',{name:'Language collection'})}).first();
    const row=section.getByRole('row').filter({hasText:'#'+sample.id+' · '+sample.alias});
    await row.getByRole('button',{name:'Inspect'}).click();
    const form=p.locator('dialog form').filter({has:p.getByRole('button',{name:'Submit independent decision'})});
    await fill(form,{decision,reason:'Time-aligned synthetic tone inspected.'});
    await submit(p,role,'/modules/datasets/actions/verify-sample','datasets/verify-sample',()=>form.locator('button.primary').click());
  }
  await transaction('expert2','datasets','adjudicate-sample',{sample_id:sample.id,decision:'verify',evidence:'Independently confirmed the labeled tone interval.'});
  assert.equal((await get('expert2','/language')).samples.find(s=>s.id===sample.id).status,'verified');
}
async function briefRevision(owner){
  let p=await go('lead','requirements');
  await p.getByRole('button',{name:'Revise brief'}).click();let form=p.locator('dialog form');
  await fill(form,{reason:'Browser audit revision',input_examples:'Use a synthetic invoice and its signed range.'});
  await submit(p,'lead','/briefs/draft','briefs/draft',()=>form.locator('button.primary').click());
  p=await go('lead','requirements');await p.getByText('Owned work packages and acceptance tests').click();
  await p.getByRole('button',{name:'Edit',exact:true}).first().click();form=p.locator('dialog form');
  await fill(form,{owner_id:owner,criterion:'Preserve source evidence',test:'Open and inspect the signed range.'});
  await submit(p,'lead','/briefs/package','briefs/package',()=>form.locator('button.primary').click());
  p=await go('client','requirements');await p.getByRole('button',{name:'Sign brief revision'}).click();form=p.locator('dialog form');
  await fill(form,{reason:'The demonstration contract now has a replayable reference.'});
  await submit(p,'client','/briefs/approve','briefs/approve',()=>form.locator('button.primary').click());
}
async function backgroundJobs(){
  const p=await go('admin','audit');
  const board=p.locator('section').filter({has:p.getByRole('heading',{name:'Background jobs'})}).first();
  await board.getByLabel('Operation').selectOption('benchmark');
  const job=await submit(p,'admin','/jobs','jobs/enqueue',()=>board.getByRole('button',{name:'Queue job'}).click());
  const row=board.getByRole('row').filter({hasText:'Benchmark'}).first();
  await submit(p,'admin','/jobs/'+job.id+'/cancel','jobs/cancel',()=>row.getByRole('button',{name:'Cancel'}).click());
  await submit(p,'admin','/jobs/'+job.id+'/retry','jobs/retry',()=>row.getByRole('button',{name:'Retry'}).click());
  await board.getByLabel('Operation').selectOption('report');
  const report=await submit(p,'admin','/jobs','jobs/enqueue',()=>board.getByRole('button',{name:'Queue job'}).click());
  const reportRow=board.getByRole('row').filter({hasText:'Report'}).first();
  const file=reportRow.getByRole('link',{name:'executive-report.pdf'});
  await file.waitFor({timeout:40000});
  const [download]=await Promise.all([p.waitForEvent('download'),file.click()]);
  assert.equal(await download.failure(),null);assert.equal(download.suggestedFilename(),'executive-report.pdf');
  assert.equal(fs.readFileSync(await download.path()).subarray(0,5).toString(),'%PDF-');
  submissions.push({role:'admin',action:'jobs/download-report',result:'Browser downloaded and parsed PDF header',record_id:report.id});
}
async function saveScope(){
  const p=await go('lead','dashboard');
  await p.getByRole('button',{name:/^Filters/}).click();
  await p.locator('dialog [name=cohort]').fill(fixture.cohort);
  await p.getByRole('button',{name:'Apply filters'}).click();await p.getByRole('button',{name:/^Filters/}).click();
  await p.getByLabel('View name').fill('Browser selected cohort');
  await submit(p,'lead','/views','dashboard/save-view',()=>p.getByRole('button',{name:'Save view'}).click());
  await p.getByText('Freeze or inspect a reporting snapshot').click();
  await p.getByLabel('Snapshot name').fill('Browser frozen report');
  const saved=await submit(p,'lead','/snapshots','dashboard/freeze-snapshot',()=>p.getByRole('button',{name:'Freeze current metrics'}).click());
  const frozen=await get('lead','/snapshots?id='+saved.id);
  assert.equal(frozen.filters.cohort,fixture.cohort);
}
try{
  const owner=(await get('lead','/me')).user.id,worker=fixture.id,domain=fixture.skill_domain;
  await milestones(owner);await incidents(owner);await workers(worker,domain);
  const task=await tasks(worker,domain);
  const sprint=await planning('sprint',{name:'Browser evidence sprint',owner_id:owner,start_at:next,end_at:deadline,goal:'Review the isolated records.'},p=>p.getByRole('button',{name:'New sprint'}).click());
  await planning('assign-sprint',{sprint_id:sprint.id,task_id:task,reason},async p=>{await p.getByText('Sprint allocation',{exact:true}).click();await p.getByRole('button',{name:'Plan a task'}).click()});
  const risk={title:'Browser risk register',probability:0.3,impact:3,trigger_text:'Late purchase file',mitigation:'Review with owner',owner_id:owner,due_at:deadline};
  await planning('risk',risk,p=>p.getByRole('button',{name:'Add risk'}).click());
  await planning('update-risk',{...risk,status:'mitigating'},p=>p.getByRole('row').filter({hasText:risk.title}).getByRole('button',{name:'Edit'}).click());
  const expense=await finance('lead','request',{task_id:task,amount_cents:1200,reason:'Browser expense request'});
  await finance('finance','approve',{id:expense.id,reason});await finance('finance','reverse',{id:expense.id,reason});
  const invoice=await finance('finance','invoice',{reason});await finance('finance','settle',{id:invoice.id,reason});
  const verifier=(await get('expert','/me')).user.id;
  await transaction('lead','datasets','linguistic-qualification',{verifier_id:verifier,language:'Audit fixture language',dialect:'Invented variety',decision:'recognize',evidence:'Scripted simulated verifier appointment.'});
  const audioSpeaker=(await transaction('lead','datasets','speaker',{alias:'Browser form volunteer',language:'English',dialect:'Synthetic',purpose:'Voluntary simulation',consent_version:1})).id;
  const langSample=(await transaction('lead','datasets','sample',{speaker_id:audioSpeaker,transcript:'Open the order',translation:'Open the order',intent:'open',source:'Invented written utterance'})).id;
  await transaction('qa','datasets','verify-sample',{sample_id:langSample,reason});
  await transaction('lead','datasets','withdraw',{speaker_id:audioSpeaker,reason});
  const a=await changeAndDecision(worker,domain);
  await transaction('reviewer','review','reserve',{},a.attempt_id);
  await transaction('reviewer','review','unreserve',{},a.attempt_id);
  await transaction('reviewer','review','vote',{decision:'accept',evidence:'B2:B4',reason},a.attempt_id);
  const expertRows=(await get('expert','/modules/adjudication?page_size=100')).rows;
  const dispute=expertRows.find(d=>d.status==='open');assert.ok(dispute,'open seed dispute');
  await transaction('expert','adjudication','decide',{decision:'return',evidence:'Pinned rubric section 2',reason},dispute.id);
  await transaction('lead','adjudication','appeal',{reason},dispute.id);
  await transaction('lead','datasets','rollback',{reason},fixture.published_release);
  await transaction('admin','audit','advance',{hours:1,reason});
  const dashboardDrill=await verifyDashboardEvidence(await session('lead'),origin);
  submissions.push({role:'lead',action:'dashboard/drill-to-source',status:200,record_id:dashboardDrill.opened_task_id},
    {role:'lead',action:'dashboard/assign-corrective-action',status:200,record_id:dashboardDrill.incident_id});
  await saveScope();
  await audioDisagreement();
  await briefRevision(owner);await backgroundJobs();
  const page=await session('lead');await page.goto(origin);await page.locator('aside .account').click();
  await page.locator('dialog').getByRole('button',{name:'Operations manager',exact:true}).click();await page.locator('dialog').waitFor({state:'hidden'});
  assert.equal((await get('lead','/me')).user.role,'operations');
  submissions.push({role:'lead',action:'session/switch-role',status:200,result:'operations'});
  assert.deepEqual(errors,[]);
  fs.writeFileSync(process.env.ATLAS_PRIMARY_RESULT,JSON.stringify({label:'Synthetic data • Portfolio simulation',profile:'demo',successful_submissions:submissions,dashboard_drill:dashboardDrill,
    prerequisites:['Stored noncritical disputed attempt permits an independent expert decision.','Contributor owns the assessment, training and assigned task.','An independent operations manager reviews the qualification appeal.','Finance and lead use separate browser contexts for submission and approval.','Clients see only the shared milestone revision.','Existing published sandbox release supplies rollback and unbilled ledger items supply the invoice.'],uncaught_browser_errors:errors},null,2));
}catch(e){console.error({last,successful:submissions.length,errors},e.message);throw e}finally{await browser.close()}

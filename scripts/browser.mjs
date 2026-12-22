import {chromium} from 'playwright';
import fs from 'node:fs';
import assert from 'node:assert/strict';
const url=process.env.ATLAS_URL||'http://127.0.0.1:8766', state=process.env.ATLAS_BROWSER_STATE;
if(!state)throw Error('Run python atlasctl.py test-e2e to use an isolated namespace.');
const exe=[process.env.ATLAS_CHROME,'/Applications/Google Chrome Beta.app/Contents/MacOS/Google Chrome Beta','/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','/usr/bin/google-chrome'].find(x=>x&&fs.existsSync(x));
const browser=await chromium.launch({executablePath:exe,headless:true});
const evidence='evidence/browser',screens='reports/screenshots';fs.mkdirSync(evidence,{recursive:true});fs.mkdirSync(screens,{recursive:true});
const errors=[]; const marks=[];const accessibility=[];
async function checkAccessibility(page,screen){
 const axe=fs.readFileSync('node_modules/axe-core/axe.min.js','utf8');
 await page.evaluate(axe);
 const result=await page.evaluate(async()=>globalThis.axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}}));
 accessibility.push({screen,passes:result.passes.length,violations:result.violations.map(v=>({id:v.id,impact:v.impact,description:v.description,nodes:v.nodes.map(n=>({selector:n.target,summary:n.failureSummary})).slice(0,8)}))});
 fs.writeFileSync(evidence+'/accessibility.json',JSON.stringify({label:'Synthetic data • Portfolio simulation',axe_version:result.testEngine.version,screens:accessibility},null,2));
}

async function session(role){
 const context=await browser.newContext({viewport:{width:1440,height:900},locale:'en-GB',timezoneId:'Africa/Lagos'});
 const p=await context.newPage(); p.on('pageerror',e=>errors.push(e.message));
 await p.goto(url);await p.locator('select[name=role]').selectOption(role);await p.getByRole('button',{name:'Open workspace'}).click();
 await p.waitForSelector('aside .account');return p;
}
async function req(p,path,body,wantOk=true){const r=await p.request.fetch(url+'/api'+path,{method:body?'POST':'GET',...(body?{data:body}:{})});const d=await r.json();if(wantOk)assert.ok(r.ok(),path+' '+r.status()+' '+JSON.stringify(d));return d;}
async function action(p,slug,id,body){
 await go(p,slug,body.record_id);await p.reload();const trigger=p.locator('[data-atlas-action="'+id+'"]').first();
 await trigger.waitFor({timeout:10000});await trigger.click();const form=p.locator('dialog form.actionForm');
 for(const [key,v] of Object.entries(body)){
   const input=form.locator('[name="'+key+'"]');if(!await input.count())continue;
   const tag=await input.evaluate(x=>x.tagName);
   if(tag==='SELECT')await input.selectOption(String(v));else await input.fill(Array.isArray(v)?v.join(','):String(v));
 }
 const endpoint='/api/modules/'+slug+'/actions/'+id;
 const response=p.waitForResponse(r=>r.url().endsWith(endpoint)&&r.request().method()==='POST',{timeout:8000});
 await form.locator('button.primary').click();const r=await response;const d=await r.json();assert.ok(r.ok(),endpoint+' '+r.status()+' '+JSON.stringify(d));
 await form.waitFor({state:'hidden'});marks.push('Browser form '+slug+'/'+id);return d;
}
async function record(p,slug,id){return req(p,'/modules/'+slug+'/'+id+'?project_id=1');}
async function go(p,slug,id){await p.goto(url+'/#view='+slug+'&project=1'+(id?'&id='+id:''));}
function version(x){return x.version??x.record?.version??x.fields?.version??1;}
async function versioned(p,slug,id,op,body){return action(p,slug,op,{record_id:id,version:version(await record(p,slug,id)),...body});}
try{
 if(process.argv[2]==='restart'){
   const ids=JSON.parse(fs.readFileSync(state));const client=await session('client');const detail=await record(client,'client',ids.release);
   assert.ok(JSON.stringify(detail).includes('accepted'));const pkg=await client.request.get(url+'/api/package/'+ids.release+'?project_id=1');assert.ok(pkg.ok());assert.deepEqual(await pkg.body(),fs.readFileSync(evidence+'/release.zip'));
   fs.writeFileSync(evidence+'/restart.json',JSON.stringify({label:'Synthetic data • Portfolio simulation',passed:true,release_id:ids.release,byte_identical_after_restart:true},null,2));console.log('Restart verified.'); 
 }else{
 const lead=await session('lead');await lead.getByRole('heading',{name:'Operations overview'}).waitFor();await lead.locator('.kpi').first().waitFor();await lead.locator('.recharts-area').first().waitFor();
 for(const [w,h] of [[1440,900],[1280,800],[768,1024],[390,844]]){await lead.setViewportSize({width:w,height:h});await lead.screenshot({path:screens+'/overview-'+w+'.png',fullPage:false,animations:'disabled'});assert.ok(await lead.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),w+'px horizontal overflow');}await lead.setViewportSize({width:1440,height:900});
 await lead.getByRole('button',{name:'Show data',exact:true}).click();assert.equal(await lead.locator('.chartTable tbody tr').count(),6);await lead.getByRole('button',{name:'Show chart',exact:true}).click();marks.push('Responsive dashboard, trend table and four screenshots');
 await checkAccessibility(lead,'dashboard');
 const me=await req(lead,'/me');
 for(const mod of me.modules){const slug=mod.slug||mod.id||mod;if(slug==='dashboard')continue;await go(lead,slug);await lead.locator('main h1').waitFor();await lead.locator('.tablewrap table').last().waitFor({timeout:10000});assert.equal(await lead.locator('.error').count(),0,'Module '+slug);await checkAccessibility(lead,slug);marks.push('Rendered '+slug);}
 const client=await session('client'),contributor=await session('contributor'),reviewer=await session('reviewer'),qa=await session('qa');
 const change=(await action(client,'requirements','request',{title:'Reference the evidence range',downstream:'Reproduce workbook calculations from recorded cells.'})).id;
 await versioned(lead,'requirements',change,'clarify',{clarification:'Capture worksheet, range and signed total.'});
 await versioned(lead,'requirements',change,'estimate',{cost_cents:220000,days:3,immediate:'Train all workers in three days at USD 2200.',phased:'Pilot Harbor first and compare outcomes before expansion.',decision:'Select phased rollout to preserve unaffected capacity.'});
 await versioned(client,'requirements',change,'sign',{});
 await versioned(lead,'requirements',change,'pilot',{cohort:'Harbor',schema_field:'source_range',guideline:'Include the source cell range for each result.',rubric:'Check signed totals and cited range.'});marks.push('Client clarification, estimate, sign-off, training pilot');
 await go(lead,'tasks');await lead.getByRole('button',{name:'Create task',exact:true}).click();const form=lead.locator('dialog form');await form.locator('[name=title]').fill('Browser verification · invoice credit');await form.locator('[name=domain_id]').fill(String((await req(lead,'/projects')).rows.find(x=>x.id===1).domain_id));await form.locator('[name=due_at]').fill('2026-12-05');await form.locator('[name=kind]').selectOption('spreadsheet');await form.locator('[name=cohort]').fill('Pilot');await form.getByRole('button',{name:'Create task',exact:true}).click();await lead.locator('dialog').waitFor({state:'hidden'});
 const found=await req(lead,'/modules/tasks?project_id=1&q='+encodeURIComponent('Browser verification'));const task=found.rows[0].id;assert.ok(task);
 await versioned(contributor,'tasks',task,'claim',{});
 const submit=(answer)=>versioned(contributor,'tasks',task,'submit',{answer,evidence:'Northstar sheet cells B2:B4 including credit',tool:'spreadsheet',active_minutes:12});
 const wrong=await submit('20800');assert.ok(wrong.findings>0);
 await action(reviewer,'review','vote',{record_id:wrong.attempt_id,decision:'return',evidence:'Signed credit at B4',reason:'Include the negative credit in the total.'});
 const fixed=await submit('19550');await action(reviewer,'review','vote',{record_id:fixed.attempt_id,decision:'accept',evidence:'B2:B4 sums to 19550 cents',reason:'Independent recomputation agrees.'});
 const release=(await action(lead,'datasets','freeze',{name:'Browser independent pilot',task_ids:[task],scope:'pilot',reason:'Freeze corrected signed total.'})).id;
 await action(qa,'datasets','audit',{record_id:release,task_id:task,outcome:'correct',reason:'Independent cents and evidence comparison.'});
 await action(lead,'datasets','publish',{record_id:release,reason:'Pilot census passed every criterion.'});await action(client,'client','feedback',{record_id:release,task_id:task,decision:'accepted',reason:'Correct and reproducible.'});
 const res=await client.request.get(url+'/api/package/'+release+'?project_id=1');assert.ok(res.ok());fs.writeFileSync(evidence+'/release.zip',await res.body());marks.push('Task UI create, contributor correction, independent review and audit, signed delivery and client acceptance');
 const other=await client.request.get(url+'/api/modules/finance?project_id=2');assert.ok([403,404].includes(other.status()));marks.push('Client scope denied unauthorized finance');
 await go(lead,'datasets',release);await lead.locator('dialog').waitFor();await lead.screenshot({path:screens+'/release-evidence.png'});
 assert.deepEqual(errors,[]);const violations=accessibility.flatMap(x=>x.violations.map(v=>x.screen+': '+v.id));assert.deepEqual(violations,[],'See evidence/browser/accessibility.json');fs.writeFileSync(state,JSON.stringify({release,task}));fs.writeFileSync(evidence+'/interaction.json',JSON.stringify({label:'Synthetic data • Portfolio simulation',marks,errors,task,release},null,2));console.log(marks.join('\n'));
 }
}finally{await browser.close();}

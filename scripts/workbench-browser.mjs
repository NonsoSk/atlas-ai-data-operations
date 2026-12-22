import {chromium} from 'playwright';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const origin=process.env.ATLAS_WORKBENCH_URL;
if(!origin||!origin.startsWith('http://127.0.0.1:'))throw Error('Use the isolated workbench browser launcher.');
const exe=[process.env.ATLAS_CHROME,'/Applications/Google Chrome Beta.app/Contents/MacOS/Google Chrome Beta','/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','/usr/bin/google-chrome'].find(path=>path&&fs.existsSync(path));
const browser=await chromium.launch({executablePath:exe,headless:true});
const errors=[],checks=[],accessibility=[];
async function inspectA11y(page,selector) {
  await page.evaluate(fs.readFileSync('node_modules/axe-core/axe.min.js','utf8'));
  const data=await page.evaluate(async selector=>{
    const r=await globalThis.axe.run(document.querySelector(selector),{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}});
    return {selector,passes:r.passes.length,violations:r.violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.map(n=>n.target)}))};
  },selector);
  accessibility.push(data);
}
async function login(role) {
  const context=await browser.newContext({viewport:{width:1440,height:900},locale:'en-GB',timezoneId:'Africa/Lagos'});
  const p=await context.newPage();p.on('pageerror',e=>errors.push(e.message));
  await p.goto(origin);
  await p.locator('select[name=role]').selectOption(role);
  await p.getByRole('button',{name:'Open workspace'}).click();
  await p.locator('aside .account').waitFor();
  return p;
}
try {
  const p=await login('lead');
  await p.goto(origin+'/#view=datasets&project=1');
  await p.getByRole('button',{name:'Import records',exact:true}).click();
  const dialog=p.getByRole('dialog');
  await dialog.getByLabel('Dataset name').fill('Invoice source comparison');
  await dialog.getByLabel('File contents').fill('uid,area,file,question,response,partition\na,Finance,invoice.csv#row=1,Sum the line,12,train\nb,Finance,invoice.csv#row=2,Verify the fee,8,test\na,Finance,invoice.csv#row=1,Sum the line,12,train');
  await dialog.getByRole('button',{name:'Preview candidate rows'}).click();
  for(const [label,col] of [['External ID','uid'],['Domain name or ID','area'],['Source reference','file'],['Prompt','question'],['Answer','response'],['Proposed split','partition']])
    await dialog.getByLabel(label,{exact:false}).selectOption(col);
  await dialog.getByRole('button',{name:'Preview candidate rows'}).click();
  await dialog.getByText('2 eligible of 3 input rows. 1 quarantined.').waitFor();
  await dialog.getByText('1 source group crossed proposed splits. 0 cross the grouped split.').waitFor();
  await inspectA11y(p,'dialog[open]');
  await dialog.getByLabel('Version note').fill('Retain two mapped invoice observations.');
  await dialog.getByRole('button',{name:'Save candidate version'}).click();
  await p.getByText('Candidate version 1 saved.').waitFor();
  checks.push('Mapped noncanonical CSV, normalized a duplicate and repaired cross-split source reuse.');
  await p.reload();await p.getByText('2 records · 1 source · 0 accepted attempt links').waitFor();
  checks.push('Version, source-group count and quarantine survived a browser reload.');
  await p.getByRole('button',{name:'Preview accepted work'}).click();
  await dialog.getByLabel('Dataset name').fill('Invoice source comparison');
  await dialog.getByLabel('Accepted work items (1–500)').fill('12');
  await dialog.getByRole('button',{name:'Preview candidate rows'}).click();
  await dialog.getByLabel('Version note').fill('Inspect accepted source-linked attempts.');
  await dialog.getByRole('button',{name:'Save candidate version'}).click();
  await p.getByText('Candidate version 2 saved.').waitFor();
  await p.getByRole('button',{name:'Prepare release handoff'}).click();
  await dialog.getByLabel('Handoff reason').fill('Freeze this source-linked version for the independent audit.');
  await dialog.getByRole('button',{name:'Freeze for independent audit'}).click();
  await p.getByRole('link',{name:/Inspect frozen release/}).waitFor();
  checks.push('Handed the pinned candidate digest to a frozen release awaiting the independent audit.');
  await p.getByLabel('Candidate version').selectOption({label:'Invoice source comparison · v1 · 2 rows'});
  await p.getByRole('button',{name:'Restore selected version'}).click();
  await dialog.getByLabel('Reason').fill('Resume the earlier invoice source comparison.');
  await dialog.getByRole('button',{name:'Restore version',exact:true}).click();
  await p.getByText('Candidate version 3 saved.').waitFor();
  checks.push('Captured accepted attempts into v2 and restored the original membership as immutable v3.');
  await p.getByRole('heading',{name:'Candidate datasets'}).scrollIntoViewIfNeeded();
  fs.mkdirSync('reports/screenshots',{recursive:true});
  await p.screenshot({path:'reports/screenshots/dataset-workbench.png'});
  await inspectA11y(p,'[aria-label="Candidate dataset workbench"]');
  for(const role of ['contributor','expert']) {
    const other=await login(role);const calls=[];
    other.on('request',r=>{if(r.url().includes('/api/dataset-workbench'))calls.push(r.method());});
    await other.goto(origin+'/#view=datasets&project=1');
    await other.locator('aside .account').waitFor();
    await other.locator('main h1').waitFor();
    assert.equal(await other.getByRole('heading',{name:'Candidate datasets'}).count(),0);
    assert.deepEqual(calls,[]);await other.context().close();
  }
  checks.push('Contributor and expert collection sessions did not render or query the restricted candidate workbench.');
  assert.deepEqual(errors,[]);fs.mkdirSync('evidence/world',{recursive:true});
  fs.writeFileSync('evidence/world/workbench-browser.json',JSON.stringify({label:'Synthetic data • Portfolio simulation',transport:'Playwright Chromium over isolated loopback HTTP',checks,accessibility,uncaught_browser_errors:errors},null,2)+'\n');
  console.log(JSON.stringify({checks,errors,accessibility},null,2));
  assert.ok(accessibility.every(r=>r.violations.length===0),'Resolve reported accessibility violations');
} finally {await browser.close();}

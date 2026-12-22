import {chromium} from 'playwright';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const origin=process.env.ATLAS_UTILITY_URL;
if(!/^http:\/\/127\.0\.0\.1:\d+$/.test(origin||''))throw Error('Use scripts/utility_browser.py and its isolated loopback demo.');
const executablePath=[process.env.ATLAS_CHROME,'/Applications/Google Chrome Beta.app/Contents/MacOS/Google Chrome Beta','/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','/usr/bin/google-chrome'].find(f=>f&&fs.existsSync(f));
const browser=await chromium.launch({headless:true,executablePath});
const context=await browser.newContext({viewport:{width:1440,height:900},locale:'en-US',timezoneId:'UTC'});
const p=await context.newPage(),checks=[],errors=[],sizes=[];
let stage='';
const stageAt=x=>{stage=x;};
const check=(name,observed)=>checks.push({control:name,observed});
p.on('pageerror',e=>errors.push(e.message));p.setDefaultTimeout(6000);
const button=(name)=>p.getByRole('button',{name,exact:true});
const dialog=()=>p.locator('dialog[open]');
const table=()=>p.locator('section').filter({has:p.getByLabel('Search records')}).locator('table');
function until(path,predicate=()=>true){return p.waitForResponse(r=>new URL(r.url()).pathname==='/api'+path&&r.ok()&&predicate(new URL(r.url()).searchParams))}
async function responseOn(path,click,predicate){const [r]=await Promise.all([until(path,predicate),click()]);return r.json()}
async function go(view){await p.goto(origin+'/#view='+view+'&project=1');await p.reload();await p.locator('main h1').waitFor()}
async function download(trigger){
  const [d]=await Promise.all([p.waitForEvent('download'),trigger()]);
  assert.equal(await d.failure(),null);
  const bytes=fs.readFileSync(await d.path(),'utf8');
  return {name:d.suggestedFilename(),rows:bytes.replace(/^\uFEFF/,'').split(/\r?\n/).filter(Boolean)};
}
try{
  stageAt('Authentication and keyboard');
  await p.goto(origin);await p.getByLabel('Demo role').selectOption('lead');await button('Open workspace').click();
  await p.locator('.kpi').first().waitFor();const filters=p.getByRole('button',{name:/^Filters/});
  await filters.focus();await p.keyboard.press('Enter');await dialog().waitFor();
  assert.ok(await dialog().evaluate(d=>d.contains(document.activeElement)));
  await p.keyboard.press('Tab');assert.ok(await dialog().evaluate(d=>d.contains(document.activeElement)));
  await p.keyboard.press('Shift+Tab');assert.ok(await dialog().evaluate(d=>d.contains(document.activeElement)));
  await p.keyboard.press('Escape');await dialog().waitFor({state:'hidden'});
  assert.ok(await filters.evaluate(e=>document.activeElement===e),'Escape must restore focus to the opening filter control');
  check('Keyboard dialog','Enter opened filters. Tab and Shift+Tab moved inside. Escape closed it and returned focus to Filters.');
  await p.keyboard.press('Control+k');await dialog().getByLabel('Module or task title').waitFor();
  assert.ok(await dialog().getByLabel('Module or task title').evaluate(el=>el===document.activeElement));
  await p.keyboard.type('Reconcile the Northstar invoice credit');
  await dialog().getByRole('button',{name:/Search tasks for/}).click();
  await p.getByLabel('Search records').waitFor();
  assert.equal(await p.getByLabel('Search records').inputValue(),'Reconcile the Northstar invoice credit');
  const row=table().locator('tbody tr').first();await row.getByText('Reconcile the Northstar invoice credit',{exact:true}).waitFor();
  await row.getByRole('button').click();await dialog().getByText(/RECORD \d+/).waitFor();
  await p.keyboard.press('Escape');await dialog().waitFor({state:'hidden'});
  check('Global search and task detail','Control+K focused the search input. Direct keyboard typing and selection opened the matching persisted record.');
  stageAt('Search, paging and sort');
  const search=p.getByLabel('Search records');
  await search.fill('No such Atlas candidate utility test');await p.getByText('No records match your search.',{exact:false}).waitFor();
  await button('Clear search').click();await table().locator('tbody tr').first().waitFor();assert.equal(await search.inputValue(),'');
  check('No-match recovery','Empty result and Clear search returned the first page.');
  const ids=async()=>table().locator('tbody tr button[aria-label^="Open record"]').evaluateAll(es=>es.map(e=>Number(e.getAttribute('aria-label').split(' ').at(-1))));
  const first=await ids();assert.equal(first.length,20);
  const next=await responseOn('/modules/tasks',()=>button('Next page').click(),q=>q.get('page')==='2');
  await p.getByText(/Page 2/).first().waitFor();const second=await ids();
  assert.deepEqual(second,next.rows.map(r=>r.id));assert.ok(second.every(n=>!first.includes(n)));
  await button('Previous page').click();await p.getByText(/Page 1/).first().waitFor();assert.deepEqual(await ids(),first);
  check('Table pagination',{rows_per_page:first.length,disjoint_second_page:second.length,previous_page_restored:true});
  const header=table().getByRole('button',{name:'Title',exact:true});
  const asc=await responseOn('/modules/tasks',()=>header.click(),q=>q.get('sort')==='title'&&q.get('order')==='asc');
  const desc=await responseOn('/modules/tasks',()=>header.click(),q=>q.get('sort')==='title'&&q.get('order')==='desc');
  assert.ok(asc.rows.every((v,i)=>!i||asc.rows[i-1].title<=v.title));assert.ok(desc.rows.every((v,i)=>!i||desc.rows[i-1].title>=v.title));
  assert.notDeepEqual(asc.rows.map(r=>r.id),desc.rows.map(r=>r.id));
  check('Header sorting',{ascending_first:asc.rows[0].title,descending_first:desc.rows[0].title});
  stageAt('Column visibility and CSV');
  await button('Columns').click();await dialog().getByRole('checkbox',{name:'Owner id',exact:true}).uncheck();
  await dialog().getByRole('button',{name:'Done'}).click();
  assert.equal(await table().getByRole('button',{name:'Owner id',exact:true}).count(),0);
  const records=await download(()=>button('Download this page as CSV').click());
  assert.equal(records.name,'atlas-tasks.csv');assert.equal(records.rows.length,21);
  assert.ok(records.rows[0].includes('"title"')&&!records.rows[0].includes('"owner_id"'));
  assert.ok(records.rows[1].includes('"'+desc.rows[0].title.replaceAll('"','""')+'"'));
  await button('Columns').click();await dialog().getByRole('checkbox',{name:'Owner id',exact:true}).check();
  await dialog().getByRole('button',{name:'Done'}).click();await table().getByRole('button',{name:'Owner id',exact:true}).waitFor();
  const sticky=await table().locator('th').first().evaluate(el=>getComputedStyle(el).position);
  assert.equal(sticky,'sticky');check('Column chooser and record download',{file:records.name,rows:20,hidden_column_excluded:true,restored:true,header_position:sticky});
  stageAt('Controlled failed GET and retry');
  let attempts=0;await p.route('**/api/modules/tasks?**',async route=>{attempts++;if(attempts===1)return route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Disposable verification outage'})});return route.continue()});
  await p.reload();await p.getByRole('alert').getByText('Disposable verification outage',{exact:false}).waitFor();
  await responseOn('/modules/tasks',()=>p.getByRole('alert').getByRole('button',{name:'Retry'}).click());
  await table().locator('tbody tr').first().waitFor();assert.equal(await p.getByRole('alert').count(),0);assert.equal(attempts,2);
  await p.unroute('**/api/modules/tasks?**');check('Fetch failure and Retry','One test-injected 503 surfaced in the live error panel. Retry issued a new GET, removed the error and restored real server rows.');
  stageAt('Chart and reporting cutoff');
  await go('dashboard');await p.locator('.recharts-area').first().waitFor();await p.getByLabel('Trend window').selectOption('3');
  await button('Show data').click();await p.waitForFunction(()=>document.querySelectorAll('.chartTable tbody tr').length===3);
  await button('Show project plan').click();await p.locator('.chartTable th').filter({hasText:/project plan/i}).waitFor();
  const cells=await p.locator('.chartTable tbody tr').first().locator('td').allTextContents();
  const trend=await download(()=>button('Download trend CSV').click());assert.equal(trend.name,'atlas-production.csv');assert.equal(trend.rows.length,4);
  assert.equal(trend.rows[1],cells.map(c=>'"'+c+'"').join(','));
  await button('Hide project plan').click();await button('Show chart').click();await p.locator('.recharts-area').first().waitFor();
  await p.locator('.dateBtn').click();await dialog().getByLabel('Inclusive UTC date').fill('2026-10-31');
  await responseOn('/insights',()=>dialog().getByRole('button',{name:'Apply cutoff'}).click(),q=>q.get('cutoff')==='2026-10-31');
  await p.getByText('Through 2026-10-31 UTC',{exact:false}).waitFor();
  check('Chart window, target, table, CSV and cutoff',{months:3,file:trend.name,verified_csv_rows:3,first_row:cells,cutoff:'2026-10-31'});
  stageAt('Saved filters and share');
  await filters.click();await dialog().locator('[name=cohort]').fill('Juniper');await dialog().getByRole('button',{name:'Apply filters'}).click();
  await filters.click();await dialog().getByLabel('View name').fill('Reusable utility scope');await dialog().getByRole('button',{name:'Save view'}).click();
  await dialog().getByText('View saved.',{exact:true}).waitFor();
  // Capture the application's actual clipboard payload in this isolated page without touching the host clipboard.
  await p.evaluate(()=>Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async v=>{window.__atlasSharedLink=v}}}));
  await dialog().getByRole('button',{name:'Copy internal link'}).click();await dialog().getByText('Scoped link copied.',{exact:true}).waitFor();
  const link=await p.evaluate(()=>window.__atlasSharedLink);assert.deepEqual(JSON.parse(new URLSearchParams(new URL(link).hash.slice(1)).get('filters')),{cohort:'Juniper'});
  await dialog().getByRole('button',{name:'Reset filters'}).click();assert.equal(new URLSearchParams(new URL(p.url()).hash.slice(1)).get('filters'),null);
  await filters.click();await dialog().getByLabel('Saved views').selectOption({label:'Reusable utility scope'});await dialog().waitFor({state:'hidden'});
  assert.deepEqual(JSON.parse(new URLSearchParams(new URL(p.url()).hash.slice(1)).get('filters')),{cohort:'Juniper'});
  const fresh=await context.newPage();const changed=fresh.waitForResponse(r=>new URL(r.url()).pathname==='/api/dashboard'&&new URL(r.url()).searchParams.get('cohort')==='Juniper'&&r.ok());
  const chartScope=fresh.waitForResponse(r=>new URL(r.url()).pathname==='/api/insights'&&new URL(r.url()).searchParams.get('cutoff')==='2026-10-31'&&new URL(r.url()).searchParams.get('months')==='3'&&r.ok());
  await fresh.goto(link);await Promise.all([changed,chartScope]);await fresh.locator('.kpi').first().waitFor();await fresh.close();
  check('Saved view, reset and scoped link','Reopened a named persisted filter; reset removed it from the URL. A new authenticated tab loaded the captured link and requested the Juniper cohort plus the original three-month chart ending 2026-10-31. Clipboard transport used a page-local capture.');
  stageAt('Responsive layout');
  for(const [w,h] of [[1440,900],[1280,800],[768,1024],[390,844]]){
    await p.setViewportSize({width:w,height:h});await go('tasks');await table().locator('tbody tr').first().waitFor();
    const box=await p.evaluate(()=>({viewport:innerWidth,document:document.documentElement.scrollWidth,height:document.documentElement.scrollHeight}));
    assert.ok(box.document<=w,'table page overflow at '+w);
    const rowids=await ids();await table().getByRole('button',{name:'Open record '+rowids[0],exact:true}).click();await dialog().waitFor();
    const bounds=await dialog().boundingBox();assert.ok(bounds.x>=-1&&bounds.x+bounds.width<=w+1&&bounds.height<=h+1,'drawer geometry at '+w);
    await dialog().getByRole('button',{name:'Close panel'}).click();await dialog().waitFor({state:'hidden'});
    const hamburger=p.getByRole('button',{name:'Open navigation',exact:true});
    let mobileNav=false;
    if(await hamburger.isVisible()){await hamburger.click();await p.locator('aside.mobileOpen').waitFor();await p.getByRole('button',{name:'Close navigation',exact:true}).click({position:{x:w-10,y:5}});await p.locator('aside.mobileOpen').waitFor({state:'hidden'});mobileNav=true}
    sizes.push({width:w,height:h,document_width:box.document,drawer_width:Math.round(bounds.width),mobile_navigation:mobileNav});
  }
  check('Four viewport sizes','Task records and their detail drawers were operable at all four widths. Collapsed navigation was opened and dismissed where present.');
  stageAt('Project switch and session exit');await p.setViewportSize({width:1440,height:900});await go('dashboard');
  const choices=await p.getByLabel('Project',{exact:true}).locator('option').evaluateAll(ops=>ops.map(o=>o.value));assert.ok(choices.length>1);
  const other=await responseOn('/dashboard',()=>p.getByLabel('Project',{exact:true}).selectOption(choices[1]),q=>q.get('project_id')===choices[1]);
  await p.locator('.kpi').first().waitFor();assert.ok(other.metrics.length>0);await p.locator('aside .account').click();
  await dialog().getByRole('button',{name:'Sign out'}).click();await p.getByRole('heading',{name:'Enter Atlas'}).waitFor();
  const closed=await p.request.get(origin+'/api/me');assert.equal(closed.status(),401);
  check('Project switch and sign out',{switched_to_project:Number(choices[1]),session_after_sign_out:closed.status()});
  assert.deepEqual(errors,[]);
  const report={label:'Synthetic data • Portfolio simulation',browser:'Chromium',checks,viewports:sizes,page_errors:errors,
    boundaries:'Recorded shared utilities, representative rows, permitted lead session, one controlled HTTP failure and viewport sizes shown. Screen-reader testing and alternate browser engines were outside this run.'};
  fs.writeFileSync('evidence/browser/utilities.json',JSON.stringify(report,null,2)+'\n');
  console.log('Verified '+checks.length+' groups of utility controls.');
}catch(error){console.error('Utility verification stopped at '+stage+': '+error.message,await p.locator('.chartTable,dialog[open],.error').allInnerTexts());throw error}finally{await browser.close()}

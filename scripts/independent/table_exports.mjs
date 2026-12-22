import fs from 'node:fs/promises';
import {chromium} from 'playwright';

const [origin, phase] = process.argv.slice(2);
if (!['localhost','127.0.0.1'].includes(new URL(origin).hostname)) throw Error('A private local demo is required');
const dir='data/independent-audit-exports/'+phase;
await fs.mkdir(dir,{recursive:true});
const exe=[process.env.ATLAS_CHROME,'/Applications/Google Chrome Beta.app/Contents/MacOS/Google Chrome Beta','/usr/bin/google-chrome'];
let executablePath;
for (const p of exe.filter(Boolean)) {try{await fs.access(p);executablePath=p;break;}catch{}}
const browser=await chromium.launch({executablePath,headless:true});
try {
  const page=await browser.newPage();
  await page.request.post(origin+'/api/demo-login',{data:{role:'lead'}});
  const evidence=[];
  for(const s of 'dashboard requirements projects workforce tasks review quality adjudication benchmark finance incidents datasets client assistant audit'.split(' ')){
    await page.goto(origin+'/#view='+s+'&project=1');
    const isTrend=s==='dashboard';
    const apiPath=isTrend?'/api/insights':'/api/modules/'+s;
    const response=page.waitForResponse(r=>new URL(r.url()).pathname===apiPath && r.status()===200);
    await page.reload({waitUntil:'networkidle'});
    const source=await response;
    const button=isTrend?page.getByRole('button',{name:/download.*(trend|data)|download.*csv/i}).first():page.getByRole('button',{name:'Download this page as CSV'});
    if(!await button.count() || !await button.isEnabled()){evidence.push({s,skipped:'empty table or unavailable control'});continue;}
    const d=page.waitForEvent('download',{timeout:6000});await button.click();
    const file=await d;await file.saveAs(dir+'/'+s+'.csv');
    const endpoint=new URL(source.url()).pathname+new URL(source.url()).search;
    const data=await source.json();
    await fs.writeFile(dir+'/'+s+'.json',JSON.stringify(data));
    evidence.push({s,file:file.suggestedFilename(),endpoint});
  }
  await fs.writeFile(dir+'/inventory.json',JSON.stringify(evidence,null,2));
} finally {await browser.close();}

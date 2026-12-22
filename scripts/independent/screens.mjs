import fs from 'node:fs';
import path from 'node:path';
import {chromium} from 'playwright';

const origin = process.env.ATLAS_AUDIT_URL;
if (!origin || !['localhost','127.0.0.1'].includes(new URL(origin).hostname)) throw Error('Set ATLAS_AUDIT_URL to an isolated local service.');
const phase = process.argv[2] || 'pre';
const out = 'evidence/independent/ui/'+phase;
const shots = 'data/independent-audit-ui/'+phase;
for (const dir of [out,shots]) fs.mkdirSync(dir,{recursive:true});
const exe = [process.env.ATLAS_CHROME,'/Applications/Google Chrome Beta.app/Contents/MacOS/Google Chrome Beta','/usr/bin/google-chrome'].find(p=>p&&fs.existsSync(p));
const browser = await chromium.launch({executablePath:exe,headless:true});
const axe = fs.readFileSync('node_modules/axe-core/axe.min.js','utf8');
const views = 'dashboard requirements projects workforce tasks review quality adjudication benchmark finance incidents datasets client assistant audit'.split(' ');
const results = [];
try {
  const context = await browser.newContext({timezoneId:'Africa/Lagos'});
  const page = await context.newPage();
  const issues = [], requests = [];
  page.on('pageerror', e=>issues.push(e.message));
  page.on('response', r=>{if(r.url().includes('/api/')) requests.push([new URL(r.url()).pathname,r.status()]);});
  await page.goto(origin);
  await page.locator('select[name=role]').selectOption('lead');
  await page.getByRole('button',{name:'Open workspace'}).click();
  await page.locator('aside .account').waitFor();
  for (const [width,height] of [[1440,900],[1280,800],[768,1024],[390,844]]) {
    await page.setViewportSize({width,height});
    for (const slug of views) {
      requests.length=0;issues.length=0;
      await page.goto(origin+'/#view='+slug+'&project=1');
      await page.reload({waitUntil:'networkidle'});
      try {
        await page.locator('main h1').waitFor();
      } catch (error) {
        const failure={slug,width,requests:[...requests],errors:[...issues],pageText:(await page.locator('body').innerText()).slice(0,800)};
        fs.writeFileSync(out+'/interrupted.json',JSON.stringify(failure,null,2)+'\n');
        throw error;
      }
      const heading = await page.locator('main h1').innerText();
      await page.screenshot({path:path.join(shots,slug+'-'+width+'.jpg'),type:'jpeg',quality:69,animations:'disabled'});
      const info = await page.evaluate(()=>{
        const box = el=>{const r=el.getBoundingClientRect(); return r.width>0 && r.height>0;};
        return {viewport:innerWidth,document:document.documentElement.scrollWidth,errors:[...document.querySelectorAll('main .error')].map(n=>n.textContent),visibleButtons:[...document.querySelectorAll('main button')].filter(box).length,tables:document.querySelectorAll('main table').length};
      });
      let violations;
      if (width===1440 || width===390) {
        await page.evaluate(axe);
        violations = await page.evaluate(async()=>{
          const a=await globalThis.axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}});
          return a.violations.map(v=>({rule:v.id,impact:v.impact,nodes:v.nodes.map(n=>n.target)}));
        });
      }
      const keyChecks={};
      if (width===390 && slug==='tasks') {
        await page.getByRole('button',{name:'Open navigation'}).click();
        keyChecks.drawerOpens = await page.locator('aside.mobileOpen').isVisible();
        await page.keyboard.press('Escape');
        keyChecks.escapeClosesNavigation = !await page.locator('aside.mobileOpen').count();
        if(!keyChecks.escapeClosesNavigation) await page.getByRole('button',{name:'Close navigation'}).click({position:{x:380,y:100}});
      }
      results.push({slug,width,height,heading,...info,api:[...requests],pageErrors:[...issues],violations,keyChecks});
      fs.writeFileSync(out+'/screens.json', JSON.stringify(results,null,2)+'\n');
    }
  }
} finally {await browser.close();}
console.log(results.length,'screen-size combinations inspected');

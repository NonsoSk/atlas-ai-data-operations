import fs from 'node:fs';
import {chromium} from 'playwright';
const [origin,file]=process.argv.slice(2);
if(!['127.0.0.1','localhost'].includes(new URL(origin).hostname))throw Error('Use an isolated local demo');
const executablePath=[process.env.ATLAS_CHROME,'/Applications/Google Chrome Beta.app/Contents/MacOS/Google Chrome Beta','/usr/bin/google-chrome'].find(p=>p&&fs.existsSync(p));
const browser=await chromium.launch({executablePath,headless:true});
try {
  const ctx=await browser.newContext();
  const page=await ctx.newPage();
  await page.request.post(origin+'/api/demo-login',{data:{role:'lead'}});
  await page.goto(origin,{waitUntil:'networkidle'});
  await page.locator('footer').waitFor();
  const online=await page.locator('footer').innerText();
  await ctx.setOffline(true);
  await page.waitForFunction(()=>!navigator.onLine);
  await page.waitForTimeout(150);
  const offline=await page.locator('footer').innerText();
  await ctx.setOffline(false);
  await page.waitForFunction(()=>navigator.onLine);
  await page.waitForTimeout(150);
  const restored=await page.locator('footer').innerText();
  fs.writeFileSync(file,JSON.stringify({online,offline,restored,passed:/offline/i.test(offline)&&!(/offline/i.test(restored))},null,2)+'\n');
} finally {await browser.close();}

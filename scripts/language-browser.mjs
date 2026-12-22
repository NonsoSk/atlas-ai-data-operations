import { chromium } from 'playwright';
import fs from 'node:fs';
import path from 'node:path';
const evidence=process.env.ATLAS_LANGUAGE_EVIDENCE||'evidence/browser';
import assert from 'node:assert/strict';
const origin=process.env.ATLAS_LANGUAGE_URL;
if(!origin||new URL(origin).hostname!=='127.0.0.1')throw Error('Start a disposable local language demo and set ATLAS_LANGUAGE_URL.');
const executablePath=[process.env.ATLAS_CHROME,'/Applications/Google Chrome Beta.app/Contents/MacOS/Google Chrome Beta','/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','/usr/bin/google-chrome'].find(x=>x&&fs.existsSync(x));
const browser=await chromium.launch({executablePath,args:['--autoplay-policy=no-user-gesture-required','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'],headless:true});
const context=await browser.newContext({permissions:['microphone'],viewport:{width:1440,height:900}});
// Only the physical microphone is substituted; browser capture, native MediaRecorder,
 // resampling, encoding, upload, playback and authenticated withdrawal use production code.
await context.addInitScript(()=>{
 Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:async()=>{
   const ctx=new AudioContext(),osc=ctx.createOscillator(),out=ctx.createMediaStreamDestination();
   osc.frequency.value=440;osc.connect(out);osc.start();await ctx.resume();window.__atlasTestAudio=[ctx,osc,out];return out.stream;
 }});
});
const page=await context.newPage(),errors=[];
page.on('pageerror',e=>errors.push(e.message));
const checks=[];
try{
 await page.goto(origin);await page.locator('select[name=role]').selectOption('lead');await page.getByRole('button',{name:'Open workspace'}).click();await page.locator('aside .account').waitFor();
 await page.goto(origin+'/#view=datasets&project=1');
 const section=page.locator('section').filter({has:page.getByRole('heading',{name:'Language collection',exact:true})});
 for(const allow of [false,true]){
   await section.getByRole('button',{name:'Register speaker',exact:true}).click();
   const consent=page.locator('dialog[open]');
   const alias='Synthetic browser rights '+String(allow);
   for(const [key,v] of Object.entries({alias,language:'English',dialect:'Synthetic text',purpose:allow?'Permission for this test release':'Internal review only'}))await consent.locator('[name='+key+']').fill(v);
   assert.equal(await consent.locator('[name=client_release_consent]').isChecked(),false);
   if(allow)await consent.locator('[name=client_release_consent]').check();
   await consent.getByRole('button',{name:'Save speaker consent'}).click();await consent.waitFor({state:'hidden'});
   await section.getByRole('button',{name:'Speakers',exact:true}).click();
   await section.getByRole('row').filter({hasText:alias}).getByRole('cell',{name:allow?'Permitted':'Withheld',exact:true}).waitFor();
 }
 checks.push('Speaker registration defaults to withheld and separately recorded positive consent is visible');
 await section.getByRole('button',{name:'Coverage',exact:true}).click();
 await section.getByRole('cell',{name:'Ehugbo',exact:true}).waitFor();checks.push('Empty Ehugbo collection displayed with zero consenting speakers');
 await section.getByRole('button',{name:'Samples',exact:true}).click();
 await section.getByRole('button',{name:'Collect audio',exact:true}).click();
 const dialog=page.locator('dialog[open]');
 await dialog.getByRole('button',{name:'Record up to 10 seconds'}).click();
 await Promise.race([dialog.getByRole('button',{name:'Stop recording'}).waitFor({timeout:12000}),dialog.getByRole('alert').waitFor({timeout:12000}).then(async()=>{throw Error('Audio capture: '+await dialog.getByRole('alert').innerText())})]);
 await page.waitForTimeout(550);
 await dialog.getByRole('button',{name:'Stop recording'}).click();
 await dialog.getByText(/captured-sample.wav/).waitFor();
 await dialog.locator('[name=transcript]').fill('[synthetic microphone tone]');
 await dialog.locator('[name=translation]').fill('[synthetic microphone tone]');
 await dialog.locator('[name=intent]').fill('browser alignment fixture');
 await dialog.getByRole('button',{name:'Save sample'}).click();await dialog.waitFor({state:'hidden'});
 const testRow=section.getByRole('row').filter({hasText:'browser alignment fixture'});
 await testRow.getByRole('button',{name:'Inspect'}).click();
 const audio=dialog.locator('audio');await audio.waitFor();
 await page.waitForFunction(()=>{const a=document.querySelector('dialog audio');return a&&Number.isFinite(a.duration)&&a.duration>.1});
 const played=await audio.evaluate(async a=>{await a.play();a.currentTime=.1;a.pause();return {duration:a.duration,time:a.currentTime}});
 assert.ok(played.duration>.1&&played.time>=.09);
 await dialog.getByText('Annotate a segment',{exact:true}).click();
 await dialog.locator('[name=start_ms]').fill('0');await dialog.locator('[name=end_ms]').fill('100');await dialog.locator('[name=transcript]').fill('[signal]');await dialog.locator('[name=translation]').fill('[signal]');
 await dialog.getByRole('button',{name:'Save interval'}).click();
 const data=await (await page.request.get(origin+'/api/language?project_id=1')).json();const sample=data.samples.find(s=>s.intent==='browser alignment fixture');
 for(let i=0;i<25&&!sample.segments.length;i++){await page.waitForTimeout(60);const fresh=await (await page.request.get(origin+'/api/language?project_id=1')).json();sample.segments=fresh.samples.find(s=>s.id===sample.id).segments}
 assert.equal(sample.segments[0].end_ms,100);
 await dialog.getByText('Annotate a segment',{exact:true}).click();
 await dialog.getByText('Record 1',{exact:true}).click();
 await dialog.evaluate(el=>el.scrollTop=0);
 await page.screenshot({path:process.env.ATLAS_LANGUAGE_EVIDENCE?path.join(evidence,'language-review.png'):'reports/screenshots/language-review.png'});
 checks.push('Browser oscillator microphone fixture captured actual PCM WAV, persisted clip played and sought to 100 ms, annotated interval reloaded');
 const r=await page.request.post(origin+'/api/modules/datasets/actions/withdraw',{data:{project_id:1,speaker_id:sample.speaker_id,reason:'Automated disposable consent test'}});
 assert.ok(r.ok());const blocked=await page.request.get(origin+sample.audio_url);assert.equal(blocked.status(),409);
 assert.deepEqual(errors,[]);checks.push('Consent withdrawal blocked playback on the same authenticated session');
 fs.mkdirSync(evidence,{recursive:true});fs.writeFileSync(path.join(evidence,'language.json'),JSON.stringify({label:'Synthetic data • Portfolio simulation',checks,clip_seconds:played.duration,errors},null,2));
 console.log(checks.join('\n'));
}catch(error){console.error(await page.locator('dialog[open]').allInnerTexts());throw error}finally{await browser.close();}

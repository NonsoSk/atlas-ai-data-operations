import {chromium} from "playwright";
import assert from "node:assert/strict";
import fs from "node:fs";
const ids=JSON.parse(process.env.ATLAS_ANNOTATION_CASES||"null");
const base=process.env.ATLAS_ANNOTATION_URL;
if(!ids||!base||new URL(base).hostname!=="127.0.0.1")throw Error("Run scripts/verify_annotations.py to create an isolated fixture.");
const exe=[process.env.ATLAS_CHROME,"/Applications/Google Chrome Beta.app/Contents/MacOS/Google Chrome Beta",
 "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome","/usr/bin/google-chrome"].find(x=>x&&fs.existsSync(x));
const browser=await chromium.launch({headless:true,executablePath:exe});
const p=await browser.newPage({viewport:{width:1440,height:900}}),errors=[];
p.on("pageerror",e=>errors.push(e.message));p.setDefaultTimeout(10000);
try{
  await p.goto(base);await p.locator("select[name=role]").selectOption("reviewer");await p.getByRole("button",{name:"Open workspace"}).click();
  await p.locator("aside .account").waitFor();
  for(const [mode,aid] of Object.entries(ids)){
    await p.goto(base+"/#view=review&project=1&id="+aid);
    const form=p.locator(".annotationEditor");
    await form.getByLabel("Annotation type").waitFor();
    assert.equal(await form.getByLabel("Annotation type").inputValue(),mode);
    await form.getByLabel("Evidence rationale").fill("Check the source before accepting.");
    if(mode==="image regions"){
      const element=form.locator(".regionCanvas");await element.scrollIntoViewIfNeeded();
      const r=await element.boundingBox();const x=r.x+r.width*.2,y=r.y+r.height*.25;
      await p.mouse.move(x,y);await p.mouse.down();await p.mouse.move(r.x+r.width*.7,r.y+r.height*.8,{steps:5});await p.mouse.up();
      assert.ok(Math.abs(Number(await form.getByLabel("Left",{exact:true}).inputValue())-.2)<.02);
      await p.reload();await form.getByLabel("Evidence rationale").waitFor();assert.equal(await form.getByLabel("Evidence rationale").inputValue(),"Check the source before accepting.");
      await form.getByRole("button",{name:"Save evidence annotation"}).scrollIntoViewIfNeeded();
      fs.mkdirSync("reports/screenshots",{recursive:true});await p.screenshot({path:"reports/screenshots/image-region-review.png"});
    }else if(mode==="audio segments"||mode==="screen actions"){
      const numbers=form.locator('input[type=number]');await numbers.nth(0).fill(mode==="screen actions"?"500":"150");await numbers.nth(1).fill(mode==="screen actions"?"900":"430");
    }else if(mode==="evidence spans"){
      const text=form.getByLabel("Select an evidence span");await text.focus();await text.press("Home");await text.press("Shift+Control+ArrowRight");
      const selected=await text.evaluate(n=>n.selectionEnd-n.selectionStart);
      if(selected===0){await text.press("Shift+ArrowRight")}
    }else if(mode==="pairwise preference"){
      const choices=form.getByRole("radio"),order=await choices.evaluateAll(x=>x.map(n=>n.value));
      await p.reload();await choices.first().waitFor();assert.deepEqual(await choices.evaluateAll(x=>x.map(n=>n.value)),order);await choices.first().check();
    }else if(mode==="scoring rubric"){await form.getByLabel("Evidence support score").selectOption("2")}
    else if(mode==="chart QA"){await form.getByLabel("Source reference").fill("current minus prior");await form.getByLabel("Answer from the chart").fill("+5 observations")}
    else {await form.getByLabel("Source reference").fill("receiving log");await form.getByLabel("Claim classification").selectOption("Contradicted")}
    const save=form.getByRole("button",{name:"Save evidence annotation"});
    await Promise.all([p.waitForResponse(r=>r.url().includes("review/actions/annotate")&&r.status()===200),save.click()]);
    if(mode==="pairwise preference"||mode==="scoring rubric"){
      const escalate=mode==="pairwise preference";
      await Promise.all([p.waitForResponse(r=>r.url().includes("review/actions/"+(escalate?"escalate":"vote"))&&r.status()===200),
        form.getByRole("button",{name:escalate?"Escalate to expert":"Abstain",exact:true}).click()]);
    }
    console.log("Verified",mode);
  }
  assert.deepEqual(errors,[]);
}finally{await browser.close()}

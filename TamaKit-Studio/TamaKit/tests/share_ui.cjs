/* Run against a private, freshly launched native instance with the matching inputs. */
const {chromium}=require('playwright'),assert=require('node:assert/strict'),fs=require('node:fs');
(async()=>{
 const url=process.argv[2];
 assert(/^http:\/\/127\.0\.0\.1:\d+\/$/.test(url));
 const browser=await chromium.launch({executablePath:process.env.CHROME||'/usr/bin/chromium'});
 try {
  const errors=[];
  for(const k of ['P1J','DIGI-V1','DIGI-V4']){
  const page=await browser.newPage({viewport:{width:1320,height:840}});
  page.on('pageerror',e=>{errors.push(e.message);console.error(e.message)});
  page.setDefaultTimeout(45000);
   await page.goto(url);
   await page.click('#btn-lab');
   await page.click('[data-lab="'+k+'"]');
   if(k==='P1J'){
    await page.click('#lab-load');
    await page.waitForFunction(()=>S.project?.inputs?.base==='P1J' && S.roster);
    await page.evaluate(async()=>{S.checkRuns=false;S.step='export';await doBuild()});
    await page.click('#btn-share-mod');
   }
   const pending=page.waitForEvent('download');
   await page.click(k==='P1J'?'#dlg-buttons [value="ok"]':'#lab-reference');
   const dl=await pending;
   const file=dl.suggestedFilename();
   assert(file.startsWith(k+'-')&&/^[A-Z0-9-]+-(friends|standard|trio)\.tkmod$/.test(file));
   assert.deepEqual(fs.readFileSync(await dl.path()),fs.readFileSync('../References/'+file));
   if(k==='P1J'){
    await page.click('#live-play');
    await page.click('#live-save');
    await page.waitForFunction(async()=> (await api('local-pets',{op:'list',job:S.buildJob})).items.length>0);
    await page.click('#live-load');
    await page.click('#dlg-buttons [value="resume"]');
    await page.waitForFunction(()=>document.body.innerText.includes('Pet loaded'));
    await page.click('#live-stop');
   }
   await page.close();
   console.log(k,'verified reference download');
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

/* Run against a disposable native Studio workspace with all seven inputs. */
const {chromium}=require('playwright'),assert=require('node:assert/strict');
(async()=>{
 const url=process.argv[2];assert(/^http:\/\/127\.0\.0\.1:\d+\/$/.test(url));
 const browser=await chromium.launch({executablePath:process.env.CHROME||'/usr/bin/chromium'});
 const page=await browser.newPage({viewport:{width:1366,height:852}});
 try{
  const errors=[];
  page.on('pageerror',e=>{errors.push(e.message);console.error(e.message)});
  await page.route('**/*',r=>r.request().url().startsWith(url)?r.continue():r.abort());
  page.setDefaultTimeout(25000);
  const fit=async label=>{
    const excess=await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
    assert(excess<=1,label+' overflows by '+excess+'px');
  };
  const click=s=>page.click(s);
  const openRail=async()=>{if(await page.isVisible('#rail-open')&&!await page.isVisible('#rail'))await click('#rail-open');};
  const go=async route=>{await openRail();await click('[data-route="'+route+'"]');await fit(route);};
  const resize=async width=>{await page.setViewportSize({width,height:812});await fit(String(width));};
  await page.goto(url);await page.waitForSelector('.model-card');
  assert.equal(await page.locator('.model-card').count(),7);
  for(const width of [320,390,760,860,1024,1300,1600])await resize(width);
  await click('[data-group=Digimon]');
  assert.equal(await page.locator('.model-card').count(),4);
  await page.fill('#library-search','v1');
  assert.equal(await page.locator('.model-card').count(),1);
  await page.fill('#library-search','missing');await click('.no-match button');
  await click('#btn-settings');await page.selectOption('#theme','dark');
  await page.waitForSelector('html[data-theme=dark]');
  await page.selectOption('#theme','light');await page.keyboard.press('Escape');
  await click('[data-model=P1J]');await page.waitForSelector('#view .card');
  await go('draw');
  const before=await page.evaluate(()=>framesOf(S.char)[0].join(''));
  await page.locator('#pixed').click({position:{x:10,y:10}});
  assert.notEqual(await page.evaluate(()=>framesOf(S.char)[0].join('')),before);
  await click('#btn-undo');
  assert.equal(await page.evaluate(()=>framesOf(S.char)[0].join('')),before);
  await click('#btn-redo');
  await click('#btn-library');await click('#dlg-buttons button[value=x]');
  assert(await page.isVisible('#pixed'));
  const name='Studio check '+Date.now();
  await page.fill('#projname',name);await click('#btn-save');await page.waitForSelector('#dirty',{state:'hidden'});
  await click('#btn-library');await click('#btn-open');
  await page.locator('#dlg-body .it').filter({hasText:name}).click();
  await page.waitForSelector('#view .card');
  assert.notEqual(await page.evaluate(()=>framesOf(1)[0].join('')),before);
  console.log('Library filters, themes, pixel edit, undo, redo and saved project verified');
  await resize(390);
  for(const k of ['draw','behaviour','chart','secrets','extras','export'])await go(k);
  await openRail();await click('#mode-advanced');
  for(const k of ['project','characters','tables','sound','scenes','minigames','menus','tree','secrets','translate','chart','build']){
    await go(k);await page.waitForTimeout(180);await fit(k);
  }
  await openRail();await click('#btn-library');
  await click('[data-model=DIGI-V1]');await page.waitForSelector('#mapped-tabs',{state:'attached',timeout:120000});
  for(const k of ['chars','evo','text','sound','pics','care','build'])await go(k);
  await go('chars');await click('#form-enable');await go('build');
  assert(await page.isEnabled('#pets-build'));
  const digiName='Digital '+Date.now();
  await page.fill('#projname',digiName);await click('#btn-save');await page.waitForSelector('#dirty',{state:'hidden'});
  await openRail();await click('#btn-library');await openRail();await click('#btn-open');
  await page.locator('#dlg-body .it').filter({hasText:digiName}).click();
  await page.waitForFunction(()=>S.pets&&S.project?.inputs.base==='DIGI-V1'&&PETS.form_art);
  await go('build');
  await resize(1200);
  await click('#pets-build');await page.waitForSelector('#pets-result',{timeout:120000});
  assert(await page.isVisible('#live-play'));
  await resize(375);
  assert.deepEqual(errors,[]);
  console.log('Guided, advanced, vintage navigation and custom form build verified');
 }catch(e){
  console.error((await page.locator('body').innerText()).slice(0,250));throw e;
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});

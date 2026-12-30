/* Private, local integration. Test the actual downloads and reimport them. */
const {chromium}=require('playwright'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
(async()=>{
 const url=process.argv[2];
 assert(/^http:\/\/127\.0\.0\.1:\d+\/$/.test(url));
 const browser=await chromium.launch({executablePath:process.env.CHROME||'/usr/bin/chromium'});
 const page=await browser.newPage({viewport:{width:1320,height:860}});
 try {
  const errors=[];
  page.on('pageerror',e=>{errors.push(e.message);console.error(e.message)});
  page.on('dialog',d=>d.accept());
  await page.route('**/*',r=>r.request().url().startsWith(url)?r.continue():r.abort());
  page.setDefaultTimeout(90000);
  await page.goto(url);
  await page.waitForFunction(()=>typeof S!=='undefined'&&S.info,null,{timeout:90000});
  await page.click('#btn-workshop');
  const save=async kind=>{
    assert(await page.isDisabled('#ws-save'));
    await page.check('#ws-rights');
    const pending=page.waitForEvent('download');
    await page.click('#ws-save');
    const dl=await pending;
    assert.equal(dl.suggestedFilename(),'tamakit-'+kind+'.tkcreate');
    const buffer=fs.readFileSync(await dl.path());
    assert.equal(JSON.parse(buffer).kind,kind);
    console.log(kind,buffer.length,'bytes');
    return {name:dl.suggestedFilename(),mimeType:'application/json',buffer};
  };
  const open=async f=>{
    await page.setInputFiles('#ws-file',f);
    await page.waitForFunction(()=>document.querySelector('#ws-note').textContent.startsWith('Checked.'));
  };
  await page.fill('#ws-name','NOVA');
  await page.click('[data-i="28"]');
  await page.click('#ws-add');
  await page.click('[data-i="29"]');
  const character=await save('character');
  assert.equal(JSON.parse(character.buffer).frames.length,2);
  await page.selectOption('#ws-kind','art');
  await page.fill('#ws-name','FAN');
  await page.click('[data-i="10"]');
  const art=await save('art');
  await page.selectOption('#ws-kind','game');
  await page.waitForSelector('#ws-rules');
  const game=await save('game');
  await page.setInputFiles('#ws-file',{...game,buffer:Buffer.concat([game.buffer,Buffer.from('PRIVATE')])});
  await page.waitForFunction(()=>document.querySelector('#ws-note').textContent.includes('Invalid'));
  await page.click('#ws-close');
  if(await page.locator('#web-rom-input').count()){
    const dir=process.env.TAMAKIT_ROMS;
    await page.setInputFiles('#web-rom-input',fs.readdirSync(dir).filter(n=>n.endsWith('.bin')).map(n=>path.join(dir,n)));
    await page.waitForFunction(()=>S.info.roms.length===3&&new Set(S.info.pets.map(p=>p.id)).size===4);
  }
  async function apply(file){
    await page.click('#btn-workshop');await open(file);
    await page.click('#ws-apply');
    await page.waitForFunction(()=>!document.querySelector('#workshop').open);
  }
  await page.evaluate(async()=>{S.project=newProject('P1J');S.step='character';await loadRoster();render();});
  await apply(character);
  assert(await page.evaluate(()=>newSpec(12).name==='NOVA'&&framesOf(12)[1][1][13]==='#'));
  await page.evaluate(()=>{
    window.savedProject=S.project; S.project=structuredClone(S.project);
    addModule(S.project,'game_menu',{games:['stock','a','b','c','d']});
    window.beforeFull=JSON.stringify(S.project);
  });
  await page.click('#btn-workshop');await open(game);await page.click('#ws-apply');
  await page.waitForFunction(()=>document.querySelector('#ws-note').textContent.includes('capacity'));
  assert(await page.evaluate(()=>JSON.stringify(S.project)===window.beforeFull));
  await page.click('#ws-close');
  await page.evaluate(()=>{S.project=window.savedProject;});
  await apply(game);
  assert(await page.evaluate(()=>S.project.scene.title==='SYNC'));
  const result=await page.evaluate(async()=>await waitJob((await api('build',{project:S.project})).job));
  assert(result.result?.ok,result.error||JSON.stringify(result.result?.bad));
  console.log('P1J built');
  await page.evaluate(async()=>{
    S.dirty=false;
    const m=(await api('lab')).models['DIGI-V1'];
    const p=S.info.pets.find(x=>x.sha256===m.original);
    await petPick(p.file,null,'',true);
  });
  await page.waitForFunction(()=>S.pets&&PETS.survey&&!PETS.busy,null,{timeout:90000});
  assert.equal(await page.evaluate(()=>PETS.survey.id),'DIGI-V1');
  await apply(art);
  await apply(game);
  assert(await page.evaluate(()=>PETS.form_art[1][2]==='#' && PETS.slots.title==='SYNC'));
  console.log('V1 applied');
  assert.deepEqual(errors,[]);
 }catch(e){
   console.error(await page.locator('#ws-note').allTextContents(),(await page.locator('body').innerText()).slice(-330));
   throw e;
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});

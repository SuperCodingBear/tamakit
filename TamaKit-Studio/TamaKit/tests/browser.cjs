const {chromium}=require('playwright'), assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME||'/usr/bin/chromium',args:['--no-sandbox']});
 try{
  const page=await browser.newPage();page.setDefaultTimeout(120000);
  const errors=[];page.on('pageerror',e=>{errors.push(e.message);console.error(e)});
  const url=process.argv[2];assert(/^http:\/\/127\.0\.0\.1:\d+\/$/.test(url));
  await page.route('**/*',r=>r.request().url().startsWith(url)?r.continue():r.abort());
  await page.goto(url);
  await page.waitForFunction(()=>typeof S!=='undefined'&&S.info&&window.__webReady);
  const dir=process.env.TAMAKIT_ROMS;
  const inputs=fs.readdirSync(dir).filter(n=>n.endsWith('.bin')).map(n=>path.join(dir,n));
  await page.setInputFiles('#web-rom-input',inputs);
  await page.waitForFunction(()=>S.info.roms.length===3&&new Set(S.info.pets.map(p=>p.id)).size===4);
  const keys=await page.evaluate(async()=>{window.profiles=(await api('lab')).models;return Object.keys(profiles)});
  assert.deepEqual(keys.sort(),['DIGI-V1','DIGI-V2','DIGI-V3','DIGI-V4','P1-EN-retail','P1J','P2J']);
  assert.equal(await page.evaluate(()=>S.info.public),true);
  assert.equal(await page.evaluate(()=>S.info.rom_files.length+S.info.rejected.length),inputs.length);
  assert.equal(await page.locator('.model-card').count(),7);
  for(const k of keys) {
   const passed=await page.evaluate(async k=>{
    const m=profiles[k], vintage=!m.project;
    let job;
    if(vintage){
      const file=S.info.pets.find(p=>p.sha256===m.original).file;
      ({job}=await api('pets/build',{file,sha256:m.original,...(m.trio||{form_art:m.art,slots:FORM_DUO})}));
    }else{
      const {mod}=await api('mod/export',{project:m.project});
      if(Object.keys(mod).sort().join()!=='format,model,preset,sha256')throw Error('bad fields');
      const {project}=await api('mod/open',{mod});
      ({job}=await api('build',{project}));
    }
    const j=await waitJob(job);
    if(!j.result?.rom||j.result.patch||j.result.report||j.result.bad?.length||j.result.ok===false)throw Error(k+' '+(j.error||JSON.stringify(j.result?.bad)));
    if(!j.result.origin?.private || Object.values(j.result.origin.counts).reduce((a,b)=>a+b,0)!==8192) throw Error('missing origin');
    const preset=vintage?(m.trio?'trio':'standard'):'friends';
    const expected=await api('reference?f='+k+'-'+preset+'.tkmod');
    if(expected.model!==k||expected.preset!==preset||Object.keys(expected).length!==4)throw Error('reference');
    const data=await (await fetch(j.result.rom)).arrayBuffer();
    const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",data)),b=>b.toString(16).padStart(2,"0")).join('');
    if(k==='P1J'){
     const {sid}=await api('play/start',{job});
     const {pet}=await api('play/save',{sid});
     await api('local-pets',{op:'save',job,pet});
     const {items}=await api('local-pets',{op:'list',job});
     const loaded=await api('local-pets',{op:'load',job,id:items[0].id});
     if(loaded.pet.state!==pet.state)throw Error('local pet state');
     await api('play/load',{sid,pet:loaded.pet});
     await api('play/stop',{sid});
     const r=await api('report',{job,note:'SECRET_TEST'});
     const zip=await (await fetch(r.download)).arrayBuffer();
     if(!new TextDecoder().decode(zip).includes('summary.json')||zip.byteLength>500)throw Error('summary');
    }
    return data.byteLength===16384&&hash===(m.trio_test||m).sha256;
   },k);
   assert(passed,k);console.log(k,'exact');
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

const {chromium}=require('playwright'), assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({executablePath:'/usr/bin/chromium',args:['--no-sandbox']});
 try {
  const page=await browser.newPage({viewport:{width:1200,height:850}});
  page.setDefaultTimeout(100000);
  const errors=[];
  page.on('pageerror',e=>{errors.push(e.message);console.error(e)});
  await page.goto(process.argv[2]);
  await page.waitForFunction(()=>typeof S!=='undefined'&&S.info&&typeof openLab==='function');
  await page.click('#btn-lab');
  await page.waitForSelector('[data-lab]');
  const keys=await page.locator('[data-lab]').evaluateAll(a=>a.map(x=>x.dataset.lab));
  assert.equal(keys.length,7);
  let total=0,cohorts=0,seen=0;
  for(const k of keys){
   await page.click('[data-lab="'+k+'"]');
   await page.click('#lab-care-paths summary');
   const stats=await page.evaluate(()=>{
     const egg=document.querySelector('#lab-care-egg'),body=document.querySelector('#lab-care-list');
     let count=0;
     for(const e of egg?egg.options:[null]){
       if(e){egg.value=e.value;egg.onchange()}
       if(!body.querySelector('.lab-branch')||/undefined|NaN/.test(body.textContent))throw Error(body.textContent);
       count+=body.querySelectorAll('.lab-branch').length;
     }
     return [egg?2:1,count];
   });
   cohorts+=stats[0]; seen+=stats[1];
   await page.click('#lab-branches summary');
   await page.waitForSelector('#lab-outcomes .lab-branch');
   const n=await page.evaluate(()=>{
     const byId=id=>document.getElementById(id);
     const selector=byId('lab-form'),egg=byId('lab-egg'),body=byId('lab-outcomes');
     let count=0,matched=0;
     for(const e of egg?egg.options:[null]){
       if(e){egg.value=e.value;egg.onchange()}
       for(const form of selector.options){
         selector.value=form.value;selector.onchange();
         if(!body.children.length||body.textContent.includes('undefined'))throw Error(body.textContent);
         count+=body.children.length;
         matched+=body.querySelectorAll('.lab-confirmed').length;
       }
     }
     return [count,matched];
   });
   console.log(k,n);
   total+=n[0];
   assert.equal(n[1],stats[1]);
   if(k.startsWith('P')){
     await page.selectOption('#lab-form','5');
     const b=await page.innerText('#lab-outcomes');
     await page.selectOption('#lab-egg','A');
     assert.notEqual(await page.innerText('#lab-outcomes'),b);
   }
  }
  assert.deepEqual(errors,[]);
  assert.equal(total,363);
  assert.equal(cohorts,10);
  assert.equal(seen,69);
  console.log(seen,"observed decisions");
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

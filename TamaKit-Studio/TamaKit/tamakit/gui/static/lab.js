'use strict';
const lab = {catalog:null,tests:new Map()};
const labText=(tag,text,cls='')=>h(tag,{class:cls},text);
const labButton=(label,id,fn,disabled=false)=>h('button',{type:'button',id,disabled,onclick:fn},label);
function labActive(){
 const baseId=S.project?.inputs?.base;
 if(S.pets) return PETS.survey?.id?.toUpperCase();
 return baseId;
}
function labRoute(k){
 if(k.startsWith('P')) return 'Choose A or B at the egg screen. Use Game for the arcade. Custom adults C–F have separate designs per egg.';
 if(k.startsWith('DIGI'))return 'Press C on Training for the arcade. B trains and the battle icon links. A virtual form uses ID 3 to preserve the link protocol.';
}
async function labLoad(k,d,trio=false){
 if(S.building||PETS.busy)return;
 if(unsaved() && !await confirmLeave())return;
 if(LIVE.sid)await liveStop();
 if(d.project){
   const p=d.project.modules.some(m=>m.params?.prepend_friends)?await api("lab/local",{model:k}):JSON.parse(JSON.stringify(d.project));
   if(S.pets)Object.assign(S,PETS.previous,{pets:false});
   Object.assign(S,{project:p,name:'',dirty:true,step:'character',mode:'beginner',editEgg:'A',hist:[],fut:[],build:null,buildJob:null,roster:null,preview:null,ed:null});
   scheduleRoom();await loadRoster();render();
 }else{
   const source=S.info.pets.find(x=>x.sha256===d.original);
   const project={format:PET_FORMAT,name:'',inputs:{base:source.id,sha256:d.original},changes:{...emptyPetChanges(),form_art:formCopy(d.art),slots:formCopy(FORM_DUO)}};
   if(trio)Object.assign(project.changes,formCopy(d.trio));
   await petPick(source.file,project,"",true);
   if(S.project!==project)return;
   S.dirty=true;render();
 }
 if(trio)return toast('Three games and expanded artwork loaded. Edit in Characters or build in Growth Lab.',5000);
 toast('Editable reference loaded. Open Growth Lab to build and compare.',5000);
}
function normalCare(k,d){
 const p=k.startsWith('P'),byHead=p;
 const {decisions}=d.care_paths, controlled=d.trio_checks||d.branch_checks;
 const section=h('details',{id:'lab-care-paths'},h('summary',{},'Normal care · '+decisions.length+' decisions observed'));
 const picker=h('select',{id:'lab-care-egg','aria-label':'Normal care egg'},...['A','B'].map(e=>h('option',{value:e},'Egg '+e)));
 const body=h('div',{id:'lab-care-list','aria-live':'polite'});
 const tip=p?'After ID 2, keep giving meals, skip discipline and wait for three care mistakes before resuming snacks. At least three of each kind lead to branch 5. Let discipline mistakes reach seven or more by the adult decision.':
   'With no care mistakes ID 2 became virtual 16, which grew into ID 6. Delaying feeding until one missed call gave native ID 3.'+(k==='DIGI-V3'?' Training 48 times from ID 3 gave ID 5. Without training it became ID 7.':'');
 const labels={care:'Care mistakes',discipline:'Discipline mistakes',disc:'Discipline mistakes',hour:'Hour',
  weight:'Weight',weight10:'Weight tens',
  overfeed:'Overfeeds',sleep:'Wakings'};
 function paint(){
   const egg=p?picker.value:'';
   const rows=decisions.filter(r=>r.egg===egg).sort((a,b)=>a.at-b.at||a.index-b.index);
   const seen=new Set(rows.map(r=>r.dst));
   const all=controlled.examples.filter(x=>d.trio_checks?x[2]!=null:x[0]===egg).map(x=>x[d.trio_checks?1:4]);
   const order=(a,b)=>a-b;
   const roster=p?d.project.modules.find(m=>m.use==='roster').params[egg==='B'?'egg_b_characters':'characters']:null;
   const name=id=>p&&id>=12?id+' '+roster[id.toString(16).toUpperCase()].name:id===16?'16 (virtual)':id;
   const missing=[...new Set(all)].filter(id=>!seen.has(id)).sort(order);
   body.replaceChildren(labText('p','Observed destinations · '+[...seen].sort(order).map(name).join(', '),'lab-ok'),
     labText('p','Still unconfirmed · '+(missing.map(name).join(', ')||'None among the tested destinations'),'muted'),
     labText('p',tip),
     ...(p?[h('div',{class:'lab-friends'},...[
       'Maintain care through the last night.',
       'Leave the lights on for one extra mistake.',
       'Around 75 h, pause food. Resume meals at four mistakes and snacks at five.',
       'Around 75 h, pause food. Resume meals at five mistakes and snacks at six.'
     ].map((hint,i)=>h('div',{class:'lab-care-tip'},labText('b',name(i+12)),labText('span',(i+3)+(i===3?'+':'')+' care mistakes · '+hint))))]:[]),
     ...rows.map(r=>{
       const parts=[(r.at/3600).toFixed(1)+' h'];
       if(byHead)parts.push('Branch '+r.head);
       parts.push((d.trio_checks?'Rule ':'Case ')+r.rule);
       for(const [key,v] of Object.entries(r.inputs)){
         if(labels[key])parts.push(labels[key]+' '+(Array.isArray(v)?v.join(' / '):v));
       }
       if(r.inputs.train1!=null)parts.push('Training '+(r.inputs.train1+16*r.inputs.train16));
       if(r.next!=null)parts.push(r.next===15?'Final':'Next branch '+r.next);
       if(r.end!==r.at)parts.push('Emerged by '+(r.end/3600).toFixed(1)+' h');
       return h('div',{class:'lab-branch'},labText('b',r.src===r.dst?'Stay at '+r.dst:'ID '+r.src+' → '+r.dst),labText('span',parts.join(' · ')));
     }));
 }
 picker.onchange=paint;
 section.append(labText('p',(d.trio_checks?'Three games + expanded art':p?'Two eggs + five games':'Editable reference')+' · Buttons and ordinary timers from hatch. Rows combine different runs. Times show when each change was first seen. Unconfirmed outcomes may still be possible.'));
 if(p)section.append(h('label',{},'Show results for ',picker));
 paint();
 section.append(body);
 return section;
}
function observedRule(k,proof,row){
 const i=proof.examples.indexOf(row);
 const match=lab.catalog.models[k].care_paths?.decisions.find(r=>r.index===i);
 return match?[labText('small','Same rule and outcome observed in care','lab-ok lab-confirmed')]:[];
}
function referenceBranches(k,proof){
 const p=k.startsWith('P'),byBranch=p;
 const section=h('details',{id:'lab-branches'},h('summary',{},'Reference evolution · '+proof.examples.length+' emulator replays'));
 const heads=[...new Set(proof.examples.map(row=>row[1]))];
 const select=h('select',{id:'lab-form','aria-label':byBranch?'Starting branch':'Starting form'},
   ...heads.map(id=>h('option',{value:String(id)},(byBranch?'Branch ':'ID ')+id+(id===16?' · virtual':''))));
 const eggs=h('select',{id:'lab-egg','aria-label':'Egg'},...['A','B'].map(e=>h('option',{value:e},'Egg '+e)));
 const body=h('div',{'aria-live':'polite',id:'lab-outcomes'});
 const labels={care:'Care mistakes',discipline:'Discipline mistakes',disc:'Discipline mistakes',hour:'Hour',
  weight:'Weight',
  weight10:'Weight tens'};
 const roster=egg=>lab.catalog.models[k].project.modules.find(m=>m.use==='roster').params[egg==='B'?'egg_b_characters':'characters'];
 function paint(){
   const id=Number(select.value);
   const rows=proof.examples.filter(([egg,head])=>head===id&&(!egg||eggs.value===egg));
   body.replaceChildren(...rows.map(([egg,,rule,from,to,inputs,next],i)=>{
     const name=p&&to>=12?' · '+roster(egg)[to.toString(16).toUpperCase()].name:'';
     const route=from===to?'Stay at '+to:'ID '+from+' → '+to+name;
     const parts=Object.entries(inputs).map(([key,value])=>labels[key]+' '+value);
     if(next!=null)parts.push(next===15?'Final':'Next branch '+next);
     return h('div',{class:'lab-branch'},labText('b',route),h('span',{},['Case '+rule,...parts].join(' · '),...observedRule(k,proof,rows[i])));
   }));
 }
 select.onchange=eggs.onchange=paint;
 select.value=String(p?5:2);
 eggs.value='A';
 paint();
 section.append(labText('p',proof.cases.toLocaleString()+' CPU input combinations checked. Each row shows a controlled emulator replay of this reference build.'),
   labText('p',p?'Both eggs followed their own growth paths. All five games ran on each of the 15 forms per egg.':
   'BEAM and BOLT ran on '+proof.forms+' forms. The original game was also checked on this build.'));
 const controls=h('div',{class:'tools'},select);
 if(p)controls.append(eggs);
 section.append(controls,body,labText('small','Examples use accelerated timers. Edited projects can give different results.','muted'));
 return section;
}
function branchChecks(k,proof){
 const total=proof.edges.reduce((sum,edge)=>sum+edge[2],0);
 const section=h('details',{id:'lab-branches'},h('summary',{},'Three-game preset · '+proof.rules+' rules · '+proof.examples.length+' emulator replays'));
 const forms=[...new Set(proof.edges.map(e=>e[0]))];
 const select=h('select',{id:'lab-form','aria-label':'Starting form'},...forms.map(id=>h('option',{value:String(id)},'ID '+id+(id===16?' · virtual':''))));
 const body=h('div',{'aria-live':'polite',id:'lab-outcomes'});
 const desc=inputs=>{
   const parts=[];
   if(inputs.care!=null)parts.push('Care mistakes '+inputs.care);
   if(inputs.overfeed!=null)parts.push('Overfeeds '+inputs.overfeed);
   if(inputs.sleep!=null)parts.push('Wakings '+inputs.sleep);
   if(inputs.train16!=null||inputs.train1!=null)parts.push('Training '+(16*(inputs.train16||0)+(inputs.train1||0)));
   if(inputs.battle!=null)parts.push(inputs.battle?'15 battles · qualifying roll':'14 battles · below minimum');
   return parts.join(' · ')||'No extra condition';
 };
 function paint(){
   const id=Number(select.value);
   const rows=proof.examples.filter(e=>e[0]===id);
   body.replaceChildren(...rows.map(([,out,rule,inputs],i)=>
      h('div',{class:'lab-branch'},labText('b',id===out?'Stay at '+id:'→ ID '+out),h('span',{},rule==null?'Final form check':'Rule '+(rule+1)+' · '+desc(inputs),...observedRule(k,proof,rows[i])))));
 }
 select.onchange=paint;
 select.value='16';
 paint();
 section.append(labText('p',total.toLocaleString()+' counter combinations checked on the CPU. The examples below use controlled inputs at evolution. Each row shows one verified outcome.'),
   labText('p','All 15 forms trained. The 13 battle-ready forms linked after arcade play. Babies 1 and 2 could not link. Virtual ID 16 uses ID 3 in battle.'),
   labText('p','All 15 forms reached nine hits in BEAM, BOLT and DRIFT and returned to care.'),
   h('label',{},'Starting form ',select),body,labText('small','The examples apply to the exact three-game preset. Each starting form has its own rule numbers.','muted'));
 return section;
}
async function openLab(preferred){
 try{
  lab.catalog??=await api('lab');
  const models=lab.catalog.models,active=labActive();
  const keys=Object.keys(models).sort();
  let key=models[preferred]?preferred:models[active]?active:'P1J';
  const shell=h('dialog',{id:'growth-lab'}),detail=h('div',{class:'lab-detail'}),nav=h('div',{class:'lab-nav'});
  const source=k=>models[k].project?S.info.roms.some(x=>x.id===k)||S.info.editions.some(x=>x.spec===k):S.info.pets.some(x=>x.sha256===models[k].original);
  const close=()=>shell.close();
  shell.addEventListener('close',()=>shell.remove());
  function paint(){
   const d=models[key],cur=active===key,k=key;
   const build=cur?(S.pets?PETS.build:S.build):null;
   const match=build?.sha256===d.sha256;
   const run=d.trio_test,trioMatch=!!run && run.sha256===build?.sha256;
   nav.replaceChildren(...keys.map(n=>h('button',{'data-lab':n,'aria-pressed':n===key?'true':'false',onclick:()=>{key=n;paint();detail.scrollTop=0}},n,h('span',{title:source(n)?'Source available':'Source required'},source(n)?'●':'○'))));
   const launch=labButton('Open editable recipe','lab-load',async()=>{close();try{await labLoad(k,d)}catch(e){toast(e.message,8000)}},!source(k));
   launch.className='primary';
   if(d.project)launch.textContent='Open two eggs + 5 games';
   const pack=build?.packing;
   const actions=h('div',{class:'tools'},launch);
   if(!d.project)actions.append(labButton('Share '+(d.trio?'three-game':'standard')+' reference','lab-reference',()=>{
      saveReference({format:'tamakit-vintage-reference/2',model:k,sha256:d.original,preset:d.trio?'trio':'standard'});
   }));
   if(k.startsWith('DIGI-')){
     actions.append(labButton('Open 3 games + expanded art','lab-trio',async()=>{
       close();
       try{await labLoad(k,d,true)}catch(e){toast(e.message,8000)}
     },!source(k)));
   }
   let packingPicker;
   if(cur){
     actions.append(labButton('Build current project','lab-build',async()=>{close();if(S.pets)await petBuild();else await doBuild();await openLab(k)},S.building||!!PETS.busy));
     if(d.project){
       const picker=h('select',{id:'lab-deep','aria-label':'Packing mode'},
        h('option',{value:'standard'},'Standard packing'),
        h('option',{value:'balanced'},'Deep · cap bank selects'),
        h('option',{value:'deep'},'Deep · fewest words'));
       picker.value=S.project.packing_mode||'standard';
       picker.onchange=()=>{commit(p=>{if(picker.value==='standard')delete p.packing_mode;else p.packing_mode=picker.value});paint()};
       packingPicker=picker;
     }
   }
   if(cur&&!d.project&&S.pets){
     actions.append(vintagePacking('lab-relocate',paint));
     if(PETS.slots?.format===FORM_DUO.format)actions.append(labButton(PETS.slots.title===FORM_TRIO.title?'Replace trio with KICK':'Replace pair with KICK','lab-kick',()=>installKick(paint)));
   }
   const state=build?.sha256?(trioMatch?'Exact match to the three-game lifecycle test':match?'Exact match to tested image':'Different from the reference · recorded lives apply to the original layout'):cur?'Build to compare against the tested image':source(k)?'Original available':'Add the matching original ROM to open this recipe';
   const card=h('section',{class:'lab-card'},labText('h2',k),labText('p','Reference · '+d.games.join('  ·  ')),labText('p',labRoute(k)),actions,labText('p',state,match||trioMatch?'lab-ok':'muted'));
   if(d.care_paths)card.append(normalCare(k,d));
   if(d.branch_checks)card.append(referenceBranches(k,d.branch_checks));
   if(run){
     const test=h('details',{id:'lab-trio-life'},h('summary',{},'Three-game preset · adult ID '+run.adult+' at '+(run.first/3600).toFixed(1)+' h'));
     if(trioMatch)test.open=true;
     const stages=run.stages.map(([sec,id,virtual])=>id+(virtual?'*':'')+' ('+(sec/3600).toFixed(1)+' h)');
     test.append(labText('p',stages.join(' → ')),labText('p','The caregiver used buttons and sensors through adulthood. The adult save reopened in Studio. A separate copy reached the end state after '+(run.unattended/3600).toFixed(1)+' h without care.'));
     if(run.frames)test.append(labText('p','P1 display · full mask in '+run.frames.visible+' of '+run.frames.total+' walking samples. Original wiring showed '+run.frames.original+' complete masks.'));
     for(const v of run.branches)test.append(labText('p',v.policy+' from '+(v.fork/3600).toFixed(1)+' h → ID '+v.adult+' at '+(v.first/3600).toFixed(1)+' h'));
     test.append(labText('small','Three-game SHA-256 · '+run.sha256,'muted'));
     card.append(test);
     if(d.trio_checks)card.append(branchChecks(k,d.trio_checks));
   }
   if(d.project){
    const single=h('details',{},h('summary',{},'One egg · open a different arcade'));
    const presets=h('div',{class:'tools'});
    for(const count of [5,7,8]){
     presets.append(labButton('Open '+count+' games','lab-arcade-'+count,async()=>{
      try{
       const project=await api('lab/arcade',{model:k,count});
       close();await labLoad(k,{project});
      }catch(e){toast(e.message,8000)}
     },!source(k)));
    }
    single.append(presets);
    card.append(single);
    single.append(labText('p','Seven adds FISH and STACK. Eight also includes RUSH. Use Build → Game catalogue on a one-egg project to exchange games for character space.','muted'));
    if(cur)card.append(labText('p','Project · '+(S.project.modules.find(m=>m.use==='game_menu')?.params?.names||['Stock menu']).join(' · ')));
   }
   if(cur&&!d.project&&PETS.slots?.title)card.append(labText('p','Project · '+PETS.slots.title+(PETS.slots.about?' · '+PETS.slots.about:'')));
   if(build?.error)card.append(labText('p',build.error,'note bad'));
   if(build?.rom){
    const warning=routeWarnings(build.findings);if(warning)card.append(warning);
    if(build.origin)card.append(privateOrigin(build.origin));
    card.append(h('a',{href:build.rom,download:''},'Save private ROM'));
    if(build.bad?.length||build.ok===false)card.append(labText('p','This build has warnings or failed checks. Review Build before use.','note bad'));
    const jid=S.buildJob,status=h('div',{class:'lab-test'});
    function refresh(){
      const r=lab.tests.get(jid);
      const sec=build.second_egg;
      const egg=h('select',{'aria-label':'Test egg'},h('option',{value:'A'},'Egg A'),sec?h('option',{value:'B'},'Egg B'):null);
      const choices=h('div',{class:'tools'},sec?egg:null);
      async function run(level){
       const v={text:'Testing…',busy:true};lab.tests.set(jid,v);refresh();
       try{
        v.job=(await api('lab/test',{job:jid,second:egg.value==='B',level})).job;
        if(shell.isConnected && k===key)refresh();
        const job=await waitJob(v.job,lines=>{if(lines.length)v.text=lines.at(-1);if(shell.isConnected && k===key)status.querySelector('output').textContent=v.text});
        if(job.status!=='done')throw Error(job.error);
        const t=job.result;
        v.text=(t.ok?'Passed':'Did not pass')+' · '+level+(sec?' · Egg '+egg.value:'')+' · '+(t.seconds/3600).toFixed(2)+' h · ID '+t.stages.map(s=>parseInt(s[1],16)).join(' → ');
        if(t.battles)v.text='15 battles · '+(t.seconds/3600).toFixed(2)+' h after link · '+(t.perfect?'Perfect ID '+parseInt(t.stages.at(-1)[1],16):'No Perfect observed');
       }catch(e){v.text=e.message}finally{v.busy=false;if(shell.isConnected && k===key)refresh()}
      }
      choices.append(labButton('Check hatch','lab-hatch',()=>run('hatch'),r?.busy));
      if(!S.info.web)choices.append(labButton('4 hours','lab-care',()=>run('care'),r?.busy),labButton('Raise to adult','lab-adult',()=>run('adult'),r?.busy));
      if(S.info.link_lab&&k.startsWith('DIGI-'))choices.append(labButton('Raise + 15 battles','lab-link',()=>run('link'),r?.busy));
      if(r?.busy&&r.job&&!S.info.web)choices.append(labButton('Stop','lab-stop',()=>api('lab/stop',{job:r.job})));
      status.replaceChildren(choices,labText('output',r?.text||'Test a fresh pet on this export.'));
    }
    refresh();card.append(status);
   }
   const layout=h('section',{class:'lab-card'},labText('h3','Reference layout · 16 KiB'),labText('p',d.project?'Compiler free words per bank':'Reference filler is unverified. Relocation uses only mapped arcade windows.','muted'));
   d.banks.forEach((bank,i)=>layout.append(h('div',{class:'lab-row'},labText('b','Bank '+i),meter(bank.free??bank.candidate,4096),labText('span',(bank.free??bank.candidate)+' words · largest '+bank.largest))));
   if(d.relocation){
     const {pair,kick}=d.relocation;
     layout.append(labText('h3','Relocated BEAM + BOLT'),
       labText('p',(pair.words+pair.saved)+' → '+pair.words+' arcade words · '+pair.saved+' saved · longest unused run '+pair.largest+' words'),
       labText('p','KICK uses '+kick.words+' arcade words alongside the reference artwork.'+(kick.saved==null?' It needs relocation on this build.':''),'muted'));
     if(build?.sha256===pair.sha256||build?.sha256===kick.sha256){
       card.append(labText('p',build.sha256===pair.sha256?'Matches the relocated image tested with both games, stock activities and controlled evolution checks.':'Matches the KICK image tested for hits, misses and recoil.','lab-ok'));
     }
   }
   if(build?.budget?.packing)layout.append(labText('p','Current export · '+packingText(build.budget.packing)));
   if(build?.budget?.bank_link){
     const link=build.budget.bank_link;
     layout.append(labText('p','Linked bank 1 · '+link.recovered+' available · '+link.art+' for linked art · '+link.game+' for games · '+link.left+' words left'));
   }
   if(packingPicker)layout.append(packingPicker);
   if(pack)layout.append(labText('p','Current export · '+pack.layouts+' layouts · '+pack.linked_words+' linked words · '+pack.saved_words+' saved · '+pack.bank_selects+' static bank selects'));
   if(pack?.search)layout.append(labText('p','Compared with standard · '+(pack.standard_words-pack.linked_words)+' words saved · bank selects '+pack.standard_selects+' → '+pack.bank_selects));
   if(cur&&d.project)layout.append(labText('small','Deep packing checks up to 42 extra placement orders. Cap bank selects limits the count to the standard layout. Neither count measures runtime speed.'));
   const growth=h('section',{class:'lab-card'},labText('h3',run?'Two-game reference lives':'Recorded lives'),labText('p','Decimal IDs · * shared virtual form · hours from boot. Select a route for the readings before each change.','muted'));
   for(const r of d.runs){
    const nodes=r.transitions;
    const name=r.fork?r.policy+' from '+(r.fork/3600).toFixed(1)+' h':(d.project?'Egg '+r.egg:'Regular care');
    const line=h('details',{},h('summary',{},labText('b',name),labText('span',nodes.map(t=>t.id+(t.virtual?'*':'')).join(' → ')),labText('span',(nodes.at(-1).second/3600).toFixed(1)+' h')));
    for(const t of nodes){
      const m={...t.before_change};if(t.care_before!=null)m.care=t.care_before;
      line.append(labText('p',(t.second/3600).toFixed(2)+' h · ID '+t.id+' · '+(Object.entries(m).filter(x=>x[1]!=null).map(([a,b])=>a.replaceAll('_',' ')+' '+b).join(' · ')||'First sample')));
    }
    growth.append(line);
   }
   const checks=h('details',{class:'lab-card'},h('summary',{},d.controls.cases.length+' controlled checks · '+d.controls.method));
   for(const c of d.controls.cases)checks.append(labText('p',Object.entries(c.inputs).map(([a,b])=>a.replaceAll('_',' ')+' '+b).join(' · ')+' → ID '+c.observed));
   if(d.later)growth.append(labText('h3','After adulthood'),labText('p',d.later));
   detail.replaceChildren(card,layout,growth,checks,labText('small','Reference SHA-256 · '+d.sha256,'muted'));
  }
  shell.append(h('div',{class:'lab-head'},labText('b','Growth Lab · '+keys.length+' builds'),labButton('Close','lab-close',close)),h('div',{class:'lab-grid'},nav,detail));
  document.body.append(shell);paint();shell.showModal();
 }catch(e){toast(e.message,8000)}
}
$('#btn-lab').onclick=()=>openLab();

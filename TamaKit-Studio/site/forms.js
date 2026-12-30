'use strict';
// A project contains just the current model's recipe. The server owns all allocation decisions.
const FORM_DUO = {format:'tamakit-duo/1',title:'BEAM + BOLT'};
const FORM_TRIO = {...FORM_DUO,title:'BEAM + BOLT + DRIFT'};
const formCopy = obj => JSON.parse(JSON.stringify(obj));
function formRender() {
  S.keepScroll = true;
  render();
}

function vintagePacking(id,done){
  return h('label',{title:'Applies to BEAM + BOLT and custom scenes. Keeps stock activity entry points fixed.'},
    h('input',{type:'checkbox',id,disabled:!!PETS.bank_link,checked:!!PETS.relocate||!!PETS.bank_link,onchange:e=>{
      PETS.relocate=e.target.checked;syncPetChanges();formRender();if(done)done();
    }}),' Relocate BEAM + BOLT and custom scenes');
}
function packingText(p){
  return (p.saved==null?'Fits only with relocation':p.saved+' arcade words saved')+
    ' · largest unused run '+p.largest+' words · '+p.layouts+' valid '+(p.layouts===1?'layout':'layouts');
}
async function installKick(done){
  const project=S.project;
  try{
    const result=await api('pets/scene',{model:PETS.survey.slots_model,example:'kick',relocate:true});
    if(S.project!==project || PETS.busy)return;
    PETS.slots=result.game; PETS.relocate=true; formRender();if(done)done();
    toast('KICK installed. Undo restores your previous selection.',4000);
  }catch(e){toast(e.message,6000)}
}
async function installTide(){
  const project=S.project;
  try{
    const {game}=await api('pets/scene',{example:'tide',model:PETS.survey.slots_model});
    await api('pets/room',{...petPayload(),bank_link:true,slots:game});
    if(S.project!==project||PETS.busy)return;
    PETS.bank_link=true;PETS.slots=game;
    syncPetChanges();formRender();toast('TIDE installed. Undo restores your previous selection.',4000);
  }catch(e){toast(e.message,8000)}
}

function playerEditor(){
  const rows=PETS.player_art;
  const grid=h('div',{id:'player-grid',style:'display:grid;grid-template-columns:repeat(8,20px);gap:1px'});
  for(let y=0;y<8;y++)for(let x=0;x<8;x++){
    const on=rows[y][x]==='#';
    grid.append(h('button',{'aria-label':'Pixel '+(x+1)+', '+(y+1),'aria-pressed':on,
      style:'padding:0;min-width:0;height:20px;border:0;border-radius:2px;background:'+(on?'#243934':'#bdce9d'),
      onclick:()=>{
        rows[y]=rows[y].slice(0,x)+(on?'.':'#')+rows[y].slice(x+1);
        syncPetChanges();formRender();
      }}));
  }
  return grid;
}
function stockOptions(){
  const box=h('div',{class:'v-budget'});
  function change(key,value){
    PETS[key]=value;
    syncPetChanges();
    formRender();
  }
  box.append(h('label',{},h('input',{id:'stock-share',type:'checkbox',disabled:!!PETS.bank_link,checked:PETS.stock_pack||!!PETS.bank_link,
    onchange:e=>change('stock_pack',e.target.checked)}),' Share identical pictures or form settings in bank 1'));
  const model=PETS.survey.slots_model;
  if(model){
    const extended=model==='tamaotch'||model.startsWith('digi-');
    const drift=PETS.slots?.title===FORM_TRIO.title;
    const needsLink=extended && (drift||PETS.form_art?.body||(model.startsWith('digi-')&&(PETS.form_art?.drawing||PETS.form_art)?.[0]?.length===16));
    box.append(h('label',{},h('input',{id:'bank-link',type:'checkbox',checked:PETS.bank_link,disabled:!!needsLink,
      onchange:e=>change('bank_link',e.target.checked)}),' Link games and art into recovered bank 1 space'));
    if(['mothra','umino'].includes(PETS.survey.slots_model))box.append(h('button',{id:'install-tide',onclick:installTide},'Replace game selection with TIDE'));
    if(PETS.bank_link && PETS.slots?.format===FORM_DUO.format){
      if(extended)box.append(h('label',{},h('input',{id:'add-drift',type:'checkbox',checked:drift,
        onchange:e=>change('slots',formCopy(e.target.checked?FORM_TRIO:FORM_DUO))}),' Add DRIFT as game 3'),
        h('small',{},'Your ship moves with the current. A pushes it ahead one lane. B fires. Each hit shifts the target.'));
      box.append(h('label',{},h('input',{id:'player-custom',type:'checkbox',checked:!!PETS.player_art,
        onchange:e=>change('player_art',e.target.checked?['...##...','...##...','..####..','..#..#..','#.####.#','########','##.##.##','.#....#.']:null)}),drift?' Draw a shared ship for all three games':' Draw a shared BEAM + BOLT ship'));
      if(PETS.player_art)box.append(playerEditor());
    }
    if(PETS.bank_link&&PETS.slots?.title==='TIDE')box.append(h('small',{},PETS.slots.about));
  }
  if(!PETS.survey.slots_model?.startsWith('digi-'))return box;
  box.append(h('label',{},h('input',{id:'p1-lcd',type:'checkbox',checked:PETS.p1_lcd??PETS.bank_link,
    onchange:e=>change('p1_lcd',e.target.checked)}),' Fit Digimon graphics to a P1 emulator LCD'),
    h('small',{},'Use this in Studio to keep all 32 columns visible. Clear it for an emulator with native Digimon wiring. Uses no extra ROM space.'));
  box.append(h('label',{},h('input',{id:'stock-times',type:'checkbox',checked:!!PETS.split_times,
    onchange:e=>change('split_times',e.target.checked?{8:null,9:null}:null)}),' Separate evolution timers for IDs 8 and 9'));
  if(PETS.split_times){
    for(const id of [8,9]){
      const select=h('select',{id:'timer-'+id,onchange:e=>change('split_times',
        {...PETS.split_times,[id]:e.target.value===''?null:Number(e.target.value)})},
        h('option',{value:''},'Use shared setting'),
        ...Array.from({length:16},(_,n)=>h('option',{value:String(n)},(16*n+8)+'–'+(16*n+15)+' h')));
      select.value=PETS.split_times[id]??'';
      box.append(h('label',{},'ID '+id+' ',select));
    }
    box.append(h('small',{},PETS.bank_link?'Uses eight adjacent bank 0 words. Growth conditions still apply.':'Uses a 10-word run in bank 0 and returns 2 words elsewhere. Growth conditions still apply.'));
  }
  return box;
}
function vintageRoom() {
  const box = h('div',{id:'vintage-room','data-state':'pending'});
  const status = h('div',{class:'v-budget','aria-live':'polite'},'Checking ROM placement…');
  const more=h('details',{open:!!PETS.showSpace,ontoggle:e=>{if(e.target.isConnected)PETS.showSpace=e.target.open;}},
    h('summary',{},'Packing options & ROM map'),vintagePacking('vintage-relocate'),stockOptions());
  box.append(status,more);
  clearTimeout(vintageRoom.timer);
  const payload = petPayload(), built = PETS.build;
  vintageRoom.timer = setTimeout(async () => {
    if (!box.isConnected) return;
    try {
      const r = built?.budget || await api('pets/room',payload);
      if (!box.isConnected) return;
      const fields = [h('b',{},'16 KiB')];
      if (r.art) {
        const [used,cap] = r.art;
        const compressed = ['angel','morino'].includes(PETS.survey.slots_model);
        fields.push(h('strong',{id:'form-cost'},compressed ? 'Art · '+used+' / '+cap+' words' : 'Art · '+used+' fixed words'));
      }
      if (r.game) fields.push(h('span',{},'Arcade · '+r.game+' words'));
      for (const [i,b] of r.banks.entries()) fields.push(h('span',{class:'art-bank',
        title:b.candidate+' possible filler words, longest run '+b.largest+'. Usability is unverified.'},
        'Bank '+i+' · '+b.changed+' changed'));
      if(r.packing)fields.push(h('strong',{id:'vintage-savings'},packingText(r.packing)));
      const pack=r.stock_pack;
      const link=r.bank_link;
      if(r.compressed)fields.push(h('strong',{id:'bank-savings'},'Bank 1 · '+link.recovered+' available · '+link.art+' for art and jumps · '+link.game+' for games · '+link.left+' left · longest run '+pack.largest));
      else if(link)fields.push(h('strong',{id:'bank-savings'},'Bank 1 · '+link.recovered+' recovered · '+link.art+' for wider art · '+link.game+' for games · '+link.left+' left · longest run '+pack.largest+(pack.timers?' · timers use 8 bank 0 words':'')));
      else if(pack)fields.push(h('strong',{id:'stock-savings'},'Bank 1 · '+pack.saved+' words freed · largest run '+pack.largest+
        (pack.timers?' · bank 0 timers use 8 words net':'')));
      status.replaceChildren(...fields);
      more.append(romMap(r.rom_map,built?'Built ROM':'Live placement',built?.inspection));
      box.dataset.state='ready';
    } catch (e) {
      if (!box.isConnected) return;
      status.replaceChildren(h('strong',{class:'bad'},'Build blocked'),h('span',{},e.message));
      box.dataset.state='error';
      const button=$('#pets-build');
      if (button) button.disabled=true;
    }
  },built ? 0 : 180);
  return box;
}

function formEditor() {
  const s=PETS.survey, key=s.slots_model, reef=key==='umino', stage=key==='tamaotch';
  const digital=key.startsWith('digi-'), virtual=key==='mothra'||digital;
  const widen=rows=>rows.map(r=>'....'+r+'....');
  const options=virtual ? [10,9,key==='mothra'?9:6] : {angel:[8,21,53,59],morino:[7,21,52],tamaotch:[9,8,7,6,8,21]}[key];
  const extra=options && PETS.form_art?.drawing ? PETS.form_art : null;
  const art=extra?.drawing||PETS.form_art, defaults=s.form_art;
  const face=['..####..','.#....#.','#.####.#','##....##','#.#..#.#','#......#','.#.##.#.','..####..'];
  const labels=reef ? ['Pincer','Lantern','Crown','Manta','Sprout'] : stage ? ['Pip','Orbit','Cap','Crown'] : [{
    angel:'Halo cat',morino:'Leaf beetle',mothra:'Moon wings'
  }[key] || 'Training mask'];
  if(stage && extra) labels.push('Encore');
  if(stage && extra?.body) labels.push('Shared body');
  const detail=extra && virtual ?
    'Zero care mistakes when leaving ID 2 unlock virtual form 16. It uses native ID 3 with a separate wake time. '+(key==='mothra'?'Choose the adult for Justice below 2. Higher Justice keeps the original rules.':'Choose the adult for fewer than four care mistakes. Training and battles use the original ID.') : extra ? {
    angel:'Slot 14 has its own wake, bed and care intervals. Evolve to Kodoten at 13:00–13:59. Other settings come from 13.',
    morino:'Cocoon branch 11 at temperature 12–14 produces the leaf beetle, ID 14. Its settings start here and continue from ID 3. Both eggs use stock child art.',
    tamaotch:'At ID 11, keep care mistakes below 3 and popularity at least 2 with Ad-lib leading. ID 15 has its own face and sleep schedule, sharing actions with ID 6.'
  }[key] : {
    angel:'An evolution to Kodoten during the 13 o’clock hour unlocks slot 14. One sprite covers all poses.',
    morino:'Choose the second egg. At ID 2 the close-up shows this sprite. The forest dot stays the same.',
    mothra:'At ID 3 with at least two quarters of Justice, this drawing replaces the normal poses.',
    tamaotch:'Slots 11–14 have their own idle faces and share one body. Other actions keep the original poses.',
    umino:'At weight 99, an evolution to Kujiratchi during hours 10–14 selects that hour’s form. Fin edits affect all five forms.'
  }[key] || 'At ID 3, 16 successful training sessions unlock this mask. It overlays the original animated body.';
  const panel=h('section',{class:'secpanel',id:'form-editor'});
  const i=Math.min(PETS.formIndex||0,labels.length-1), fin=reef ? PETS.fin||0 : 0;
  const rowsFor=(data,j=i,part=fin)=>reef ? (part ? data.fins[part-1] : data.forms[j].art) : stage ? (j===5 ? (data===defaults ? s.stage_costume : extra.body) : j===4 ? (data===defaults ? face : extra.face) : data[j]) : data;
  const tabs=h('div',{class:'form-tabs'});
  const install=()=>{PETS.form_art=formCopy(defaults);PETS.fin=0;formRender();};
  const file=h('input',{type:'file',accept:'.json',hidden:true,id:'form-import'});
  file.onchange=async()=>{
    try {
      const data=JSON.parse(await file.files[0].text());
      const next=data[key] ?? (reef && data.forms ? data : null);
      if (!next) throw Error('Select a recipe for '+s.id+'.');
      const draft={...petPayload(),form_art:next};
      if(s.detailed_form || (stage&&next.body) || (virtual&&(next.drawing||next)[0]?.length===16))draft.bank_link=true;
      await api('pets/room',draft);
      if (!file.isConnected) return;
      PETS.bank_link=draft.bank_link; PETS.form_art=next; PETS.fin=PETS.formIndex=0; formRender();
    } catch(e){toast(e.message,8000);}
    finally{file.value='';}
  };
  panel.append(h('div',{class:'tools'},h('h3',{},'Custom forms'),
    art ? h('button',{id:'form-disable',onclick:()=>{PETS.form_art=null;formRender();}},'Remove forms') :
      h('button',{id:'form-enable',class:'primary',onclick:install},'Add custom forms'),
    file,h('button',{onclick:()=>file.click()},'Open recipe')));
  panel.append(h('p',{class:'muted'},detail));
  if(options && art)panel.append(h('label',{},h('input',{type:'checkbox',id:'form-independent',checked:!!extra,onchange:e=>{
    PETS.form_art=e.target.checked ? {drawing:art,settings:options,...(stage?{face}:{} )} : art;
    PETS.formIndex=0;formRender();
  }}),virtual?' Enable virtual form 16':{angel:' Give ID 14 separate care settings',morino:' Raise the leaf beetle as adult ID 14',tamaotch:' Add adult ID 15 and separate wake times for IDs 11–14'}[key]));
  if(stage && extra)panel.append(h('label',{},h('input',{type:'checkbox',id:'stage-body',checked:!!extra.body,onchange:e=>{
    if(e.target.checked){
      PETS.bank_link=true;
      extra.body=s.stage_costume.slice();
      PETS.formIndex=5;
    }else{
      delete extra.body;
      PETS.formIndex=0;
    }
    formRender();
  }}),' Draw a shared 16 × 8 costume for all five faces'));
  const paired=PETS.slots?.format===FORM_DUO.format;
  if (art && PETS.slots && !paired) panel.append(h('button',{onclick:()=>{PETS.slots=false;formRender();}},'Keep stock activities only'));
  if (art) panel.append(h('label',{},h('input',{type:'checkbox',id:'form-duo',checked:paired,onchange:e=>{
    PETS.slots=e.target.checked ? formCopy(FORM_DUO) : false;formRender();
  }}), ' Include '+(paired?PETS.slots.title:FORM_DUO.title)+' and keep stock activities'));
  for (const [j,name] of labels.entries()) {
    const sample=rowsFor(art||defaults,j,0);
    const preview=reef ? sample.concat((art||defaults).fins[0]) : sample;
    tabs.append(h('button',{'aria-pressed':!!art&&i===j,onclick:()=>{PETS.formIndex=j;PETS.fin=0;if(!art)install();else formRender();}},
      lcdCanvas(preview,4),h('span',{},(stage&&j!==5||reef ? (j+(reef?10:11))+' · ' : '')+name)));
  }
  panel.append(tabs);
  if (!art) return panel;
  const rows=rowsFor(art), width=rows[0].length, height=rows.length;
  const canvas=h('canvas',{id:'form-grid',class:'lcd','aria-label':'Edit '+labels[i]+' pixels'});
  const refresh=()=>paintLcd(canvas,rows,Math.min(28,Math.floor(288/width)));
  refresh();
  let ink=null;
  function stroke(e,start) {
    const r=canvas.getBoundingClientRect(),x=Math.floor((e.clientX-r.left)*width/r.width),y=Math.floor((e.clientY-r.top)*height/r.height);
    if (!rows[y]?.[x]) return;
    if (start) {
      canvas.setPointerCapture(e.pointerId);
      ink=rows[y][x]==='#'?'.':'#';
      clearTimeout(vintageRoom.timer);
      const room=$('#vintage-room');
      room.dataset.state='drawing';room.replaceChildren(h('p',{class:'muted'},'Release to check placement…'));
    }
    rows[y]=rows[y].slice(0,x)+ink+rows[y].slice(x+1);
    refresh();
  }
  canvas.onpointerdown=e=>{if(ink===null)stroke(e,true);};
  canvas.onpointermove=e=>{if(ink!==null)stroke(e,false);};
  canvas.onlostpointercapture=canvas.onpointercancel=canvas.onpointerup=()=>{if(ink!==null){ink=null;formRender();}};
  const tools=h('div',{class:'form-tools'},h('b',{},(fin?'Shared fins '+(fin===1?'A':'B'):labels[i])+' · '+width+' × '+height));
  if(s.detailed_form)tools.append(h('button',{id:'detailed-form',onclick:()=>{
    PETS.bank_link=true;
    rows.splice(0,height,...s.detailed_form);
    formRender();
  }},key==='angel'?'Try Halo fox · link bank 1':'Try Lantern beetle · link bank 1'),
    h('small',{},'The artwork and custom arcade sprites share space. Undo restores your drawing.'));
  if(key==='mothra')tools.append(h('button',{id:'moon-width',onclick:()=>{
    if(width===12)PETS.bank_link=true;
    rows.splice(0,height,...rows.map(r=>width===12?'..'+r+'..':r.slice(2,14)));
    formRender();
  }},width===12?'Expand to 16 × 16 and link bank 1':'Crop to middle 12 columns'));
  if(digital)tools.append(h('button',{id:'mask-width',onclick:()=>{
    if(width===8)PETS.bank_link=true;
    rows.splice(0,height,...(width===8?widen(rows):rows.map(r=>r.slice(4,12))));
    formRender();
  }},width===8?'Expand to 16 × 8 and link bank 1':'Crop to middle 8 columns'),
    h('small',{},'The mask moves and mirrors with the original body.'));
  if(stage && i===5)tools.append(h('small',{},'This costume appears below each custom face. Select a face to edit its wake time.'));
  if(extra && !(stage && i===5)) {
    const inputs=h('div',{class:'form-fields'});
    const fields=virtual ? [[0,'Wake hour (AM)',10,11],[1,'Sleep hour (PM)',6,11]] : stage ? [[i,'Wake hour',5,11],...(i===4?[[5,'Sleep hour',17,23]]:[])] :
      [[0,'Wake hour',5,key==='morino'?7:11],[1,'Sleep hour',17,23],[2,'Hunger (min)',1,99],...(key==='angel'?[[3,'Happiness (min)',1,99]]:[])];
    for(const [n,title,min,max] of fields){
      const value=extra.settings[n];
      inputs.append(h('label',{},title,h('input',{type:'number',min,max,value,'data-extra':n,onchange:e=>{
        if(!Number.isInteger(e.target.valueAsNumber)||!e.target.checkValidity()){e.target.value=value;return;}
        extra.settings[n]=e.target.valueAsNumber;formRender();
      }})));
    }
    if(virtual){
      const select=h('select',{'data-extra':2,onchange:e=>{extra.settings[2]=Number(e.target.value);formRender();}});
      for(const id of key==='mothra'?[8,9,10]:[5,6,7,8,10]){
        select.append(h('option',{value:id,selected:id===extra.settings[2]},'ID '+id));
      }
      inputs.append(h('label',{},'Adult',select));
    }
    tools.append(inputs);
  }
  if(reef) {
    tools.append(h('div',{class:'tools'},['Character','Fins A','Fins B'].map((t,j)=>h('button',{'aria-pressed':fin===j,onclick:()=>{PETS.fin=j;formRender();}},t))));
    const f=art.forms[i], settings=h('div',{class:'form-fields'});
    for(const [field,title,min,max] of [['wake','Wake hour',0,23],['sleep','Sleep hour',0,23],['weight','Weight',0,99],['evolve_hours','Timer hours',1,99]]) {
      const value=f.settings?.[field]??defaults.forms[i].settings[field];
      settings.append(h('label',{},title,h('input',{type:'number',min,max,value,'data-setting':field,onchange:e=>{
        if(!Number.isInteger(e.target.valueAsNumber)||!e.target.checkValidity()){e.target.value=value;return;}
        (f.settings||={})[field]=e.target.valueAsNumber;formRender();
      }})));
    }
    tools.append(h('small',{},labels[i]+' · '+(10+i)+':00–'+(10+i)+':59'),settings);
  }
  const change=next=>{rows.splice(0,height,...next);formRender();};
  tools.append(h('div',{class:'tools'},h('button',{onclick:()=>change(rows.map(r=>[...r].reverse().join('')))},'Mirror'),
    h('button',{onclick:()=>change(key==='mothra'&&width===16?defaults.map(r=>'..'+r+'..'):digital&&width===16?widen(defaults):rowsFor(defaults))},'Reset drawing')),
    h('small',{class:'muted'},'Drag to draw or erase. Each stroke is one undo step. The ROM map updates on release.'));
  panel.append(h('div',{class:'form-layout'},canvas,tools));
  return panel;
}

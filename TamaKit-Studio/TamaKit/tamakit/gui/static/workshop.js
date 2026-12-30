'use strict';
// The Workshop draft is independent of the open project. Data flows one way,
// from a checked draft into a local project, on an explicit user action.
(()=>{
  const format='tamakit-creation/1';
  const blank=(w,h)=>Array(h).fill('.'.repeat(w));
  let d={format,kind:'character',name:'',frames:[blank(16,16)]}, pose=0, gameText='';
  const button=(name,id,onclick)=>h('button',{id,onclick,type:'button'},name);
  const opt=(value,label)=>h('option',{value},label);
  const dlg=h('dialog',{id:'workshop','aria-labelledby':'ws-heading',onkeydown:e=>e.stopPropagation()});
  document.body.append(dlg);
  const note=h('p',{role:'status',id:'ws-note'});
  const rights=h('input',{id:'ws-rights',type:'checkbox'});
  const save=button('Download creation','ws-save',()=>run(async()=>{
    const {file}=await api('creation',{draft:draft(),rights:rights.checked});
    const url=URL.createObjectURL(new Blob([file],{type:'application/json'}));
    h('a',{download:'tamakit-'+d.kind+'.tkcreate',href:url}).click();
    setTimeout(()=>URL.revokeObjectURL(url),30000);
    note.textContent='Downloaded a checked creation. Keep ROMs and project files private.';
  }));
  save.className='primary';
  const picker=h('input',{id:'ws-file',type:'file',accept:'.tkcreate',hidden:true});
  const target=h('select',{id:'ws-target','aria-label':'Local destination'});
  const source=h('textarea',{id:'ws-rules',rows:13,spellcheck:false,'aria-label':'Scene rules',
    oninput:()=>{gameText=source.value;edited();}});
  function draft(){
    if(d.kind!=='game') return JSON.stringify(d);
    // Keep duplicate keys visible to the strict parser.
    return '{"format":"tamakit-creation/1","kind":"game","game":'+gameText+'}';
  }
  function edited(){note.textContent='';rights.checked=false;save.disabled=true;}
  rights.onchange=()=>save.disabled=!rights.checked;
  let pending=false;
  async function run(fn){
    if(pending)return;
    pending=true;note.textContent='Checking…';
    dlg.querySelector('fieldset').disabled=true;
    try{await fn();}catch(e){note.textContent=e.message;}
    finally{pending=false;dlg.querySelector('fieldset').disabled=false;}
  }
  picker.onchange=()=>run(async()=>{
    const f=picker.files[0];picker.value='';
    if(!f || f.size>8192 || !/\.tkcreate$/i.test(f.name))throw Error('Choose a .tkcreate up to 8 KiB.');
    const file=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(await f.arrayBuffer());
    const result=await api('creation',{file});
    d=result.design;pose=0;gameText=pretty(d.game);paint();
    note.textContent='Checked. Review this creation before applying it locally.';
  });
  function pretty(g){
    if(!g)return '';
    return '{\n'+Object.entries(g).map(([k,v])=>'  '+JSON.stringify(k)+': '+JSON.stringify(v)).join(',\n')+'\n}';
  }
  function pad(rows,w,h){
    const a=rows[0].length,b=rows.length;
    if(a>w||b>h)throw Error('This target takes up to '+w+' × '+h+' pixels. Choose a smaller drawing.');
    const out=blank(w,h),prefix='.'.repeat(Math.floor((w-a)/2));
    rows.forEach((r,i)=>out[Math.floor((h-b)/2)+i]=(prefix+r).padEnd(w,'.'));
    return out;
  }
  async function install(){
    const project=S.project;
    const {design:x}=await api('creation',{check:draft()});
    if(!project || S.project!==project || S.building || PETS.busy)throw Error('Open a local edition and wait for it to finish loading first.');
    if(S.pets){
      const key=PETS.survey.slots_model;
      const next=petPayload();
      const j=Number(target.value)||0;
      if(x.kind==='game'){
        if(PETS.slots&&!confirm('Replace the custom arcade with '+x.game.title+'?')){note.textContent='Kept existing arcade.';return;}
        next.slots=x.game;next.relocate=true;next.player_art=null;
        if(Object.keys(x.game.pictures).length)next.bank_link=true;
      }else{
        const rows=x.frames[pose],art=formCopy(PETS.form_art||PETS.survey.form_art);
        const shape=art.drawing||art;
        if(key==='umino')shape.forms[j].art=pad(rows,16,8);
        else if(key==='tamaotch'){
          if(j===4)art.face=pad(rows,8,8);else shape[j]=pad(rows,8,8);
        }else{
          const wide=rows.length>shape.length||rows[0].length>shape[0].length;
          if(wide && (key.startsWith('digi-')||key==='mothra')) next.bank_link=true;
          const drawing=pad(rows,wide&&next.bank_link?16:shape[0].length,wide&&next.bank_link?16:shape.length);
          if(art.drawing)art.drawing=drawing;else next.form_art=drawing;
        }
        if(art.drawing||key==='umino'||key==='tamaotch')next.form_art=art;
      }
      await api('pets/room',next);
      if(project!==S.project)throw Error('The project changed. Try again.');
      for(const k of ['slots','relocate','player_art','bank_link','form_art'])PETS[k]=next[k];
      if(x.kind!=='game'){PETS.formIndex=j;PETS.fin=0;}
      syncPetChanges();formRender();
    }else if(x.kind==='game'){
      const r=await api('pets/scene',{model:'portable',game:x.game});
      if(project.scene?.title===x.game.title&&!confirm('Replace the existing scene of this name?')){note.textContent='Kept existing scene.';return;}
      if(!await installCompact(r.programs,r.game,true)){
        note.textContent='Could not add this scene. Check menu capacity and title conflicts.';return;
      }
    }else{
      if(!S.roster)throw Error('Load a P1 or P2 roster first.');
      if(x.kind==='art'){
        const frames=framesOf(S.char).slice();
        frames[S.pose]=pad(x.frames[0],16,16);setFrames(S.char,frames);
      }else{
        const c=Number(target.value);
        if(!NEWCH.includes(c))throw Error('Choose a custom slot.');
        if(newSpec(c)){
          if(!confirm('Replace the name and poses in '+hexId(c)+'? Local behavior stays in place.')){note.textContent='Kept existing character.';return;}
          artEdit(()=>{
            setNewChar(c,s=>s.name=x.name);
            setFrames(c,framesOf(c).map((_,i)=>pad(x.frames[i%x.frames.length],16,16)));
          });
        }else{
          const src=7;
          addNewChar(src,{name:x.name,frames:framesOf(src).map((_,i)=>pad(x.frames[i%x.frames.length],16,16))});
        }
        S.char=c;S.pose=0;
      }
      S.mode='beginner';S.step='character';render();
    }
    dlg.close();toast('Applied locally. Check room and evolution before building.',5000);
  }
  function grid(rows){
    const w=rows[0].length;
    const el=h('div',{class:'ws-grid',style:'grid-template-columns:repeat('+w+',1fr)'});
    let ink=null;
    function dot(b){
      if(!b||b.parentNode!==el)return;
      const i=Number(b.dataset.i),x=i%w,y=Math.floor(i/w);
      rows[y]=rows[y].slice(0,x)+ink+rows[y].slice(x+1);
      b.setAttribute('aria-pressed',ink==='#');edited();
    }
    rows.join('').split('').forEach((v,i)=>{
      const cell=h('button',{'aria-label':'Pixel '+(1+i%w)+', '+(1+Math.floor(i/w)),'aria-pressed':String(v==='#'),'data-i':i,
        onclick:e=>{if(!e.detail){ink=cell.getAttribute('aria-pressed')==='true'?'.':'#';dot(cell);ink=null;}}});
      el.append(cell);
    });
    el.onpointerdown=e=>{
      if(e.target===el||pending)return;
      e.preventDefault();el.setPointerCapture(e.pointerId);
      ink=e.target.getAttribute('aria-pressed')==='true'?'.':'#';dot(e.target);
    };
    el.onpointermove=e=>{if(ink)dot(document.elementFromPoint(e.clientX,e.clientY));};
    el.onlostpointercapture=()=>ink=null;
    return el;
  }
  function paint(){
    edited();const game=d.kind==='game',character=d.kind==='character';
    const top=h('div',{class:'ws-row'},h('h2',{id:'ws-heading'},'Workshop'),
      picker,button('Open creation…','ws-open',()=>picker.click()),button('Close','ws-close',()=>dlg.close()));
    const type=h('select',{id:'ws-kind','aria-label':'Creation type'},opt('character','Character'),opt('art','Artwork'),opt('game','Minigame'));
    type.value=d.kind;
    type.onchange=()=>run(async()=>{
      const kind=type.value;
      if(kind==='game'){
        gameText=pretty((await api('gamefile?path=games/scenes/sync.json')).program);d={format,kind};
      }else d={format,kind,name:'',frames:[blank(kind==='art'?8:16,kind==='art'?8:16)]};
      pose=0;paint();
    });
    const toolbar=h('div',{class:'ws-row'},type), editor=h('div',{}), help=h('div',{});
    if(game){
      source.value=gameText;editor.append(source);
      help.append(h('h3',{},'Two rows · four lanes'),h('p',{},'Edit the rules here. In SYNC the markers move in opposite directions. A nudges left. B locks a match for a point or clears your streak. Aim for nine.'),
        h('details',{},h('summary',{},'Rule guide'),h('p',{},'Use up to four counters with periods 2–10. Draw digits or sprites in lanes 0–3. A, B and tick accept inc, dec, set, if and reset. C exits.'),
        h('p',{},'Choose star, ship, heart or skull. Add pictures keyed by a used sprite with eight rows of eight dots and # marks. Descriptions and code are excluded. Counter names become v0–v3.')));
    }else{
      const rows=d.frames[pose],w=rows[0].length;
      const sizes=h('select',{id:'ws-size','aria-label':'Drawing size'},...[['8x8','8 × 8'],['16x8','16 × 8'],['12x16','12 × 16'],['16x16','16 × 16']].map(a=>opt(...a)));
      sizes.value=w+'x'+rows.length;
      sizes.onchange=()=>{
        if(d.frames.flat().join('').includes('#')&&!confirm('Clear all poses to change size?')){sizes.value=w+'x'+rows.length;return;}
        d.frames=[blank(...sizes.value.split('x').map(Number))];pose=0;paint();
      };
      toolbar.append(h('input',{id:'ws-name','aria-label':'Name',maxlength:5,placeholder:'NAME',value:d.name,oninput:e=>{e.target.value=d.name=e.target.value.toUpperCase();edited();}}),sizes);
      editor.append(grid(rows));
      if(character){
        const tabs=h('div',{class:'ws-row'});
        d.frames.forEach((_,i)=>{const b=button('Pose '+(i+1),'ws-p'+i,()=>{pose=i;paint();});b.disabled=i===pose;tabs.append(b);});
        if(d.frames.length<4)tabs.append(button('Duplicate','ws-add',()=>{pose=d.frames.push(rows.slice())-1;paint();}));
        if(d.frames.length>1)tabs.append(button('Remove','ws-remove',()=>{d.frames.splice(pose,1);pose=0;paint();}));
        help.append(tabs);
      }
      help.append(h('p',{},'Draw or erase by dragging. Give it a short name starting with a letter.'),
        button('Clear drawing','ws-clear',()=>{d.frames[pose]=blank(w,rows.length);paint();}));
    }
    const local=h('section',{class:'ws-local'},h('strong',{},'Apply locally'));
    target.replaceChildren();
    if(S.project && (S.pets?PETS.survey:S.roster)){
      let info='Compile this game with the open project. Check available room before playing.';
      if(!game && S.pets){
        const key=PETS.survey.slots_model;
        const count=key==='umino'?5:key==='tamaotch'?(PETS.form_art?.face?5:4):1;
        for(let i=0;i<count;i++)target.append(opt(i,'Custom form '+(i+1)));
        target.value=String(Math.min(PETS.formIndex||0,count-1));
        info='Use the displayed pose for '+key+'. Settings and other poses stay local.';
      }else if(character){
        const free=NEWCH.find(c=>!newSpec(c));
        for(const c of NEWCH)if(c===free||newSpec(c))target.append(opt(c,hexId(c)+' · '+(newSpec(c)?.name||'New character')));
        target.value=String(free??NEWCH[0]);
        info='Poses repeat to fill the local set. New slots use adult 7 settings. Connect new slots in Evolution. Existing slots keep their behavior.';
      }else if(!game) info='Replace pose '+(S.pose+1)+' of '+charInfo(S.char).name+' in this project.';
      local.append(h('p',{},info),h('div',{class:'ws-row'},target.options.length?target:null,button('Apply to project','ws-apply',()=>run(install))));
    }else local.append(h('p',{},'Open an edition in Studio to apply a creation. This draft stays here until you switch types, open a file or reload.'));
    help.append(local);
    dlg.replaceChildren(h('fieldset',{},top,h('p',{},'Start from scratch or open a .tkcreate. Switching types or opening a file replaces this draft.'),
      toolbar,h('div',{class:'ws-layout'},editor,help),
      h('p',{class:'muted'},'Only original drawings and rules belong here. The local check can miss copies and flag coincidences. Never share traced art, builds or saves.'),
      h('div',{class:'ws-row'},h('label',{},rights,' I created this work and have permission to share it.'),save),note));
  }
  $('#btn-workshop').onclick=()=>{paint();dlg.showModal();};
})();

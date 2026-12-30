'use strict';
// Shared Studio navigation and library. All illustrations are original, independent of ROMs.
const studioPaths = {
  library:'M3 4h7v7H3z M14 4h7v7h-7z M3 15h7v6H3z M14 15h7v6h-7z',
  folder:'M3 18V6q0-2 2-2h5l2 3h7q2 0 2 2v1M3 19l3-8h16l-3 9H4z',
  wand:'M3 19l12-12 3 3L6 22z M11 11l3 3 M7 3v6 M4 6h6 M19 14v6 M16 17h6 M19 2v3 M17.5 3.5h3',
  sprout:'M12 21v-7 Q12 5 3 6 Q2 16 12 15 M12 12Q12 3 21 3Q22 12 12 12 M7 21h10',
  help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M9 9a3 3 0 1 1 5 2q-2 1-2 3 M12 17v.3',
  gear:'M10 2h4l.6 2.4 2 .9 2.1-1.2 2.9 3-1.1 2.2.7 1.9 1.8.6v3l-2.4.7-1 2 1 1.9-2.8 2.4-2.2-1.2-2 .7-.7 1.7H10l-.7-2.4-2-1-2 1.1-2.7-3 1.2-2.1-.9-2.2L1 13v-3l2.5-.7 1-2-1-2L6.6 3l2.1 1.2z M15.7 12a3.7 3.7 0 1 1-7.4 0 3.7 3.7 0 1 1 7.4 0',
  file:'M5 3h9l5 5v13H5z M14 3v6h5 M9 13h6 M9 17h4',
  menu:'M3 5h18M3 12h18M3 19h18',close:'M5 5l14 14M5 19L19 5',plus:'M4 12h16M12 4v16',
  undo:'M9 4L3 10l6 6 M3 10h11q7 0 7 7v2',redo:'M15 4l6 6-6 6 M21 10H10q-7 0-7 7v2',
  history:'M3 5v5h5 M3 10a9 9 0 1 1 .5 6 M12 7v6l3 2',save:'M4 3h13l4 4v14H3V3z M8 3v6h8V3 M7 21v-8h10v8',
  play:'M6 4l13 8-13 8z',refresh:'M21 4v6h-6 M3 20v-6h6 M21 10a9 9 0 0 0-17-2 M3 14a9 9 0 0 0 17 2',
  search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6',
  next:'M9 5l7 7-7 7',back:'M15 5l-7 7 7 7',
  face:'M4 6h3V3h10v3h3v4h2v9h-3v2h-4v-2H9v2H5v-2H2v-9h2zM8 10v3M16 10v3M11 15h2',
  pen:'M4 16L17 3l4 4-13 13-5 1z M14 6l4 4',
  sliders:'M3 6h4m4 0h10M3 12h10m4 0h4M3 18h4m4 0h10 M7 4h4v4H7z M13 10h4v4h-4z M7 16h4v4H7z',
  tree:'M9 3h6v5H9z M12 8v5 M5 16v-3h14v3 M2 16h6v5H2z M16 16h6v5h-6z',
  lock:'M5 10h14v11H5z M8 10V7a4 4 0 1 1 8 0v3 M12 14v3',
  game:'M7 6h10q3 0 4 5l1 7q-1 4-6-2H8q-5 6-6 2l1-7q1-5 4-5z M6 11h4M8 9v4M16 12v.2M18 10v.2',
  box:'M12 2l10 5v10l-10 5-10-5V7z M2 7l10 5 10-5 M12 12v10 M7 4.5l10 5',
  sound:'M4 9h4l6-5v16l-6-5H4z M17 9q3 3 0 6M20 6q5 6 0 12',
  text:'M4 8V4h16v4M12 4v16M8 20h8', image:'M3 4h18v16H3z M3 17l6-6 5 5 3-3 4 4 M16 8h1v1h-1z',
  star:'M12 2l3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1z',
  list:'M9 5h12M9 12h12M9 19h12M3 5h1M3 12h1M3 19h1',
  table:'M3 4h18v16H3zM3 10h18M10 10v10M3 15h18',
};
function studioIcon(name){
  const ns='http://www.w3.org/2000/svg', svg=document.createElementNS(ns,'svg');
  svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('class','studio-icon');svg.setAttribute('aria-hidden','true');
  const path=document.createElementNS(ns,'path');path.setAttribute('d',studioPaths[name]||studioPaths.file);svg.append(path);return svg;
}
function pixels(rows,colors,x,y,scale=1){
  const lines={};
  rows.forEach((line,j)=>{
    for(let i=0;i<line.length;){
      const k=line[i],start=i++;
      while(line[i]===k)i++;
      if(colors[k])lines[k]=(lines[k]||'')+'M'+start+' '+j+'h'+(i-start)+'v1H'+start+'z';
    }
  });
  return '<g transform="translate('+x+' '+y+') scale('+scale+')">'+Object.entries(lines).map(([k,d])=>'<path fill="'+colors[k]+'" d="'+d+'"/>').join('')+'</g>';
}
function meadow(){
  const sky=h('div',{class:'meadow','aria-hidden':'true'});
  const palette={x:'#312957',w:'#fffefa',s:'#d1ceff',p:'#ff93b1',l:'#d4bafa',v:'#9a81e8',g:'#77d09b',d:'#429879',h:'#ff678d',r:'#d63a70',y:'#fff29f'};
  const cloud=(x,y,s)=>pixels(['.....wwww','...wwwwwwww','..wwwwwwwwww.ww','wwwwwwwwwwwwwwwww'],palette,x,y,s);
  const hill=(y,c,offset,high)=>{
    let d='M0 120';
    for(let x=0;x<=330;x+=3){
      const peak=Math.sin(x/28+offset)*.51+Math.cos(x/13+offset)*.26+Math.sin(x/56)*.5;
      d+='V'+Math.round(y-high*peak)+'h3';
    }
    return '<path fill="'+c+'" d="'+d+'V120Z"/>';
  };
  const tree=(x,y,s)=>pixels(['.....g','....ggg','....ggg','...ggggg','...ggggd','..gggggdd','..gggggdd','.ggggggddd','.gggggdddd','ggggggddddd','....dd','....dd'],{g:'#8a9ae1',d:'#777fce'},x,y,s);
  const flower=(x,y,c)=>pixels(['.cc..','cyyc.','.cc..','..d.g','.gdg.','..d..'],{...palette,c},x,y);
  const plus=(x,y,c)=>pixels(['..a','..a','aaaaa','..a','..a'],{a:c},x,y);
  sky.innerHTML='<svg viewBox="0 0 330 110" preserveAspectRatio="xMaxYMax slice" shape-rendering="crispEdges">'+
    cloud(97,27,2)+cloud(266,15,3)+cloud(303,44,1)+cloud(142,42,1)+cloud(56,54,1)+
    hill(71,'#cdc7fb',1,21)+hill(81,'#b6b1f2',2,16)+hill(89,'#a19ee8',4,12)+
    tree(120,66,2)+tree(100,48,4)+tree(281,52,3)+tree(307,33,5)+tree(289,71,2)+
    hill(98,'#8caad2',0,10)+
    '<path fill="#b3e7bb" d="M0 94h105v-5h36v-3h42v-2h68v3h28v-2h51v25H0z"/>'+
    '<path fill="#86cda7" d="M0 101h138v-3h23v3h67v-2h35v-5h37v-3h30v19H0z"/>'+
    '<path fill="#65ad99" d="M136 106h19v-3h7v4h36v3h-62zM280 104h26v-3h10v-3h14v12h-50z"/>'+
    '<path fill="#629e97" d="M166 91h7v-2h47v2h7v3h-7v2h-47v-2h-7zM234 93h7v-2h30v4h-37z"/>'+
    pixels([
      '..............xxxxxx','.......xxxx..xgggggx','......xggggxxgggddx','.......xddggxgddxx','.........xxxxxxx',
      '...........xx','.......xxxxxxxxxx','.....xxwwwwwwwwwwxx','....xwwwwwwwwwwwwwwx','...xwwwwwwwwwwwwwwwwx',
      '..xwwwwwwwwwwwwwwwwwsx','..xwwwwwwwwwwwwwwwwwsx','.xwwwwwwxxwwwwwwxxwwwsx','.xwwwwwwxxwwwwwwxxwwwsx',
      '.xwwwwwwxxwwwwwwxxwwwsx','xwwwpppwwwwwxxwwwwpppwsx','xwwwpppwwwwwwwwwwwpppwsx','xwwwswwwwwwwwwwwwwwwsssx',
      '.xxswwwwwwwwwwwwwwwssxx','..xsswwwwwwwwwwwwssssx','...xxssssssssssssssxx','....xssxxxxxxssxxxx','....xxx......xxx'
    ],palette,158,20,3)+
    pixels(['....xx......xx','...xllx....xllx','...xllx....xllx','...xllxxxxxxllx','..xllllllllllllx','.xlllllllllllllvx',
      'xlllllllllllllllvx','xllxxlllllxxllllvx','xllxxlllllxxllllvx','xpllllxxllllppplvx','xpllllllllllppplvx',
      'xvlllllllllllllvvx','.xvvlllllllllvvvx','..xxvvvvvvvvvvxx','...xxxxxxxxxxxx'],palette,228,48,3)+
    pixels(['.rr..rr.','rwhrrhhr','rhhhhhhr' ,'rhhhhhhr','.rhhhhr','..rhhr','...rr'],palette,227,22,2)+
    plus(149,39,'#fff')+plus(249,12,'#fff')+plus(276,44,'#fff6b3')+plus(123,16,'#fff')+
    [[127,94,'#fff'],[142,91,'#ff93b1'],[149,100,'#fff'],[163,96,'#fff'],[208,100,'#fff'],[218,97,'#fff093'],[277,96,'#fff'],[289,85,'#fff48c'],[298,94,'#ff91b7'],[316,89,'#fff']].map(a=>flower(...a)).join('')+'</svg>';
  return sky;
}
const studioModels=[
  ['P1J','Tamagotchi P1','Japanese','rose'],
  ['P1-EN-retail','Tamagotchi P1','English · Retail','green'],
  ['P2J','Tamagotchi P2','Japanese','gold'],
  ...['1','2','3','4'].map((v,i)=>['DIGI-V'+v,'Digital Monster','Version '+v,['coral','blue','violet','green'][i]])
].map(([id,name,edition,color])=>({id,name,edition,color,family:id.startsWith('DIGI')?'Digimon':id.startsWith('P')?id.slice(0,2):'Vintage'}));
function deviceArt(m){
  const box=h('span',{class:'device','aria-hidden':'true'});
  const [base,lit,shade]={
    rose:['#ff94b2','#ffdfe7','#e76891'],blue:['#85bafa','#def4ff','#5182d7'],green:['#85ddbd','#e0ffe9','#46b895'],
    gold:['#ffd16f','#fff3c6','#e79a44'],violet:['#b69afd','#eee5ff','#8962d9'],coral:['#ffac83','#ffe3bd','#df735a']
  }[m.color];
  const digi=m.family==='Digimon',p2=m.family==='P2';
  box.innerHTML='<svg viewBox="0 0 40 40" shape-rendering="crispEdges"><g fill="#353051">'+
    (digi?'<path d="M0 8h40v24H0z"/><path fill="'+shade+'" d="M1 9h38v22H1z"/><path fill="'+base+'" d="M1 9h37v20H1z"/><path fill="'+lit+'" d="M2 9h35v1H2z M2 11h1v17H2z"/><path d="M6 12h23v16H6z M32 13h4v3h-4z M32 19h4v3h-4z M32 25h4v3h-4z"/>':
    '<path d="M16 1h8v2h4v3h3v4h2v4h2v5h1v9h-2v4h-3v3h-4v2H13v-2H9v-3H6v-4H4v-9h1v-5h2v-4h2V6h3V3h4z"/>'+
    '<path fill="'+shade+'" d="M16 3h8v2h4v3h2v3h2v4h1v5h1v7h-2v4h-2v2h-4v2H14v-2h-4v-2H8v-4H6v-7h1v-5h2v-4h2V8h2V5h3z"/>'+
    '<path fill="'+base+'" d="M16 3h8v2h3v3h2v4h2v5h1v9h-2v3h-3v3H12v-2H9v-4H6v-6h1v-5h2v-4h2V8h2V5h3z"/>'+
    '<path fill="'+lit+'" d="M16 4h6v1h-6v2h-3V5h3z M10 10h2v3h-2z M7 19h1v5H7z"/>'+
    (p2?'<path fill="#fffced" d="M24 6h2v2h2v2h-2v2h-2v-2h-2V8h2z"/>':'')+
    '<path d="M12 12h16v2h2v10h-2v2H12v-2h-2V14h2z M12 28h4v3h-4z M18 30h4v3h-4z M24 28h4v3h-4z"/><path fill="#ffeb9f" d="M13 28h2v2h-2z M19 30h2v2h-2z M25 28h2v2h-2z"/>')+
    '<g transform="translate('+(digi?'9 14':'12 13')+')"><path fill="#819491" d="M0 0h16v12H0z"/><path fill="#d5e7bd" d="M0 1h16v11H0z"/>'+
    (digi?'<path d="M3 4h4v3H3zM9 4h4v3H9zM7 8h2v1H7z"/>':p2?'<path d="M4 4h3v2H4zM9 4h3v2H9zM6 7h4v2H6z"/>':'<path d="M4 4h2v3H4zM10 4h2v3h-2zM7 7h2v1H7z"/>')+'</g></g></svg>';
  return box;
}
const libraryFilter={family:'All',text:''};
function libraryModels(){
  const local=[...S.info.roms,...(S.info.pets||[])];
  return studioModels.map(m=>({...m,local:local.find(r=>r.id===m.id),spec:S.info.editions?.find(e=>e.id===m.id)?.spec||m.id}));
}
function manageFiles(){
  const d=h('dialog',{class:'studio-dialog file-manager','aria-label':'Manage ROM files'});
  function paint(){
    const body=h('div',{},h('div',{class:'dialog-title'},h('h2',{},'ROM files'),h('button',{'aria-label':'Close',onclick:()=>d.close()},studioIcon('close'))),
      h('p',{},S.info.web?'Files stay in this browser. Keep a separate copy of your originals.':'Place your ROM files directly in this folder, then rescan.'),
      !S.info.web?h('code',{},S.info.roms_dir):null);
    body.append(h('div',{class:'tools'},h('button',{class:'primary',onclick:()=>{d.close();$('#web-rom-add, #roms-rescan').click();}},S.info.web?'Add ROMs':'Rescan folder')));
    const available=[...S.info.roms,...(S.info.pets||[])],files=S.info.web?S.info.rom_files:[...new Set([...available,...(S.info.skipped||[])].map(x=>x.file))];
    for(const f of files||[]){
      const match=available.find(x=>x.file===f);
      const why=S.info.skipped?.find(x=>x.file===f)?.why;
      body.append(h('div',{class:'file-row'},h('div',{},h('strong',{},f),h('div',{class:'muted'},match?.id||why||'Unrecognized file')),
        S.info.web?h('button',{onclick:async()=>{
          if(!confirm('Remove '+f+' from this browser? Projects that use it will need it again.'))return;
          try{S.info=await api('webroms',{remove:[f]});paint();render();}catch(e){body.prepend(h('p',{class:'bad'},e.message));}
        }},'Remove'):null));
    }
    if(S.info.rejected?.length)body.append(h('p',{class:'bad'},'Skipped '+S.info.rejected.length+' unsupported file(s). '+S.info.rejected[0].why));
    body.append(h('details',{},h('summary',{},'Supported editions'),h('p',{},studioModels.map(m=>m.id).join(' · '))));
    d.replaceChildren(body);
  }
  paint();document.body.append(d);d.onclose=()=>d.remove();d.showModal();
}
async function scanLibrary(add){
  try{
    const q=add?'webroms':'rescan';
    const info=await api(q,add?{add}:{});
    S.info=info;
    libraryFilter.family='All';libraryFilter.text='';
    render();
    const n=libraryModels().filter(m=>m.local).length;
    const skipped=info.rejected?.length;
    toast(skipped?'Unsupported files were skipped. See Manage files.':n+' edition'+(n===1?'':'s')+' available.');
  }catch(e){toast(e.message,8000);}
}
function libraryView(){
  const web=S.info.web, all=libraryModels(), ready=all.filter(m=>m.local);
  const list=ready.length?ready:all;
  const input=h('input',{id:'web-rom-input',type:'file',accept:'.bin,.rom,application/octet-stream',multiple:true,hidden:true,onchange:async()=>{
    try{
      const add=[];
      for(const f of input.files){
        if(f.size>1024*1024)throw Error('Choose individual ROM files smaller than 1 MB.');
        const bytes=new Uint8Array(await f.arrayBuffer());let raw='';
        for(let i=0;i<bytes.length;i+=8192)raw+=String.fromCharCode(...bytes.subarray(i,i+8192));
        add.push({name:f.name,b64:btoa(raw)});
      }
      if(add.length)await scanLibrary(add);
    }catch(e){toast(e.message,7000);}finally{input.value='';}
  }});
  const add=h('button',{class:'primary',id:web?'web-rom-add':'roms-rescan',onclick:()=>web?input.click():scanLibrary()},studioIcon(web?'plus':'refresh'),web?'Add ROMs':'Rescan folder');
  const desc=ready.length?'Choose a pet to start a project. Your original ROM stays untouched.':web?
    'Add your original ROM to start editing. Files stay in this browser.':'Add your own ROM files to the local folder, then rescan to start editing.';
  const hero=h('section',{class:'library-hero'},meadow(),h('div',{class:'hero-copy'},
    h('h1',{},'ROM library'),h('p',{},desc),
    h('div',{class:'tools'},web?input:null,add,h('button',{onclick:manageFiles},studioIcon('folder'),web?'Manage files':'ROM folder'))));
  const tabs=h('div',{class:'library-tabs',role:'group','aria-label':'Filter editions'});
  const search=h('input',{type:'search',id:'library-search',placeholder:'Search ROMs…','aria-label':'Search ROMs',value:libraryFilter.text});
  const grid=h('div',{class:'library-grid'});
  const count=h('span',{class:'sr-only',role:'status'});
  function filter(){
    const q=libraryFilter.text.trim().toLowerCase();
    const found=list.filter(m=>(libraryFilter.family==='All'||m.family===libraryFilter.family)&&
      [m.id,m.name,m.edition,m.family,m.local?.file].join(' ').toLowerCase().includes(q));
    count.textContent=found.length+' editions';
    for(const b of tabs.children)b.setAttribute('aria-pressed',String(b.dataset.group===libraryFilter.family));
    grid.replaceChildren(...found.map(m=>{
      const action=m.local?()=>startEdition(m):web?()=>input.click():manageFiles;
      return h('button',{class:'model-card','data-spec':m.local&&m.family.startsWith('P')?m.spec:null,
        'data-pet':m.local&&!m.family.startsWith('P')?m.id:null,'data-model':m.id,
        title:m.local?.file||'Add a matching ROM',onclick:action},deviceArt(m),
        h('span',{class:'model-info'},h('strong',{},m.name),h('span',{},m.edition),h('code',{},m.id)),
        studioIcon(m.local?'next':'plus'));
    }));
    if(!found.length)grid.append(h('div',{class:'no-match'},h('h3',{},'No matching ROMs'),h('button',{onclick:()=>{
      libraryFilter.family='All';libraryFilter.text=search.value='';filter();search.focus();
    }},'Clear filters')));
  }
  for(const family of ['All','P1','P2','Digimon']){
    if(family!=='All'&&!list.some(m=>m.family===family))continue;
    tabs.append(h('button',{'data-group':family,onclick:()=>{libraryFilter.family=family;filter();}},family,
      family==='All'?h('span',{},list.length):null));
  }
  if(!tabs.querySelector('[data-group="'+libraryFilter.family+'"]'))libraryFilter.family='All';
  search.oninput=()=>{libraryFilter.text=search.value;filter();};filter();
  return [hero,...(!ready.length?[h('h2',{class:'supported'},'Supported models'),h('p',{class:'lead'},'Select a model to add a matching file, or open Workshop to draw without a ROM.')]:[]),
    h('div',{class:'library-bar'},tabs,h('label',{class:'library-search'},studioIcon('search'),search)),count,grid];
}
function railOpen(open){
  const mobile=open&&matchMedia('(max-width: 850px)').matches;
  document.body.classList.toggle('rail-open',mobile);
  $('#rail-open').setAttribute('aria-expanded',String(mobile));
  $('#veil').hidden=!mobile;
  $('main').inert=mobile;
  if(mobile)$('#rail-close').focus();
}
function setupStudio(){
  document.querySelectorAll('[data-icon]').forEach(el=>el.prepend(studioIcon(el.dataset.icon)));
  $('#rail-open').onclick=()=>railOpen(true);
  $('#veil').onclick=$('#rail-close').onclick=()=>{railOpen(false);$('#rail-open').focus();};
  $('#side').addEventListener('keydown',e=>{
    if(e.key==='Enter'&&e.target.matches('.roombox a'))e.target.click();
  });
  $('#rail').addEventListener('click',e=>{if(e.target.closest('button,a')&&!e.target.closest('.roombox'))railOpen(false);},true);
  document.addEventListener('keydown',e=>{
    if(e.key==='Escape'&&!$('dialog[open]')&&!$('#veil').hidden)$('#rail-close').click();
    if((e.key==='Enter'||e.key===' ')&&e.target.matches('[data-studio-key]')){e.preventDefault();e.target.click();}
  });
  matchMedia('(max-width: 850px)').addEventListener('change',()=>railOpen(false));
  $('#btn-library').onclick=async()=>{
    if(PETS.busy||S.building)return;
    if(unsaved()&&!await confirmLeave())return;
    if(LIVE.sid)await liveStop();
    Object.assign(S,{project:null,dirty:false,build:null,buildJob:null,roster:null,rosterBase:null,ed:null,preview:null,hist:[],fut:[],name:'',pets:false,mode:'beginner',step:'base',tab:'project'});
    PETS.previous=null;PETS.survey=null;PETS.build=null;ROOM.open=false;
    studioSections.clear();scheduleRoom();render();window.scrollTo(0,0);
  };
  $('#btn-settings').onclick=()=>$('#preferences').showModal();
  $('#btn-report').onclick=e=>{e.preventDefault();$('#preferences').close();reportProblem();};
}
async function startEdition(m){
  if(startEdition.loading||PETS.busy)return;
  if(unsaved()&&!await confirmLeave())return;
  if(LIVE.sid)await liveStop();
  if(!m.family.startsWith('P')){window.scrollTo(0,0);return petPick(m.local.file,null,'',true);}
  const previous={...S};
  try{
    startEdition.loading=true;
    Object.assign(S,{project:newProject(m.id),pets:false,editEgg:'A',char:1,pose:0,name:'',dirty:false,build:null,buildJob:null,
      preview:null,hist:[],fut:[],roster:null,rosterBase:null,ed:null,mode:'beginner',step:'character',tab:'project'});
    $('main').inert=true;$('#rail').inert=true;
    await loadRoster(); scheduleRoom();render();window.scrollTo(0,0);
  }catch(e){Object.assign(S,previous);render();toast(e.message);}
  finally{startEdition.loading=false;$('main').inert=false;$('#rail').inert=false;}
}
const studioTools={
  character:'face',characters:'face',draw:'pen',behaviour:'sliders',secrets:'lock',extras:'game',export:'box',build:'box',
  chart:'sprout',tables:'table',minigames:'game',menus:'list',tree:'tree',scenes:'image',translate:'text',sound:'sound',
  chars:'face',evo:'tree',settings:'sliders',set:'sliders',care:'game',text:'text',pics:'image'
};
function studioLink(key,title,active,action){
  return h('button',{'data-route':key,'aria-current':active?'page':null,onclick:()=>{
    action();window.scrollTo(0,0);$('#view').focus({preventScroll:true});
  }},studioIcon(studioTools[key]),title);
}
function studioTop(){
  const home=!S.pets&&(!S.project||S.mode==='beginner'&&S.step==='base');
  document.body.classList.toggle('library-screen',home);
  $('#btn-library').setAttribute('aria-current',home?'page':'false');
  $('#studio-version').textContent='Studio '+S.info.version;
  $('#model-code').textContent=base()||'';
  $('#btn-library').disabled=!!PETS.busy||S.building;
  if(S.pets&&!PETS.build){
    $('#btn-play').disabled=!!PETS.busy||!PETS.survey||!PETS.hasEdits;
    $('#btn-play').textContent='Build';
    $('#btn-play').title='Build a copy with your edits';
  }else{
    $('#btn-play').prepend(studioIcon('play'));
    $('#btn-play').title='Play (Ctrl+P)';
  }
}
function studioView(side,view){
  const mode=$('#mode-beginner').parentNode;
  $('#mode-holder').append(mode);
  side.replaceChildren();
  if(!S.pets&&(!S.project||S.mode==='beginner'&&S.step==='base')){
    view.replaceChildren(...libraryView());return;
  }
  const label=t=>h('div',{class:'rail-label'},t);
  if(S.pets){
    view.replaceChildren(...petsView().filter(Boolean));
    const tabs=$('#view > .pet-tools');
    if(tabs)side.append(label('Editor'),tabs);
  }else{
    const guided=S.mode==='beginner';
    side.append(label('Editor'),mode);
    const routes=guided?STEPS:TABS;
    for(const [k,t] of routes){
      side.append(studioLink(k,t,(guided?S.step:S.tab)===k,()=>{
        if(guided)S.step=k;else S.tab=k;
        render();
      }));
    }
    if(!guided&&S.tab==='project'&&S.project.modules.length){
      const modules=h('details',{class:'module-links'},h('summary',{},'Jump to module'));
      S.project.modules.forEach((m,i)=>modules.append(h('button',{onclick:()=>{S.selMod=i;render();}},m.use)));
      side.append(modules);
    }
    side.append(roomPanel());
    const contents=guided?beginnerView():advancedView();
    view.replaceChildren(...contents.filter(x=>x!=null));
  }
  view.querySelectorAll('.cards:not(#mapped-chars,#umino-chars) .card:not(button),.tabs a:not([href]),.petpic,.poses .p').forEach(el=>{
    el.tabIndex=0;el.setAttribute('role','button');el.dataset.studioKey='';
  });
}

// Preserve the section a creator opened across editor repaint and budget checks.
const studioSections=new Set();
function studioSection(name,title,...content){
  return h('details',{class:'studio-section',open:studioSections.has(name),ontoggle:e=>{
    if(e.target.isConnected)studioSections[e.target.open?'add':'delete'](name);
  }},h('summary',{},title),...content);
}

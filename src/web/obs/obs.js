'use strict';
var tr=window.tr||Object.assign(x=>x,{status:x=>x});


const overlay=document.getElementById('overlay');
const backdrop=document.getElementById('backdrop');
let lastRender='', lastOpening='', expiryTimer;
const board=document.getElementById('board');
const canvas=document.getElementById('intro');
const ctx=canvas.getContext('2d');
let scene, introFrame=0;
const clamp=value=>Math.min(1,Math.max(0,value));

// Use plain RGB in embedded browsers that can't parse CSS color-mix().
function mix(a,b,weight){
  const rgb=[1,3,5].map(i=>Math.round(parseInt(a.slice(i,i+2),16)*(1-weight)+parseInt(b.slice(i,i+2),16)*weight));
  return 'rgb('+rgb.join(',')+')';
}
function prepareMap(title){
  scene=BattleScenes.prepare(title);
  for(const key of ['ally','enemy','accent','sky','mid']){
    overlay.style.setProperty('--'+key,scene[key]);
  }
  for(const side of ['ally','enemy']){
    overlay.style.setProperty('--'+side+'-sky',mix(scene.sky,scene[side],.1));
    overlay.style.setProperty('--'+side+'-shade',scene[side]+'1a');
  }
  overlay.style.setProperty('--odd-bg',mix('#0c1526',scene.mid,.17));
  overlay.style.setProperty('--even-bg',mix('#0b1220',scene.mid,.09));
  const banner=document.getElementById('landscape').getContext('2d');
  BattleScenes.banner(scene,banner);
  const map=document.getElementById('map');
  map.textContent=tr(title);
  map.style.fontSize=tr(title).length>10?'24px':'';
}

function emblem(t,title){
  const scale=1-(1-clamp((t-125)/340))**3;
  const fade=clamp((1450-t)/290);
  if(!scale||!fade)return;
  ctx.save();
  ctx.globalAlpha*=fade*scale;
  ctx.translate(640,270);
  ctx.scale(1.16-scale*.16,1.16-scale*.16);
  const bg=ctx.createRadialGradient(0,-25,112,0,-25,385);
  bg.addColorStop(0,'#050917f9');
  bg.addColorStop(.45,'#050917da');
  bg.addColorStop(1,'#05091700');
  ctx.fillStyle=bg;
  ctx.fillRect(-389,-270,778,540);
  if(scene.map){
    const w=232*clamp((t-106)/414);
    ctx.save();
    ctx.beginPath();
    ctx.rect(-w,-230,2*w,262);
    ctx.clip();
    ctx.drawImage(scene.map,-232,-230);
    if(w<232){
      ctx.fillStyle='#ccfaff77';
      for(const u of [-w,w-2])ctx.fillRect(u,-189,2,180);
    }
    ctx.restore();
  }
  ctx.textAlign='center';
  ctx.shadowColor='#04091b';
  ctx.shadowBlur=13;
  ctx.fillStyle='#fff';
  ctx.font='900 62px "Microsoft YaHei UI", sans-serif';
  ctx.fillText(tr(title),0,110+20*(1-scale),680);
  ctx.translate(0,scene.map?162:-67);
  ctx.font=scene.map?'italic 900 34px "Segoe UI", sans-serif':'italic 900 82px "Segoe UI", sans-serif';
  ctx.fillStyle=scene.accent;
  ctx.fillText('VS',-2,scene.map?12:25);
  ctx.shadowBlur=0;
  for(const side of [-1,1]){
    ctx.save();
    ctx.scale(side,1);
    const x=scene.map?44:76;
    const beam=ctx.createLinearGradient(x,0,x+216,0);
    beam.addColorStop(0,'#fff');
    beam.addColorStop(.14,side<0?scene.ally:scene.enemy);
    beam.addColorStop(1,scene.accent+'00');
    ctx.fillStyle=beam;
    ctx.fillRect(x,-1,224*scale,2.5);
    for(let k=0;k<3;k++){
      ctx.beginPath();
      ctx.moveTo(x+16+k*13,-5);
      ctx.lineTo(x+5+k*13,-15);
      ctx.lineTo(x+77+k*21,-5);
      ctx.fill();
    }
    ctx.restore();
  }
  ctx.restore();
}

function paintIntro(t,title){
  ctx.clearRect(0,0,1280,540);
  ctx.save();
  ctx.globalAlpha=clamp(t/140)*clamp((1610-t)/320);
  const aperture=1-(1-clamp(t/390))**3;
  const h=270*aperture;
  ctx.beginPath();
  ctx.rect(0,270-h,1280,h*2);
  ctx.clip();
  BattleScenes.paint(scene,ctx,t);
  emblem(t,title);
  ctx.restore();
}

function stopIntro(){
  cancelAnimationFrame(introFrame);
  introFrame=0;
  canvas.hidden=true;
  board.classList.remove('enter');
}
function playIntro(title){
  stopIntro();
  if(matchMedia('(prefers-reduced-motion: reduce)').matches)return;
  canvas.hidden=false;
  // Flush the old animation before replaying the same preview.
  void board.offsetWidth;
  board.classList.add('enter');
  const start=performance.now();
  function tick(now){
    const elapsed=Math.max(0,now-start);
    if(elapsed<1610)paintIntro(elapsed,title);
    else canvas.hidden=true;
    if(elapsed<2380)introFrame=requestAnimationFrame(tick);
    else stopIntro();
  }
  tick(start);
}

function fit(){
  if(overlay.hidden)return;
  const scale=Math.min(innerWidth/overlay.offsetWidth,innerHeight/overlay.offsetHeight);
  const x=(innerWidth-overlay.offsetWidth*scale)/2,y=(innerHeight-overlay.offsetHeight*scale)/2;
  overlay.style.transform='translate('+x+'px,'+y+'px) scale('+scale+')';
}
function clearOverlay(){
  clearTimeout(expiryTimer);
  if(!overlay.hidden)stopIntro();
  backdrop.hidden=overlay.hidden=true;
  lastRender='';
}
function element(tag,text){
  const node=document.createElement(tag);
  node.textContent=text;
  return node;
}
function statCell(value,label){
  const cell=document.createElement('td');
  const [games,rate]=value.split(' · ');
  if(!rate||rate==='—')cell.className='empty';
  const count=rate?games.replace('*','').replace(/ games?$/,''):'';
  cell.append(element('strong',rate||'—'),element('small',label+' '+count));
  return cell;
}
function team(side,rows){
  const panel=document.createElement('section');
  panel.className=side===tr("我方")?'ally':'enemy';
  const heading=document.createElement('div');
  heading.className='team-head';
  heading.append(element('h2',side));
  const table=document.createElement('table');
  const titles=table.createTHead().insertRow();
  titles.append(element('th',tr("玩家")),element('th',tr("常用英雄")));
  const rates=element('th',tr("我的胜率"));
  rates.colSpan=2;
  titles.append(rates);
  const body=table.createTBody();
  for(const player of rows){
    const row=body.insertRow();
    if(player.self)row.classList.add('self');
    row.style.setProperty('--row',row.sectionRowIndex);
    const name=row.insertCell();
    const suffix=player.name.match(/#\d+$/);
    const username=element('div',suffix?player.name.slice(0,suffix.index):player.name);
    const account=element('div','');
    account.className='suffix';
    if(player.self)account.append(element('b',tr("本人")));
    if(suffix)account.append(suffix[0]);
    name.append(username,account);
    const heroes=row.insertCell();
    heroes.className='heroes';
    const favs=Array.isArray(player.favs)?player.favs:[];
    if(favs.length){
      for(const hero of favs){
        const item=document.createElement('span');
        item.className='hero';
        if(hero.slug){
          const img=new Image();
          img.src='/heroes/micro/'+encodeURIComponent(hero.slug)+'.png?v=20261221';
          img.alt=hero.name;
          img.title=hero.name;
          item.append(img);
        }else item.append(element('b',hero.name));
        item.append(element('small','×'+hero.count));
        heroes.append(item);
      }
    }else if(player.fav&&player.fav!=='—'&&player.fav!==tr("暂无历史")){
      for(const hero of player.fav.split('\n'))heroes.append(element('div',hero));
    }else{
      heroes.classList.add('empty');
      heroes.textContent='—';
    }
    if(player.self){
      row.append(statCell(player.mapRecord,tr("本图")),statCell(player.overall,tr("总计")));
    }else{
      row.append(statCell(player.ally,tr("同队")),statCell(player.enemy,tr("对阵")));
    }
  }
  panel.append(heading,table);
  return panel;
}
function draw(data){
  if(!data.overlay){clearOverlay();return;}
  const state=data.overlay;
  const key=JSON.stringify(state);
  const opening=data.opening||JSON.stringify([state.preview,state.map,state.player]);
  if(key!==lastRender){
    document.getElementById('kind').hidden=!state.preview;
    if(!scene||document.getElementById('map').textContent!==tr(state.map))prepareMap(state.map);
    const me={self:true,name:state.player,fav:'—',mapRecord:'—',overall:'—',...state.personal};
    const allies=[me,...state.rows.filter(row=>row.side==='队友')];
    const enemies=state.rows.filter(row=>row.side==='对手');
    const teams=document.getElementById('teams');
    teams.textContent='';
    teams.append(team(tr("我方"),allies),team(tr("敌方"),enemies));
    lastRender=key;
    backdrop.hidden=overlay.hidden=false;
    fit();
  }
  if(opening!==lastOpening){
    lastOpening=opening;
    if(data.remainingMs==null||data.remainingMs>2400)playIntro(state.map);
    else stopIntro();
  }
  clearTimeout(expiryTimer);
  if(data.remainingMs!==null)expiryTimer=setTimeout(clearOverlay,data.remainingMs);
}
async function refresh(){
  const controller=new AbortController();
  const timeout=setTimeout(()=>controller.abort(),2500);
  try{
    const response=await fetch('/obs/state',{cache:'no-store',signal:controller.signal});
    if(!response.ok)throw Error();
    draw(await response.json());
  }catch{clearOverlay();}
  finally{clearTimeout(timeout);setTimeout(refresh,750);}
}
addEventListener('resize',fit);
refresh();

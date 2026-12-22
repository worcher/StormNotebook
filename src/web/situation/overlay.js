'use strict';

const {$,team,name,dim,color,limit,round,both,reduced,validFrame,update}=StormBoard;

// Time in game seconds. The result at the horn is the last available five-second sample.
function clock(seconds){
  const t=Math.max(0,Math.floor(seconds));
  return [Math.floor(t/60),t%60].map(x=>String(x).padStart(2,'0')).join(':');
}
const METRICS={
  overall:[tr("综合局势"),0],performance:[tr("临场发挥"),6],threat:[tr("终局威胁度"),8],
  level:[tr("等级优势"),1],structures:[tr("建筑优势"),2],lanes:[tr("兵线优势"),3],resources:[tr("资源优势"),4],objective:[tr("机制优势"),5]
};
const FALLBACK={seconds:20,metrics:['overall','performance','threat']};
function recapPages(metrics){
  // Balance the pages, keeping the selected items in display order.
  const count=Math.ceil(metrics.length/3);
  return Array.from({length:count},(_,i)=>
    metrics.slice(Math.ceil(i*metrics.length/count),Math.ceil((i+1)*metrics.length/count)));
}
function drawRecap(game,metrics,page,count){
  const rowHeight=180/metrics.length, height=rowHeight-22;
  const frames=game.f, last=frames[frames.length-1];
  const end=Math.max(Number(game.end)||0,(frames.length-1)*5,1);
  const X=t=>round(100*(12+328*t/end))/100;
  const text=(x,y,content,cls='',align='start')=>
    '<text x="'+x+'" y="'+y+'" class="'+cls+'" text-anchor="'+align+'">'+content+'</text>';
  const trace=(column,top,stroke,stepped=false)=>{
    const center=top+height/2;
    const signed=column<6;
    const base=signed?center:top+height;
    let line='',area='',start=null,px=null,py=null;
    function finishLine(){
      if(start===null)return;
      if(!stepped)area+=line+'L'+px+' '+base+'H'+start+'Z';
      linePaths+=line;
      start=null;line='';
    }
    let linePaths='';
    for(let i=0;i<frames.length;i++){
      const v=frames[i][column];
      if(!Number.isFinite(v)){finishLine();continue}
      const x=X(i*5),y=round(100*(base-height*(signed?.5:1)*v/100))/100;
      if(start===null){start=x;line='M'+x+' '+y}
      else if(stepped){line+='H'+x+'V'+y}
      else{line+='L'+x+' '+y}
      px=x;py=y;
    }
    const endpoint=start!==null;
    if(endpoint&&px<340){line+='H340';px=340}
    finishLine();
    return (area?'<path d="'+area+'" fill="'+stroke+'" opacity="'+(signed?.24:.17)+'"/>':'')+
      (linePaths?'<path d="'+linePaths+'" stroke="'+stroke+'" class="layer"/>':'')+
      (endpoint?'<circle cx="'+px+'" cy="'+py+'" r="2.25" fill="'+stroke+'"/>':'');
  };
  // Shared zero sections have no team colour, even when the red path is drawn last.
  function commonZero(col,top){
    const y=top+(col<6?height/2:height);
    const shared=f=>f[col]===0&&(col<6||f[col+1]===0);
    let d='';
    for(let i=1;i<frames.length;i++){
      if(shared(frames[i-1])&&shared(frames[i]))d+='M'+X(5*(i-1))+' '+y+'H'+X(5*i);
    }
    if(shared(last))d+='M'+X(5*(frames.length-1))+' '+y+'H340';
    return d?'<path class="layer" stroke="#718297" d="'+d+'"/>'+(shared(last)?'<circle cx="340" cy="'+y+'" r="2.25" fill="#718297"/>':''):'';
  }
  const markings=[0,.25,.5,.75,1].map(f=>X(f*end));
  const winner=game.win===0||game.win===1?name[game.win]+(tr.en?' wins':tr("胜")):'';
  let svg='<rect width="352" height="28" fill="#142033"/><use href="#stamp" transform="translate(20 14) scale(.62)"/>'+
    text(37,19,tr.en?'Recap':tr("全局回顾"),'title')+'<text x="110" y="19" id="recapMap" style="fill:#aebed0;font-size:12px"></text>'+
    (count>1?text(261,19,(page+1)+' / '+count,'time','end'):'')+
    (winner?text(340,19,winner,team[game.win],'end'):'');
  const show=x=>x==null?'—':x;
  metrics.forEach((key,index)=>{
    const [title,col]=METRICS[key];
    const top=50+index*rowHeight, signed=col<6;
    svg+=text(12,top-6,title);
    if(signed){
      const lead=last[col],leadText=lead===0?tr("均势"):name[+(lead<0)]+(tr.en?' ':'')+(tr("领先")+" ")+Math.abs(lead);
      svg+=text(340,top-6,leadText,lead?team[+(lead<0)]:'','end');
      svg+='<defs><linearGradient id="signed'+col+'" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="'+top+'" y2="'+(top+height)+'">'+
        '<stop offset=".5" stop-color="'+color[0]+'"/><stop offset=".5" stop-color="'+color[1]+'"/></linearGradient></defs>';
    }else{
      svg+=both(s=>{
        const value=show(last[col+s]),x=264+(game.blueRight?1-s:s)*76;
        return text(x-6-8*String(value).length,top-6,name[s],team[s],'end')+
          text(x,top-6,value,'last '+team[s],'end');
      });
    }
    svg+='<rect x="12" y="'+top+'" width="328" height="'+height+'" fill="#131f30"/>'+
      '<path stroke="#2d3c4f" stroke-width=".75" d="'+markings.map(x=>'M'+x+' '+top+'v'+height).join('')+'"/>'+
      '<path stroke="'+(signed?'#708093':'#415169')+'" stroke-width=".8" '+(signed?'':'stroke-dasharray="3 3"')+' d="M12 '+(top+height/2)+'h328"/>';
    svg+='<g class="trace" data-metric="'+key+'">'+(signed?trace(col,top,'url(#signed'+col+')'):
      both(s=>trace(col+s,top,color[s],col===6)))+commonZero(col,top)+'</g>';
  });
  svg+=markings.map((x,i)=>text(x,227,clock(end*i/4),'time',i===0?'start':i===4?'end':'middle')).join('');
  $('recap').innerHTML=svg;
  const map=$('recapMap');
  map.textContent=tr(game.map)||'';
  if(tr.en){
    map.setAttribute('x','86');
    map.style.fontSize=map.textContent.length>20?'10px':'11px';
  }
}

// On air only between a confirmed gate and the end of the recap.
// All expiry decisions use the original end timestamp, including after reloading a browser source.
const INTRO_MS=1650, OUT_MS=550;
let matchId='',pageRev='',gateUntil=0,entryTimer=0,expiryTimer=0;
let cycle=0,animOut,pageTimer,latestFrame,historyRequest='';
const stage=$('stage');
let minimal=false,blueRight=false,highlights=[],redrawRecap=null;
function renderLive(instant){
  if(!minimal)return update(latestFrame,instant);
  if($('late').textContent)return StormStrip.notice(tr("等待写入 ·")+' '+$('late').textContent,blueRight,true);
  StormStrip.live(latestFrame,blueRight,highlights);
}
function setStyle(style){
  const next=style==='minimal';
  if(next===minimal)return;
  minimal=next;
  stage.dataset.style=minimal?'minimal':'classic';
  StormBoard.reset();
  StormStrip.stop();
  if(stage.dataset.mode==='live')renderLive(true);
  if(stage.dataset.mode==='intro'&&minimal)StormStrip.notice($('mapTitle').textContent,blueRight);
  if(stage.dataset.mode==='recap')redrawRecap?.();
}
function show(mode){
  stage.hidden=false;
  if(stage.dataset.mode!==mode)stage.dataset.mode=mode;
  if(mode==='intro'&&minimal)StormStrip.notice($('mapTitle').textContent,blueRight);
}
function stopDrawing(){
  StormBoard.reset();
  StormStrip.stop();
  clearTimeout(entryTimer);
  $('late').textContent='';
}
function clearStage(){
  cycle++;
  stopDrawing();
  StormBoard.orient(false);
  clearTimeout(expiryTimer);
  clearTimeout(pageTimer);animOut?.cancel();
  redrawRecap=null;highlights=[];blueRight=false;
  stage.hidden=true;stage.dataset.mode='idle';
  $('recap').replaceChildren();
  historyRequest=matchId=pageRev='';
  gateUntil=0;latestFrame=null;
}
function toLive(){
  if(!latestFrame)return;
  show('live');
  renderLive(true);
}
function startMatch(s){
  matchId=s.id;
  $('mapTitle').textContent=tr(s.map)||tr("时空枢纽");
  const fresh=s.openedAt?Date.now()-s.openedAt*1000<INTRO_MS:(s.sec??0)<=20;
  if(fresh||!s.frame){
    show('intro');
    gateUntil=Date.now()+INTRO_MS;
    entryTimer=setTimeout(toLive,INTRO_MS);
  }
}
function present(game,deadline,revision,options){
  const remaining=deadline-Date.now(), duration=options.seconds*1000;
  if(remaining<=0||duration<=0)return clearStage();
  stopDrawing();latestFrame=null;
  pageRev=revision;
  const pages=recapPages(options.metrics), slice=duration/pages.length;
  function display(){
    clearTimeout(pageTimer);
    const elapsed=Math.max(0,Date.now()-deadline+duration);
    if(elapsed>=duration)return clearStage();
    if(minimal)return StormStrip.recap(game,options.metrics,deadline-duration,duration);
    const currentPage=Math.floor(elapsed/slice);
    const delay=(currentPage+1)*slice-elapsed;
    $('recap').style.setProperty('--trace-ms',Math.min(1100,delay*.24)+'ms');
    drawRecap(game,pages[currentPage],currentPage,pages.length);
    if(currentPage+1<pages.length)pageTimer=setTimeout(display,Math.ceil(delay));
  }
  redrawRecap=display;
  show('recap');display();
  if(!reduced.matches){
    const fade=Math.min(OUT_MS,slice*.2);
    animOut=stage.animate([{opacity:1},{opacity:1,offset:1-fade/duration},{opacity:0}],
      {duration,delay:remaining-duration,fill:'both'});
  }
  expiryTimer=setTimeout(clearStage,remaining);
}
async function handleState(s,readGame){
  if(s?.state==='retry'&&s.id===matchId&&stage.dataset.mode==='live')return;
  if(!s?.id||s.enabled===false||!['opening','live','ended'].includes(s.state)){
    if(matchId)clearStage();
    return;
  }
  if(s.id!==matchId)clearStage();
  if(s.state==='ended'){
    const options=s.recap||FALLBACK;
    const deadline=Number(s.updated)*1000+options.seconds*1000;
    if(!options.seconds||!Number.isFinite(deadline)||Date.now()>=deadline||!s.rev||s.openedAt===0){
      if(matchId)clearStage();
      return;
    }
    if((pageRev===s.rev&&stage.dataset.mode==='recap')||historyRequest===s.rev)return;
    if(stage.dataset.mode==='recap')clearStage();
    matchId=s.id;
    const generation=cycle;
    historyRequest=s.rev;
    try{
      const payload=await readGame(s.rev);
      if(generation!==cycle)return;
      if(payload.rev!==s.rev)return clearStage();
      const g=payload.games?.[0];
      if(!g?.ended||!Array.isArray(g.f)||!g.f.length||!g.f.every(validFrame))return clearStage();
      present(g,deadline,s.rev,options);
    }finally{
      if(generation===cycle)historyRequest='';
    }
    return;
  }
  if(s.state==='opening'&&!s.openedAt)return;
  if(s.state==='live'&&!validFrame(s.frame))return clearStage();
  const flipped=StormBoard.orient(s.blueRight);
  blueRight=s.blueRight===true;
  if(flipped&&minimal&&stage.dataset.mode==='intro')StormStrip.notice($('mapTitle').textContent,blueRight);
  if(!matchId)startMatch(s);
  if(s.state==='opening')return;
  if(stage.dataset.mode==='recap')return;
  const ageSeconds=Math.max(0,Math.floor(Date.now()/1000-s.updated));
  const late=ageSeconds>=40?ageSeconds+(" "+tr("秒前")):'';
  const changed=late!==$('late').textContent;
  $('late').textContent=late;
  if(pageRev!==s.rev||!latestFrame||flipped||(minimal&&changed)){
    pageRev=s.rev;
    latestFrame=s.frame.map(round);
    highlights=s.highlights||[];
    if(stage.dataset.mode==='live')renderLive(flipped);
    else if(Date.now()>=gateUntil)toLive();
  }
}
function lost(){
  if(stage.dataset.mode!=='recap'&&(!previewWindow||testing))clearStage();
}
reduced.addEventListener('change',()=>{
  if(stage.dataset.mode==='live')renderLive(true);
});

// A test uses fictional scores. OBS and the settings iframe both join the
// server's current preview at the same point, even on a late browser refresh.
const previewWindow=location.pathname==='/situation/preview';
let testing='',testTimers=[],sample;
function makeSample(){
  const game={map:tr("巨龙镇"),end:1080,ended:true,win:0,f:[]};
  const leads=[0,9,16,-7,-29,-18,-46,-12,11,34,23,-13,-21,16,52,42,35,57,79];
  const form=[[null,null],[56,43],[62,48],[47,59],[33,71],[54,62],[56,70],[69,57],
    [65,34],[81,46],[59,53],[49,71],[32,69],[62,48],[79,33],[57,41],[58,46],[76,26],[83,22]];
  const peak=(t,a,w)=>Math.max(0,1-Math.abs(t-a)/w);
  for(let i=0;i<=216;i++){
    const t=i/12,k=Math.floor(t),u=t-k;
    const v=leads[k]+((leads[k+1]??leads[k])-leads[k])*u+Math.sin(i*.6)*Math.sin(i*.09)*6;
    const dims=dim.map((_,j)=>limit(v+Math.min(1,t)*(25*Math.sin(t*(j+1)*.65)+10*Math.sin(i*.39+j)),-99,99));
    const blue=peak(t,14.15,.8)*23+peak(t,16.75,.5)*44+peak(t,18,1.1)*92;
    const red=peak(t,6.1,.43)*11+peak(t,11.9,.68)*63+peak(t,12.5,.21)*25;
    game.f.push([v,...dims,...form[k],blue,red].map(round));
  }
  return game;
}
function report(phase){
  if(previewWindow&&window.parent!==window)
    window.parent.postMessage({type:'recap-status',phase},location.origin);
}
function stopTest(){
  testTimers.forEach(clearTimeout);
  testTimers=[];testing='';
  clearStage();report(tr("已清屏"));
}
function startTest(test){
  if(testing===test.id&&matchId===test.id)return;
  stopTest();
  testing=test.id;
  const game=sample||=makeSample();
  const at=(time,fn)=>testTimers.push(setTimeout(fn,Math.max(0,time-Date.now())));
  const send=(state,fields={})=>handleState({
    id:test.id,state,map:game.map,updated:Date.now()/1000,...fields
  },async rev=>({rev,games:[game]}));
  const finish=()=>{
    if(!test.settings.seconds||Date.now()>=test.until)return stopTest();
    report(tr("同步直播源 · 终局回顾"));
    send('ended',{rev:test.id+'-end',updated:test.recapAt/1000,recap:test.settings});
  };
  const now=Date.now();
  if(now>=test.recapAt){finish()}
  else{
    const liveAt=test.start+INTRO_MS;
    const picks=[0,49,78,120,142,170,200,216];
    const showPick=i=>{
      if(Date.now()>=test.recapAt)return;
      const n=picks[i];
      report(tr("同步直播源 · 对局中"));
      const highlights=[];
      if(i===2||i===3)highlights.push({kind:'performance',before:game.f[49].slice(6,8),
        after:game.f[78].slice(6,8),until:(liveAt+3200)/1000});
      if(i>=6)highlights.push({kind:'threat',before:game.f[197].slice(8),after:game.f[200].slice(8),
        trend:game.f.slice(196,201).map(row=>row.slice(8)),until:test.recapAt/1000});
      send('live',{sec:n*5,frame:game.f[n],highlights,rev:test.id+'-'+n,openedAt:test.start/1000});
    };
    if(now<liveAt){
      matchId=test.id;
      report(tr("同步直播源 · 开门入场"));
      $('mapTitle').textContent=tr(game.map);
      show('intro');
      for(const a of $('stage').getAnimations({subtree:true}))a.currentTime=Math.max(0,now-test.start);
    }
    const currentPick=Math.min(picks.length-1,Math.floor((now-liveAt)/800));
    if(currentPick>=0)showPick(currentPick);
    for(let i=Math.max(0,currentPick+1);i<picks.length;i++)at(liveAt+i*800,()=>showPick(i));
    at(test.recapAt,finish);
  }
  at(test.until,stopTest);
}
function receive(s){
  setStyle(s.style);
  if(s.preview&&s.preview.until>Date.now())return startTest(s.preview);
  if(testing)stopTest();
  if(previewWindow)return;
  return handleState(s,rev=>getJSON('/situation/data?v='+encodeURIComponent(rev)));
}
function setupPreview(){
  window.addEventListener('message',e=>{
    if(window.parent===window||e.source!==window.parent||e.origin!==location.origin||e.data?.type!=='recap-test')return;
    const {action,settings}=e.data;
    if(testing)return;
    if(action==='stop')return stopTest();
    if(action!=='still'||!settings||!Array.isArray(settings.metrics)||!settings.metrics.length||
       settings.metrics.length>8||!settings.metrics.every(key=>Object.hasOwn(METRICS,key)))return;
    clearStage();
    if(!settings.seconds)return report(tr("已关闭回顾"));
    const pages=recapPages(settings.metrics);
    const game=sample||=makeSample();
    redrawRecap=()=>{
      if(minimal)StormStrip.recap(game,settings.metrics,Date.now(),settings.metrics.length*3000);
      else drawRecap(game,pages[0],0,pages.length);
    };
    redrawRecap();
    show('recap');report(minimal?tr("仅本页可见"):tr("静态预览 · 仅本页可见"));
  });
}
// Paint only when the local notebook requests a still. This frame is never
// connected to OBS polling or recap previews. Background tabs may pause rAF.
if(location.search==='?game'){
  window.renderGameOverlay=async ({width,height,state})=>{
    if(!validFrame(state.frame))throw Error('Invalid frame');
    await handleState({...state,id:'desktop',state:'live',openedAt:1});
    if(state.notice)$('late').textContent=tr(state.notice);
    const svg=$('scores').cloneNode(true);
    svg.prepend($('symbols').querySelector('defs').cloneNode(true));
    svg.setAttribute('width',width);
    svg.setAttribute('height',height);
    // Standalone SVG images don't inherit the page's CSS. Carry over the
    // board's own styles, including the active language and color variables.
    const css=document.createElementNS(svg.namespaceURI,'style');
    css.textContent=[...document.querySelectorAll('style')].map(s=>s.textContent).join('\n')
      .replaceAll('html:lang(en)',':root:lang(en)');
    svg.setAttribute('lang',document.documentElement.lang);
    svg.prepend(css);
    const blob=new Blob([new XMLSerializer().serializeToString(svg)],{type:'image/svg+xml'});
    const url=URL.createObjectURL(blob);
    const img=new Image();
    const canvas=document.createElement('canvas');
    canvas.width=width;canvas.height=height;
    const ctx=canvas.getContext('2d');
    try{
      img.src=url;
      await img.decode();
      ctx.drawImage(img,0,0,width,height);
    }finally{URL.revokeObjectURL(url)}
    ctx.drawImage($('heat'),0,height*5/6,width,height/6);
    const late=$('late');
    if(late.textContent){
      const style=getComputedStyle(late);
      ctx.font=style.font;
      const pad=parseFloat(style.paddingRight);
      const w=ctx.measureText(late.textContent).width+2*pad;
      const h=parseFloat(style.lineHeight);
      ctx.fillStyle=style.backgroundColor;
      ctx.fillRect(width-w,0,w,h);
      ctx.fillStyle=style.color;
      ctx.textBaseline='middle';
      ctx.fillText(late.textContent,width-w+pad,h/2);
    }
    const rgba=ctx.getImageData(0,0,width,height).data;
    const rgb=new Uint8Array(width*height*3);
    for(let i=0,j=0;i<rgba.length;i+=4){
      rgb[j++]=rgba[i];rgb[j++]=rgba[i+1];rgb[j++]=rgba[i+2];
    }
    return rgb;
  };
}else{
  if(previewWindow)setupPreview();
  listen();
}

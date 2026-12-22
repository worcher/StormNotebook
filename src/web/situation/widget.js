'use strict';
var tr=window.tr||Object.assign(x=>x,{status:x=>x});


// A single scoreboard for the stream and the analysis timeline. Only the
// stream controller handles polling, previews, the entrance and the recap.
const StormBoard=(()=>{
  const style=document.createElement('style');
  style.textContent=`
*{box-sizing:border-box}
:root{--blue:#55c7ff;--red:#ff727b;--track:#2b3546;--muted:#8597aa}
html,body{margin:0;width:100%;height:100%;overflow:hidden;background:transparent!important}
body{display:grid;place-items:center;font-family:"Microsoft YaHei UI","Microsoft YaHei","PingFang SC",sans-serif}
[hidden]{display:none!important}
#stage{position:relative;width:min(100vw,146.66666667vh,704px);aspect-ratio:352/240;overflow:hidden;isolation:isolate;color:#e7eef9;background:#0d1420}
#board{position:absolute;inset:0;width:100%;height:100%;background:#0d1420}
#symbols{position:absolute;top:0;left:0;width:0;height:0}
#stage svg{display:block;user-select:none}
#scores{position:absolute;inset:0;width:100%;height:100%}
#heat{display:block;position:absolute;left:0;bottom:0;width:100%;height:16.666667%;pointer-events:none}
#scores text{font-family:'Microsoft YaHei UI','Microsoft YaHei','PingFang SC',sans-serif;fill:#e7eef9;text-anchor:middle;user-select:none;font-weight:600}
#scores .number{font-family:'Bahnschrift','DIN Alternate','Segoe UI',sans-serif;font-weight:700;font-variant-numeric:tabular-nums}
#scores .blue{fill:var(--blue)}
#scores .red{fill:var(--red)}
#scores .mute{fill:#718098}
#scores .lane{fill:var(--track)}
#scores .dim{font-size:13px;font-weight:500;letter-spacing:1px}
#scores .caption{font-size:14px;font-weight:600;letter-spacing:.8px}
#scores .team{font-size:16px;font-weight:700;letter-spacing:1px}
html:lang(en) #scores .dim{font:600 11px 'Segoe UI',sans-serif;letter-spacing:0}
html:lang(en) #scores .caption{font:600 12px 'Segoe UI',sans-serif;letter-spacing:0}
html:lang(en) #scores #head{font-size:12px;letter-spacing:0}
#scores .mainScore{font-size:31px;letter-spacing:-.7px}
`;
  document.head.append(style);
  document.body.insertAdjacentHTML('afterbegin',`
<svg id="symbols" aria-hidden="true" xmlns="http://www.w3.org/2000/svg"><defs>
    <g id="blade"><path fill="#e5edf9" d="M-5-14.4 C3.4-17.1 13.9-10.9 15.1-3 C11.3-8.9 1.2-11.4-5-5.8Z"/><path fill="#87b3e4" d="M-5-14.4V-5.8L-2.8-9.8Z"/></g>
    <g id="stamp"><use href="#blade"/><use href="#blade" transform="rotate(120)"/><use href="#blade" transform="rotate(240)"/></g>
    <g id="pointer"><path d="M-6 0H6 M1 -5L6 0L1 5" fill="none" stroke="currentColor" stroke-width="2.25" stroke-linecap="round" stroke-linejoin="round"/></g>
    <path id="chev" d="M4.5-9H-.9L-7.5 0-.9 9H4.5L-2 0Z"/>
  </defs></svg>
`);
  document.getElementById('stage').insertAdjacentHTML('afterbegin',`
 <div id="board" role="img" aria-label="${tr("局势直播小窗")}">
 <svg viewBox="0 0 352 240" id="scores" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">

  <rect width="352" height="240" fill="#0d1420"/>
  <rect width="352" height="64" fill="#111c2c"/>
  <text class="team blue" x="30" y="36">${tr("蓝方")}</text>
  <text class="team red" x="323" y="36">${tr("红方")}</text>
  <use href="#stamp" transform="translate(140 14.5) scale(.68)"/>
  <text id="head" x="188.5" y="19.5" font-size="14" letter-spacing=".9">${tr("综合局势")}</text>
  <g id="primary"></g>
  <rect class="lane" x="12" y="55" width="328" height="6" rx="1.5"/>
  <rect id="swing" x="176" y="55" width="0" height="6" rx="1"/>
  <path d="M176 53v10" stroke="#f0f5ff" stroke-width="2"/>
  <g id="details"></g>
  <path d="M12 168.5H340M12 201.5H340" stroke="#2b3646"/>
  <text x="176.5" y="190" class="caption">${tr("临场发挥")}</text>
  <text x="176.5" y="226" class="caption">${tr("终局威胁度")}</text>
  <g id="closing"></g>
 </svg>
 <canvas id="heat" width="1056" height="120" aria-hidden="true"></canvas>
 </div>
`);

  const $=id=>document.getElementById(id);
  const team=['blue','red'],name=[tr("蓝方"),tr("红方")],dim=[tr("等级"),tr("建筑"),tr("兵线"),tr("资源"),tr("机制")];
  const color=['#55c7ff','#ff727b'];
  const limit=(v,lo=0,hi=1)=>Math.max(lo,Math.min(v,hi));
  const round=v=>v==null?null:Math.round(v);
  const both=fn=>[0,1].map(fn).join('');
  const number=(x,y,v,cls,size=16)=>'<text class="number '+cls+'" x="'+x+'" y="'+y+'" font-size="'+size+'">'+(v==null?'–':v)+'</text>';
  const bar=(x,y,w,h,cls)=>w>0?'<rect class="'+cls+'" x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+Math.min(w/2,1.3)+'"/>':'';
  // Scores stay in blue/red order. Only spatial elements follow the spawn side.
  let blueRight=false;
  const right=side=>Boolean(side)!==blueRight;
  const at=(side,x)=>right(side)?352-x:x;
  const segment=(side,x,y,len,h,cls)=>bar(right(side)?352-x-len:x,y,len,h,cls);
  function orient(value){
    const next=value===true;
    if(next===blueRight)return false;
    blueRight=next;
    $('scores').querySelector('.team.blue').setAttribute('x',blueRight?323:30);
    $('scores').querySelector('.team.red').setAttribute('x',blueRight?30:323);
    document.querySelectorAll('#intro use[href="#entrySide"]').forEach((el,i)=>{
      el.setAttribute('color',color[blueRight?1-i:i]);
    });
    return true;
  }
  function main(v){
    const n=Math.abs(v),side=+(v<0),cnt=Math.ceil(n/20),dir=right(side)?-1:1;
    const txt=number(176,49,n,(n?team[side]:'')+' mainScore');
    const edge=n===100?144:n>9?151:158;
    let arrows='';
    for(let j=0;j<cnt;j++){
      arrows+='<use href="#chev" class="'+team[side]+'" opacity="'+(1-(cnt-j-1)*.135)+'" transform="translate('+at(side,edge-j*10)+' 38) scale('+dir+' 1)"/>';
    }
    $('primary').innerHTML=txt+arrows;
    const w=n*1.64;
    $('swing').setAttribute('x',right(side)?176:176-w);
    $('swing').setAttribute('width',w);
    $('swing').setAttribute('class',team[side]);
  }
  function dimension(v,k){
    const y=77+k*20, n=Math.abs(v);
    const len=109*n/100;
    return '<text class="dim" x="176.5" y="'+(y+4.7)+'">'+dim[k]+'</text>'+both(side=>{
      const on=(v<0)===!!side && n>0;
      return segment(side,42,y-2.5,109,5,'lane')+(on?segment(side,151-len,y-2.5,len,5,team[side])+number(at(side,25),y+5.2,n,team[side],16):'');
    });
  }
  function grade(v){return v>=65?2:v>=56?1:v>=45?0:v>=36?-1:-2}
  function finish(s,effort,threat){
    const tone=team[s], anchor=at(s,26),p=grade(effort);
    const arrow=effort==null?'':'<use href="#pointer" transform="translate('+at(s,54)+' 185) rotate('+(-45*p)+')" style="color:'+(p===0?'#9ba9ba':color[s])+'"/>';
    const progress=segment(s,70,182.5,62,5,'lane')+segment(s,70,182.5,62*(effort||0)/100,5,tone)+'<path d="M'+at(s,101)+' 181v8" stroke="#e6edf9" stroke-width="1.1"/>';
    return number(anchor,192,effort,effort==null?'mute':tone,effort===100?19:21)+arrow+progress+
        number(anchor,229,threat,threat==null?'mute':tone,threat===100?22:25)+segment(s,51,224,78,5,'lane');
  }
  function draw(v){
    main(v[0]);
    $('details').innerHTML=v.slice(1,6).map(dimension).join('');
    $('closing').innerHTML=both(s=>finish(s,v[6+s],v[8+s]));
    if(tr.en){
      const lead=x=>x?name[Number(x<0)]+' leads by '+Math.abs(x):'even';
      $('board').setAttribute('aria-label',['Advantage '+lead(v[0]),...dim.map((d,i)=>d+' '+lead(v[i+1])),
        ...name.map((n,i)=>n+' performance '+(v[6+i]??'pending')+', core threat '+(v[8+i]??'unknown'))].join('. '));
      return;
    }
    const side=x=>x===0?tr("均势"):name[+(x<0)]+tr("领先")+Math.abs(x)+tr("分");
    $('board').setAttribute('aria-label',[tr("综合局势")+side(v[0]),...dim.map((d,i)=>d+side(v[i+1])),
      ...team.map((_,s)=>name[s]+tr("临场发挥")+(v[6+s]??tr("待评价"))+tr("，终局威胁度")+(v[8+s]??tr("未知")))].join('。'));
  }

  // Only the threat rail moves when the score is unchanged.
  const paint=$('heat').getContext('2d');
  paint.setTransform(3,0,0,3,0,0);
  const reduced=location.search==='?game'?{matches:true,addEventListener(){}}:matchMedia('(prefers-reduced-motion:reduce)');
  function fire(side,value,sec){
    if(!value)return;
    const n=limit(value/100),heat=limit((n-.1)/.9),w=n*78;
    const c=paint;
    c.save();
    if(right(side)){c.translate(352,0);c.scale(-1,1)}
    c.translate(51,24);
    const glow=side?'#ff4220':'#188bff',edge=side?'#ff8637':'#33d9ff',light=side?'#ffdf85':'#c3f9ff';
    const base=c.createLinearGradient(0,0,w,0);
    base.addColorStop(0,color[side]);base.addColorStop(1,heat>.45?light:color[side]);
    c.fillStyle=base;
    c.beginPath();c.roundRect(0,0,w,5,Math.min(w/2,1.2));c.fill();
    if(heat>0){
      const t=sec*(2.1+heat*2.25)+side*4.24;
      const height=2+heat*18;
      c.save();c.translate(w/2,1);c.scale((w+20)/2,height+3);
      const halo=c.createRadialGradient(0,0,.2,0,0,1);
      halo.addColorStop(0,glow+'a4');halo.addColorStop(.6,glow+'50');halo.addColorStop(1,glow+'00');
      c.globalAlpha=heat;
      c.fillStyle=halo;c.fillRect(-1,-1,2,2);c.restore();
      const count=Math.ceil(w/4.75);
      for(let layer=0;layer<2;layer++){
        const grad=c.createLinearGradient(0,1,0,-height*(layer?.6:1));
        grad.addColorStop(0,layer?'#fff8d8':edge);
        grad.addColorStop(.35,layer?light:edge);
        grad.addColorStop(1,layer?edge:glow);
        c.fillStyle=grad;
        c.globalAlpha=heat*(layer?.85:1);
        for(let i=0;i<count;i++){
          const k=(i+.5)/count,x=k*w;
          const phi=i*8.76+layer*1.5+t*(1+.21*Math.sin(1.71*i));
          const r=(1.3+2.9*heat)*(.90+.25*Math.cos(phi))*(layer?.72:1);
          const h=height*(layer?.46:1)*(.66+.25*Math.sin(phi)+.15*Math.cos(1.33*phi+2))*(.54+.54*k);
          const curl=(.7+Math.sin(phi*.78)*2.5)*heat;
          c.beginPath();c.moveTo(x-r,1);
          c.bezierCurveTo(x-r,-h*.42,x+curl,-h*.37,x+curl*.5-1,-h);
          c.bezierCurveTo(x+.68*r+curl,-h*.74,x+r*.9,-h*.31,x+r,1);c.closePath();c.fill();
        }
      }
      if(heat>.49){
        c.fillStyle=light;
        for(let i=0;i<Math.floor(11*heat);i++){
          const a=(sec*(.7+(i%3)*.2)+i*.727)%1;
          const x=w*((.18+i*.38197)%1)+Math.sin(t+i*3.1)*a*3;
          c.globalAlpha=heat*Math.sin(a*Math.PI);
          c.beginPath();c.ellipse(x,-4-a*18,.75,1.35,.32,0,Math.PI*2);c.fill();
        }
      }
      c.globalAlpha=1;
      c.fillStyle=base;c.fillRect(0,0,w,2);
      c.fillStyle=light;c.globalAlpha=heat;c.fillRect(0,0,w,1.25);
    }
    c.restore();
  }
  let current,goal,initial,started,raf=0,lastPaint=0;
  function update(data,instant){
    initial=current||data;goal=data;
    started=instant||reduced.matches?-Infinity:performance.now();
    cancelAnimationFrame(raf);
    tick(performance.now(),true);
  }
  function tick(t,force=false){
    const p=reduced.matches?1:limit((t-started)/360);
    const ease=p*p*(3-2*p);
    if(force||current!==goal){
      current=p===1?goal:goal.map((x,i)=>x==null||initial[i]==null?x:round(initial[i]+(x-initial[i])*ease));
      draw(current);
    }
    if(force||p<1||t-lastPaint>=32||reduced.matches||lastPaint<started+360){
      paint.clearRect(0,0,352,40);
      for(let s=0;s<2;s++)fire(s,current[8+s],reduced.matches?0:t/1000);
      lastPaint=t;
    }
    if(p<1||(!reduced.matches&&Math.max(...current.slice(8))>10))raf=requestAnimationFrame(tick);
  }

  const validFrame=f=>Array.isArray(f)&&f.length===10&&f.every((v,i)=>
     (i>=6&&v===null)||(Number.isFinite(v)&&v>=(i>=6?0:-100)&&v<=100));

  function reset(){
    cancelAnimationFrame(raf);
    current=goal=initial=null;
    paint.clearRect(0,0,352,40);
  }

  if(location.pathname==='/situation/widget' && window.parent!==window){
    window.addEventListener('message',event=>{
      if(event.origin!==location.origin || event.source!==window.parent ||
         event.data?.view!=='storm-score')return;
      const frame=event.data.values;
      if(!validFrame(frame))return;
      const flipped=orient(event.data.blueRight);
      $('stage').hidden=false;
      update(frame.map(round),flipped || event.data.instant===true || !current);
    });
    reduced.addEventListener('change',()=>{if(goal)update(goal,true)});
  }

  return {$,team,name,dim,color,limit,round,both,reduced,validFrame,update,reset,orient};
})();

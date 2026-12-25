'use strict';
var tr=window.tr||Object.assign(x=>x,{status:x=>x});

const $=id=>document.getElementById(id), E=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const pages=[tr("我的战绩"),tr("玩家名册"),tr("对局记录"),tr("录像管理"),tr("对局浮窗"),tr("组队战绩"),tr("局势直播"),tr("版本更新")], icons=['◈','◎','☷','▤','◩','♧','◒','↻']
const UPDATE_TAB=7
const recentPeriods=[['6m',tr("近 6 个月")],['3m',tr("近 3 个月")],['1m',tr("近 1 个月")],['7d',tr("近 1 星期")],['3d',tr("近 3 天")],['1d',tr("近 1 天")]]
let lib,names,owners,families,all,scope,players,mine,tab=0,pg={},sorts={},focusId,stack=[],timer
const F=n=>n.toLocaleString('en-US'), pct=(a,b)=>b?(100*a/b).toFixed(1)+'%':'—'
const total=s=>s.w+s.l, rate=s=>pct(s.w,total(s)), ratio=s=>total(s)?s.w/total(s):-1
const wl=s=>F(s.w)+(" "+tr("胜 ·")+" ")+F(s.l)+(" "+tr("负")),color=s=>total(s)?(ratio(s)>=.5?'win':'loss'):'muted'
const winrate=s=>'<b class="'+color(s)+'">'+rate(s)+'</b>'
const quantity=(n,zh,en)=>tr.en?F(n)+' '+en+(n===1?'':'s'):F(n)+' '+zh
const games=n=>quantity(n,'局','game')
const stat=()=>({n:0,w:0,l:0})
function add(s,g,p){s.n++;if(g.valid)s[p[4]===1?'w':'l']++;return s}
function bucket(m,k){if(!m.has(k))m.set(k,stat());return m.get(k)}
const opt=(v,t)=>'<option value="'+E(v)+'">'+E(t)+'</option>'
function options(id,rows){let v=$(id).value;$(id).innerHTML=rows.map(([a,b])=>opt(a,b)).join('');if(rows.some(r=>r[0]===v))$(id).value=v}
function toast(s){$('toast').textContent=s;clearTimeout(timer);timer=setTimeout(()=>$('toast').textContent='',4000)}
async function req(path,body){
 const r=await fetch('/'+path,body===undefined?{}:{method:'POST',body:JSON.stringify(body)})
 if(!r.ok)throw Object.assign(Error(r.status),{status:r.status})
 const value=await r.json()
 if(value?.error)value.error=tr.status(value.error)
 return value
}
const name=id=>names.get(id)?.label||id
const heroVer='?v=20261221'
const heroSlug=hero=>(lib?.heroPortraits||{})[hero]||''
function heroIcon(hero,variant){
 const slug=heroSlug(hero)
 if(!slug)return E(hero||'—')
 return '<img class="heroImg '+variant+'" src="/heroes/'+variant+'/'+slug+'.png'+heroVer+'" alt="'+E(hero)+'" title="'+E(hero)+'" loading="lazy">'
}
function leaderboardSlug(slug){return slug==='d2amazonf'?'amazon':slug==='nexus2'?'nexushunter':slug}
function heroFavs(favs,fallback){
 if(!favs?.length)return E(fallback||'—').replace('\n','<br>')
 return '<span class="favHeroes">'+favs.map(f=>(f.slug?
  '<img class="heroImg square" src="/heroes/micro/'+f.slug+'.png'+heroVer+'" alt="" loading="lazy">':
  heroIcon(f.name,'leaderboard'))+'<small>×'+f.count+'</small>').join('')+'</span>'
}
function heroTarget(slug){
 if(!slug)return '<span class="muted">—</span>'
 return '<img class="heroImg wide" src="/heroes/leaderboard/'+leaderboardSlug(slug)+'.png'+heroVer+'" alt="当前英雄" loading="lazy">'
}
const link=(id,label)=>'<button class="link" data-player="'+E(id)+'">'+E(label||name(id))+'</button>'
const tag=id=>(lib.tags[id]||'').split(/[,，\n]/).map(t=>t.trim()).filter(Boolean).map(t=>'<span class="pill" title="'+E(t)+'">'+E(t)+'</span>').join('')
// Restore the active page and filters across a language change.
const language=$('language')
const filters=['mode','year','map']
let restore=JSON.parse(sessionStorage.getItem('languageView')||'null')
sessionStorage.removeItem('languageView')
if(restore&&Number.isInteger(restore.tab)&&pages[restore.tab])tab=restore.tab
language.value=tr.language||'zh-CN'
language.disabled=!tr.language
if(!tr.language)language.title='请退出旧版并重启小本本 / Close the old console and restart Storm Notebook'
language.onchange=async()=>{
 language.disabled=true
 try{
  const next=language.value
  if(await req('language',next)!==next)throw Error()
  const view={tab,path:$('initialPath')?.value}
  for(const key of filters)view[key]=key==='map'||key==='mode'?$(key).selectedOptions[0]?.dataset.original:$(key).value
  sessionStorage.setItem('languageView',JSON.stringify(view))
  location.reload()
 }catch{
  language.disabled=false;language.value=tr.language
  toast(tr("无法保存设置，请检查文件夹写入权限"))
 }
}
function index(data){
 lib=data;all=lib.games;names=new Map();owners=new Map();families=new Map()
 for(const g of all){
  // This is a client-side view. Preview requests still use the original map ID.
  g.mapKey=g.map;g.modeKey=g.mode
  g.map=tr(g.map);g.mode=tr(g.mode)
  for(const player of g.players)player[2]=tr(player[2])
  for(const [id,path] of g.sources){
   const folder=path.match(/[\\/]Accounts[\\/](\d+)[\\/]/i)?.[1]
   if(!folder||!id)continue
   if(!families.has(folder))families.set(folder,new Set())
   families.get(folder).add(id)
  }
  g.owners=[...new Set(g.sources.map(r=>r[0]).filter(Boolean))]
  for(const id of g.owners)owners.set(id,(owners.get(id)||0)+1)
  for(const [id,n] of g.players){
   if(!id)continue
   if(!names.has(id))names.set(id,{label:n,aliases:new Set()})
   names.get(id).aliases.add(n)
  }
 }
}
function firstRun(data){
 document.body.classList.add('starting')
 $('main').innerHTML=`<article class="welcome">
  <div class="welcomeBanner"><div class="mark">✦</div><div><h1>${tr("风暴小本本")}</h1><p>${tr("一眼认出老队友，也记得老对手。")}</p></div></div>
  <div class="welcomeForm">
   <h2>${tr("你的录像放在哪儿？")}</h2>
   <p class="note">${data.detected?tr("找到了游戏默认的录像目录，确认一下就能开始。"):tr("选一个放着 .StormReplay 的文件夹，子文件夹也会一起读。")}</p>
   <div class="tools"><input id="initialPath" aria-label="${tr("录像文件夹")}" placeholder="${tr("粘贴文件夹路径")}"><button id="browseFirst">${tr("选择文件夹…")}</button></div>
   <p class="note">${tr("录像和标签都留在这台电脑上。以后想换目录，去「录像管理」就行。")}</p>
   <label class="releaseChoice"><input type="checkbox" id="firstAuto" disabled>${tr("自动从 GitHub 更新小本本（可选）")}</label>
   <div id="initStatus" role="status"></div><progress id="initProgress" hidden></progress>
   <button id="begin" class="primary">${tr("开始导入")}</button>
   <div class="welcomeMerge">
    <div><b>${tr("用过旧版小本本？")}</b><span>${tr("直接带回战绩、标签和设置，无需先扫录像。")}</span></div>
    <button id="mergeFirst">${tr("合并旧版数据")}</button>
   </div>
  </div></article>`
 const path=$('initialPath'),browse=$('browseFirst'),begin=$('begin'),info=$('initStatus'),bar=$('initProgress')
 path.value=restore?.path??(data.detected?data.root:'')
 $('firstAuto').onchange=e=>setSoftware(e.target.checked?'enable':'disable')
 paintSoftware()
 const merge=$('mergeFirst')
 merge.onclick=openMerge
 function busy(on){language.disabled=on||!tr.language;path.disabled=browse.disabled=begin.disabled=merge.disabled=on}
 browse.onclick=async()=>{
  busy(true)
  try{
   const value=await req('folder/pick',{})
   if(value?.error)info.textContent=value.error
   else if(value){path.value=value;info.textContent=''}
  }catch{info.textContent=tr("也可以直接粘贴文件夹路径。")}
  finally{busy(false)}
 }
 begin.onclick=async()=>{
  if(!path.value.trim()){info.textContent=tr("先选一个文件夹。");path.focus();return}
  busy(true);bar.hidden=false;bar.removeAttribute('value');info.textContent=tr("正在找录像…")
  try{
   const r=await req('folder',path.value.trim())
   if(r.error){info.textContent=r.error;return}
   let s
   while((s=await req('status')).busy){
    if(s.total){
     bar.max=s.total;bar.value=s.done
     info.textContent=(tr("正在导入")+"　")+F(s.done)+' / '+F(s.total)
    }
    await new Promise(resolve=>setTimeout(resolve,450))
   }
   if(s.error){info.textContent=s.error;return}
   await loadLibrary()
   if(!lib.games.length){render(3);toast(s.total?tr("这些录像没能读出来，看看下方记录。"):tr("这里还没有录像。打完一局会自动导入，也可以换个文件夹。"))}
   else toast(tr.en?("Imported "+games(lib.games.length)+". You’re ready to go!"):(tr("已导入")+" ")+F(lib.games.length)+(" "+tr("局，开始看看吧！")))
  }catch{info.textContent=tr("导入中断了，确认小本本的运行窗口还开着，再试一次。")}
  finally{bar.hidden=true;busy(false)}
 }
 path.onkeydown=e=>{if(e.key==='Enter')begin.click()}
}
async function loadLibrary(background=false){
 const data=await req('library')
 const m=data.migration
 if(m){
  $('migrationLocation').hidden=false
  $('installFolder').value=m.directory
  $('databaseName').textContent=m.atRoot?'notebook.sqlite':'data\\notebook.sqlite'
  $('copyData').textContent=m.atRoot
    ?tr("复制旧版启动脚本旁的 notebook.sqlite 和同目录中可能存在的 notebook.sqlite-wal、notebook.sqlite-shm，放到新版启动脚本旁。")
    :tr("复制旧版整个 data 文件夹，放到新版启动脚本旁。复制后应为 data\\notebook.sqlite。")
 }
 if(data.configured===false){firstRun(data);return}
 document.body.classList.remove('starting')
 if(background&&($('drawer').open||document.activeElement?.matches('input,select')))return
 const fields=['query','order','rel','min','gamequery','outcome'].filter(k=>$(k)).map(k=>[k,$(k).value])
 index(data)
 const multi=[...families].filter(([k,ids])=>ids.size>1).map(([k,ids])=>[k,name([...ids][0])+(" "+tr("· 跨区合并（"))+ids.size+(tr.en?") · ":" "+tr("个）·")+" ")+k])
 options('account',[['',tr("合并目录账号（")+owners.size+(tr.en?")":" "+tr("个）"))],...multi,...[...owners].sort((a,b)=>b[1]-a[1]).map(([id,n])=>[id,name(id)+' · '+id+' · '+games(n)])])
 for(let [key,label] of [['mode',tr("全部模式")],['year',tr("全部时间")],['map',tr("全部地图")]]){
  let keys=[...new Set(all.map(g=>key==='year'?g.date.slice(0,4):g[key]))]
  const extra=key==='year'?recentPeriods:key==='mode'?[['pvp',tr("仅真人对战")]]:[]
  options(key,[['',label],...extra,...keys.map(v=>[v,v])])
  const originals=new Map(all.map(g=>[g[key],g[key+'Key']]))
  for(const item of $(key).options){
   const raw=originals.get(item.value)??item.value
   item.dataset.original=raw
   if(!background&&restore?.[key]===raw)item.selected=true
  }
 }
 restore=null
 if(owners.has(localStorage.account)||multi.some(x=>x[0]===localStorage.account))$('account').value=localStorage.account
 rebuild()
 if(background&&fields.length){
  for(let [k,v] of fields)if($(k))$(k).value=v
  if(tab===1)fillRoster()
  if(tab===2)$('outcome').onchange()
 }
}
function perspective(g,account){
 const ps=g.players.filter(p=>p[0]&&(account?p[0]===account||families.get(account)?.has(p[0]):g.owners.includes(p[0])))
 return ps.length===1?ps[0]:null
}
// Replay timestamps use Beijing time; use UTC methods on a shifted clock for calendar arithmetic.
function recentBounds(period,now=Date.now()){
 if(!recentPeriods.some(([key])=>key===period))return null
 const end=new Date(now+8*3600000), start=new Date(end)
 const amount=parseInt(period,10)
 if(period.endsWith('d')) start.setUTCDate(start.getUTCDate()-amount)
 else{
  const day=start.getUTCDate()
  start.setUTCDate(1)
  start.setUTCMonth(start.getUTCMonth()-amount)
  const lastDay=new Date(Date.UTC(start.getUTCFullYear(),start.getUTCMonth()+1,0)).getUTCDate()
  start.setUTCDate(Math.min(day,lastDay))
 }
 const stamp=d=>d.toISOString().slice(0,19).replace('T',' ')
 return [stamp(start),stamp(end)]
}
function collect(account,mode,year,map){
 players=new Map();scope=[];mine=[]
 const bounds=recentBounds(year)
 for(const g of all){
  g.me=perspective(g,account)
  if(bounds?(g.date<bounds[0]||g.date>bounds[1]):(year&&!g.date.startsWith(year)))continue
  if((account&&!g.me&&!g.owners.some(x=>x===account||families.get(account)?.has(x)))||(mode&&(mode==='pvp'?g.players.some(p=>!p[0])||new Set(g.players.map(p=>p[3])).size!==2:g.mode!==mode))||(map&&map!==g.map))continue
  scope.push(g)
  if(g.me)mine.push([g,g.me])
  for(const p of g.players){
   const id=p[0];if(!id)continue
   if(!players.has(id))players.set(id,{id,s:stat(),ally:stat(),enemy:stat(),self:0,rows:[],heroes:new Map(),party:0})
   let a=players.get(id)
   a.rows.push([g,p]);add(a.s,g,p);add(bucket(a.heroes,p[2]),g,p)
   if(p[5]>0&&g.players.some(x=>x!==p&&x[5]===p[5]&&x[0]&&x[3]===p[3]))a.party++
   if(!g.me)continue
   if(g.me===p)a.self++
   else add(p[3]===g.me[3]?a.ally:a.enemy,g,p)
  }
 }
}
function rebuild(){
 localStorage.account=$('account').value
 collect(...['account','mode','year','map'].map(k=>$(k).value))
 render(tab)
}
function cards(rows){return '<div class="cards">'+rows.map(([k,v,h])=>'<div class="card">'+k+'<b>'+v+'</b><small>'+h+'</small></div>').join('')+'</div>'}
function table(head,rows){return rows.length?'<div class="scroll"><table><thead><tr>'+head.map(v=>'<th>'+v+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>':("<div class=\"empty\">"+tr("当前条件下没有记录")+"</div>")}
const redraw={}
function paged(id,rows,head,fn,size=30){
 function draw(){
  const last=Math.max(1,Math.ceil(rows.length/size)),n=pg[id]=Math.min(last,Math.max(1,pg[id]||1))
  $(id).innerHTML=table(head,rows.slice((n-1)*size,n*size).map(fn))+("<div class=\"page\"><span>"+tr("共")+" ")+quantity(rows.length,'条','record')+("</span><div><button data-page=\"")+id+'" data-step="-1" '+(n===1?'disabled':'')+(">"+tr("上一页")+"</button>　")+n+' / '+last+'　<button data-page="'+id+'" data-step="1" '+(n===last?'disabled':'')+(">"+tr("下一页")+"</button></div></div>")
 }
 redraw[id]=draw;draw()
}
function aggregate(rows,field){
 let m=new Map()
 for(let [g,p] of rows){
  if(field==='party'){
   if(p[5]>0)for(const q of g.players)if(q!==p&&q[0]&&q[3]===p[3]&&q[5]===p[5])add(bucket(m,q[0]),g,p)
  }else add(bucket(m,field==='hero'?p[2]:g.map),g,p)
 }
 return m
}
function board(id,rows,field,title,size=10){
 const m=aggregate(rows,field),party=field==='party'
 $(id).classList.toggle('heroBoard',field==='hero')
 $(id).innerHTML='<div class="head"><h2>'+title+("</h2><select aria-label=\""+tr("排序")+"\" id=\"")+id+'Sort">'+opt('n',tr("按场次"))+opt('w',tr("按胜率"))+opt('l',tr("按败场"))+'</select></div><div id="'+id+'List"></div>'
 let sel=$(id+'Sort');sel.value=sorts[id]||'n'
 function show(){
  let by=sorts[id]=sel.value
  let list=[...m].sort((a,b)=>(by==='w'?ratio(b[1])-ratio(a[1]):b[1][by]-a[1][by])||b[1].n-a[1].n||a[0].localeCompare(b[0]))
  paged(id+'List',list,[party?tr("组队玩家"):field==='hero'?tr("英雄"):tr("地图"),party?tr("组队次数"):tr("场次"),tr("占比"),tr("胜 / 负"),tr("胜率")],([key,s])=>[
   party?link(key)+'<br><small>'+E(key)+'</small>':field==='hero'?heroIcon(key,'leaderboard'):E(key||tr("未知")),F(s.n),pct(s.n,rows.length)+'<span class="track"><i style="width:'+pct(s.n,rows.length)+'"></i></span>',s.w+' / '+s.l,winrate(s)],size)
 }
 sel.onchange=()=>{pg[id+'List']=1;show()};show()
}
function overview(){
 const s=stat();for(const [g,p] of mine)add(s,g,p)
 const recent=mine.filter(([g])=>g.valid).slice(0,20).reverse(),met=[...players.values()].filter(a=>a.ally.n+a.enemy.n)
 $('main').innerHTML=cards([[tr("我的胜率"),rate(s),wl(s)],[tr("参战局数"),F(s.n),F(s.n-total(s))+(" "+tr("局无明确胜负"))],[tr("遇到的玩家"),F(met.length),tr("按游戏账号去重")],[tr("使用过的英雄"),aggregate(mine,'hero').size,tr("按实际出场统计")]])+
 ("<article class=\"row recent\"><b>"+tr("最近")+" ")+games(recent.length)+("</b><div class=\"days\"><small>"+tr("较早")+"　"+"</small>")+recent.map(([g,p])=>'<i title="'+E(g.date+' '+p[2])+'" class="'+(p[4]===1?'':'lost')+'"></i>').join('')+("<small>"+"　"+tr("最近")+"</small></div><span><b class=\"win\">"+tr("● 胜")+"</b>　<b class=\"loss\">"+tr("● 负")+"</b></span></article>")+
 ("<div class=\"note\">"+tr("场次和占比包含无明确胜负的出场，胜率只统计已结算对局。全部模式包含人机，可在上方切换。")+"</div><div class=\"grid\"><article id=\"hero\"></article><article id=\"maps\"></article></div><article id=\"partners\"></article>")
 board('hero',mine,'hero',tr("我的英雄"));board('maps',mine,'map',tr("我的地图"));board('partners',mine,'party',tr("我的组队搭档"))
}
function render(n){
 tab=n;pg={};$('title').textContent=pages[n]
 $('nav').innerHTML=[0,5,1,2,3,4,6,UPDATE_TAB].map(i=>`<button data-nav="${i}"${i===tab?' class="on" aria-current="page"':''}><b aria-hidden="true">${icons[i]}</b>${pages[i]}</button>`).join('')
 $('filters').style.display=[3,4,6,UPDATE_TAB].includes(n)?'none':'flex'
 $('scan').hidden=n===UPDATE_TAB
 $('versionHistory').hidden=n!==UPDATE_TAB
 ;[overview,roster,historyView,report,liveView,teamView,situationView,updatesView][n]()
 paintSoftware()
}
const recapSection=`<article class="pad recapSettings">
 <section>
  <h2>${tr("终局回顾")}</h2>
  <fieldset id="recapFields" disabled>
   <div class="recapDuration">
    <label for="recapSeconds">${tr("保留时间")}</label>
    <input id="recapSeconds" type="number" min="0" step="1" required inputmode="numeric">
    <span>${tr("秒")}</span><small>${tr("填 0 跳过回顾")}</small>
   </div>
   <div class="recapLegend">${tr("展示数据")}</div>
   <div id="recapOptions"></div>
   <small id="recapHint"></small>
   <div class="recapActions">
    <button id="saveRecap" class="primary">${tr("保存设置")}</button>
    <button id="resetRecap">${tr("恢复默认")}</button>
    <small id="recapNotice" role="status">${tr("正在读取设置…")}</small>
   </div>
  </fieldset>
 </section>
 <section class="recapDemo">
  <div class="row"><b>${tr("测试预览")}</b><small id="recapState"></small></div>
  <div class="recapCanvas"><iframe id="recapPlayer" title="${tr("局势直播测试预览")}" src="about:blank"></iframe></div>
  <small class="previewTip">${tr("点击预览或测试，会同步到 OBS 和直播姬。")}</small>
  <div class="recapActions">
   <button id="testRecap" disabled>${tr("预览终局")}</button><button id="testFull" disabled>${tr("测试全程")}</button><button id="stopRecap" disabled>${tr("清屏")}</button>
  </div>
 </section>
</article>`
window.addEventListener('message',event=>{
 const player=$('recapPlayer')
 if(!player||event.origin!==location.origin||event.source!==player.contentWindow||event.data?.type!=='recap-status')return
 $('recapState').textContent=event.data.phase
})
async function recapEditor(){
 const fields=$('recapFields'),notice=$('recapNotice'),player=$('recapPlayer')
 const seconds=$('recapSeconds'),options=$('recapOptions'),save=$('saveRecap')
 const test=$('testRecap'),full=$('testFull'),stop=$('stopRecap'),hint=$('recapHint')
 let ready=false,stored,defaults,maximum
 function read(){
  const metrics=Array.from(options.querySelectorAll('input:checked'),el=>el.value)
  if(!metrics.length||!seconds.validity.valid)return null
  return {seconds:seconds.valueAsNumber,metrics}
 }
 function set(value){
  seconds.value=value.seconds
  for(const cb of options.querySelectorAll('input'))cb.checked=value.metrics.includes(cb.value)
 }
 function play(action){
  const settings=read()
  if(!ready||!player.isConnected||(!settings&&action!=='stop'))return
  player.contentWindow.postMessage({type:'recap-test',settings,action},location.origin)
 }
 async function broadcast(action){
  const settings=read()
  if(!ready||(!settings&&action!=='stop'))return
  test.disabled=full.disabled=stop.disabled=true
  try{
   const command=action==='stop'?{action}:{action,settings}
   const result=await req('situation/preview',command)
   if(!fields.isConnected)return
   if(result.error){toast(result.error);return}
   if(action==='stop')play('stop')
   $('recapState').textContent=action==='stop'?tr("已清除测试"):tr("正在同步直播源…")
  }catch{toast(tr("测试指令发送失败，请检查小本本是否在运行"))}
  finally{
   const draft=read()
   test.disabled=!draft||!draft.seconds
   full.disabled=!draft
   stop.disabled=false
  }
 }
 function refresh(){
  const draft=read(),changed=JSON.stringify(draft)!==JSON.stringify(stored)
  const pages=draft?Math.ceil(draft.metrics.length/3):0
  save.disabled=!draft||!changed
  test.disabled=!ready||!draft||!draft.seconds
  full.disabled=!ready||!draft
  stop.disabled=!ready
  notice.classList.toggle('invalid',!draft)
  if(!draft){
   notice.textContent=seconds.validity.valid?tr("至少选一项"):(tr("请输入 0 到")+" ")+maximum+(" "+tr("的整数"))
   hint.textContent=''
   play('stop')
   return
  }
  hint.textContent=!draft.seconds?tr("终局后直接清屏。"):$('situationStyle').value==='minimal'?
    tr("极简样式在保留时间内逐项轮播终局分数。"):pages>1?
    (tr("共")+" ")+pages+(" "+tr("页，依次播放，总计")+" ")+draft.seconds+(" "+tr("秒。")):tr("最多同屏显示 3 项，多选时自动分页。")
  notice.textContent=changed?tr("尚未保存"):''
  play('still')
 }
 try{
  const data=await req('situation/recap')
  if(!fields.isConnected)return
  stored=data.settings;defaults=data.defaults;seconds.max=maximum=data.maxSeconds
  const labels=Object.entries(data.labels).map(([k,v])=>[k,tr(v)])
  const group=(list)=>'<div>'+list.map(([key,title])=>'<label><input type="checkbox" value="'+E(key)+'">'+E(title)+'</label>').join('')+'</div>'
  options.innerHTML=group(labels.slice(0,3))+group(labels.slice(3))
  set(stored);fields.disabled=false
  $('situationStyle').addEventListener('stylechange',refresh)
  options.onchange=seconds.oninput=refresh
  $('resetRecap').onclick=()=>{set(defaults);refresh()}
  test.onclick=()=>broadcast('end')
  full.onclick=()=>broadcast('full')
  stop.onclick=()=>broadcast('stop')
  player.onload=()=>{
   if(!player.isConnected)return
   ready=true;refresh()
  }
  player.src='/situation/preview'
  refresh()
  save.onclick=async()=>{
   const draft=read()
   if(!draft)return
   fields.disabled=true;notice.textContent=tr("正在保存…")
   try{
    stored=await req('situation/recap',draft)
    if(!fields.isConnected)return
    set(stored);save.disabled=true;notice.textContent=tr("已保存，下次终局生效")
   }catch{notice.textContent=tr("保存失败，请重试")}
   finally{fields.disabled=false}
  }
 }catch{
  notice.textContent=tr("设置读取失败，请重新打开局势直播")
 }
}
function situationView(){
 const entries=[['overlay',tr("OBS / 哔哩哔哩直播姬"),tr("浏览器源　·　352 × 240"),tr("打开直播画面")],['analysis',tr("局势实时监控"),tr("实时走势、机会结算、事件记录和全部时点"),tr("打开完整分析")]]
 $('main').innerHTML=`<article class="pad broadcastHead">
  <div><h2>${tr("局势直播")}</h2><span id="situationStatus" role="status">${tr("读取状态中…")}</span></div>
  <div class="broadcastControls">
   <label class="styleLabel">${tr("直播样式")}
    <select id="situationStyle" disabled>
     ${opt('classic',tr("经典样式"))}${opt('minimal',tr("极简样式"))}
    </select>
   </label>
   <label class="switchLabel"><span id="switchText">${tr("开启直播")}</span><input type="checkbox" role="switch" aria-label="${tr("开启局势直播")}" id="situationToggle" disabled></label>
  </div></article>`+
  '<div class="sourcePair">'+entries.map(([page,title,hint,action])=>`<article class="pad broadcastCard">
   <h2>${title}</h2><small id="hint-${page}">${hint}</small>
   <div class="tools"><input readonly id="source-${page}" aria-label="${title+tr("地址")}" value="${E(location.origin+'/situation/'+page)}">
    <button data-copy="${page}">${tr("复制地址")}</button><a target="_blank" rel="noopener" href="/situation/${page}">${action} ↗</a></div>
   </article>`).join('')+
  '</div>'+hudSection+briefSection+recapSection
 mountHud()
 mountBrief()
 recapEditor()
 for(const btn of document.querySelectorAll('[data-copy]'))btn.onclick=async()=>{
  const field=$('source-'+btn.dataset.copy)
  try{await navigator.clipboard.writeText(field.value);toast(tr("已复制地址"))}
  catch{field.select();toast((tr("按 Ctrl + C 复制地址")))}
 }
 const toggle=$('situationToggle'),style=$('situationStyle')
 let serial=0,savedStyle='',savingStyle=false,styleRevision=0
 function paintStyle(value){
  const minimal=value==='minimal'
  style.value=minimal?'minimal':'classic'
  if(savedStyle===style.value)return
  savedStyle=style.value
  $('hint-overlay').textContent=minimal?tr("浏览器源　·　352 × 40　·　常显综合局势，变化时插播发挥与威胁"):entries[0][2]
  $('recapPlayer').classList.toggle('minimal',minimal)
  style.dispatchEvent(new Event('stylechange'))
 }
 style.onchange=async()=>{
  savingStyle=style.disabled=true
  try{
   const result=await req('situation/style',style.value)
   if(!style.isConnected)return
   paintStyle(result.style)
  }catch{
   style.value=savedStyle
   if(style.isConnected)toast(tr("保存失败，请重试"))
  }finally{
   styleRevision++
   savingStyle=style.disabled=false
  }
 }
 async function update(value){
  const n=++serial,revision=styleRevision
  if(value!==undefined)toggle.disabled=true
  try{
   const state=await req(value===undefined?'situation/state':'situation',value)
   if(n!==serial||!toggle.isConnected)return
   if(!savingStyle&&revision===styleRevision){
    paintStyle(state.style)
    style.disabled=false
   }
   toggle.checked=state.enabled
   $('switchText').textContent=state.enabled?tr("已开启"):tr("已关闭")
   $('situationStatus').textContent=state.preview?tr("测试中 · 已同步到直播源"):state.state==='live'?tr(state.map)+'　·　'+[Math.floor(state.sec/60),state.sec%60].map(x=>String(x).padStart(2,'0')).join(':')+("　"+tr("·　正在更新")):tr.status(state.label)
  }catch{
   if(n===serial&&toggle.isConnected){
    if(value!==undefined)toggle.checked=!value
    $('situationStatus').textContent=tr("连接失败，请检查小本本是否在运行")
   }
  }finally{if(n===serial)toggle.disabled=false}
 }
 toggle.onchange=()=>update(toggle.checked)
 async function refresh(){
  if(!toggle.isConnected)return
  if(!toggle.disabled||!serial)await update()
  if(toggle.isConnected)setTimeout(refresh,2000)
 }
 refresh()
}
const briefSection=`<article class="pad briefCard">
  <div class="row">
   <h2>${tr("局中简报")}</h2>
   <label class="releaseChoice"><input id="briefEnabled" type="checkbox" disabled>${tr("启用快捷键")}</label>
  </div>
  <p>${tr("在游戏画面上方查看局势、双方等级、存活人数和终局威胁。再按一次刷新并重新计时。")}</p>
  <div class="tools">
   <span class="briefShortcut">${tr("快捷键")} <kbd>Ctrl + F8</kbd></span>
   <label>${tr("显示时长")}<select id="briefSeconds" disabled><option>${tr("读取中…")}</option></select></label>
   <button class="primary" id="briefDemo" disabled>${tr("预览简报")}</button>
   <button id="briefRetry" hidden>${tr("重试注册")}</button>
   <span id="briefStatus" role="status">${tr("正在检查快捷键…")}</span>
  </div>
  <small>${tr("直播关闭时也能使用。简报预览只在本机显示，分数随游戏分批更新。独占全屏看不到时可改用无边框窗口。")}</small>
 </article>`
function mountBrief(){
 const enabled=$('briefEnabled'),seconds=$('briefSeconds'),status=$('briefStatus')
 const demo=$('briefDemo'),retry=$('briefRetry')
 let timer,serial=0,last,disconnected=false
 const value=()=>({enabled:enabled.checked,key:8,seconds:+seconds.value})
 function paint(result){
  const {config:c,state}=result
  if(!last){
   seconds.innerHTML=result.durations.map(n=>opt(n,n+(" "+tr("秒")))).join('')
  }
  enabled.checked=c.enabled
  seconds.value=c.seconds
  last=result
  disconnected=false
  enabled.disabled=false
  seconds.disabled=!c.enabled
  demo.disabled=state!=='ready'
  retry.hidden=!['failed','conflict'].includes(state)
  retry.textContent=tr("重试注册")
  retry.disabled=false
  status.classList.toggle('problem',!retry.hidden)
  const hotkey='Ctrl + F8'
  status.textContent=({
   off:tr("快捷键已关闭。"),
   starting:(tr("正在注册")+" ")+hotkey+'…',
   ready:hotkey+(" "+tr("已就绪　·　显示")+" ")+c.seconds+(" "+tr("秒后自动收起")),
   conflict:hotkey+(" "+tr("注册失败。请解除其他程序对该快捷键的占用后重试。")),
   failed:tr("简报浮窗未启动，请确认新版已完整解压，再点重试。")
  })[state]||tr("正在检查…")
 }
 async function syncBrief(body){
  clearTimeout(timer)
  const id=++serial
  if(body!==undefined)enabled.disabled=seconds.disabled=demo.disabled=retry.disabled=true
  try{
   const r=await req('brief',body)
   if(id!==serial||!status.isConnected)return
   if(r.error){toast(r.error);if(last)paint(last);return}
   paint(r)
  }catch(err){
   if(id!==serial||!status.isConnected)return
   if(last)paint(last)
   else seconds.options[0].textContent=tr("未连接")
   disconnected=true
   enabled.disabled=seconds.disabled=demo.disabled=true
   retry.hidden=retry.disabled=false
   retry.textContent=tr("重新连接")
   status.classList.add('problem')
   status.textContent=err.status===404
    ?tr("当前后台不支持局中简报。请关闭所有小本本运行窗口，启动新版后重新连接。")
    :tr("无法连接小本本。请确认运行窗口已打开，再点「重新连接」。")
  }finally{
   if(id===serial&&status.isConnected)timer=setTimeout(()=>{if(status.isConnected)syncBrief()},!disconnected&&last?.state==='starting'?400:3500)
  }
 }
 enabled.onchange=seconds.onchange=()=>syncBrief(value())
 retry.onclick=()=>syncBrief(disconnected?undefined:value())
 demo.onclick=()=>syncBrief('preview')
 syncBrief()
}
const hudSection=`<article class="pad briefCard hudCard">
 <div class="row"><h2>${tr("游戏内浮窗")}</h2><label class="releaseChoice"><input id="hudOn" type="checkbox" disabled>${tr("对局中自动显示")}</label></div>
 <div class="tools">
  <span class="briefShortcut">${tr("快捷键")} <kbd>Ctrl + F7</kbd></span>
  <span class="muted">${tr("本局显示或隐藏，终局自动收起。下一局沿用自动显示设置。")}</span>
  <span id="hudKeyStatus" role="status"></span>
 </div>
 <div class="tools">
 <label>${tr("宽度")} <output style="display:inline-block;width:64px;font-variant-numeric:tabular-nums" id="hudW"></output><input type="range" id="hudWidth" style="width:min(260px,58vw);height:28px;padding:0;cursor:pointer;accent-color:#5849ce;touch-action:pan-y" min="220" max="704" disabled></label>
 <label>${tr("不透明度")} <output style="display:inline-block;width:64px;font-variant-numeric:tabular-nums" id="hudA"></output><input type="range" id="hudAlpha" style="width:min(260px,58vw);height:28px;padding:0;cursor:pointer;accent-color:#5849ce;touch-action:pan-y" min="10" max="100" disabled></label>
 <button class="primary" id="hudEdit" disabled>${tr("预览并拖动")}</button>
 <button id="hudReset" disabled>${tr("重置位置和外观")}</button></div>
 <div style="display:flex;align-items:center;gap:18px;margin:14px 0;flex-wrap:wrap">
 <div id="hudScreen" aria-label="${tr("桌面位置预览")}" style="position:relative;width:min(320px,100%);background:linear-gradient(145deg,#243657,#101929);border-radius:6px;overflow:hidden">
 <div id="hudBox" style="position:absolute;background:#101927;box-shadow:inset 0 0 0 2px #76daff;border-radius:3px;display:grid;place-items:center">
 <div style="width:75%;height:34%;border-top:2px solid #54c7ff;border-bottom:2px solid #ff727b"></div></div></div>
 <div><b>${tr("桌面位置预览")}</b><p id="hudCoords" style="font-variant-numeric:tabular-nums"></p><span class="muted" id="hudInfo"></span></div></div>
 <small>${tr("拖动桌面浮窗，松手自动保存位置。右键或等待 2 分钟锁定。锁定后鼠标穿透。建议使用无边框窗口模式。")}</small></article>`
function mountHud(){
 const [on,w,a,edit,reset,info]=['On','Width','Alpha','Edit','Reset','Info'].map(k=>$('hud'+k))
 let editing=false, queue=Promise.resolve(), timer, revision=0
 function labels(){
  $('hudW').textContent=w.value+' px'
  $('hudA').textContent=a.value+'%'
 }
 let current, raf=0
 function render(c){
   const [left,top,sw,sh]=c.desktop||[0,0,screen.width,screen.height]
   const height=Math.round(c.width*240/352)
   $('hudScreen').style.aspectRatio=sw+'/'+sh
   Object.assign($('hudBox').style,{left:100*(c.x-left)/sw+'%',top:100*(c.y-top)/sh+'%',
    opacity:c.opacity/100,width:100*c.width/sw+'%',height:100*height/sh+'%'})
   $('hudCoords').textContent='X '+c.x+'　 Y '+c.y+'　 ·　 '+c.width+' × '+height+' px'
 }
 function sync(body){
  const id=++revision
  queue=queue.then(()=>{
   if(body?.preview && id!==revision)return
   return req('hud',body)
  }).then(c=>{
   if(body?.preview)return
   if(!info.isConnected||id!==revision)return
   if(c.error)throw Error(c.error)
   for(const el of [on,w,a,edit,reset])el.disabled=false
   on.checked=c.enabled
   w.value=c.width
   a.value=c.opacity
   labels()
   current=c
   render(c)
   editing=c.edit
   edit.textContent=editing?tr('完成调整'):tr('预览并拖动')
   $('hudKeyStatus').textContent=c.hotkeyConflict?tr("Ctrl + F7 已被占用，请检查其他程序的快捷键。"):''
   info.textContent=c.saveFailed?tr('浮窗设置读写失败，请刷新重试')
    :c.nativeFailed?tr("游戏内浮窗未连接，正在重试…")
    :editing?tr('可拖动 · 无实时数据时显示示例')
    :c.matchOverride===true?tr("本局已临时开启"):c.matchOverride===false?tr("本局已临时隐藏")
    :on.checked?tr('已锁定 · 收到本局数据后显示'):tr('已关闭')
   clearTimeout(timer)
   timer=setTimeout(function refresh(){
    if(!info.isConnected||id!==revision)return
    if(document.hidden)timer=setTimeout(refresh,2000)
    else sync()
   },editing?350:2000)
  }).catch(()=>{info.textContent=tr('浮窗设置读写失败，请刷新重试')})
 }
 on.onchange=()=>sync({enabled:on.checked})
 edit.onclick=()=>sync({edit:!editing})
 reset.onclick=()=>sync({x:24,y:120,width:352,opacity:90,edit:true})
 const values=()=>({width:+w.value,opacity:+a.value})
 w.oninput=a.oninput=()=>{
  ++revision
  clearTimeout(timer)
  labels()
  render({...current,...values()})
  if(!raf)raf=requestAnimationFrame(()=>{
   raf=0
   sync({...values(),preview:true})
  })
 }
 w.onchange=a.onchange=()=>{
  cancelAnimationFrame(raf)
  raf=0
  sync(values())
 }
 sync()
}

async function liveView(){
 $('main').innerHTML=("<article class=\"pad\"><h2 id=\"liveStatus\">"+tr("正在检查…")+"</h2></article><article class=\"pad\"><div class=\"tools\"><label>"+tr("加载时自动弹出")+"<select id=\"enabled\">")+opt('yes',tr("开启"))+opt('no',tr("关闭"))+("</select></label><label>"+tr("历史范围")+"<select id=\"range\">")+opt('all',tr("合并目录账号"))+opt('current',tr("仅本局账号"))+("</select></label><label>"+tr("自动隐藏")+"<select id=\"seconds\">")+[20,30,45,90,0].map(n=>opt(n,n?n+(" "+tr("秒")):tr("手动隐藏"))).join('')+("</select></label><label>"+tr("本人识别")+"<select style=\"max-width:290px\" id=\"who\">")+opt('',tr("自动识别"))+[...owners.keys()].map(id=>opt(id,name(id)+' · '+id)).join('')+("</select></label></div><div class=\"tools\"><button class=\"primary\" id=\"demo\">"+tr("预览上一局")+"</button><button id=\"showLive\">"+tr("重新显示")+"</button><button id=\"endLive\">"+tr("清除画面")+"</button></div><p class=\"muted\">"+tr("拖动标题移动浮窗　·　Alt + Shift + H 显示或隐藏")+"</p></article><article id=\"livePanel\"></article>")
 const target=$('liveStatus')
 $('main').insertAdjacentHTML('afterbegin',("<article class=\"pad\"><div class=\"row\"><h2>"+tr("OBS / 哔哩哔哩直播姬")+"</h2><small>"+tr("1280 × 540　·　阵容实色背景")+"</small></div><div class=\"tools\"><input id=\"obsAddress\" aria-label=\""+tr("直播浏览器源地址")+"\" readonly><button id=\"copyObs\">"+tr("复制地址")+"</button><a href=\"/obs\" target=\"_blank\" rel=\"noopener\">"+tr("打开直播画面")+"</a></div><small>"+tr("预览会同步到直播源，清除画面后自动隐藏。")+"</small></article>"))
 const obsAddress=$('obsAddress')
 obsAddress.value=location.origin+'/obs'
 $('copyObs').onclick=async()=>{
  try{await navigator.clipboard.writeText(obsAddress.value);toast(tr("已复制直播浏览器源地址"))}
  catch{obsAddress.select();toast((tr("地址已选中，按 Ctrl + C 复制")))}
 }
 $('main').insertAdjacentHTML('afterbegin',("<article class=\"pad\"><div class=\"row\"><h2>"+tr("赛后标签")+"</h2><button class=\"primary\" id=\"recentEdit\">"+tr("编辑最近一局标签")+"</button></div><p><label><input type=\"checkbox\" id=\"postEnabled\" disabled>"+" "+tr("赛后自动打开标签编辑窗口")+"</label></p><p id=\"postStatus\" class=\"muted\"></p></article>"))
 $('recentEdit').onclick=()=>editPost('recent')
 $('postEnabled').onchange=async e=>{
  let el=e.target;el.disabled=true
  try{await req('postgame',el.checked)}catch{el.checked=!el.checked;toast(tr("设置保存失败"))}
  finally{el.disabled=false}
 }
 req('updates').then(x=>{
  if($('liveStatus')!==target)return
  $('postEnabled').checked=x.enabled
  $('postEnabled').disabled=false
  $('postStatus').textContent=tr.status(x.message)
 }).catch(()=>{if($('postStatus'))$('postStatus').textContent=tr("请退出旧版本并重新启动工具")})
 let old='',first=true
 async function update(){
  if($('liveStatus')!==target)return
  try{
   let x=await req('live')
   if($('liveStatus')!==target)return
   const c=x.config,p=x.panel
   target.textContent=(c.enabled?tr("● 自动识别已开启"):tr("○ 自动识别已关闭"))+'　'+tr.status(x.message)
   if(first){
    $('enabled').value=c.enabled?'yes':'no';$('range').value=c.scope;$('who').value=c.me;$('seconds').value=c.seconds
    first=false
   }
   let now=JSON.stringify(p)
   if(old!==now){
    old=now
    $('showLive').disabled=!p
    $('livePanel').innerHTML=!p?("<div class=\"empty\">"+tr("等待新对局，也可以用最近一局测试浮窗。")+"</div>"):'<div class="head"><h2>'+E(p.title)+'</h2><small>'+E(p.subtitle)+'</small></div>'+table([tr("阵营"),tr("战网昵称"),tr("标签"),tr("当前英雄"),tr("常用英雄"),tr("同队 · 我的胜率"),tr("对阵 · 我的胜率")],(p.me?[p.me,...p.rows]:p.rows).map(r=>[
     '<div style="display:flex;align-items:center;gap:6px"><b class="'+(r.side==='我'?'me':r.side==='队友'?'win':'loss')+'" style="min-width:2.7em">'+tr(r.side)+'</b>'+(r.party==null?'':'<span style="display:inline-block;width:16px;text-align:center;font-size:'+(r.party>0?16:12)+'px;line-height:1;color:'+(r.party>0?["#ff6ec7","#5fd4ff","#ffd93d","#7dff8a","#c08bff"][(r.party-1)%5]:'#97a6bf')+'" title="'+(r.party>0?tr("组")+' '+r.party:tr("散人"))+'">'+(r.party>0?'★':'⚪')+'</span>')+'</div>',E(r.name)+'<br><small>'+E(r.id)+'</small>','<div class="path" style="max-width:240px">'+E(r.tag)+'</div>',heroTarget(r.hero),heroFavs(r.favs,r.fav),E(r.ally),E(r.enemy)]))
   }
  }catch(e){target.textContent=tr("请关闭旧版运行窗口，重新启动小本本。")}
  setTimeout(update,1000)
 }
 const send=v=>req('live',v).catch(e=>toast(tr("操作失败，请检查本地工具是否运行")))
 for(let k of ['enabled','range','who','seconds'])$(k).onchange=()=>send({enabled:$('enabled').value==='yes',me:$('who').value,seconds:+$('seconds').value,scope:$('range').value})
 const previewMaps=new Set(all.filter(g=>g.valid&&g.players.length===10&&g.players.every(p=>p[0])&&g.players.filter(p=>p[3]===0).length===5).map(g=>g.mapKey))
 const chooseMap=document.createElement('select')
 chooseMap.setAttribute('aria-label',tr("预览地图"))
 chooseMap.innerHTML=opt('',tr("最近一局"))+[...previewMaps].sort((a,b)=>tr(a).localeCompare(tr(b),tr.language)).map(v=>opt(v,tr(v))).join('')
 const demo=$('demo')
 demo.before(chooseMap)
 demo.textContent=tr("预览阵容")
 demo.onclick=()=>send(chooseMap.value?'demo:'+chooseMap.value:'demo')
 $('showLive').onclick=()=>send('show')
 $('endLive').onclick=()=>send('end')
 update()
}
function debounce(fn){let id;return ()=>{clearTimeout(id);id=setTimeout(fn,175)}}
const match=(id,q)=>!q||[id,lib.tags[id]||'',...names.get(id).aliases].some(v=>v.toLowerCase().includes(q))
function roster(){
 $('main').innerHTML=("<div class=\"tools\"><input id=\"query\" placeholder=\""+tr("搜索战网昵称、曾用名、账号 ID 或标签")+"\"><select id=\"rel\">")+[tr("所有玩家"),tr("当过队友"),tr("当过对手"),tr("有标签"),tr("目录账号")].map((s,i)=>opt(i,s)).join('')+'</select><select id="order">'+[tr("相遇最多"),tr("同队最多"),tr("对阵最多"),tr("出场最多"),tr("最近遇到"),tr("玩家胜率最高")].map((s,i)=>opt(i,s)).join('')+'</select><select id="min">'+[1,3,5,10,20,50].map(n=>opt(n,tr.en?games(n)+" or more":n+(" "+tr("局以上")))).join('')+("</select></div><p class=\"note\">"+tr("点击昵称查看英雄、地图、组队搭档和标签。队友胜率双方相同，对阵时分别列出我的胜率和玩家胜率。")+"</p><article id=\"roster\"></article>")
 for(let k of ['rel','order','min','query'])$(k).oninput=debounce(()=>{if(tab===1){pg.roster=1;fillRoster()}})
 fillRoster()
}
function fillRoster(){
 let q=$('query').value.trim().toLowerCase(),r=+$('rel').value,o=+$('order').value,min=+$('min').value
 let rows=[...players.values()].filter(a=>[a.s.n,a.ally.n,a.enemy.n,lib.tags[a.id]?a.s.n:0,owners.has(a.id)?a.s.n:0][r]>=min&&match(a.id,q))
 const value=a=>[a.ally.n+a.enemy.n,a.ally.n,a.enemy.n,a.s.n,0,ratio(a.s)][o]
 rows.sort((a,b)=>value(b)-value(a)||(o===5?total(b.s)-total(a.s):0))
 paged('roster',rows,[tr("玩家 / 标签"),tr("最常用英雄"),tr("出场 / 玩家胜率"),tr("同队 / 胜率"),tr("对阵 / 我的胜率"),tr("对阵 / 玩家胜率")],a=>{
  let fav=[...a.heroes].sort((x,y)=>y[1].n-x[1].n),[h,s]=fav[0],ties=fav.filter(x=>x[1].n===s.n).length
  const pair=s=>s.n?games(s.n)+"　"+winrate(s):'—'
  return [link(a.id)+(owners.has(a.id)?(" <span class=\"pill\">"+tr("目录账号")+"</span>"):'')+'<br><small>'+E(a.id)+'</small><div class="tagline">'+tag(a.id)+'</div>',heroIcon(h,'leaderboard')+(ties>1?tr.en?' + '+(ties-1):(" "+tr("等")+" ")+ties+(" "+tr("位")):'')+'<br><small>'+games(s.n)+" · "+pct(s.n,a.s.n)+'</small>',pair(a.s),pair(a.ally),pair({n:a.enemy.n,w:a.enemy.l,l:a.enemy.w}),winrate(a.enemy)]
 })
}

const result=(g,p)=>!p?tr("未参战 / 视角不明"):!g.valid?tr("胜负未知"):p[4]===1?("<b class=\"win\">"+tr("胜")+"</b>"):("<b class=\"loss\">"+tr("负")+"</b>")
const relation=(g,p)=>!g.me?tr("无视角"):p===g.me?tr("本人"):p[3]===g.me[3]?tr("队友"):tr("对手")
function matches(id,rows,personal){
 paged(id,rows,[tr("录像时间 · 北京"),tr("地图"),tr("模式"),personal?tr("与我关系"):tr("我的账号"),tr("英雄"),personal?tr("玩家结果"):tr("我的结果"),tr("对局详情")],([g,p])=>[
 E(g.date.slice(0,16)),E(g.map),E(g.mode),personal?relation(g,p):E(p?.[1]||'—'),p?.[2]?heroIcon(p[2],'leaderboard'):'—',result(g,p),'<button class="link" data-game="'+g.id+("\">"+tr("查看 ›")+"</button>")],personal?10:30)
}
function historyView(){
 $('main').innerHTML=("<div class=\"tools\"><input id=\"gamequery\" placeholder=\""+tr("搜索日期、玩家、标签或英雄")+"\"><select id=\"outcome\">")+[tr("全部对局"),tr("我赢了"),tr("我输了"),tr("胜负未知"),tr("无本人视角")].map((x,i)=>opt(i,x)).join('')+'</select></div><article id="history"></article>'
 function update(){
  if(tab!==2)return
  let q=$('gamequery').value.toLowerCase().trim(),i=+$('outcome').value
  pg.history=1
  matches('history',scope.filter(g=>[true,g.valid&&g.me?.[4]===1,g.valid&&g.me?.[4]===2,!g.valid,!g.me][i]&&(!q||g.date.includes(q)||g.players.some(p=>(p[2]||'').toLowerCase().includes(q)||p[0]&&match(p[0],q)))).map(g=>[g,g.me]),false)
 }
 $('gamequery').oninput=debounce(update);$('outcome').onchange=update;update()
}

function matchesTeam(game,me,selected,rule){
 if(!selected.length)return false
 const teammates=game.players.filter(p=>p!==me&&p[0]&&p[3]===me[3])
 if(rule==='side')return selected.every(id=>teammates.some(p=>p[0]===id))
 if(!(me[5]>0))return false
 const party=teammates.filter(p=>p[5]===me[5])
 if(rule==='exact'&&(party.length!==selected.length||teammates.some(p=>p[5]==null)))return false
 return selected.every(id=>party.some(p=>p[0]===id))
}

function teamView(){
 const account=$('account').value,storageKey='teamQuery.'+account
 let saved={}
 try{saved=JSON.parse(localStorage.getItem(storageKey))||{}}catch{}
 const selected=Array.isArray(saved.ids)?[...new Set(saved.ids)].filter(id=>names.has(id)&&id!==account).slice(0,4):[]
 const counts=new Map()
 // Keep the picker usable even if the time or map filter returns no games.
 for(const g of all){
  const me=g.me
  if(!me)continue
  for(const p of g.players)if(p[0]&&p!==me&&p[3]===me[3])counts.set(p[0],1+(counts.get(p[0])||0))
 }
 const choices=[...names.keys()].filter(id=>id!==account).sort((a,b)=>(counts.get(b)||0)-(counts.get(a)||0))
 $('main').innerHTML=("<article class=\"pad\"><div class=\"head\"><h2>"+tr("选择队友")+"</h2><label>"+tr("匹配条件")+" "+"<select id=\"teamRule\">")+opt('party',tr("所选成员均与我组队"))+opt('exact',tr("队伍恰好由我和所选成员组成"))+opt('side',tr("所选成员均与我同队"))+("</select></label></div><div id=\"teamMembers\" class=\"tools teamMembers\"></div><div class=\"tools\"><input id=\"teamSearch\" aria-label=\""+tr("搜索队友")+"\" placeholder=\""+tr("输入昵称、战网账号 ID 或标签添加队友，最多 4 人")+"\"></div><div id=\"teamChoices\" class=\"teamChoices\"></div></article><div id=\"teamResult\"></div>")
 const rule=$('teamRule')
 if(['side','exact','party'].includes(saved.rule))rule.value=saved.rule
 function refreshChoices(){
  const term=$('teamSearch').value.trim().toLowerCase()
  const list=[]
  for(const id of choices){
   if(!term&&!counts.has(id))break
   if(!selected.includes(id)&&match(id,term))list.push(id)
   if(list.length===8)break
  }
  $('teamChoices').innerHTML=selected.length===4?("<small>"+tr("已选满 4 人")+"</small>"):list.length?list.map(id=>'<button data-add="'+E(id)+'"><b>＋ '+E(name(id))+'</b><small>'+E(id)+(" "+tr("· 同队")+" ")+F(counts.get(id)||0)+(" "+tr("局")+"</small></button>")).join(''):("<small>"+tr("没有匹配的玩家")+"</small>")
 }
 function showTeam(){
  localStorage.setItem(storageKey,JSON.stringify({ids:selected,rule:rule.value}))
  $('teamMembers').innerHTML=selected.length?selected.map(id=>'<button data-remove="'+E(id)+'" title="'+E(id)+'"> '+E(name(id))+' ×</button>').join(''):("<small>"+tr("可从常见队友中选择，或搜索录像库中的玩家。")+"</small>")
  refreshChoices()
  const dest=$('teamResult')
  if(!selected.length){dest.innerHTML='';return}
  const rows=mine.filter(([g,me])=>matchesTeam(g,me,selected,rule.value))
  const s=stat()
  for(const [g,p] of rows)add(s,g,p)
  const latest=rows[0]?.[0]
  dest.innerHTML=cards([[tr("组合胜率"),rate(s),wl(s)],[tr("共同出场"),F(s.n),F(s.n-total(s))+(" "+tr("局胜负未知"))],[tr("最近同场"),latest?latest.date.slice(5,10):'—',latest?E(latest.map):''],[tr("所选队友"),quantity(selected.length,'人','player'),E(rule.selectedOptions[0].text)]])+("<article><div class=\"head\"><h2>"+tr("组合对局记录")+"</h2></div><div id=\"teamHistory\"></div></article>")
  pg.teamHistory=1
  matches('teamHistory',rows,false)
 }
 $('teamSearch').oninput=refreshChoices
 $('teamChoices').onclick=e=>{
  const b=e.target.closest('[data-add]')
  if(!b||selected.includes(b.dataset.add)||selected.length===4)return
  selected.push(b.dataset.add)
  $('teamSearch').value=''
  showTeam()
 }
 $('teamMembers').onclick=e=>{
  const b=e.target.closest('[data-remove]')
  if(!b)return
  selected.splice(selected.indexOf(b.dataset.remove),1)
  showTeam()
 }
 rule.onchange=showTeam
 showTeam()
}

function report(){
 let issues=lib.errors.map(([p,e])=>[p,(tr("读取失败 ·")+" ")+tr.status(e)]),missing=0,unknown=0,valid=0,doubles=lib.total-all.length-lib.errors.length,mode=0,pending=0
 for(let g of all){
  const problems=[],me=perspective(g,'')
  if(!me){missing++;problems.push(tr("无法确定本人参战"))}
  if(!g.valid){pending++;problems.push(tr("胜负未知"))}
  if(g.valid&&me)valid++
  if(g.mode.startsWith(tr("其他"))){mode++;problems.push(tr("其他 / 未识别模式"))}
  if(g.players.some(x=>x[0]&&x[5]==null)){unknown++;problems.push(tr("组队字段不完整"))}
  if(g.sources.length>1)problems.push((tr("已合并")+" ")+g.sources.length+(" "+tr("份")))
  if(problems.length)issues.push([g.sources.map(x=>x[1]).join('\n'),problems.join(' · ')])
 }
 $('main').innerHTML=cards([[tr("已索引文件"),F(lib.total),lib.errors.length+(" "+tr("份读取失败"))],[tr("独立对局"),F(all.length),tr.en?"Duplicates or partials merged · "+doubles:(tr("合并")+" ")+doubles+(" "+tr("份重复或分段录像"))],[tr("可计我的胜率"),F(valid),tr("合并目录账号 · 全部模式")],[tr("真人账号"),F(names.size),Object.keys(lib.tags).length+(" "+tr("个已标注"))]])+
 ("<article class=\"pad\"><h2>"+tr("录像文件夹")+"</h2><p class=\"muted\" id=\"currentFolder\">"+tr("当前目录")+"　")+E(lib.root)+("</p><div class=\"tools\"><input id=\"folderPath\" aria-label=\""+tr("录像文件夹完整路径")+"\"><button id=\"chooseFolder\">"+tr("选择文件夹…")+"</button><button id=\"saveFolder\" class=\"primary\">"+tr("保存并扫描")+"</button></div><p id=\"folderStatus\" role=\"status\" class=\"muted\">"+tr("扫描和赛后自动导入会读取所选文件夹及其子目录。以前导入的对局和标签保留在本机录像库。")+"</p></article>")+
 ("<article class=\"pad\"><h2>"+tr("统计口径")+"</h2><p>"+tr("合并模式按每份录像所在目录识别本人。指定账号后，统计录像库里该账号参战的全部对局。以游戏账号 ID 区分玩家，昵称取最近一次记录，曾用名可搜索。")+"</p><p>"+tr("胜率 = 胜场 ÷（胜场 + 败场）。出场和偏好占比包含胜负未知的对局。无本人视角的对局只计入玩家自身统计。人机角色不建档。")+"</p><p>"+tr("同局同队且组队标记一致才算组队，多人队分别给每位搭档计一次。偏好按出场频次衡量，乱斗等模式受到可选英雄限制。所有数据仅来自本地录像。")+"</p><p class=\"muted\">"+tr("胜负未知")+" ")+pending+(" "+tr("局 · 本人视角不明")+" ")+missing+(" "+tr("局 · 组队字段不完整")+" ")+unknown+(" "+tr("局 · 其他或未识别模式")+" ")+mode+((tr.en?"":" ")+tr("局。分类可能重叠。")+"</p></article><article><div class=\"head\"><h2>"+tr("合并与异常记录")+"</h2></div><div id=\"issues\"></div></article>")
 paged('issues',issues,[tr("录像路径"),tr("处理说明")],([p,e])=>['<div class="path">'+E(p).replaceAll('\n','<br>')+'</div>','<div class="path">'+E(e)+'</div>'],15)
 const path=$('folderPath'),pick=$('chooseFolder'),save=$('saveFolder'),message=$('folderStatus')
 path.value=lib.root
 pick.onclick=async()=>{
  pick.disabled=save.disabled=true
  try{
   const selected=await req('folder/pick',{})
   if(selected?.error)message.textContent=selected.error
   else if(selected){path.value=selected;message.textContent=tr("点击「保存并扫描」应用此目录。")}
  }catch{message.textContent=tr("无法打开选择窗口，可直接输入路径。")}
  finally{pick.disabled=save.disabled=false}
 }
 save.onclick=async()=>{
  pick.disabled=save.disabled=true
  try{
   const result=await req('folder',path.value)
   if(result.error){message.textContent=result.error;return}
   lib.root=result.folder
   if($('currentFolder'))$('currentFolder').textContent=(tr("当前目录")+"　")+result.folder
   message.textContent=tr("目录已保存，正在扫描。")
   await sync(false)
   const state=await req('status')
   if(message.isConnected&&!state.busy)message.textContent=state.error||((tr("扫描完成，共找到")+" ")+quantity(state.total,"份录像","replay")+(tr.en?".":"。"))
  }catch{message.textContent=tr("目录设置失败，请检查本地工具是否运行。")}
  finally{pick.disabled=save.disabled=false}
 }
}
function safeLeave(){return !$('edit')||$('edit').value===(lib.tags[focusId]||'')||confirm(tr("标签尚未保存，放弃修改吗？"))}
function openDetail(type,key,back=false){
 if(!safeLeave())return
 const dlg=$('drawer')
 if(!dlg.open){stack=[];dlg.showModal()}
 if(back){stack.pop();[type,key]=stack.at(-1)}
 else stack.push([type,key])
 dlg.classList.toggle('gameDrawer',type==='game')
 dlg.innerHTML='<header><div>'+(stack.length>1?("<button id=\"back\">"+tr("‹ 返回")+"</button>　"):'')+'<b>'+(type==='player'?tr("玩家档案"):tr("对局详情"))+("</b></div><button id=\"close\">"+tr("关闭 ×")+"</button></header><div id=\"detail\"></div>")
 $('close').onclick=()=>{if(safeLeave())dlg.close()}
 if($('back'))$('back').onclick=()=>openDetail(null,null,true)
 dlg.scrollTop=0
 if(type==='player')playerView(key)
 else gameView(scope.find(g=>g.id===key))
}
function gameView(g){
 const teams=[...new Set(g.players.map(p=>p[3]))].sort((a,b)=>Number(b===g.me?.[3])-Number(a===g.me?.[3]))
 const side=team=>!teams.includes(team)?tr("其他"):!g.me?(tr.en?'Team '+(team+1):'第 '+(team+1)+' 队'):team===g.me[3]?tr("我方"):tr("对方")
 $('detail').innerHTML='<div class="gameSummary"><div><h2>'+E(g.map)+'　'+E(g.mode)+'</h2><p class="note">'+E(g.date)+(" "+tr("· 版本")+" ")+g.build+(" "+tr("· 我的结果")+"　")+result(g,g.me)+'</p></div></div>'+
 ("<div class=\"gameTabs\"><button class=\"on\" data-pane=\"lineup\">"+tr("双方阵容")+"</button><button data-pane=\"chat\">"+tr("聊天记录")+"</button></div>")+
 '<div class="gameBody"><div class="lineup">'+teams.map((team,i)=>{
  let ps=g.players.filter(p=>p[3]===team)
  return '<article class="pad"><h3><span class="teamColor side'+i+'">'+side(team)+'</span>　'+result(g,ps[0])+'</h3>'+table([tr("当时的昵称"),tr("英雄"),tr("关系"),tr("本局组队"),tr("标签")],ps.map(p=>[
   p[0]?link(p[0],p[1]):E(p[1])+tr("（电脑）"),heroIcon(p[2],'leaderboard'),relation(g,p),!p[0]?'—':p[5]==null?tr("未知"):p[5]>0?(tr("组")+" ")+p[5]:'—',tag(p[0])]))+'</article>'
 }).join('')+("</div><article id=\"chatPanel\" aria-label=\""+tr("聊天记录")+"\"></article></div>")+
 '<p class="note">'+g.sources.map(r=>E(r[1])).join('<br>')+'</p>'
 const actions=document.createElement('div')
 actions.className='reviewActions'
 actions.innerHTML=("<button class=\"primary\" id=\"analyzeGame\">"+tr("分析该局 ↗")+"</button>")
 document.querySelector('.gameSummary').appendChild(actions)
 $('analyzeGame').onclick=()=>window.open('/game/'+encodeURIComponent(g.id)+'/analysis','_blank','noopener')
 if(g.valid&&perspective(g,'')){
  actions.insertAdjacentHTML('beforeend',("<button id=\"editGame\">"+tr("批量编辑本局标签")+"</button>"))
  $('editGame').onclick=()=>{editPost(g.id);$('drawer').close()}
 }
 const body=document.querySelector('.gameBody')
 for(const button of document.querySelectorAll('.gameTabs button'))button.onclick=()=>{
  body.classList.toggle('showChat',button.dataset.pane==='chat')
  for(const tab of button.parentElement.children)tab.classList.toggle('on',tab===button)
 }
 showChat(g,teams,side,$('chatPanel'))
}
function chatTime(loop){
 const sec=Math.floor(loop/16)
 return [Math.floor(sec/60),sec%60].map(n=>String(n).padStart(2,'0')).join(':')
}
async function showChat(g,teams,side,panel){
 panel.innerHTML=("<div class=\"head\"><h3>"+tr("聊天记录")+"</h3></div><div role=\"status\" class=\"empty\">"+tr("正在读取录像…")+"</div>")
 let data
 try{data=await req('game/'+g.id+'/chat')}
 catch{data={error:tr("聊天读取失败，请检查小本本服务是否已更新并启动。")}}
 if(!panel.isConnected)return
 if(data.error){
  panel.innerHTML=("<div class=\"head\"><h3>"+tr("聊天记录")+"</h3></div><div class=\"empty\">")+E(data.error)+("<p><button>"+tr("重试")+"</button></p></div>")
  panel.querySelector('button').onclick=()=>showChat(g,teams,side,panel)
  return
 }
 const roster=new Map(g.players.filter(p=>p[0]).map(p=>[p[0],p]))
 const messages=data.messages.map(m=>{
  const p=roster.get(m.id),team=p?.[3]??(teams.includes(m.team)?m.team:-1),nick=p?.[1]||m.name||tr("未知玩家"),hero=p?.[2]||''
  const channel=({All:tr("全体"),Observers:tr("观战"),Enemies:tr("敌方频道")})[m.channel]||''
  const text=E(m.text),who=p?link(p[0],nick):E(nick)
  const html='<li class="side'+teams.indexOf(team)+'"><div class="chatMeta">'+
   ("<time title=\""+tr("录像时间")+"\">")+chatTime(m.loop)+'</time><b class="teamColor">'+side(team)+'</b>'+
   '<span class="chatNick">'+who+'</span><small>'+(hero?heroIcon(hero,'micro'):'')+'</small></div>'+
   '<div class="chatText" dir="auto">'+(channel?'<span class="pill">'+channel+'</span> ':'')+text+'</div></li>'
  return {team,html,search:[nick,hero,m.text].join('\n').toLowerCase()}
 })
 const filters=[{key:null,label:tr("全部")},...teams.map(key=>({key,label:side(key)}))]
 if(messages.some(m=>!teams.includes(m.team)))filters.push({key:-1,label:tr("其他")})
 panel.innerHTML=("<div class=\"chatHeader\"><div class=\"row\"><h3>"+tr("聊天记录")+"</h3><small id=\"chatTotal\" role=\"status\"></small></div>")+
  ("<div class=\"chatFilters\" role=\"group\" aria-label=\""+tr("发言阵营")+"\">")+filters.map(({key,label})=>
   '<button>'+label+' <b>'+F(messages.filter(m=>key===null||m.team===key).length)+'</b></button>').join('')+'</div>'+
  ("<input type=\"search\" id=\"chatQuery\" aria-label=\""+tr("搜索聊天")+"\" placeholder=\""+tr("搜索发言、玩家或英雄")+"\">")+
  (data.partial?("<p class=\"chatWarning\">"+tr("部分录像未能完整读取，聊天可能有缺失。")+"</p>"):'')+'</div>'+
  ("<ol id=\"chatList\" tabindex=\"0\" aria-label=\""+tr("按录像时间排序的聊天")+"\"></ol>")
 const query=$('chatQuery'),list=$('chatList'),buttons=[...panel.querySelectorAll('.chatFilters button')]
 let active=0
 function update(){
  const q=query.value.trim().toLowerCase(),{key,label}=filters[active]
  const rows=messages.filter(m=>(key===null||m.team===key)&&m.search.includes(q))
  buttons.forEach((b,i)=>b.setAttribute('aria-pressed',String(i===active)))
  $('chatTotal').textContent=quantity(rows.length,'条','message')
  const empty=q?tr("没有匹配的聊天"):key===null?tr("本局录像未记录到文字聊天"):tr.en?'No messages from '+label:'录像中没有'+label+'的发言'
  list.innerHTML=rows.length?rows.map(m=>m.html).join(''):'<li class="empty">'+empty+'</li>'
  list.scrollTop=0
 }
 buttons.forEach((b,i)=>b.onclick=()=>{active=i;update()})
 query.oninput=update
 update()
}
function playerView(id){
 focusId=id
 let a=players.get(id),s=a.s,e=a.enemy,rev={w:e.l,l:e.w},aliases=[...names.get(id).aliases].slice(1)
 $('detail').innerHTML='<h2>'+E(name(id))+'</h2><p class="note">'+E(id)+("　"+tr("·　最近出场")+" ")+a.rows[0][0].date.slice(0,10)+(aliases.length?("<br>"+tr("曾用名")+"　")+aliases.map(E).join(tr.en?', ':'、'):'')+'</p>'+
 ("<article class=\"pad\"><label for=\"edit\">"+tr("个人标签 · 多个标签用逗号分开，清空后保存可删除")+"</label><div class=\"row\"><input id=\"edit\" maxlength=\"500\" placeholder=\""+tr("例如　擅长治疗，配合默契")+"\"><button class=\"primary\" id=\"save\">"+tr("保存标签")+"</button><span id=\"saved\"></span></div></article>")+
 cards([[(tr("玩家胜率 ·")+" ")+games(s.n),rate(s),wl(s)],[(tr("同队胜率 ·")+" ")+games(a.ally.n),rate(a.ally),wl(a.ally)],[(tr("对阵时我的胜率 ·")+" ")+games(e.n),rate(rev),(tr("玩家")+" ")+rate(e)+(" "+tr("· 我")+" ")+wl(rev)]])+
 '<div class="tools"><select id="subset">'+[tr("全部出场"),tr("当我队友"),tr("当我对手")].map((s,i)=>opt(i,s)).join('')+'</select>'+[tr("英雄偏好"),tr("地图"),tr("组队搭档"),tr("对局")].map((s,i)=>'<button data-view="'+i+'">'+s+'</button>').join('')+'</div><p class="note" id="sample"></p><article id="stats"></article>'
 $('edit').value=lib.tags[id]||''
 $('edit').oninput=()=>$('saved').textContent=''
 $('edit').onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing)$('save').click()}
 $('save').onclick=async()=>{
  const btn=$('save'),v=$('edit').value.trim();btn.disabled=true
  try{
   let before=lib.tags[id]||''
   while(true){
    const changed=await req('tag',[id,v,before])
    if(!Object.hasOwn(changed,id))break
    before=changed[id]
    if(!confirm(tr("标签已在其他窗口改为「")+before+tr("」。要用此处的输入覆盖吗？")))return
   }
   if(v)lib.tags[id]=v;else delete lib.tags[id]
   if($('save')===btn){$('edit').value=v;$('saved').textContent=tr("已保存")}
   if(tab===1)fillRoster()
  }catch(err){alert(tr("保存失败，请检查本地工具是否仍在运行。"))}
  finally{btn.disabled=false}
 }
 let view=0
 function draw(i){
  view=i
  let sub=+$('subset').value,rows=sub?a.rows.filter(([g,p])=>relation(g,p)===(sub===1?tr("队友"):tr("对手"))):a.rows
  for(let b of $('drawer').querySelectorAll('[data-view]')){b.classList.toggle('on',+b.dataset.view===i);b.onclick=()=>draw(+b.dataset.view)}
  pg.statsList=pg.stats=1;sorts.stats='n'
  let n=rows.length,partied=rows.filter(([g,p])=>p[5]>0&&g.players.some(q=>q!==p&&q[0]&&q[3]===p[3]&&q[5]===p[5])).length
  $('sample').textContent=(tr("下表从该玩家视角统计。共")+" ")+games(n)+(tr.en?", ":"，")+rows.filter(r=>r[0].valid).length+(" "+tr("局有明确胜负。"))+(tr.en?' ':'')+(i===2?(tr("确认组队")+" ")+games(partied)+(tr.en?". Each partner counts separately.":"，多人队按搭档分别计数。"):i===0?tr("偏好按出场占比衡量。"):'')
  if(i===3)matches('stats',rows,true)
  else board('stats',rows,['hero','map','party'][i],[tr("英雄出场与胜率"),tr("地图出场与胜率"),tr("组队次数与胜率")][i],12)
 }
 $('subset').onchange=()=>draw(view);draw(0)
}
$('drawer').oncancel=e=>{if(!safeLeave())e.preventDefault()}
$('drawer').onclose=()=>{$('drawer').innerHTML=''}
window.onbeforeunload=e=>{if($('edit')&&$('edit').value!==(lib.tags[focusId]||'')){e.preventDefault();e.returnValue=true}}
document.addEventListener('click',e=>{
 let b=e.target.closest('button');if(!b)return
 let d=b.dataset
 if(d.nav)render(+d.nav)
 if(d.page){pg[d.page]+=+d.step;redraw[d.page]();$(d.page).scrollIntoView({block:'start'})}
 if(d.player)openDetail('player',d.player)
 if(d.game)openDetail('game',d.game)
})
$('filters').onchange=rebuild
$('reset').onclick=()=>{for(let e of $('filters').querySelectorAll('select'))e.value='';rebuild()}
async function sync(start){
 let btn=$('scan');btn.disabled=true
 try{
  if(start)await req('scan',{})
  let s=await req('status'),active=start||s.busy
  while(s.busy){
   btn.textContent=(tr("读取")+" ")+s.done+' / '+s.total
   await new Promise(r=>setTimeout(r,700));s=await req('status')
  }
  if(s.error)throw Error(s.error)
  if(active){
   if($('drawer').open)await new Promise(r=>$('drawer').addEventListener('close',r,{once:true}))
   await loadLibrary();toast((tr("扫描完成 · 处理")+" ")+quantity(s.new,"份","file")+(tr.en?" · Failed ":" · 读取失败 ")+quantity(lib.errors.length,"份","file"))
  }
 }catch(e){toast((tr("扫描失败 ·")+" ")+e.message)}
 finally{btn.textContent=tr("↻ 扫描新录像");btn.disabled=false}
}
$('scan').onclick=()=>sync(true)
async function editPost(key){
 try{await req('postgame',key);toast((tr("正在打开赛后标签窗口，已打开时可按 Alt + Tab 切换")))}
 catch{toast(tr("请退出旧版本并重新启动工具"))}
}
// Load notes from this installation, independently of GitHub and update checks.
const notesList=$('releaseNotes'),toggleNotes=$('toggleNotes')
function syncNoteToggle(){
 const expanded=!notesList.querySelector('details:not([open])')
 toggleNotes.textContent=expanded?tr("收起全部"):tr("展开全部")
}
toggleNotes.onclick=()=>{
 const expand=!!notesList.querySelector('details:not([open])')
 for(const row of notesList.querySelectorAll('details'))row.open=expand
 syncNoteToggle()
}
notesList.addEventListener('toggle',syncNoteToggle,true)
function markInstalled(){
 const preview=!$('previewLabel').hidden
 for(const row of notesList.querySelectorAll('[data-version]')){
  const current=row.dataset.version===softwareState?.version
  row.classList.toggle('installed',current)
  const badge=row.querySelector('.installedBadge')
  badge.hidden=!current
  badge.textContent=preview?tr("基础版本"):tr("当前版本")
 }
}
async function updatesView(){
 $('main').replaceChildren()
 if(notesList.childElementCount)return
 notesList.innerHTML=`<p class="notesMessage">${tr("正在读取更新记录…")}</p>`
 try{
  const records=await req('release-notes')
  if(!Array.isArray(records)||!records.length)throw Error()
  notesList.innerHTML=records.map((record,index)=>{
   const [title,...items]=record[tr.language||'zh-CN']
   const preview=record.kind==='preview'
   const tag=preview?tr("本次预览"):'v'+record.version
   const intermediate=record.kind==='intermediate'
   return `<details class="versionEntry" data-version="${E(record.version)}"${index?'':' open'}>
    <summary>
     <span class="versionNumber">${E(tag)}<small class="installedBadge" hidden></small>${intermediate?`<small class="buildBadge">${tr("中间版本")}</small>`:''}</span>
     <span class="versionTitle">${E(title)}</span>
     <time>${E(record.date)}</time>
    </summary>
    <ul>${items.map(item=>`<li>${E(item)}</li>`).join('')}</ul>
   </details>`
  }).join('')
  $('previewLabel').hidden=records[0].kind!=='preview'
  toggleNotes.hidden=false
  markInstalled()
  syncNoteToggle()
 }catch{
  notesList.innerHTML=`<p class="notesMessage">${tr("更新记录读取失败。")} <button>${tr("重试")}</button></p>`
  notesList.querySelector('button').onclick=()=>{notesList.replaceChildren();updatesView()}
 }
}
let softwareState,softwareRequest=0,softwareTimer
function paintSoftware(){
 const x=softwareState
 const active=!!lib&&tab===UPDATE_TAB
 const welcome=document.body.classList.contains('starting')
 $('software').hidden=!(active||welcome&&(x?.phase==='failed'||x?.phase==='ready'||x?.busy))
 $('updateHint').hidden=!active
 if(!x)return
 const failed=x.phase==='failed',ready=x.phase==='ready'
 for(const id of ['autoUpdate','firstAuto']){
  if($(id)){$(id).checked=x.enabled;$(id).disabled=false}
 }
 $('appVersion').textContent=$('buildNumber').textContent='v'+x.version
 $('software').classList.toggle('updateError',failed)
 const labels={
  idle:x.enabled?tr("自动更新已开启"):tr("已关闭自动更新，可以手动检查。"),
  checking:tr("正在检查新版本…"),downloading:(tr("正在下载")+" ")+x.target+'　'+x.progress+'%',
  installing:(tr("正在校验并安装")+" ")+x.target+'…',current:tr.status(x.message)||tr("已是最新版本"),
  ready:x.target+(" "+tr("已安装，下次启动自动启用。现在可以继续使用当前版本。")),
  failed:tr.status(x.message)+tr("。当前版本仍可用。"),cancelled:tr("本次更新已取消，继续使用当前版本。"),
  skipped:(tr("已跳过")+" ")+x.target+tr("，手动检查可以重新尝试。")
 }
 $('releaseText').textContent=labels[x.phase]||''
 const entry=document.querySelector('#nav [data-nav="'+UPDATE_TAB+'"]')
 if(entry){
  const signal=failed?'failed':ready?'ready':x.busy?'busy':''
  entry.dataset.update=signal
  entry.title=signal?$('releaseText').textContent:''
  entry.setAttribute('aria-label',pages[UPDATE_TAB]+(signal?' · '+entry.title:''))
 }
 $('checkRelease').hidden=ready||x.busy
 $('checkRelease').textContent=failed?tr("重试"):tr("检查并更新")
 $('cancelRelease').hidden=!(failed||ready||x.busy&&x.phase!=='cancelled')
 $('cancelRelease').textContent=failed?tr("取消本次更新，继续使用旧版"):tr("取消本次更新")
 $('skipRelease').hidden=!x.target||!(failed||ready)
 $('releaseProgress').hidden=x.phase!=='downloading'
 $('releaseProgress').value=x.progress
}
async function setSoftware(action){
 clearTimeout(softwareTimer)
 const serial=++softwareRequest
 try{
  const status=await req('software',action)
  if(serial!==softwareRequest)return
  const changed=status.version!==softwareState?.version
  softwareState=status
  if(changed)markInstalled()
  paintSoftware()
  if(action==='cancel'||action==='skip')toast($('releaseText').textContent)
 }catch{
  if(action){paintSoftware();toast(tr("未能保存更新选项，请检查运行窗口。"))}
 }finally{
  if(serial===softwareRequest)softwareTimer=setTimeout(()=>setSoftware(),softwareState?.busy?650:10000)
 }
}
$('autoUpdate').onchange=e=>setSoftware(e.target.checked?'enable':'disable')
$('checkRelease').onclick=()=>setSoftware('check')
$('cancelRelease').onclick=()=>setSoftware('cancel')
$('skipRelease').onclick=()=>setSoftware('skip')
function openMerge(){
 const dialog=$('mergeDialog'),path=$('oldFolder'),pick=$('pickOld'),go=$('mergeGo'),cancel=$('mergeCancel')
 const status=$('mergeStatus'),summary=$('mergeSummary'),info=$('mergeInfo')
 const labels={replay_folder:tr("录像目录"),live:tr("赛前浮窗"),post_popup:tr("赛后弹窗"),situation_live:tr("局势直播"),situation_recap:tr("终局回顾"),situation_style:tr("直播样式"),brief:tr("局中简报"),score_hud:tr("游戏内浮窗")}
 let token='',done=false,busy=false,needsFolder=false
 function reset(message=''){
  token=''
  summary.hidden=true
  go.hidden=false
  go.textContent=tr("预览数据")
  status.className=message?'problem':''
  status.textContent=message
 }
 function working(on){
  busy=path.disabled=pick.disabled=go.disabled=cancel.disabled=on
 }
 function line(text,cls=''){
  const p=document.createElement('p')
  p.textContent=text;p.className=cls;info.append(p)
 }
 function show(r){
  summary.hidden=false
  $('mergeCounts').innerHTML=[[r.games,tr("新增对局")],[r.tags,tr("更新玩家标签")],[r.settings.length,tr("补充设置")]]
   .map(([n,label])=>'<div><b>'+F(n)+'</b>'+label+'</div>').join('')
  info.replaceChildren()
  if(!done)line((tr("旧库")+"　")+r.source,'location')
  if(r.changed){
   line((tr.en?'Replay records to include · '+F(r.files)+'. Each match counts once.':(tr("纳入")+" ")+F(r.files)+(" "+tr("份录像记录，同一局只计一次。")))+(r.combined?tr.en?' Players with combined tags · '+F(r.combined):(tr("合并")+" ")+F(r.combined)+(" "+tr("位玩家的新旧标签。")):''))
   if(r.settings.length)line(tr("沿用旧版的")+r.settings.map(k=>labels[k]).join(tr.en?', ':'、')+(tr.en?'.':'。'))
   if(r.settings.includes('replay_folder'))line((tr("录像目录")+"　")+r.folder,'location')
   if(!done)line(tr("确认后先备份当前数据库，再合并。当前设置优先，同一玩家的不同标签会合并。"))
  }
  if(r.conflicts)line(tr.en?"Conflicting paths · "+F(r.conflicts)+". Current matches will be kept.":F(r.conflicts)+(" "+tr("份同路径录像对应不同对局，保留当前记录。")),'warning')
  if(r.tooLong)line(tr.en?"Players over the 500-character limit · "+F(r.tooLong)+". Current tags will be kept. Check the old library.":F(r.tooLong)+(" "+tr("位玩家的标签合并后会超过 500 字，保留当前内容。请到旧版核对。")),'warning')
  if(r.skipped)line(tr.en?"Unreadable or incompatible records skipped · "+F(r.skipped):(tr("跳过")+" ")+F(r.skipped)+(" "+tr("条读取失败或格式不兼容的记录。")),'warning')
  if(r.needsFolder)line(tr("录像目录不可用。请另行选择原录像所在的文件夹，战绩和标签仍可保留。"),'warning')
  if(r.backup)line((tr("合并前备份")+"　")+r.backup,'location')
  if(r.restart)line(tr("数据已保存，请重启新版以应用设置。"),'warning')
 }
 async function run(browse=false){
  if(busy)return
  if(done){
   dialog.close()
   if(needsFolder&&lib){render(3);$('folderPath').focus()}
   return
  }
  working(true)
  try{
   if(browse){
    const value=await req('migration/pick',{})
    if(value?.error){reset(value.error);return}
    if(!value)return
    path.value=value
    reset()
   }
   const folder=path.value.trim()
   if(!folder){reset(tr("请先选择旧版本文件夹。"));return}
   status.className=''
   status.textContent=token?tr("正在备份并合并，请保持运行窗口开启…"):tr("正在检查旧版数据…")
   const r=await req(token?'migration/merge':'migration/preview',{folder,token})
   if(r.error){reset(r.error);return}
   token=r.token||''
   done=!!r.backup
   needsFolder=r.needsFolder
   show(r)
   if(done){
    status.className='done'
    status.textContent=tr("合并完成，旧版数据已保留。")
    $('mergeSource').hidden=$('mergeHelp').hidden=cancel.hidden=true
    try{await loadLibrary()}catch{line(tr("已合并，请刷新页面查看。"),'warning')}
    go.textContent=needsFolder?tr("选择录像目录"):tr("完成")
   }else{
    status.textContent=r.changed?tr("请核对本次合并内容"):tr("没有可新增的数据，当前库保持不变。")
    go.textContent=tr("确认合并")
    go.hidden=!r.changed
   }
  }catch{reset(token?tr("连接中断，请刷新页面核对合并结果。"):tr("无法读取旧库，请检查运行窗口，或粘贴文件夹路径。"))}
  finally{working(false)}
 }
 path.value=''
 $('mergeSource').hidden=$('mergeHelp').hidden=cancel.hidden=false
 $('mergeHelp').open=false
 reset()
 path.oninput=()=>reset()
 path.onkeydown=e=>{if(e.key==='Enter'&&!token)run()}
 pick.onclick=()=>run(true)
 go.onclick=()=>run()
 cancel.onclick=()=>dialog.close()
 dialog.oncancel=e=>{if(busy)e.preventDefault()}
 dialog.showModal()
}
$('mergeFromLibrary').onclick=openMerge
$('copyInstall').onclick=async()=>{
 const path=$('installFolder')
 try{await navigator.clipboard.writeText(path.value);toast(tr("已复制启动目录，粘贴到文件资源管理器地址栏即可打开"))}
 catch{path.select();toast((tr("请按 Ctrl + C 复制目录")))}
}
setSoftware()
async function checkUpdates(){
 try{
  if(!lib||document.hidden||$('mergeDialog').open)return
  let x=await req('updates')
  if($('postStatus'))$('postStatus').textContent=tr.status(x.message)
  const editingFolder=$('folderPath')&&($('folderPath').value!==lib.root||$('chooseFolder').disabled)
  if(x.revision!==lib.revision&&!editingFolder&&!x.busy&&!$('scan').disabled&&!$('drawer').open&&!document.activeElement?.matches('input,select')){
   await loadLibrary(true)
  }
 }catch{}finally{setTimeout(checkUpdates,3000)}
}
checkUpdates()
loadLibrary().then(()=>{if(lib)return sync(false)}).catch(e=>{$('main').textContent=tr("数据库加载失败，请重新启动工具。")+e.message})

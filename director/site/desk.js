"use strict"
const $=id=>document.getElementById(id), esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const tabs=['主编','分镜','提示词','制片检查','本地模型'], colors=['#75a8ac','#dbaf96','#98af87','#bbaee3']
let data,p,tab=0,ix=-1,time=0,playing=false,origin=0,timer,db,scope,custom=[],dirty=false,req=0,editing=false,stale=false
function toast(s){$('toast').innerText=s;$('toast').hidden=false;clearTimeout(timer);timer=setTimeout(()=>$('toast').hidden=true,3600)}
function setState(){ $('state').textContent=dirty?'● 未保存':data.demo?'● 本机示例':'● 本机项目' }
function changed(){dirty=true;stale=true;req++;setState()}
function dump(name,info,type="text/plain"){
 const a=document.createElement('a');a.download=name;a.href=URL.createObjectURL(new Blob([info],{type}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
}
const json=v=>JSON.stringify(v,null,2)
function intro(){
 const c=data.report.cost
 $('intro').innerHTML='<div class="series"><div class="eyebrow">MY ・ EP '+String(p.episode).padStart(2,'0')+'　/　剧本开发</div><h1>'+esc(p.title)+'</h1><small>'+esc(p.ms)+'</small></div>'+
 [[p.shots.length,'镜头'],[p.duration+' s','成片目标'],[p.speed.toFixed(2)+'×','对白速度'],[c.episode,'credits 预估']].map(([x,k],i)=>'<div class="stat '+(i?'':'push')+'">'+x+'<small>'+k+'</small></div>').join('')
 $('status').textContent=(p.notes||'')+'　·　所有在线生成均关闭　·　字体预览优先使用本机 Classic'
 setState()
}
const list=()=>p.assets.concat(custom), shot=()=>p.shots[ix], asset=id=>list().find(x=>x.id===id)
function photo(a){
 if(!a)return '<div class="photo">参考待补</div>'
 if(a.url)return '<div class="photo">'+(a.video?'<video muted playsinline preload="metadata" src="'+esc(a.url)+'#t=0.1"></video>':'<img src="'+esc(a.url)+'" alt="">')+'</div>'
 if(!a.file)return '<div class="photo">'+esc(a.title)+'</div>'
 const style=a.panel===undefined?'center / cover':(Number(a.panel)*50)+'% center / 300% 100%'
 return '<div class="photo" style="background:url(/asset/'+encodeURIComponent(a.id)+') '+style+' no-repeat"></div>'
}
function crop(a){return a&&['角色','构图'].includes(a.kind)?'pic portrait':'pic'}
function library(){
 const old=$('kind').value
 $('kind').innerHTML=['全部',...new Set(list().map(a=>a.kind))].map(v=>'<option>'+esc(v)+'</option>').join('')
 $('kind').value=[...$('kind').options].some(o=>o.value===old)?old:'全部'
 const q=$('query').value.trim().toLowerCase()
 $('assets').innerHTML=list().filter(a=>($('kind').value==='全部'||$('kind').value===a.kind)&&a.title.toLowerCase().includes(q)).map(a=>'<button draggable="true" data-asset="'+esc(a.id)+'" class="'+(a.id===shot()?.asset?'chosen':'')+'" title="'+esc(a.title)+'"><span class="'+crop(a)+'">'+photo(a)+'</span><span class="caption">'+esc(a.title)+'</span></button>').join('')||'<small>暂无匹配项</small>'
}
function bind(id){
 if(!asset(id))return
 pause();shot().asset=id;changed();library();rail();seek(time,true);audit();toast(shot().id+' 已绑定 · 请保存版本')
}
function tx(type,fn){
 return new Promise((resolve,reject)=>{const tr=db.transaction('media',type),r=fn(tr.objectStore('media'));tr.oncomplete=()=>resolve(r.result);tr.onabort=tr.onerror=()=>reject(tr.error)})
}
function media(m){return {id:m.id,title:m.file.name,kind:m.file.webkitRelativePath?.split('/')[0]||'本地',url:URL.createObjectURL(m.file),video:m.file.type.startsWith('video/')}}
async function memory(){
 scope=JSON.stringify([data.projectKey,p.title,p.episode])
 db=await new Promise((ok,bad)=>{const r=indexedDB.open('layar-desk-v2',1);r.onupgradeneeded=()=>r.result.createObjectStore('media',{keyPath:'id'}).createIndex('project','scope');r.onsuccess=()=>ok(r.result);r.onerror=()=>bad(r.error)})
 custom=(await tx('readonly',s=>s.index('project').getAll(scope))).map(media)
}
async function importFiles(files){
 if(!db)return toast('请允许浏览器使用本地存储')
 let n=0
 for(const f of [...files]){
  if(!/^(image\/(jpeg|webp|png|gif)|video\/(mp4|quicktime|webm))$/.test(f.type))continue
  const m={scope,id:'local-'+crypto.randomUUID(),file:f}
  try{await tx('readwrite',s=>s.put(m));custom.unshift(media(m));n++}catch{toast('本地空间不足');break}
 }
 $('query').value='';$('kind').value='全部';library();toast('已导入 '+n+' 份文件 · 仅存此浏览器')
}
function rail(){
 $('summary').textContent=p.shots.length+' 镜　·　'+p.jobs.length+' 组　·　'+p.duration+' 秒'
 $('rail').innerHTML=p.shots.map((r,i)=>'<button data-i="'+i+'" style="--mark:'+(r.job?colors[p.jobs.findIndex(j=>j.id===r.job)%4]:'#646b74')+'"><span class="'+crop(asset(r.asset))+'">'+photo(asset(r.asset))+'</span><small>'+esc(r.id)+'　'+r.start.toFixed(2)+'s</small><span class="caption">'+esc(r.title)+'</span></button>').join('')
 mark()
}
function mark(){
 for(const b of $('rail').children)b.classList.toggle('chosen',+b.dataset.i===ix)
 for(const b of $('assets').querySelectorAll('button'))b.classList.toggle('chosen',b.dataset.asset===shot()?.asset)
 const r=$('rail'),b=r.children[ix]
 if(b&&(b.offsetLeft-r.offsetLeft<r.scrollLeft||b.offsetLeft-r.offsetLeft+b.offsetWidth>r.scrollLeft+r.clientWidth))r.scrollLeft=b.offsetLeft-r.offsetLeft-r.clientWidth/3
}
function seek(v,force=false){
 time=Math.min(p.duration,Math.max(0,v))
 $('seek').value=time;$('clock').textContent=time.toFixed(2)+' / '+p.duration+'s'
 const n=p.shots.findIndex(r=>r.end>time),i=n===-1?p.shots.length-1:n
 if(i===ix&&!force)return
 ix=i;mark();frame();if(tab===0&&playing&&$('side').querySelector('.callout')){const t=$('side').scrollTop;panel();$('side').scrollTop=t}else if(tab!==3||force)panel()
}
function frame(){
 const r=shot()
 $('number').textContent=r.id+' · '+(r.voice||'无对白')
 $('frame').innerHTML=photo(asset(r.asset))+(r.super?'<span class="super">'+esc(r.super)+'</span>':'')+(r.line?'<div class="subtitle" lang="ms">'+esc(r.line)+'</div>':'')
}
function pause(){playing=false;$('play').innerText='▶'}
function tick(t){if(!playing)return;seek((t-origin)/1000);if(time>=p.duration)pause();else requestAnimationFrame(tick)}
function toggle(){
 if(playing)return pause()
 if(time>=p.duration)seek(0)
 playing=true;$('play').innerText='Ⅱ';origin=performance.now()-1000*time;requestAnimationFrame(tick)
}
function jump(i){pause();seek(p.shots[Math.max(0,Math.min(i,p.shots.length-1))].start,true)}
function title(r){return '<div class="eyebrow">'+esc(r.id)+'　'+r.start.toFixed(2)+' – '+r.end.toFixed(2)+' s</div><h2>'+esc(r.title)+'</h2>'}
function editor(r){
 let out='<div class="eyebrow">STORY EDITOR　/　剧本主编</div><h2>'+esc(p.editorDraft||'待首次盲读')+'</h2><p>'+esc(p.goal)+'</p>'
 out+='<div class="callout"><h3>'+esc(r.id)+' · '+esc(r.title)+'</h3><p>'+esc(r.action)+'</p><small>'+esc(r.speaker)+'　'+esc(r.line)+'</small></div>'
 out+='<div class="row"><button id="blind">导出盲读稿 ↓</button><button id="goedit">改这场戏 →</button></div>'
 if(p.editorStale||dirty)out+='<p class="label">下方为上一稿意见 · 改稿后请重新盲读</p>'
 out+=(p.editor||[]).map(x=>'<button class="note" data-at="'+esc(x.at)+'"><span class="index">'+esc(x.at)+'</span><b>'+esc(x.title)+'</b><p>'+esc(x.body)+'</p></button>').join('')
 return out+'<h3>下一集的问题</h3><p>'+esc(p.cliff)+'</p><small>主编评语来自独立读稿。实际追看和付费意愿仍要观众验证。</small>'
}
function field(k,name,r,area=false){return '<label>'+name+(area?'<textarea rows="2" data-key="'+k+'">'+esc(r[k])+'</textarea>':'<input data-key="'+k+'" value="'+esc(r[k])+'">')+'</label>'}
function script(r){
 return title(r)+field('action','可见动作',r,true)+field('expression','微表情',r,true)+field('transition','转场与声音',r)+
 '<div class="row">'+field('speaker','说话人',r)+'<label>声源<select data-key="voice">'+['','现场','OS','设备'].map(v=>'<option value="'+v+'" '+(v===r.voice?'selected':'')+'>'+(v||'无对白')+'</option>').join('')+'</select></label><label>对嘴秒数<input type="number" min="0" step=".1" data-key="sync" value="'+r.sync+'"></label></div>'+field('line','马来文字幕 · Classic · 无标点',r)+
 '<div class="row"><button id="check">重新检查</button><small>只变速现场对白及对应画面</small></div>'
}
function promptPanel(r){
 const j=data.prompts.find(x=>x.id===r.job),a=asset(r.asset)
 const q=encodeURIComponent((a?.title||r.title)+' Malaysia drama cinematography')
 let t=title(r)+'<div class="row"><a target="_blank" rel="noopener noreferrer" href="https://www.google.com/search?tbm=isch&amp;q='+q+'">按参考名称找图 ↗</a><small>点击后向搜索引擎发送名称</small></div>'
 if(!j)return t+'<p>插镜 · 计划使用自有素材或本地制作。使用前确认素材和权利。</p><pre>'+esc(r.action+' '+r.expression+' '+r.transition)+'</pre>'
 return t+'<h3>'+esc(j.id)+' 组 · '+j.seconds+' 秒 · '+esc(j.images.map(k=>asset(k)?.title||'参考待补').join(' / '))+'</h3>'+['still','video'].map((k,i)=>'<button data-copy="'+k+'">复制'+(i?'视频时间线':'静帧提示词')+'</button><pre>'+esc(j[k])+'</pre>').join('')+'<small>对白按原速生成，剪辑时声画同步变速。设备声与 OS 另录。</small>'
}
function budget(){
 const c=data.report.cost,n=p.budget.episodes
 return '<div class="eyebrow">PRODUCER　/　执行制片人</div><h2>'+data.report.status+' · '+data.report.issues.length+' 项</h2><div class="callout"><h3>'+c.episode+' credits / 集　·　全季 '+c.total+' / '+c.limit+'</h3><p>'+n+' 集同配比 '+c.base+' ＋ 预留 '+c.reserve+'</p><small>静态规划价 · 无扣费权限</small></div><label>集数<select id="episodes">'+Array.from({length:11},(_,i)=>'<option '+(i+40===n?'selected':'')+'>'+(40+i)+'</option>').join('')+'</select></label><div class="row">'+p.jobs.map((j,i)=>'<label>'+esc(j.id)+' · '+j.seconds+'s<select data-job="'+i+'">'+Object.entries({cloud:'云端 '+j.quote,local:'本机试验',reuse:'复用'}).map(([k,v])=>'<option value="'+k+'" '+(j.mode===k?'selected':'')+'>'+v+'</option>').join('')+'</select></label>').join('')+'</div><div class="row"><button id="report">导出复核单 ↓</button><button id="check">重新检查</button></div>'+
 data.report.issues.map(x=>'<div class="note"><span class="index">'+esc(x.stage+' · '+x.ref+' · '+x.level)+'</span><b>'+esc(x.reason)+'</b><p>'+esc(x.fix)+'</p></div>').join('')
}
function local(){
 return '<div class="eyebrow">ON DEVICE　/　h3.c</div><h2>'+(data.local?'已发现路径 · 待试机':'未配置本机模型')+'</h2><p>先用一个非对白动作试机。检查皮肤、手部与视线，再决定能否用于插镜。失败不会转到云端。</p><div class="callout"><h3>本机检查</h3><p>在 director 目录运行以下命令。将 PLAN 换成项目文件路径。</p></div><pre>python3 h3_local.py PLAN '+esc(shot().job||p.jobs[0]?.id||'A')+'</pre><p>默认只打印提示词。自备 h3.c 和权重后配置 LAYAR_H3、LAYAR_H3_WEIGHTS。额外加 --render-test 才会跑 512 × 512 短测。</p><a href="https://github.com/antirez/h3.c" target="_blank" rel="noreferrer">查看引擎与设备要求 ↗</a>'
}
function panel(){
 $('tabs').innerHTML=tabs.map((v,i)=>'<button data-tab="'+i+'" class="'+(i===tab?'active':'')+'">'+v+'</button>').join('')
 $('side').innerHTML=[editor,script,promptPanel,budget,local][tab](shot())
}

async function audit(save=false){
 if(editing)return false
 const serial=++req
 if(save){pause();editing=true;$('save').disabled=true;$('desk').inert=true}
 try{
  const response=await fetch(save?'/save':'/audit',{method:'POST',headers:{'X-Desk':'1','Content-Type':'application/json'},body:json({revision:data.revision,shots:p.shots,jobs:p.jobs,episodes:p.budget.episodes})})
  const packet=await response.json()
  if(!response.ok)throw Error(packet.error)
  if(serial!==req)return false
  data=packet;p=data.plan;stale=false
  if(save){if(data.demo)dump('project.json',json(p),'application/json');dirty=false;toast(data.demo?'示例仅下载到本机':'已保存 · 上一版已归档')}
  intro();if(tab!==1)panel();return true
 }catch(e){toast(e.message);return false}
 finally{if(save){editing=false;$('save').disabled=false;$('desk').inert=false}}
}
async function select(i){tab=i;pause();$('side').scrollTop=0;if(stale&&(tab===2||tab===3)){if(!await audit())return}else panel()}
function wire(){
 $('tabs').onclick=e=>{if(e.target.dataset.tab)select(+e.target.dataset.tab)}
 $('side').onfocusin=e=>{if(e.target.matches('textarea,input,select'))pause()}
 $('side').oninput=e=>{
  const el=e.target,k=el.dataset.key
  if(k){shot()[k]=k==='sync'?Number(el.value):el.value;changed();frame()}
 }
 $('side').onchange=e=>{
  const el=e.target
  if(el.dataset.job!==undefined)p.jobs[+el.dataset.job].mode=el.value
  else if(el.id==='episodes')p.budget.episodes=Number(el.value)
  else return
  changed();audit()
 }
 $('side').onclick=async e=>{
  const b=e.target.closest('button');if(!b)return
  if(b.dataset.at){const i=p.shots.findIndex(r=>r.id===b.dataset.at);if(i>=0)jump(i)}
  if(b.dataset.copy){try{await navigator.clipboard.writeText(data.prompts.find(j=>j.id===shot().job)[b.dataset.copy]);toast('已复制')}catch{toast('请手动选择下方文本复制')}}
  if(b.id==='goedit')select(1)
  if(b.id==='report'&&await audit())dump('review.md',data.review)
  if(b.id==='check')select(3)
  if(b.id==='blind')dump('blind.txt',p.shots.map(x=>[x.start+'–'+x.end+'s',x.action,x.expression,x.super||'',x.voice,x.line].filter(Boolean).join('　')).join('\n\n'))
 }
 $('download').onclick=async()=>{if(await audit())dump('director-plan.json',json({...p,prompts:data.prompts,report:data.report}),'application/json')}
 $('save').onclick=()=>audit(true)
 $('rail').onclick=e=>{const b=e.target.closest('button');if(b)jump(+b.dataset.i)}
 $('assets').onclick=e=>{const b=e.target.closest('button');if(b)bind(b.dataset.asset)}
 $('assets').ondragstart=e=>{const b=e.target.closest('button');if(b)e.dataTransfer.setData('text/plain',b.dataset.asset)}
 $('query').oninput=$('kind').onchange=library
 $('prev').onclick=()=>jump(ix-1);$('next').onclick=()=>jump(ix+1)
 $('seek').max=p.duration;$('seek').oninput=e=>{pause();seek(Number(e.target.value))}
 $('play').onclick=toggle
 $('add').onclick=()=>$('files').click();$('folder').onclick=()=>$('folders').click()
 $('files').onchange=$('folders').onchange=async e=>{await importFiles(e.target.files);e.target.value=''}
 document.ondragover=e=>e.preventDefault()
 document.ondrop=e=>{e.preventDefault();if(e.dataTransfer.files.length)importFiles(e.dataTransfer.files);else if(e.target.closest('#screen'))bind(e.dataTransfer.getData('text/plain'))}
 window.onbeforeunload=e=>{if(dirty){e.preventDefault();e.returnValue=''}}
 document.onkeydown=e=>{
  if(editing||e.target.matches('input,textarea,select,button'))return
  if(e.key===' '){e.preventDefault();toggle()}
  if(e.key==='ArrowLeft')jump(ix-1);if(e.key==='ArrowRight')jump(ix+1)
 }
}
async function start(){
 data=await (await fetch('/project')).json();p=data.plan
 try{await memory()}catch{toast('本地素材存储不可用')}
 intro();library();rail();wire();seek(0,true)
 if(p.shots.some(r=>!asset(r.asset)))toast('部分本地参考缺失，请在导入时使用的浏览器中查看')
}
start().catch(e=>{toast('项目未载入 · '+e.message);console.error(e)})


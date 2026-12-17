'use strict'
const el=id=>document.getElementById(id)
const tag=(name,cls,txt)=>{const node=document.createElement(name);node.className=cls||'';if(txt!=null)node.textContent=txt;return node}
const show=(node,...children)=>{node.replaceChildren(...children);return node}
const link=(url,cls)=>{const a=tag('a',cls);a.href=url;a.rel='noreferrer';a.target='_blank';return a}
const state=x=>x.conclusion||x.status
const status=x=>({success:'通过',failure:'失败',in_progress:'运行中',queued:'排队中',cancelled:'已取消',skipped:'跳过',completed:'已完成',pending:'等待中',timed_out:'超时'})[x]||x||'待核'
const tone=x=>['success','通过','已连接','已完成','已检查','本机自动'].includes(x)?'ok':['failure','失败','超时','需修复'].includes(x)?'bad':'wait'
const badge=v=>tag('span','badge '+tone(v),status(v))
const stamp=v=>v?new Date(v).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',timeZone:'Asia/Kuala_Lumpur',hour12:false}):'未知'
let project={},github={}
function stats(){
 const films=project.episodes||[],orders=project.orders||[],cost=orders.reduce((s,o)=>s+o.cost,0),jobs=orders.reduce((s,o)=>s+o.completed,0),target=project.target||0,cap=project.cap||0
 function card(t,n,u,frac){const x=tag('div','metric');x.append(tag('p','dim',t),tag('b','',n),tag('em','',u));if(frac!==null){const i=tag('i');i.style.width=(Math.min(frac,1)*100)+'%';x.append(show(tag('div','track'),i))}return x}
 const last=(github.runs||[])[0]
 show(el('stats'),card('审片版已导出',films.filter(f=>f.ready).length,target?'/ '+target+' 集':'集',target?films.filter(f=>f.ready).length/target:0),card('Higgsfield 回片',jobs,'/ '+orders.reduce((s,o)=>s+o.count,0)+' 条',jobs/Math.max(1,orders.reduce((s,o)=>s+o.count,0))),card('本剧订单报价合计',cost,'/ '+cap+' credits',cap?cost/cap:0),card('GitHub 最近运行',last?'#'+last.run_number:'—',last?status(state(last)):'暂无记录',null))
}
function play(e,at=0,mode='full',note=e.note){
 const video=document.querySelector('video'),blind=mode==='audio'
 video.muted=mode==='silent'
 video.classList.toggle('blind',blind)
 video.onloadedmetadata=()=>{video.currentTime=Math.max(0,at-.5)}
 video.src='/media/'+e.id+'.mp4?rev='+encodeURIComponent(e.sha256||'')
 show(el('caption'),tag('b','',e.id+'　'+(blind?'只听声音':e.name)),tag('p','',blind?'先复述听到的原句，再对照台词。':note))
 el('viewer').showModal()
 video.play().catch(()=>{})
}
el('viewer').onclose=()=>{const v=document.querySelector('video');v.onloadedmetadata=null;v.pause();v.removeAttribute('src');v.load()}
function drawReview(){
 const group=el('issues'),selected=el('episode').value
 show(group)
 let pending=0,total=0
 for(const e of project.episodes||[]){
  if(selected&&e.id!==selected)continue
  for(const item of e.review||[]){
   const key=JSON.stringify(['layar-review',e.sha256,e.id,item.at,item.title,item.detail])
   const options=['待复核','通过','退修']
   const row=tag('article','issue'),jump=tag('button','jump','▶ '+e.id+'　'+Number(item.at).toFixed(2)+' s')
   jump.disabled=!e.ready
   jump.onclick=()=>play(e,item.at,el('listen').value,item.detail)
   const decision=tag('select')
   decision.setAttribute('aria-label',e.id+' '+item.title)
   for(const t of options)decision.append(tag('option','',t))
   decision.disabled=!e.sha256
   try{const saved=e.sha256&&localStorage.getItem(key);if(options.includes(saved))decision.value=saved}
   catch{decision.disabled=true;el('saveInfo').textContent='浏览器已禁用本地存储，复核标记不可用。'}
   total++
   if(decision.value!=='通过')pending++
   else if(el('pending').checked)continue
   decision.onchange=()=>{
    try{localStorage.setItem(key,decision.value);drawReview()}
    catch{decision.value='待复核';el('saveInfo').textContent='本地保存失败，请检查浏览器存储权限。'}
   }
   decision.className=decision.value==='退修'?'bad':decision.value==='通过'?'ok':'wait'
   row.append(jump,show(tag('div'),tag('b','',item.title),tag('p','',item.detail)),decision)
   group.append(row)
  }
 }
 if(!group.children.length)group.append(tag('p','dim',total?'当前筛选下没有待核项':'暂无时间码记录'))
 el('remaining').textContent=pending+' / '+total+' 项需复核'
}
el('pending').onchange=el('episode').onchange=drawReview
function drawProject(d){
 project=d
 const filter=el('episode'),selection=filter.value
 show(filter,new Option('全部',''),...(d.episodes||[]).map(e=>new Option(e.id,e.id)))
 filter.value=selection
 drawReview()
 el('title').textContent=d.title||'制片总览'
 el('local').textContent='本机 · '+stamp(d.updated)
 show(el('films'),...(d.episodes||[]).map(e=>{
 const b=tag('button','film'),poster=tag('div','poster')
 if(e.ready){const im=tag('img');im.src='/media/'+e.id+'.jpg';im.alt=e.name;poster.append(im);b.onclick=()=>play(e)}else b.disabled=true
 poster.append(tag('span','tag',e.id),tag('span','duration',e.ready?'▶ '+e.duration+'s':'待剪'))
 b.append(poster,tag('b','',e.name),tag('span','dim',e.status));return b}))
 if(!d.episodes?.length)el('films').textContent='未加载本地审片报告'
 show(el('process'),...(d.tasks||[]).map(([name,v,desc],j)=>{
 const a=tag('details'),title=tag('summary');title.append(tag('small','',String(j+1).padStart(2,'0')),name,' ',badge(v));a.append(title,tag('p','',desc));return a}))
 show(el('notes'),...(d.notes||[]).map(s=>tag('p','',s)));stats()
}
function drawGit(g){
 github=g;const [first]=g.runs||[]
 el('conn').className=g.live?'ok':'wait';el('conn').textContent=g.live?'已连接':'离线快照'
 const latest=el('latest');show(latest);show(el('runs'))
 if(!first){latest.textContent='暂时没有可用的运行记录，点击上方仓库查看。';stats();return}
 const job=link(first.url,'line job');job.append(tag('b','',first.name+' #'+first.run_number+' ↗'),badge(state(first)));latest.append(job)
 for(const j of g.jobs||[])for(const s of j.steps||[]){
 const st=state(s),dt=s.completed_at&&s.started_at?Math.max(0,Math.round((Date.parse(s.completed_at)-Date.parse(s.started_at))/1000))+'s':''
 const text=s.name.replace(/^Run /,'').replace('sudo apt-get update && sudo apt-get install -y ffmpeg','安装 FFmpeg').replace('python3 -m pip install Pillow','安装图像依赖').replace('actions/checkout@v4','检出仓库').replace('actions/setup-python@v5','配置 Python').replace('bash ci/check.sh','运行制片与剪辑测试').replace(/^python3 .*producer.py.*/,'生成制片报告')
 latest.append(show(tag('div','step'),tag('i','dot '+tone(st),st==='success'?'✓':st==='failure'?'×':'·'),tag('span','',text),tag('small','dim',dt)))}
 for(const r of g.runs){const l=link(r.url,'run');const k=tag('div');k.append(tag('b','','#'+r.run_number+'　'+r.head_branch+' · '+r.event),tag('p','dim',stamp(r.created_at)+'　'+r.head_sha.slice(0,7)));l.append(k,badge(state(r)),tag('span','','↗'));el('runs').append(l)}
 el('time').textContent='GitHub 数据时间　'+stamp(g.at*1000)+'　MYT';stats()
}
let lastProject=''
async function refresh(){el('reload').disabled=true
 await Promise.all([fetch('/studio').then(r=>r.json()).then(d=>{let next=JSON.stringify(d);if(lastProject!==next){drawProject(d);lastProject=next}}).catch(()=>el('local').textContent='本机报告不可用'),
 fetch('/actions').then(r=>r.json()).then(drawGit).catch(()=>{el('conn').textContent='连接中断';el('conn').className='wait'})]);el('reload').disabled=false}
function openTab(tab){
 for(const b of document.querySelectorAll('nav button')){b.classList.toggle('on',tab===b.dataset.tab);b.setAttribute('aria-pressed',String(tab===b.dataset.tab))}
 el('review').classList.toggle('hidden',tab!=='review')
 el('work').classList.toggle('hidden',tab!=='all');el('cols').classList.toggle('single',tab==='git');el('cols').classList.toggle('hidden',tab==='flow'||tab==='review');el('flow').classList.toggle('hidden',tab==='git'||tab==='review');el('detail').classList.toggle('hidden',tab==='git'||tab==='review')
}
for(const b of document.querySelectorAll('nav button'))b.onclick=()=>{location.hash=b.dataset.tab;openTab(b.dataset.tab)}
window.onhashchange=()=>openTab(location.hash.slice(1)||'all');window.onhashchange()
el('reload').onclick=refresh;refresh();setInterval(refresh,30000)
